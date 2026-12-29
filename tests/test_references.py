"""Verify read-only reference checks against a temporary Home Assistant registry."""

import json
from types import MappingProxyType
from types import SimpleNamespace as NS
from unittest.mock import Mock

import pytest
import test_real_registry
from homeassistant.components.matter.helpers import get_node_device_identifier
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.matter_keeper import references as refs
from custom_components.matter_keeper.diagnostics import async_get_config_entry_diagnostics
from custom_components.matter_keeper.model import Record, Rejected

home = test_real_registry.home


@pytest.fixture
async def recovered(home):
    home.old, home.new = await test_real_registry.pair(home)
    home.row = home.keeper.rows[0]
    hass = home.keeper.hass
    for domain in ("automation", "group", "script", "scene"):
        hass.config.components.add(domain)
    hass.config_entries.async_entries.return_value = []
    return home


async def test_pairing_ids_follow_live_registry_without_checking_references(recovered, monkeypatch):
    h = recovered
    before = h.keeper.vault.file.read_bytes()
    lookup = Mock(return_value=[])
    monkeypatch.setattr(refs.automation, "automations_with_device", lookup)
    monkeypatch.setattr(refs.group, "groups_with_entity", lookup)
    with monkeypatch.context() as patch:
        inventory = Mock(return_value=h.keeper.inventory())
        connection = Mock(wraps=h.keeper.connection)
        patch.setattr(h.keeper, "inventory", inventory)
        patch.setattr(h.keeper, "connection", connection)
        row = h.keeper.status()["saved"][0]
        inventory.assert_called_once_with()
        connection.assert_called_once_with()
    assert row["pairing_ids"] == {"current": "light.spot_7", "previous": "light.spot_3"}
    assert h.keeper.vault.file.read_bytes() == before
    test_real_registry.assert_unchanged(h, h.old, h.new)
    await h.keeper.change({"action": "approve", "tokens": [row["review"]["token"]]})
    assert h.keeper.status()["saved"][0]["pairing_ids"] == {
        "current": "light.spot_3",
        "previous": "light.spot_3_previous_3",
    }
    h.entities.async_update_entity("light.spot_3", new_entity_id="light.reading")
    h.entities.async_update_entity("light.spot_3_previous_3", new_entity_id="light.old")
    assert h.row.light_id == "light.spot_3"
    assert h.keeper.status()["saved"][0]["pairing_ids"] == {
        "current": "light.reading",
        "previous": "light.old",
    }
    lookup.assert_not_called()


@pytest.mark.parametrize("side", ["old", "new"])
@pytest.mark.parametrize("problem", ["missing", "disabled", "device_disabled", "multiple"])
async def test_pairing_ids_require_two_unambiguous_enabled_lights(recovered, side, problem):
    h = recovered
    entity = getattr(h, side)
    if problem == "missing":
        h.entities.async_remove(entity.entity_id)
    elif problem == "disabled":
        h.entities.async_update_entity(entity.entity_id, disabled_by=er.RegistryEntryDisabler.USER)
    elif problem == "device_disabled":
        h.devices.async_update_device(entity.device_id, disabled_by=dr.DeviceEntryDisabler.USER)
    else:
        h.entities.async_get_or_create(
            "light", "matter", "second", config_entry=h.entry, device_id=entity.device_id
        )
    assert h.keeper.status()["saved"][0]["pairing_ids"] is None


async def test_pairing_ids_never_substitute_older_history(recovered):
    h = recovered
    h.row.previous = [3, 5]
    assert h.keeper.status()["saved"][0]["pairing_ids"] is None
    h.row.previous = [5, 3]
    assert h.keeper.status()["saved"][0]["pairing_ids"]["previous"] == h.old.entity_id
    h.nodes.append(NS(node_id=5, available=True, node_data=h.nodes[0].node_data))
    assert h.keeper.status()["saved"][0]["pairing_ids"] is None


