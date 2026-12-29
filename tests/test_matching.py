"""Factory reset fixtures use synthetic Wi-Fi addresses and a public test QR."""

from types import SimpleNamespace as NS
from unittest.mock import AsyncMock

import pytest

from custom_components.matter_keeper import matching, review
from custom_components.matter_keeper.matching import REVIEW, adopt, reconcile
from custom_components.matter_keeper.model import Record, wifi_id

CODE = "MT:Y.K9042C00KA0648G00"
KEY = (65521, 32768)
HW = "001122334455"


def fixture():
    row = Record("Table", "dining", CODE, True, 3, "before", updated=100, tries=1, hold=REVIEW)
    old = dict(uid="before", hardware=HW, online=False, name="Table", area="dining", key=KEY)
    new = dict(uid="after", hardware=HW, online=True, key=KEY, created=135)
    return row, {3: old, 7: new}


def test_matter_wifi_interface():
    valid = {"7": 1, "4": "ABEiM0RV"}
    assert wifi_id({"0/51/0": [valid]}) == HW
    assert wifi_id({"0/51/0": [{7: 1, 4: bytes.fromhex(HW)}]}) == HW
    for value in [
        None,
        [],
        [None],
        [dict(valid, **{"7": 3})],
        [valid, {"7": 1, "4": "ABEiM0RW"}],
        [{"7": 1, "4": "invalid"}],
        [{7: 1, 4: bytes(6)}],
        [{7: 1, 4: bytes.fromhex("021122334455")}],
    ]:
        assert wifi_id({"0/51/0": value}) == ""


def test_recover_legacy_then_repeat_reset():
    row, nodes = fixture()
    assert reconcile(row, nodes, [row])
    assert (row.node, row.previous, row.uid, row.hardware, row.hold) == (7, [3], "after", HW, "")
    nodes[7]["online"] = False
    adopt(row, 12, KEY, "new", HW, nodes, [row])
    assert (row.node, row.previous, row.uid) == (12, [3, 7], "new")


@pytest.mark.parametrize(
    "change",
    [
        "ambiguous",
        "missing",
        "wrong",
        "product",
        "active",
        "claimed",
        "time",
        "custom",
        "pause",
        "disabled",
        "stale",
    ],
)
def test_no_guesses(change):
    row, nodes = fixture()
    rows = [row]
    if change == "ambiguous":
        nodes[9] = nodes[7].copy()
    if change == "missing":
        nodes[3].pop("hardware")
    if change == "wrong":
        nodes[7]["hardware"] = "001122334466"
    if change == "product":
        nodes[7]["key"] = (1, 1)
    if change == "active":
        nodes[3]["online"] = True
    if change == "claimed":
        rows.append(Record("Mine", "", CODE, node=7))
    if change == "time":
        nodes[7]["created"] = 99
    if change == "custom":
        nodes[7]["custom"] = True
    if change == "pause":
        row.enabled = False
    if change == "disabled":
        row.recovery = False
    if change == "stale":
        nodes[3]["uid"] = "different"
    reconcile(row, nodes, rows)
    assert row.node == 3 and row.hold == REVIEW and not row.metadata_pending


def test_unassigned_qr_learns_which_bulb_was_paired():
    _, nodes = fixture()
    row = Record("Unassigned code", "newroom", CODE, True, auto=True)
    nodes[8] = {**nodes[3], "hardware": "001122334466"}
    adopt(row, 7, KEY, "after", HW, nodes, [row])
    assert (row.name, row.area, row.node, row.previous, row.auto) == (
        "Table",
        "dining",
        7,
        [3],
        False,
    )
    new = Record("Unassigned code", "newroom", CODE, True, auto=True)
    adopt(new, 15, KEY, "new", "001122334477", nodes, [new])
    assert new.node == 15 and new.area == "newroom" and not new.previous


def test_unassigned_never_steals_another_saved_light():
    row, nodes = fixture()
    auto = Record("Unassigned code", "", CODE, True, auto=True)
    adopt(auto, 7, KEY, "after", HW, nodes, [row, auto])
    assert auto.node is None and auto.hold == REVIEW and not auto.metadata_pending


@pytest.mark.parametrize("collision", [False, True])
async def test_light_group_target_and_rollback(monkeypatch, collision):
    row, nodes = fixture()
    reconcile(row, nodes, [row])
    original = "light.dining"
    other = "light.new"
    entries = {
        eid: NS(
            id=str(i),
            entity_id=eid,
            device_id=i,
            platform="matter",
            name=None,
            config_entry_id="m",
            entity_category=None,
            disabled=False,
        )
        for i, eid in [(3, original), (7, other)]
    }

    def update(key, new_entity_id):
        if collision and key == other:
            raise ValueError("occupied")
        assert new_entity_id not in entries
        entries[new_entity_id] = NS(**{**vars(entries.pop(key)), "entity_id": new_entity_id})

    registry = NS(async_get=entries.get, async_update_entity=update)
    monkeypatch.setattr(matching.er, "async_get", lambda h: registry)
    monkeypatch.setattr(
        matching.er,
        "async_entries_for_device",
        lambda r, d, **kwargs: [x for x in entries.values() if x.device_id == d],
    )
    keeper = NS(
        save=AsyncMock(),
        device=lambda e, c, n: NS(id=n),
        hass=NS(states=NS(get=lambda eid: None)),
        inventory=lambda: nodes,
        areas=lambda: {"dining": "Dining"},
        rows=[row],
        select=lambda key: row,
        broken=False,
        reviews={},
        connection=lambda: (NS(entry_id="m"), None),
        paused=False,
    )

    nodes[7].update(name=row.name, area=row.area)

    async def restore():
        ticket, _ = review.preview(keeper, row, NS(entry_id="m"), None, nodes)
        await review.decide(keeper, {"action": "approve", "tokens": [ticket["token"]]})

    if collision:
        with pytest.raises(ValueError):
            await restore()
        assert entries[original].device_id == 3 and entries[other].device_id == 7
    else:
        await restore()
        assert not row.metadata_pending
        assert entries[original].device_id == 7 and entries[original + "_previous_3"].device_id == 3
        assert not row.light_issue and row.light_id == original
