"""Use Home Assistant's Matter helper and registries in an isolated temporary home."""

from types import MappingProxyType
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock

import pytest
from homeassistant.components.matter.helpers import get_node_device_identifier
from homeassistant.config_entries import ConfigEntries, ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.matter_keeper import manager, review
from custom_components.matter_keeper.manager import Manager
from custom_components.matter_keeper.model import Rejected, parse_qr
from custom_components.matter_keeper.vault import Vault

CODE = "MT:Y.K9042C00KA0648G00"
SECOND = CODE[:13] + "L" + CODE[14:]


async def test_get_matter_only_after_validating_loaded_entries(home, monkeypatch):
    entry = NS(entry_id="no-private-runtime-data")
    loaded = home.keeper.hass.config_entries.async_loaded_entries
    helper = Mock(return_value=NS(matter_client=home.client))
    monkeypatch.setattr(manager, "get_matter", helper)
    for entries in ([], [entry, home.entry]):
        loaded.return_value = entries
        with pytest.raises(Rejected):
            home.keeper.connection()
    helper.assert_not_called()
    loaded.return_value = [entry]
    assert home.keeper.connection() == (entry, home.client)
    loaded.assert_called_with("matter")
    helper.assert_called_once_with(home.keeper.hass)


@pytest.fixture
async def home(tmp_path):
    hass = HomeAssistant(str(tmp_path))
    entry = ConfigEntry(
        domain="matter",
        source="user",
        title="Matter",
        version=1,
        minor_version=1,
        discovery_keys=MappingProxyType({}),
        data={},
        options={},
        unique_id=None,
        subentries_data=(),
        state=ConfigEntryState.LOADED,
    )
    nodes = []
    client = NS(
        server_info=NS(
            compressed_fabric_id=42,
            bluetooth_enabled=True,
            ble_proxy_enabled=False,
            wifi_credentials_set=True,
            thread_credentials_set=False,
        ),
        connection=NS(connected=True),
        get_nodes=lambda: nodes,
        commission_with_code=AsyncMock(),
    )
    entry.runtime_data = NS(adapter=NS(matter_client=client))
    hass.config_entries = Mock(spec=ConfigEntries)
    hass.config_entries.async_get_entry.return_value = entry
    hass.config_entries.async_loaded_entries.return_value = [entry]
    dr.async_setup(hass)
    await ar.async_load(hass, load_empty=True)
    await dr.async_load(hass, load_empty=True)
    await er.async_load(hass, load_empty=True)
    keeper = Manager(hass, None, Vault(tmp_path / "matter_keeper"))
    await keeper.open()
    keeper.observe = lambda: {}
    try:
        yield NS(
            keeper=keeper,
            client=client,
            entry=entry,
            nodes=nodes,
            area=ar.async_get(hass).async_create("Dining room"),
            devices=dr.async_get(hass),
            entities=er.async_get(hass),
        )
    finally:
        keeper.close()
        await hass.async_stop(force=True)


async def pair(home, old=3, new=7, code=CODE):
    """Commission a synthetic reset light, then let HA discover its replacement."""
    keeper = home.keeper
    vendor, product, discriminator = key = parse_qr(code)

    def register(node, online):
        attrs = {
            "0/40/2": vendor,
            "0/40/4": product,
            "0/40/18": f"uid-{node}",
            "0/51/0": [{7: 1, 4: bytes([0, 17, 34, 51, 68, old])}],
        }
        data = NS(attributes=attrs, is_bridge=False)
        home.nodes.append(NS(node_id=node, available=online, node_data=data))
        device = home.devices.async_get_or_create(
            config_entry_id=home.entry.entry_id,
            identifiers={get_node_device_identifier(home.client.server_info, node)},
            name="Generic bulb",
        )
        return home.entities.async_get_or_create(
            "light",
            "matter",
            f"unique-{node}",
            config_entry=home.entry,
            device_id=device.id,
            suggested_object_id=f"spot_{node}",
        )

    original = register(old, False)
    home.devices.async_update_device(
        original.device_id, name_by_user=f"Spot {old}", area_id=home.area.id
    )
    await keeper.change({"action": "add", "node": old, "qr": code, "recovery": True})
    keeper.observe = lambda: {discriminator: {"test": key}}
    keeper.deadline = 0

    async def commission(qr, *, network_only):
        nonlocal replacement
        replacement = register(new, True)
        return NS(node_id=new, attributes=home.nodes[-1].node_data.attributes)

    replacement = None
    home.client.commission_with_code.side_effect = commission
    await keeper.tick()
    home.client.commission_with_code.assert_awaited_with(code, network_only=False)
    keeper.observe = lambda: {}
    assert replacement and keeper.rows[-1].metadata_pending
    return original, replacement


