"""Use a deterministic clock and a mutable controller to exercise pairing boundaries."""

import asyncio
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.matter_keeper import manager, matching
from custom_components.matter_keeper.model import Record, Rejected, parse_qr
from custom_components.matter_keeper.vault import Vault

CODE = "MT:Y.K9042C00KA0648G00"
SECOND = CODE[:13] + "L" + CODE[14:]
KEY = parse_qr(CODE)
HW = "001122334455"


def bulb(online=True, uid="new", hardware=HW):
    return dict(name="Bulb", area="", key=KEY[:2], uid=uid, hardware=hardware, online=online)


def result(node=7, hardware=HW):
    attrs = {"0/40/2": KEY[0], "0/40/4": KEY[1], "0/40/18": "new"}
    if hardware:
        attrs["0/51/0"] = [{7: 1, 4: bytes.fromhex(hardware)}]
    return NS(node_id=node, attributes=attrs)


@pytest.fixture
async def radio(tmp_path, monkeypatch):
    rig = NS(now=1000, entry=NS(entry_id="test"), nodes={}, raw=[], signals={})
    clock = NS(time=lambda: rig.now, monotonic=lambda: rig.now)
    monkeypatch.setattr(manager, "time", clock)
    monkeypatch.setattr(matching, "time", clock)
    rig.sleep = AsyncMock()
    monkeypatch.setattr(manager, "asyncio", NS(**{**vars(asyncio), "sleep": rig.sleep}))
    rig.client = NS(
        server_info=NS(
            compressed_fabric_id=42,
            bluetooth_enabled=True,
            ble_proxy_enabled=False,
            wifi_credentials_set=True,
            thread_credentials_set=False,
        ),
        get_nodes=lambda: rig.raw,
        commission_with_code=AsyncMock(),
    )
    hass = NS(async_add_executor_job=asyncio.to_thread)
    keeper = rig.keeper = manager.Manager(hass, None, Vault(tmp_path))
    await keeper.open()
    keeper.connection = lambda: (rig.entry, rig.client)
    keeper.inventory = lambda: rig.nodes
    keeper.observe = lambda: rig.signals
    keeper.wake = Mock()
    for i, qr in enumerate((CODE, SECOND)):
        row = Record(f"Bulb {i}", "", qr, recovery=True, auto=True, updated=i)
        keeper.rows.append(row)
        rig.signals[row.key[2]] = {str(i): row.key}
    rig.first, rig.second = keeper.rows
    await keeper.save()
    return rig


@pytest.mark.parametrize(("duration", "next_start"), [(1, 1005), (42, 1043)])
async def test_confirmed_handoff_survives_reload_and_rechecks(radio, duration, next_start):
    keeper = radio.keeper
    calls = []

    async def commission(code, *, network_only):
        assert not network_only
        calls.append((code, radio.now))
        radio.now += duration
        address = HW if code == CODE else "001122334466"
        node = 7 if code == CODE else 8
        radio.nodes[node] = bulb(hardware=address)
        return result(node, address)

    radio.client.commission_with_code.side_effect = commission
    await keeper.tick()
    keeper.wake.assert_called_once_with(1)
    await keeper.open()
    assert keeper.deadline == next_start
    assert keeper.rows[0].due == 1000 + duration + 180
    radio.now = next_start - 0.1
    await keeper.tick()
    radio.now = next_start
    signal = radio.signals[radio.second.key[2]]
    signal["other"] = radio.second.key
    await keeper.tick()
    assert calls == [(CODE, 1000)]
    del signal["other"]
    await keeper.tick()
    assert calls == [(CODE, 1000), (SECOND, next_start)]


async def test_brief_unlocked_wait_for_a_late_node_event(radio):
    keeper = radio.keeper

    async def appear(delay):
        assert not keeper.lock.locked() and keeper.busy == radio.first.id
        radio.now += delay
        radio.nodes[7] = bulb()
        await keeper.tick()

    radio.client.commission_with_code.return_value = result()
    radio.sleep.side_effect = appear
    await keeper.tick()
    radio.sleep.assert_awaited_once_with(1)
    assert keeper.deadline == 1005
    assert radio.first.node == 7
    radio.client.commission_with_code.assert_awaited_once()


async def test_no_extra_cooldown_after_slow_confirmed_success_with_no_queue(radio):
    async def commission(*args, **kwargs):
        radio.now += 75
        radio.nodes[7] = bulb()
        radio.signals.pop(radio.second.key[2])
        return result()

    radio.client.commission_with_code.side_effect = commission
    await radio.keeper.tick()
    await radio.keeper.open()
    assert radio.keeper.deadline == 1076
    radio.sleep.assert_not_awaited()


@pytest.mark.parametrize("outcome", ["failure", "timeout", "none", "offline", "missing"])
async def test_no_fast_handoff_without_confirmation_and_a_waiting_device(radio, outcome):
    keeper = radio.keeper

    async def commission(*args, **kwargs):
        radio.now += 195
        if outcome == "failure":
            raise RuntimeError(CODE)
        if outcome == "timeout":
            raise TimeoutError
        if outcome == "none":
            return None
        if outcome != "missing":
            radio.nodes[7] = bulb(online=outcome != "offline")
        return result()

    radio.client.commission_with_code.side_effect = commission
    await keeper.tick()
    await keeper.open()
    assert keeper.deadline == 1225
    if outcome == "failure":
        assert keeper.rows[0].due == 1180 and not keeper.rows[0].hold
    elif outcome == "timeout":
        assert keeper.rows[0].hold == "Check timeout in Matter"
    elif outcome == "none":
        assert keeper.rows[0].hold == "Check interrupted attempt"
    radio.now = 1224.9
    await keeper.tick()
    radio.client.commission_with_code.assert_awaited_once()