async def test_reports_device_and_secondary_entity_references(recovered, monkeypatch):
    h = recovered
    secondary = h.entities.async_get_or_create(
        "select",
        "matter",
        "power-on",
        config_entry=h.entry,
        device_id=h.old.device_id,
        disabled_by=er.RegistryEntryDisabler.USER,
        suggested_object_id="power_on",
    )
    h.entities.async_get_or_create(
        "sensor",
        "other",
        "unrelated",
        device_id=h.old.device_id,
        suggested_object_id="external",
    )
    lookup = Mock(return_value=["automation.awake"])
    monkeypatch.setattr(refs.automation, "automations_with_device", lookup)
    monkeypatch.setattr(refs.script, "scripts_with_device", lambda *_: ["script.all_off"])
    monkeypatch.setattr(
        refs.scene,
        "scenes_with_entity",
        lambda _, eid: ["scene.movie", "scene.movie"] if eid == h.old.entity_id else [],
    )
    monkeypatch.setattr(
        refs.script,
        "scripts_with_entity",
        lambda _, eid: ["script.power"] if eid == secondary.entity_id else [],
    )
    entity_lookup = Mock(return_value=[])
    monkeypatch.setattr(refs.automation, "automations_with_entity", entity_lookup)
    before = h.keeper.vault.file.read_bytes()
    result = refs.inspect_recovery(h.keeper, h.row)
    lookup.assert_called_once_with(h.keeper.hass, h.old.device_id)
    assert {call.args[1] for call in entity_lookup.call_args_list} == {
        h.old.entity_id,
        secondary.entity_id,
    }
    assert result["node"] == 7 and result["previous"] == [3] and not result["unavailable"]
    assert not result["incomplete"] and not result["truncated"]
    assert [(r["source"], r["target"], r["entity_id"]) for r in result["references"]] == [
        ("device", "Node 3", "automation.awake"),
        ("device", "Node 3", "script.all_off"),
        ("entity", "light.spot_3", "scene.movie"),
        ("entity", "select.power_on", "script.power"),
    ]
    for private in [h.old.device_id, h.old.id, h.row.hardware, h.row.uid, h.row.qr]:
        assert private not in json.dumps(result)
    assert before == h.keeper.vault.file.read_bytes()
    test_real_registry.assert_unchanged(h, h.old, h.new)


async def test_group_by_registry_id_follows_archived_light(recovered):
    """HA's own group helper resolves registry IDs even after an entity is renamed."""
    h = recovered
    entry = ConfigEntry(
        domain="group",
        source="user",
        title="Table",
        version=1,
        minor_version=1,
        discovery_keys=MappingProxyType({}),
        data={},
        options={"entities": [h.old.id]},
        unique_id=None,
        subentries_data=(),
    )
    h.keeper.hass.config_entries.async_entries.return_value = [entry]
    h.keeper.hass.config_entries.async_get_entry.side_effect = {
        entry.entry_id: entry,
        h.entry.entry_id: h.entry,
    }.get
    group = h.entities.async_get_or_create(
        "light", "group", "table", config_entry=entry, suggested_object_id="table"
    )
    before = refs.inspect_recovery(h.keeper, h.row)
    assert before["references"] == [
        dict(node=3, source="entity", target=h.old.entity_id, entity_id=group.entity_id)
    ]
    token = h.keeper.status()["saved"][0]["review"]["token"]
    await h.keeper.change({"action": "approve", "tokens": [token]})
    after = refs.inspect_recovery(h.keeper, h.row)
    assert after["references"] == [
        dict(node=3, source="entity", target="light.spot_3_previous_3", entity_id=group.entity_id)
    ]


@pytest.mark.parametrize(
    "problem",
    [
        "no_previous",
        "no_hardware",
        "wrong_uid",
        "old_online",
        "new_offline",
        "wrong_product",
        "wrong_hardware",
        "old_taken",
        "new_taken",
        "same_device",
        "candidate",
        "ambiguous_hardware",
        "untracked",
        "hold",
    ],
)
async def test_unverified_nodes_are_never_inspected(recovered, monkeypatch, problem):
    h = recovered
    row = h.row
    if problem == "no_previous":
        row.previous = []
    if problem == "no_hardware":
        row.hardware = ""
    if problem == "wrong_uid":
        row.uid = "changed"
    if problem == "old_online":
        h.nodes[0].available = True
    if problem == "new_offline":
        h.nodes[1].available = False
    if problem == "wrong_product":
        h.nodes[0].node_data.attributes["0/40/4"] = 1
    if problem == "wrong_hardware":
        h.nodes[0].node_data.attributes["0/51/0"] = []
    if problem in ("old_taken", "new_taken"):
        h.keeper.rows.append(
            Record(
                "Another", "", test_real_registry.SECOND, node=3 if problem == "old_taken" else 7
            )
        )
    if problem == "same_device":
        monkeypatch.setattr(h.keeper, "device", lambda *_: h.devices.async_get(h.new.device_id))
    if problem == "candidate":
        row.candidate = 9
    if problem == "ambiguous_hardware":
        h.nodes.append(NS(node_id=9, available=False, node_data=h.nodes[0].node_data))
    if problem == "untracked":
        h.keeper.rows = []
    if problem == "hold":
        row.hold = "Check identity in Matter"
    lookup = Mock(return_value=[])
    monkeypatch.setattr(refs.automation, "automations_with_device", lookup)
    with pytest.raises(Rejected):
        refs.inspect_recovery(h.keeper, row)
    if problem != "untracked":
        assert h.keeper.status()["saved"][0]["pairing_ids"] is None
    lookup.assert_not_called()