def assert_unchanged(home, original, replacement):
    assert home.entities.async_get(original.entity_id) == original
    assert home.entities.async_get(replacement.entity_id) == replacement
    device = home.devices.async_get(replacement.device_id)
    assert device.name_by_user is None and device.area_id is None


@pytest.mark.parametrize("bulk", [False, True])
async def test_real_registry_requires_approval_even_after_reload(home, bulk):
    keeper = home.keeper
    pairs = [await pair(home)]
    if bulk:
        pairs.append(await pair(home, 4, 8, SECOND))
    await keeper.tick()
    await keeper.open()
    await keeper.tick()
    saved = keeper.status()["saved"]
    for (original, replacement), item in zip(pairs, saved, strict=True):
        assert_unchanged(home, original, replacement)
        assert item["metadata_pending"]
        changes = item["review"]["changes"]
        archive = f"{original.entity_id}_previous_{item['previous'][-1]}"
        assert [(c["pairing"], c["before"], c["after"]) for c in changes if "pairing" in c] == [
            ("previous", original.entity_id, archive),
            ("current", replacement.entity_id, original.entity_id),
        ]
        assert {c["after"] for c in changes} == {
            archive,
            original.entity_id,
            item["name"],
            home.area.name,
        }
    tokens = [item["review"]["token"] for item in saved]
    result = await keeper.change({"action": "approve", "tokens": tokens})
    assert result["applied"] == len(tokens)
    await keeper.open()
    await keeper.tick()
    for (original, replacement), item in zip(pairs, keeper.status()["saved"], strict=True):
        assert not item["metadata_pending"] and not item.get("review")
        archive = f"{original.entity_id}_previous_{item['previous'][-1]}"
        assert home.entities.async_get(archive).id == original.id
        assert home.entities.async_get(original.entity_id).id == replacement.id
        assert home.entities.async_get(replacement.entity_id) is None
        device = home.devices.async_get(replacement.device_id)
        assert device.name_by_user == item["name"] and device.area_id == home.area.id


async def test_stale_second_device_prevents_all_writes(home):
    keeper = home.keeper
    first = await pair(home)
    old, new = await pair(home, 4, 8, SECOND)
    await keeper.tick()
    tokens = [item["review"]["token"] for item in keeper.status()["saved"]]
    home.devices.async_update_device(new.device_id, name_by_user="Changed in Home Assistant")
    with pytest.raises(Rejected):
        await keeper.change({"action": "approve", "tokens": tokens})
    assert_unchanged(home, *first)
    assert home.entities.async_get(old.entity_id) == old
    assert home.entities.async_get(new.entity_id) == new
    assert home.devices.async_get(new.device_id).name_by_user == "Changed in Home Assistant"
    assert all(row.metadata_pending for row in keeper.rows)


async def test_keep_current_does_not_move_light_on_next_tick(home):
    keeper = home.keeper
    pair_entries = await pair(home)
    await keeper.tick()
    token = keeper.status()["saved"][0]["review"]["token"]
    result = await keeper.change({"action": "keep", "tokens": [token]})
    assert result["applied"] == 1
    await keeper.open()
    await keeper.tick()
    assert_unchanged(home, *pair_entries)
    assert not keeper.rows[0].metadata_pending
    with pytest.raises(Rejected):
        await keeper.change({"action": "approve", "tokens": [token]})


async def test_failed_entity_move_rolls_back_the_archive(home, monkeypatch):
    keeper = home.keeper
    old, new = await pair(home)
    await keeper.tick()
    token = keeper.status()["saved"][0]["review"]["token"]
    archive = f"{old.entity_id}_previous_3"
    update = home.entities.async_update_entity
    archived = []

    def fail_replacement(entity_id, **kwargs):
        if entity_id == new.entity_id:
            archived.append(home.entities.async_get(archive).id)
            raise ValueError("Simulated entity ID collision")
        return update(entity_id, **kwargs)

    monkeypatch.setattr(home.entities, "async_update_entity", fail_replacement)
    with pytest.raises(Rejected):
        await keeper.change({"action": "approve", "tokens": [token]})
    assert archived == [old.id]
    assert home.entities.async_get(archive) is None
    assert home.entities.async_get(old.entity_id).id == old.id
    assert home.entities.async_get(new.entity_id).id == new.id
    assert home.devices.async_get(new.device_id).name_by_user is None
    assert keeper.rows[0].metadata_pending