async def test_interrupted_request_propagates_after_persisting_the_guard(radio):
    async def commission(*args, **kwargs):
        radio.now += 75
        raise asyncio.CancelledError

    radio.client.commission_with_code.side_effect = commission
    with pytest.raises(asyncio.CancelledError):
        await radio.keeper.tick()
    await radio.keeper.open()
    assert not radio.keeper.busy and radio.keeper.deadline == 1105
    assert radio.keeper.rows[0].hold == "Check interrupted attempt"


async def test_postflight_inventory_failure_still_persists_the_guard(radio):
    async def commission(*args, **kwargs):
        radio.now += 75
        radio.keeper.inventory = Mock(side_effect=RuntimeError(CODE))
        return result()

    radio.client.commission_with_code.side_effect = commission
    await radio.keeper.tick()
    await radio.keeper.open()
    assert not radio.keeper.busy and radio.keeper.deadline == 1105
    assert radio.keeper.rows[0].hold == matching.MANUAL
    assert CODE not in radio.keeper.error


def recover(radio):
    radio.first.node = 3
    radio.first.uid = "old"
    radio.first.hardware = HW
    radio.first.auto = False
    radio.nodes[3] = bulb(online=False, uid="old")


@pytest.mark.parametrize(
    "change", ["new_address", "collision", "gone", "online", "radio", "entry", "client", "fabric"]
)
async def test_change_during_preflight_rolls_back_without_spending_an_attempt(radio, change):
    keeper = radio.keeper
    recover(radio)
    keeper.deadline = 940
    radio.first.tries = 1
    radio.first.due = 930
    save = keeper.save
    controller = radio.client

    async def interrupt():
        await save()
        if radio.first.hold:
            if change == "new_address":
                radio.signals[KEY[2]] = {"different": KEY}
            elif change == "collision":
                radio.signals[KEY[2]]["different"] = KEY
            elif change == "gone":
                radio.signals.clear()
            elif change == "online":
                radio.nodes[3]["online"] = True
            elif change == "radio":
                radio.client.server_info.bluetooth_enabled = False
            elif change == "entry":
                radio.entry = NS(entry_id="other")
            elif change == "client":
                radio.client = NS(**vars(controller))
            elif change == "fabric":
                radio.client.server_info.compressed_fabric_id = 43

    keeper.save = interrupt
    await keeper.tick()
    controller.commission_with_code.assert_not_awaited()
    assert not keeper.busy and not keeper.attempts
    await keeper.open()
    row = keeper.rows[0]
    assert (row.tries, row.due, row.updated, row.hold, keeper.deadline) == (1, 930, 0, "", 940)


@pytest.mark.parametrize(
    "change",
    ["existing", "bridge", "controller", "reconnect", "missing", "conflict", "wrong", "mismatch"],
)
async def test_unsafe_result_stays_on_manual_review_after_reload(radio, change):
    keeper = radio.keeper
    recover(radio)
    if change == "existing":
        radio.nodes[7] = bulb(online=False)
    elif change == "bridge":
        radio.raw = [NS(node_id=7)]

    async def commission(*args, **kwargs):
        radio.nodes[7] = bulb()
        if change == "controller":
            radio.client.server_info.compressed_fabric_id = 43
        elif change == "reconnect":
            radio.nodes[3]["online"] = True
        elif change == "missing":
            radio.nodes.pop(3)
        elif change == "conflict":
            radio.nodes[10] = bulb()
        elif change == "wrong":
            radio.nodes[7]["uid"] = "other"
        elif change == "mismatch":
            radio.nodes[7]["hardware"] = "001122334466"
            return result(hardware="001122334466")
        return result()

    radio.client.commission_with_code.side_effect = commission
    await keeper.tick()
    await keeper.open()
    assert keeper.deadline == 1030
    radio.nodes = {3: bulb(online=False, uid="old"), 7: bulb()}
    radio.signals.clear()
    await keeper.tick()
    row = keeper.rows[0]
    assert row.hold == matching.MANUAL and row.node == 3 and not row.metadata_pending
    with pytest.raises(Rejected, match="Inspect"):
        await keeper.change({"action": "retry", "id": row.id})


async def test_adoption_uses_latest_name_and_area(radio):
    recover(radio)
    radio.nodes[3].update(custom=True, name="Original", area="old_area")

    async def commission(*args, **kwargs):
        radio.nodes[3].update(name="Renamed", area="new_area")
        radio.nodes[7] = bulb()
        return result()

    radio.client.commission_with_code.side_effect = commission
    await radio.keeper.tick()
    assert (radio.first.name, radio.first.area) == ("Renamed", "new_area")
    assert radio.first.node == 7 and radio.first.metadata_pending