async def test_partial_history_and_optional_lookup_failure(recovered, monkeypatch):
    h = recovered
    h.row.previous = [1, 2, 3]
    monkeypatch.setattr(
        refs.group, "groups_with_entity", Mock(side_effect=RuntimeError("private details"))
    )
    monkeypatch.setattr(refs.script, "scripts_with_device", lambda *_: ["script.reading"])
    result = refs.inspect_recovery(h.keeper, h.row)
    assert result["incomplete"] and not result["truncated"]
    assert result["previous"] == [3] and result["unavailable"] == [1, 2]
    assert result["references"] == [
        dict(node=3, source="device", target="Node 3", entity_id="script.reading")
    ]
    assert "private details" not in json.dumps(result)


async def test_result_and_history_limits(recovered, monkeypatch):
    h = recovered
    h.row.previous = [*range(20, 20 + refs.MAX_NODES), 3]
    monkeypatch.setattr(
        refs.automation,
        "automations_with_device",
        lambda *_: [f"automation.ref_{i}" for i in range(refs.MAX_REFERENCES + 1)],
    )
    result = refs.inspect_recovery(h.keeper, h.row)
    assert result["truncated"] and result["incomplete"]
    assert len(result["references"]) == refs.MAX_REFERENCES
    assert len(result["unavailable"]) == refs.MAX_NODES - 1
    assert result["previous"] == [3]


async def test_reference_button_uses_the_same_history_window_as_the_check(recovered):
    h = recovered
    h.row.previous = [3, *range(20, 20 + refs.MAX_NODES - 1)]
    assert h.keeper.status()["saved"][0]["can_check_links"]
    assert refs.inspect_recovery(h.keeper, h.row)["previous"] == [3]
    h.row.previous.append(99)
    assert not h.keeper.status()["saved"][0]["can_check_links"]
    with pytest.raises(Rejected):
        refs.inspect_recovery(h.keeper, h.row)


async def test_diagnostics_count_previous_pairings_without_claiming_restoration(recovered):
    h = recovered
    entry = NS(runtime_data=h.keeper)
    pending = await async_get_config_entry_diagnostics(h.keeper.hass, entry)
    assert pending["with_previous_pairings"] == 1 and pending["metadata_pending"] == 1
    assert "restored" not in pending
    token = h.keeper.status()["saved"][0]["review"]["token"]
    await h.keeper.change({"action": "keep", "tokens": [token]})
    kept = await async_get_config_entry_diagnostics(h.keeper.hass, entry)
    assert kept["with_previous_pairings"] == 1 and kept["metadata_pending"] == 0
    assert "restored" not in kept
    test_real_registry.assert_unchanged(h, h.old, h.new)


async def test_multiple_prior_nodes_and_missing_optional_integration(recovered, monkeypatch):
    h = recovered
    h.row.previous = [2, 3]
    h.nodes.append(NS(node_id=2, available=False, node_data=h.nodes[0].node_data))
    h.devices.async_get_or_create(
        config_entry_id=h.entry.entry_id,
        identifiers={get_node_device_identifier(h.client.server_info, 2)},
        name="Another previous node",
    )
    h.keeper.hass.config.components.remove("scene")
    monkeypatch.setattr(refs.script, "scripts_with_device", lambda *_: ["script.all_off"])
    result = refs.inspect_recovery(h.keeper, h.row)
    assert result["previous"] == [2, 3] and result["incomplete"] and not result["truncated"]
    assert [(r["node"], r["target"]) for r in result["references"]] == [
        (2, "Node 2"),
        (3, "Node 3"),
    ]


async def test_only_valid_reference_ids_are_exposed(recovered, monkeypatch):
    h = recovered
    bad = [None, 42, h.old.device_id, h.row.qr, "script." + "a" * 256, "script.legit"]
    monkeypatch.setattr(refs.script, "scripts_with_entity", lambda *_: bad)
    result = refs.inspect_recovery(h.keeper, h.row)
    assert result["incomplete"] and not result["truncated"]
    assert [r["entity_id"] for r in result["references"]] == ["script.legit"]


async def test_entity_limit_caps_related_lookups(recovered, monkeypatch):
    h = recovered
    monkeypatch.setattr(refs, "MAX_ENTITIES", 1)
    h.entities.async_get_or_create(
        "sensor",
        "matter",
        "power",
        config_entry=h.entry,
        device_id=h.old.device_id,
        suggested_object_id="power",
    )
    lookup = Mock(return_value=[])
    monkeypatch.setattr(refs.scene, "scenes_with_entity", lookup)
    result = refs.inspect_recovery(h.keeper, h.row)
    assert result["incomplete"] and result["truncated"]
    lookup.assert_called_once()