@pytest.mark.parametrize("race", ["old_back_online", "claimed_target", "replaced_archive"])
async def test_recheck_while_waiting_for_home_assistant_to_release_id(home, race):
    """A registry listener changes the situation after the first rename."""
    keeper = home.keeper
    old, new = await pair(home)
    archive = f"{old.entity_id}_previous_3"
    hass = keeper.hass
    hass.states.async_set(old.entity_id, "unavailable")
    token = keeper.status()["saved"][0]["review"]["token"]

    async def on_archive(event):
        if event.data.get("old_entity_id") != old.entity_id:
            return
        hass.states.async_remove(old.entity_id)
        if race == "old_back_online":
            home.nodes[0].available = True
            return
        if race == "replaced_archive":
            home.entities.async_update_entity(archive, new_entity_id="light.manual")
        target = archive if race == "replaced_archive" else old.entity_id
        home.entities.async_get_or_create(
            "light", "other", "claim", suggested_object_id=target.split(".")[1]
        )

    unsubscribe = hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, on_archive)
    try:
        with pytest.raises(Rejected):
            await keeper.change({"action": "approve", "tokens": [token]})
    finally:
        unsubscribe()
    assert home.entities.async_get(new.entity_id).id == new.id
    assert home.devices.async_get(new.device_id).name_by_user is None
    assert keeper.rows[0].metadata_pending
    if race == "old_back_online":
        assert home.nodes[0].available
        assert home.entities.async_get(old.entity_id).id == old.id
        assert home.entities.async_get(archive) is None
    elif race == "claimed_target":
        assert home.entities.async_get(old.entity_id).unique_id == "claim"
        assert home.entities.async_get(archive).id == old.id
    else:
        assert home.entities.async_get("light.manual").id == old.id
        assert home.entities.async_get(archive).unique_id == "claim"
        assert home.entities.async_get(old.entity_id) is None


async def test_timeout_keeps_occupied_state_and_requires_new_approval(home, monkeypatch):
    keeper = home.keeper
    old, new = await pair(home)
    archive = f"{old.entity_id}_previous_3"
    states = keeper.hass.states
    states.async_set(old.entity_id, "unavailable")
    token = keeper.status()["saved"][0]["review"]["token"]

    async def timeout(hass, entity_id):
        # A different writer now owns the state. Neither rename may overwrite it.
        states.async_set(entity_id, "on", {"friendly_name": "Other writer"})
        return False

    with monkeypatch.context() as patch:
        patch.setattr(review, "wait_free", timeout)
        with pytest.raises(Rejected):
            await keeper.change({"action": "approve", "tokens": [token]})
    assert states.get(old.entity_id).attributes["friendly_name"] == "Other writer"
    assert home.entities.async_get(old.entity_id) is None
    assert home.entities.async_get(archive).id == old.id
    assert home.entities.async_get(new.entity_id).id == new.id

    states.async_remove(old.entity_id)
    await keeper.open()
    await keeper.tick()
    assert home.entities.async_get(old.entity_id) is None
    assert home.devices.async_get(new.device_id).name_by_user is None
    retry = keeper.status()["saved"][0]["review"]
    assert retry["token"] != token
    assert all(change["after"] != archive for change in retry["changes"])
    await keeper.change({"action": "approve", "tokens": [retry["token"]]})
    assert home.entities.async_get(old.entity_id).id == new.id
    assert home.entities.async_get(archive).id == old.id


async def test_multiple_lights_on_both_nodes_block_metadata_only_fallback(home):
    original, replacement = await pair(home)
    keeper = home.keeper
    token = keeper.status()["saved"][0]["review"]["token"]
    keeper.rows[0].updated -= 60
    for entity in (original, replacement):
        home.entities.async_get_or_create(
            "light",
            "matter",
            f"extra-{entity.id}",
            config_entry=home.entry,
            device_id=entity.device_id,
            suggested_object_id=f"extra_{entity.id}",
        )
    with pytest.raises(Rejected, match="multiple Matter lights"):
        await keeper.change({"action": "approve", "tokens": [token]})
    await keeper.tick()
    item = keeper.status()["saved"][0]
    assert item["metadata_pending"] and not item["review"]
    assert "multiple Matter lights" in item["review_issue"]
    assert_unchanged(home, original, replacement)


async def test_eight_recoveries_through_panel_and_http(home, aiohttp_client, monkeypatch):
    """Drive the real panel, HTTP view and registries together, using synthetic Matter data."""
    import os
    from pathlib import Path

    from aiohttp import web
    from homeassistant.helpers import network
    from homeassistant.helpers.http import KEY_AUTHENTICATED, KEY_HASS
    from playwright.async_api import async_playwright, expect

    from custom_components.matter_keeper import Admin

    keeper = home.keeper
    pairs = []
    for i, char in enumerate("KLMNOPQR"):
        pairs.append(await pair(home, i + 1, i + 21, CODE[:13] + char + CODE[14:]))

    power_on = [(setting(home, old), setting(home, new)) for old, new in pairs]
    checked = []
    check = manager.inspect_recovery

    def track_check(keeper, row):
        checked.append(row.node)
        return check(keeper, row)

    monkeypatch.setattr(manager, "inspect_recovery", track_check)

    @web.middleware
    async def simulated_admin(request, handler):
        request[KEY_AUTHENTICATED] = True
        request["hass_user"] = NS(is_admin=True)
        return await handler(request)

    async def index(request):
        return web.Response(
            text="""<!doctype html><meta name="viewport" content="width=device-width">
            <matter-keeper-panel></matter-keeper-panel>
            <script type="module">
            import "/static/panel.js";
            document.querySelector("matter-keeper-panel").hass = {
              async callApi(method, path, body) {
                const response = await fetch('/api/' + path, { method,
                  headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body) });
                if (!response.ok) throw {body: await response.json()};
                return response.json();
              }
            };
            </script>""",
            content_type="text/html",
        )

    hass = keeper.hass
    hass.data["matter_keeper"] = keeper
    app = web.Application(middlewares=[simulated_admin])
    app[KEY_HASS] = hass
    app.router.add_get("/", index)
    app.router.add_static("/static/", Path(manager.__file__).parent)
    monkeypatch.setattr(network, "get_url", lambda *a, **kw: "https://example.test")
    Admin().register(hass, app, app.router)
    http = await aiohttp_client(app)
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=os.environ.get("CHROME_PATH"))
        page = await browser.new_page(viewport={"width": 390, "height": 844})
        await page.goto(str(http.make_url("/")))
        await page.get_by_role("button", name="Review & restore").click(timeout=5000)
        dialog = page.get_by_role("dialog")
        await expect(dialog.locator("input:checked")).to_have_count(0)
        await dialog.get_by_role("checkbox", name="Select all").check()
        for original, replacement in pairs:
            assert_unchanged(home, original, replacement)
        await dialog.get_by_role("button", name="Apply to 8 devices").click(timeout=5000)
        await expect(dialog.get_by_role("status")).to_contain_text("Applied changes to 8 devices")
        await expect(dialog.get_by_text("Restored lights")).to_be_visible()
        assert not checked
        await dialog.get_by_role("button", name="Check references").click(timeout=5000)
        await expect(dialog.get_by_text("No direct references found", exact=False)).to_have_count(8)
        assert sorted(checked) == list(range(21, 29))
        await dialog.get_by_role("button", name="Done").click()
        await expect(page.get_by_role("button", name="Review & restore")).to_have_count(0)
        await browser.close()
    await keeper.open()
    for i, (original, replacement) in enumerate(pairs):
        assert not keeper.rows[i].metadata_pending
        prior, active = power_on[i]
        assert home.entities.async_get(prior.entity_id).id == active.id
        assert home.entities.async_get(original.entity_id).id == replacement.id
        assert home.entities.async_get(f"{original.entity_id}_previous_{i + 1}").id == original.id
        device = home.devices.async_get(replacement.device_id)
        assert device.name_by_user == f"Spot {i + 1}" and device.area_id == home.area.id


def setting(home, light, key="startup_on_off", suffix="", **kwargs):
    from homeassistant.const import EntityCategory

    domain = "select" if key == "startup_on_off" else "number"
    return home.entities.async_get_or_create(
        domain,
        "matter",
        f"{light.id}-{key}-{suffix}",
        config_entry=home.entry,
        device_id=light.device_id,
        suggested_object_id=light.entity_id.split(".")[1] + "_" + key + suffix,
        translation_key=key,
        entity_category=EntityCategory.CONFIG,
        **kwargs,
    )


async def test_power_on_ids_and_summary_for_multiple_devices(home):
    keeper = home.keeper
    pairs = [await pair(home), await pair(home, 4, 8, SECOND)]
    secondaries = []
    for old, new in pairs:
        secondaries.append(
            [
                (setting(home, old, key), setting(home, new, key))
                for key in ("startup_on_off", "power_on_level", "power_on_color_temperature")
            ]
        )
    await keeper.tick()
    await keeper.open()
    saved = keeper.status()["saved"]
    for row, (old, new), extras in zip(saved, pairs, secondaries, strict=True):
        assert row["can_check_links"]
        assert_unchanged(home, old, new)
        changes = row["review"]["changes"]
        assert len(changes) == 10
        for previous, current in extras:
            assert home.entities.async_get(previous.entity_id) == previous
            assert home.entities.async_get(current.entity_id) == current
            assert any(
                c["before"] == current.entity_id and c["after"] == previous.entity_id
                for c in changes
            )
            archive = f"{previous.entity_id}_previous_{row['previous'][-1]}"
            assert any(c["before"] == previous.entity_id and c["after"] == archive for c in changes)
        assert not any(
            private in str(row) for private in [old.device_id, new.device_id, old.id, new.id]
        )
    reply = await keeper.change(
        {"action": "approve", "tokens": [r["review"]["token"] for r in saved]}
    )
    assert reply["applied"] == 2
    await keeper.open()
    await keeper.tick()
    for row, (old, new), extras, summary in zip(
        saved, pairs, secondaries, reply["restored"], strict=True
    ):
        assert summary == {
            "id": row["id"],
            "name": row["name"],
            "node": row["node"],
            "previous": row["previous"][-1],
            "entity_id": old.entity_id,
            "can_check_links": True,
        }
        assert home.entities.async_get(old.entity_id).id == new.id
        for previous, current in extras:
            assert home.entities.async_get(previous.entity_id).id == current.id
            assert (
                home.entities.async_get(f"{previous.entity_id}_previous_{summary['previous']}").id
                == previous.id
            )
        assert not keeper.select(row["id"]).metadata_pending


@pytest.mark.parametrize(
    "reason",
    [
        "disabled",
        "two",
        "duplicate_disabled",
        "custom",
        "unrelated",
        "occupied",
        "archived",
        "keep",
    ],
)
async def test_settings_require_one_unambiguous_match_and_approval(home, reason):
    keeper = home.keeper
    old, new = await pair(home)
    key = "other_key" if reason == "unrelated" else "startup_on_off"
    previous = setting(home, old, key)
    current = setting(home, new, key)
    if reason == "disabled":
        home.entities.async_update_entity(
            current.entity_id, disabled_by=er.RegistryEntryDisabler.USER
        )
    if reason in ("two", "duplicate_disabled"):
        setting(
            home,
            new,
            key,
            "_extra",
            disabled_by=er.RegistryEntryDisabler.USER if reason == "duplicate_disabled" else None,
        )
    if reason == "custom":
        home.entities.async_update_entity(current.entity_id, name="Owner edit")
    if reason == "occupied":
        home.entities.async_get_or_create(
            "select",
            "other",
            "claimed",
            suggested_object_id=previous.entity_id.split(".")[1] + "_previous_3",
        )
    if reason == "archived":
        previous = home.entities.async_update_entity(
            previous.entity_id, new_entity_id=previous.entity_id + "_previous_3"
        )
    ticket = keeper.status()["saved"][0]["review"]
    assert len(ticket["changes"]) == (6 if reason == "keep" else 4)
    await keeper.change(
        {"action": "keep" if reason == "keep" else "approve", "tokens": [ticket["token"]]}
    )
    assert home.entities.async_get(previous.entity_id).id == previous.id
    assert home.entities.async_get(current.entity_id).id == current.id
    assert home.entities.async_get(old.entity_id).id == (old.id if reason == "keep" else new.id)


async def test_stale_secondary_prevents_any_registry_edit(home):
    keeper = home.keeper
    old, new = await pair(home)
    before = setting(home, old)
    after = setting(home, new)
    token = keeper.status()["saved"][0]["review"]["token"]
    home.entities.async_update_entity(after.entity_id, name="New owner choice")
    with pytest.raises(Rejected):
        await keeper.change({"action": "approve", "tokens": [token]})
    assert_unchanged(home, old, new)
    assert home.entities.async_get(before.entity_id).id == before.id
    assert keeper.status()["saved"][0]["review"]["token"] != token


async def test_race_during_power_on_move_rolls_back_only_pending_id(home, monkeypatch):
    keeper = home.keeper
    old, new = await pair(home)
    before = setting(home, old)
    after = setting(home, new)
    token = keeper.status()["saved"][0]["review"]["token"]

    async def on_wait(hass, entity_id):
        if entity_id == before.entity_id:
            home.nodes[0].available = True
        return True

    monkeypatch.setattr(review, "wait_free", on_wait)
    with pytest.raises(Rejected, match="Applied 0 of 1"):
        await keeper.change({"action": "approve", "tokens": [token]})
    assert home.entities.async_get(old.entity_id).id == new.id
    assert home.entities.async_get(before.entity_id).id == before.id
    assert home.entities.async_get(after.entity_id).id == after.id
    assert home.devices.async_get(new.device_id).name_by_user is None
    assert keeper.rows[0].metadata_pending
    home.nodes[0].available = False
    await keeper.open()
    retry = keeper.status()["saved"][0]["review"]
    assert retry["token"] != token
    assert len(retry["changes"]) == 4
    monkeypatch.setattr(review, "wait_free", AsyncMock(return_value=True))
    await keeper.change({"action": "approve", "tokens": [retry["token"]]})
    assert home.entities.async_get(before.entity_id).id == after.id


@pytest.mark.parametrize("disposition", ["approve", "keep", "occupied", "renamed", "replaced"])
async def test_interrupted_setting_archive_survives_reload(home, monkeypatch, disposition):
    keeper = home.keeper
    old, new = await pair(home)
    before, after = setting(home, old), setting(home, new)
    archive = f"{before.entity_id}_previous_3"
    token = keeper.status()["saved"][0]["review"]["token"]

    async def timeout(hass, entity_id):
        # Both the transfer and the rollback found the old state still busy.
        return entity_id != before.entity_id

    with monkeypatch.context() as patch:
        patch.setattr(review, "wait_free", timeout)
        with pytest.raises(Rejected, match="Applied 0 of 1"):
            await keeper.change({"action": "approve", "tokens": [token]})
    assert home.entities.async_get(before.entity_id) is None
    assert home.entities.async_get(archive).id == before.id
    assert home.entities.async_get(after.entity_id).id == after.id
    if disposition == "occupied":
        home.entities.async_get_or_create(
            "select", "other", "claim", suggested_object_id=before.entity_id.split(".")[1]
        )
    if disposition == "renamed":
        home.entities.async_update_entity(after.entity_id, new_entity_id="select.renamed")
    if disposition == "replaced":
        home.entities.async_remove(after.entity_id)
        setting(home, new, suffix="_replacement")
    await keeper.open()
    await keeper.tick()
    saved = keeper.status()["saved"][0]
    with pytest.raises(Rejected):
        await keeper.change({"action": "approve", "tokens": [token]})
    assert keeper.rows[0].pending_setting and saved["metadata_pending"]
    assert before.id not in str(saved) and after.id not in str(saved)
    assert home.entities.async_get(archive).id == before.id
    if disposition not in ("approve", "keep"):
        assert not saved["review"] and "power-on setting" in saved["review_issue"]
        if disposition == "occupied":
            assert home.entities.async_get(before.entity_id).unique_id == "claim"
        return
    retry = saved["review"]
    assert retry["token"] != token
    assert [(c["before"], c["after"]) for c in retry["changes"] if "pairing" in c] == [
        (after.entity_id, before.entity_id)
    ]
    assert home.entities.async_get(before.entity_id) is None
    await keeper.change({"action": disposition, "tokens": [retry["token"]]})
    await keeper.open()
    assert not keeper.rows[0].pending_setting and not keeper.rows[0].metadata_pending
    assert home.entities.async_get(archive).id == before.id
    if disposition == "approve":
        assert home.entities.async_get(before.entity_id).id == after.id
    else:
        assert home.entities.async_get(before.entity_id) is None
        assert home.entities.async_get(after.entity_id).id == after.id


async def test_setting_transfer_committed_before_final_vault_write(home, monkeypatch):
    keeper = home.keeper
    old, new = await pair(home)
    before, after = setting(home, old), setting(home, new)
    token = keeper.status()["saved"][0]["review"]["token"]
    with monkeypatch.context() as patch:
        patch.setattr(review, "finish", AsyncMock(side_effect=RuntimeError))
        with pytest.raises(Rejected):
            await keeper.change({"action": "approve", "tokens": [token]})
    await keeper.open()
    assert keeper.rows[0].pending_setting
    assert home.entities.async_get(before.entity_id).id == after.id
    with monkeypatch.context() as patch:
        patch.setattr(home.entities, "async_update_entity", Mock(side_effect=AssertionError))
        await keeper.tick()
    await keeper.open()
    assert not keeper.rows[0].metadata_pending and not keeper.rows[0].pending_setting
    assert home.entities.async_get(before.entity_id).id == after.id


async def test_resume_setting_before_replacing_its_checkpoint(home, monkeypatch):
    keeper = home.keeper
    old, new = await pair(home)
    level = "power_on_level"
    before, after = setting(home, old, level), setting(home, new, level)
    token = keeper.status()["saved"][0]["review"]["token"]

    async def timeout(hass, entity_id):
        return entity_id != before.entity_id

    with monkeypatch.context() as patch:
        patch.setattr(review, "wait_free", timeout)
        with pytest.raises(Rejected):
            await keeper.change({"action": "approve", "tokens": [token]})
    await keeper.open()
    # A newly registered setting sorts ahead of the interrupted one.
    first, second = setting(home, old), setting(home, new)
    retry = keeper.status()["saved"][0]["review"]
    save = keeper.save

    async def interrupt_before_archive():
        await save()
        if keeper.rows[0].pending_setting.get("wanted") == first.entity_id:
            raise RuntimeError("Simulated interruption before second setting archive")

    with monkeypatch.context() as patch:
        patch.setattr(keeper, "save", interrupt_before_archive)
        with pytest.raises(Rejected):
            await keeper.change({"action": "approve", "tokens": [retry["token"]]})
    await keeper.open()
    assert home.entities.async_get(before.entity_id).id == after.id
    assert home.entities.async_get(first.entity_id).id == first.id
    assert keeper.rows[0].pending_setting["wanted"] == first.entity_id
    ticket = keeper.status()["saved"][0]["review"]
    await keeper.change({"action": "approve", "tokens": [ticket["token"]]})
    await keeper.open()
    assert not keeper.rows[0].pending_setting and not keeper.rows[0].metadata_pending
    assert home.entities.async_get(first.entity_id).id == second.id
    assert home.entities.async_get(before.entity_id).id == after.id


async def test_reference_action_only_uses_the_stored_pair(home, monkeypatch):
    keeper = home.keeper
    old, new = await pair(home)
    saved = keeper.status()["saved"][0]
    assert saved["can_check_links"]
    body = {"action": "references", "id": saved["id"]}
    for bad in [
        {"id": "missing"},
        {"id": None},
        {"device": new.device_id},
        {"node": 7},
        {"tokens": []},
    ]:
        with pytest.raises(Rejected):
            await keeper.change({**body, **bad})
    monkeypatch.setattr(keeper, "save", Mock(side_effect=AssertionError))
    result = await keeper.change(body)
    assert result["node"] == 7 and result["previous"] == [3]
    assert_unchanged(home, old, new)
    home.nodes[0].available = True
    assert not keeper.status()["saved"][0]["can_check_links"]
    with pytest.raises(Rejected):
        await keeper.change(body)


@pytest.mark.parametrize("extra", [False, True])
async def test_disabled_light_cannot_redirect_a_saved_target(home, extra):
    old, new = await pair(home)
    keeper = home.keeper
    token = keeper.status()["saved"][0]["review"]["token"]
    if extra:
        home.entities.async_get_or_create(
            "light",
            "matter",
            "disabled",
            config_entry=home.entry,
            device_id=new.device_id,
            disabled_by=er.RegistryEntryDisabler.USER,
            suggested_object_id="second_light",
        )
    else:
        home.entities.async_update_entity(new.entity_id, disabled_by=er.RegistryEntryDisabler.USER)
    with pytest.raises(Rejected):
        await keeper.change({"action": "approve", "tokens": [token]})
    assert home.entities.async_get(old.entity_id) == old
    assert home.entities.async_get(new.entity_id).id == new.id
    item = keeper.status()["saved"][0]
    assert item["metadata_pending"] and not item["review"] and item["review_issue"]
