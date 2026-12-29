"""Only public example payloads or synthetic devices are used in tests."""

import asyncio
import json
import time
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock

import pytest
from aiohttp.test_utils import make_mocked_request
from cryptography.fernet import InvalidToken
from homeassistant.components.http import KEY_HASS
from homeassistant.exceptions import Unauthorized

from custom_components.matter_keeper import Admin, review
from custom_components.matter_keeper.manager import Manager
from custom_components.matter_keeper.model import SERVICE, Record, Rejected, parse_qr, scan
from custom_components.matter_keeper.vault import Vault

CODE = "MT:Y.K9042C00KA0648G00"
KEY = (65521, 32768, 3840)
ATTRS = {"0/40/2": 65521, "0/40/4": 32768, "0/40/18": "stable"}
SIGNAL = {3840: {"a": KEY}}


ADV = bytes.fromhex("00000ff1ff008000")


def packet(addr="a", stamp=100, raw=ADV):
    return NS(service_data={SERVICE: raw}, address=addr, time=stamp)


def test_reference_vector():
    assert parse_qr(CODE) == KEY
    assert scan([packet()], 101) == SIGNAL


@pytest.mark.parametrize(
    "bad",
    [
        None,
        123,
        "",
        "00000000000",
        "MT:" + "A" * 513,
        "MT:" + "." * 19,
        CODE + "?",
        CODE.lower(),
        "MT:" + "0" * 19,
        CODE + "0",
    ],
)
def test_invalid_qr(bad):
    with pytest.raises(Rejected):
        parse_qr(bad)


def test_discovery():
    assert not scan([packet(stamp=0), packet(raw=b"short"), packet(stamp=110)], 101)
    row = Record("One", "", CODE)
    assert row.state({}, scan([packet(), packet("b")], 101), 120) == "Conflicting signal"
    assert row.state({}, {3840: {"x": (1, 1, 3840)}}, 120) == "Conflicting signal"
    assert row.state({}, SIGNAL, 120) == "Ready"


def test_vault(tmp_path):
    vault = Vault(tmp_path)
    assert vault.load() == ([], False, 0)
    item = Record("Name", "", CODE)
    vault.write([item], True, 50)
    assert Vault(tmp_path).load() == ([item], True, 50)
    assert CODE not in repr(item)
    assert vault.file.stat().st_mode & 0o777 == 0o600
    assert vault.key.stat().st_mode & 0o777 == 0o600
    data = vault.file.read_bytes()
    assert CODE.encode() not in data and b"Name" not in data
    vault.file.write_bytes(data[:-6] + b"xxxxxx")
    with pytest.raises(InvalidToken):
        vault.load()
    vault.key.unlink()
    with pytest.raises(ValueError):
        vault.load()
    assert not vault.key.exists()


@pytest.fixture
async def keeper(tmp_path):
    client = NS(
        connection=NS(connected=True),
        server_info=NS(
            compressed_fabric_id=42,
            bluetooth_enabled=True,
            ble_proxy_enabled=False,
            wifi_credentials_set=True,
            thread_credentials_set=False,
        ),
        get_nodes=lambda: [],
        commission_with_code=AsyncMock(return_value=NS(node_id=7, attributes=ATTRS)),
    )
    hass = NS(async_add_executor_job=asyncio.to_thread)
    keeper = Manager(hass, None, Vault(tmp_path))
    await keeper.open()
    keeper.connection = lambda: (None, client)
    keeper.inventory = lambda: {}
    keeper.areas = lambda: {"test": "Test"}
    keeper.observe = lambda: SIGNAL
    return keeper


async def enroll(keeper, **opts):
    await keeper.change({"action": "add", "name": "Lamp", "qr": CODE, **opts})
    return keeper.rows[0]


async def test_first_pair(keeper):
    await enroll(keeper)
    with pytest.raises(Rejected):
        await enroll(keeper)
    await keeper.tick()
    assert keeper.rows[0].node == 7
    keeper.connection()[1].commission_with_code.assert_awaited_once_with(CODE, network_only=False)
    assert CODE not in json.dumps(keeper.status())
    await keeper.tick()
    assert keeper.connection()[1].commission_with_code.await_count == 1


async def test_review_failures_survive_reboot(keeper, caplog):
    client = keeper.connection()[1]
    client.commission_with_code.side_effect = RuntimeError(CODE)
    await enroll(keeper)
    for i in range(3):
        await keeper.tick()
        await keeper.open()
        assert keeper.rows[0].tries == i + 1
        keeper.deadline = 0
        await keeper.tick()
        assert client.commission_with_code.await_count == i + 1
        keeper.rows[0].due = 0
    await keeper.tick()
    assert client.commission_with_code.await_count == 3
    assert keeper.status()["saved"][0]["state"] == "Retry limit"
    assert CODE not in caplog.text
    await keeper.change({"action": "retry", "id": keeper.rows[0].id})
    assert keeper.rows[0].tries == 0


async def test_existing_offline_and_confirmed_advertisement(keeper):
    nodes = {3: {"key": KEY[:2], "uid": "stable", "online": True}}
    keeper.inventory = lambda: nodes
    row = await enroll(keeper, node=3, recovery=True)
    await keeper.tick()
    assert row.tries == 0
    nodes[3]["online"] = False
    keeper.observe = lambda: {}
    await keeper.tick()
    assert row.tries == 0
    keeper.observe = lambda: SIGNAL
    await keeper.tick()
    assert (row.node, row.previous) == (7, [3])
    assert row.metadata_pending
    nodes[7] = nodes[3].copy()
    keeper.device = Mock()
    keeper.deadline = 0
    await keeper.tick()
    keeper.device.assert_not_called()
    assert row.metadata_pending
    assert keeper.connection()[1].commission_with_code.await_count == 1


async def test_timeout_unknown_state(keeper):
    row = await enroll(keeper)
    keeper.connection()[1].commission_with_code.side_effect = TimeoutError()
    await keeper.tick()
    assert row.hold == "Check timeout in Matter"
    await keeper.open()
    assert keeper.rows[0].hold == row.hold


async def test_storage_failure_does_not_pair(keeper):
    await enroll(keeper)
    keeper.vault.write = Mock(side_effect=OSError("Disk full"))
    await keeper.tick()
    assert keeper.broken
    keeper.connection()[1].commission_with_code.assert_not_awaited()


async def test_unknown_identity_no_rename(keeper):
    keeper.inventory = lambda: {3: {"key": KEY[:2], "uid": "other", "online": False}}
    row = await enroll(keeper, node=3, recovery=True)
    await keeper.tick()
    assert row.hold == "Check identity in Matter"
    assert not row.metadata_pending and row.node == 3


async def test_pause_resume_forget(keeper):
    row = await enroll(keeper)
    await keeper.change({"action": "pause", "value": True})
    await keeper.tick()
    await keeper.open()
    assert keeper.paused
    await keeper.change({"action": "pause", "value": False})
    await keeper.change({"action": "enabled", "id": row.id, "value": False})
    await keeper.tick()
    keeper.connection()[1].commission_with_code.assert_not_awaited()
    await keeper.change({"action": "forget", "id": row.id})
    await keeper.open()
    assert not keeper.rows


async def test_overlap(keeper):
    client = keeper.connection()[1]
    started, release = asyncio.Event(), asyncio.Event()

    async def commission(*a, **kw):
        started.set()
        await release.wait()
        return NS(node_id=7, attributes=ATTRS)

    client.commission_with_code.side_effect = commission
    await enroll(keeper)
    task = asyncio.create_task(keeper.tick())
    await asyncio.wait_for(started.wait(), 3)
    await keeper.tick()
    assert Vault(keeper.vault.root).load()[0][0].hold == "Check interrupted attempt"
    with pytest.raises(Rejected):
        await keeper.change({"action": "pause", "value": True})
    # A user can queue a second label while commissioning is in progress.
    second = CODE[:13] + "L" + CODE[14:]
    assert parse_qr(second)[2] != KEY[2]
    await keeper.change({"action": "add", "auto": True, "qr": second, "recovery": True})
    second_key = parse_qr(second)
    keeper.observe = lambda: {**SIGNAL, second_key[2]: {"b": second_key}}
    active, waiting = keeper.status()["saved"]
    assert active["state"] == "Pairing" and not active["held"]
    assert waiting["queue"] == 1
    with pytest.raises(Rejected):
        await keeper.change({"action": "add", "auto": True, "qr": second})
    release.set()
    await task
    client.commission_with_code.assert_awaited_once()
    await keeper.open()
    assert keeper.rows[0].node == 7 and keeper.rows[1].auto
    assert second not in json.dumps(keeper.status())


async def test_quick_check_debounce_and_unload(keeper, monkeypatch):
    """Multiple packets share a short timer, cancelled on unload."""
    from custom_components.matter_keeper import manager

    monkeypatch.setattr(manager.bluetooth, "MONOTONIC_TIME", lambda: 101)
    await enroll(keeper)
    keeper.entry = Mock()
    keeper.advertised(packet(stamp=1), None)
    keeper.advertised(packet(raw=bytes.fromhex("00010ff1ff008000")), None)
    assert keeper.timer is None
    keeper.advertised(packet(), None)
    first = keeper.timer
    assert 0 < first.when() - asyncio.get_running_loop().time() <= 2
    keeper.advertised(packet(), None)
    assert keeper.timer is first
    keeper.wake(0.5)
    assert first.cancelled()
    next_check = keeper.timer
    keeper.close()
    assert next_check.cancelled()
    keeper.advertised(packet(), None)
    assert keeper.timer is None
    keeper.entry.async_create_background_task.assert_not_called()


async def test_queue_rechecks_signals_and_deadline(keeper):
    """An old conflicting address must expire before commissioning starts."""
    row = await enroll(keeper)
    keeper.wake = Mock()
    client = keeper.connection()[1]
    keeper.observe = lambda: scan([packet("old"), packet("new", 126)], 130)
    await keeper.tick()
    keeper.wake.assert_called_once_with(3)
    assert keeper.status()["saved"][0]["conflict"] == "multiple"
    keeper.observe = lambda: {3840: {"other": (1, 1, 3840)}}
    await keeper.tick()
    assert keeper.status()["saved"][0]["conflict"] == "product"
    fresh = packet("new", 126)
    fresh.rssi = -85
    keeper.observe = lambda: scan([packet("old"), fresh], 131, keeper.strengths)
    keeper.deadline = time.time() + 10
    await keeper.tick()
    assert 0 < keeper.wake.call_args.args[0] <= 10
    client.commission_with_code.assert_not_awaited()
    status = keeper.status()["saved"][0]
    assert status["queue"] == 1 and status["rssi"] == -85
    assert "new" not in json.dumps(status) and CODE not in json.dumps(status)
    keeper.wake.reset_mock()
    keeper.deadline = 0
    await keeper.tick()
    client.commission_with_code.assert_awaited_once()
    keeper.wake.assert_called_once_with()
    status = keeper.status()["saved"][0]
    assert row.metadata_pending and status["duration"] >= 0 and status["start_rssi"] == -85


async def test_bluetooth_wake_drains_queue_without_the_periodic_tick(keeper):
    """Two slow pairs finish in sequence, with a new inventory check between them."""
    second = CODE[:13] + "L" + CODE[14:]
    key = parse_qr(second)
    await enroll(keeper)
    await keeper.change({"action": "add", "auto": True, "qr": second})
    keeper.observe = lambda: {**SIGNAL, key[2]: {"b": key}}
    tasks = []

    def run(hass, coro, name):
        tasks.append(asyncio.create_task(coro))

    keeper.entry = NS(async_create_background_task=run)
    client = keeper.connection()[1]
    events = []
    nodes = {}
    keeper.inventory = lambda: nodes

    async def commission(code, **kwargs):
        node = 7 if code == CODE else 8
        nodes[node] = {"online": True, "key": KEY[:2], "uid": "stable"}
        events.append(("pair", node))
        return NS(node_id=node, attributes=ATTRS)

    client.commission_with_code.side_effect = commission
    keeper.device = lambda *a: NS(id="new")
    entry = NS(entry_id="m")
    keeper.connection = lambda: (entry, client)
    keeper.wake()
    for _ in range(3):
        # Simulate the timer firing, without waiting for wall time.
        assert 0 < keeper.timer.when() - asyncio.get_running_loop().time() <= 2
        keeper.timer.cancel()
        keeper._run()
        await tasks[-1]
        keeper.deadline = 0  # Simulate a commission that took over 30 seconds.
    keeper.close()
    assert client.commission_with_code.await_count == 2
    assert events == [("pair", 7), ("pair", 8)]
    assert keeper.rows[0].metadata_pending and not keeper.rows[1].metadata_pending


async def test_fast_check_waits_for_light_registration(keeper, monkeypatch):
    row = await enroll(keeper)
    row.previous, row.hardware, row.node = [1], "synthetic", 2
    row.metadata_pending = True
    client = keeper.connection()[1]
    keeper.connection = lambda: (NS(entry_id="m"), client)
    keeper.device = lambda e, c, n: NS(id=n)
    keeper.inventory = lambda: {
        n: dict(online=n == 2, key=KEY[:2], hardware="synthetic", name="Generic") for n in [1, 2]
    }
    keeper.hass.states = NS(get=lambda eid: None)
    registry = Mock()
    registry.async_get.return_value = None
    monkeypatch.setattr(review.er, "async_get", lambda h: registry)
    monkeypatch.setattr(review.er, "async_entries_for_device", lambda *args, **kwargs: [])
    monkeypatch.setattr(review, "light", lambda *a: None)
    await keeper.tick()
    assert row.metadata_pending and not row.light_issue
    assert "Waiting" in keeper.status()["saved"][0]["review_issue"]
    monkeypatch.setattr(
        review, "light", lambda _, d, e: NS(entity_id=f"light.bulb_{d.id}", id=str(d.id), name=None)
    )
    await keeper.tick()
    assert keeper.status()["saved"][0]["review"]["changes"][1]["after"] == "light.bulb_1"
    registry.async_update_entity.assert_not_called()


@pytest.mark.parametrize("method", ["get", "post"])
async def test_admin_only(method):
    request = make_mocked_request(method.upper(), "/api/matter_keeper")
    request["hass_user"] = NS(is_admin=False)
    assert Admin.requires_auth
    with pytest.raises(Unauthorized):
        await getattr(Admin(), method)(request)


async def test_admin_response(keeper):
    request = make_mocked_request("GET", "/api/matter_keeper")
    request["hass_user"] = NS(is_admin=True)
    request.app[KEY_HASS] = NS(data={"matter_keeper": keeper})
    await enroll(keeper)
    result = await Admin().get(request)
    assert result.status == 200 and result.headers["Cache-Control"] == "no-store"
    assert CODE not in result.text
    assert "Lamp" in result.text


async def test_planned_light(keeper, monkeypatch):
    from custom_components.matter_keeper import manager

    slot = "light.test_position"
    spec = dict(name="Spot A", area="test", row="Back", product=list(KEY[:2]), entity_id=slot)
    (keeper.vault.root / "positions.json").write_text(json.dumps([spec]))
    await keeper.open()
    assert keeper.status()["positions"][0]["slot"] == slot
    registry = Mock()
    monkeypatch.setattr(manager.er, "async_get", lambda h: registry)
    keeper.hass.states = NS(get=lambda eid: None)
    with pytest.raises(Rejected):
        await enroll(keeper, slot="light.unplanned")
    with pytest.raises(Rejected):
        await enroll(keeper, slot=slot)
    registry.async_get.return_value = None
    row = await enroll(keeper, slot=slot, recovery=True)
    assert (row.name, row.area, row.light_id) == ("Spot A", "test", slot)
    await keeper.tick()
    await keeper.open()
    assert not keeper.status()["positions"]
    row = keeper.rows[0]
    keeper.device = lambda *args: NS(id="new")
    monkeypatch.setattr(review, "light", lambda *a: NS(id="a", entity_id="light.generic"))
    dev = Mock()
    monkeypatch.setattr(manager.dr, "async_get", lambda h: dev)
    client = keeper.connection()[1]
    keeper.connection = lambda: (NS(entry_id="m"), client)
    keeper.inventory = lambda: {7: dict(key=KEY[:2], uid="stable", online=True, name="Generic")}
    await keeper.tick()
    registry.async_update_entity.assert_not_called()
    dev.async_update_device.assert_not_called()
    token = keeper.status()["saved"][0]["review"]["token"]
    await keeper.change({"action": "approve", "tokens": [token]})
    registry.async_update_entity.assert_called_once_with("light.generic", new_entity_id=slot)
    dev.async_update_device.assert_called_once_with("new", name_by_user="Spot A", area_id="test")


@pytest.mark.parametrize("initial", ["on", "off"])
async def test_two_blinks_and_state_restoration(initial, monkeypatch):
    from custom_components.matter_keeper import placement

    service = AsyncMock()
    hass = NS(states=NS(get=lambda eid: NS(state=initial)), services=NS(async_call=service))
    monkeypatch.setattr(placement.asyncio, "sleep", AsyncMock())
    await placement.pulse(hass, "light.one")
    other = "off" if initial == "on" else "on"
    assert [call.args[1] for call in service.await_args_list] == [
        "turn_" + other,
        "turn_" + initial,
    ] * 2
    assert all(call.args[2] == {"entity_id": "light.one"} for call in service.await_args_list)
    service.reset_mock()
    service.side_effect = [TimeoutError(), None]
    with pytest.raises(Rejected, match="interrupted"):
        await placement.pulse(hass, "light.one")
    assert service.await_args_list[-1].args[1] == "turn_" + initial


@pytest.mark.parametrize("interruption", ["none", "save", "rename"])
async def test_blink_assign_and_resume(keeper, monkeypatch, interruption):
    from custom_components.matter_keeper import manager, placement

    slot = "light.test_position"
    spec = dict(name="Spot A", area="test", row="Back", product=list(KEY[:2]), entity_id=slot)
    (keeper.vault.root / "positions.json").write_text(json.dumps([spec]))
    await keeper.open()
    row = await enroll(keeper, auto=True, recovery=True)
    await keeper.tick()
    assert row.node == 7 and row.unplaced
    nodes = {7: dict(key=KEY[:2], uid="stable", online=True)}
    keeper.inventory = lambda: nodes
    client = keeper.connection()[1]
    keeper.connection = lambda: (NS(entry_id="m"), client)
    keeper.device = lambda *args: NS(id="new")
    keeper.hass.states = NS(get=lambda eid: None)
    registry = Mock()
    registry.async_get.return_value = None
    dev = Mock()
    monkeypatch.setattr(manager.er, "async_get", lambda h: registry)
    monkeypatch.setattr(manager.dr, "async_get", lambda h: dev)
    for module in (review, placement):
        monkeypatch.setattr(module, "light", lambda *a: NS(id="a", entity_id="light.generic"))
    pulse = AsyncMock()
    monkeypatch.setattr(placement, "pulse", pulse)
    await keeper.tick()
    assert keeper.status()["saved"][0]["ready_to_place"]
    blink = {"action": "blink", "id": row.id, "entity_id": "light.not_allowed"}
    assign = {"action": "assign", "id": row.id, "slot": slot}
    with pytest.raises(Rejected):
        await keeper.change(assign)
    first = await keeper.change(blink)
    pulse.assert_awaited_once_with(keeper.hass, "light.generic")
    second = await keeper.change(blink)
    with pytest.raises(Rejected):
        await keeper.change({**assign, **first})
    with pytest.raises(Rejected):
        await keeper.change({**assign, **second, "slot": "light.other"})
    nodes[7]["online"] = False
    with pytest.raises(Rejected):
        await keeper.change({**assign, **second})
    nodes[7]["online"] = True
    registry.async_get.return_value = object()
    with pytest.raises(Rejected):
        await keeper.change({**assign, **second})
    registry.async_get.return_value = None
    if interruption == "save":
        monkeypatch.setattr(keeper.vault, "write", Mock(side_effect=OSError()))
        with pytest.raises(Rejected, match="Storage unavailable"):
            await keeper.change({**assign, **second})
        assert keeper.broken and row.unplaced and not row.light_id
        registry.async_update_entity.assert_not_called()
        return
    if interruption == "rename":
        registry.async_update_entity.side_effect = ValueError()
        with pytest.raises(Rejected, match="Position saved"):
            await keeper.change({**assign, **second})
        await keeper.open()
        assert keeper.rows[0].metadata_pending and not keeper.status()["positions"]
        registry.async_update_entity.reset_mock(side_effect=True)
        await keeper.tick()
        registry.async_update_entity.assert_not_called()
        token = keeper.status()["saved"][0]["review"]["token"]
        await keeper.change({"action": "approve", "tokens": [token]})
    else:
        await keeper.change({**assign, **second})
    registry.async_update_entity.assert_called_once_with("light.generic", new_entity_id=slot)
    dev.async_update_device.assert_called_with("new", name_by_user="Spot A", area_id="test")
    await keeper.open()
    saved = keeper.rows[0]
    assert saved.name == "Spot A" and saved.light_id == slot and saved.recovery
    assert not saved.unplaced and not keeper.status()["positions"]
    with pytest.raises(Rejected):
        await keeper.change(blink)
    assert pulse.await_count == 2


@pytest.mark.parametrize(
    "override",
    [
        {"name": ""},
        {"product": [True, 12]},
        {"product": [1]},
        {"entity_id": "switch.desk"},
        {"area": 42},
        {"row": None},
        {"product": [1, 65536]},
        {"product": "123"},
    ],
)
async def test_bad_plan_does_not_stop_recovery(keeper, override):
    row = await enroll(keeper, recovery=True)
    spec = dict(
        name="Desk", area="office", row="Back", product=list(KEY[:2]), entity_id="light.desk"
    )
    (keeper.vault.root / "positions.json").write_text(
        json.dumps([spec, {**spec, "entity_id": "light.other", **override}])
    )
    await keeper.open()
    assert keeper.rows[0].id == row.id
    status = keeper.status()
    assert not status["positions"]
    assert "positions.json" in status["issue"]
    assert CODE not in str(status)
    await keeper.tick()
    assert keeper.rows[0].node == 7


def reviewed(keeper, monkeypatch, extra=False):
    """Emulate an already paired set with proposed names and rooms."""
    client = keeper.connection()[1]
    keeper.connection = lambda: (NS(entry_id="m"), client)
    keeper.device = lambda e, c, n: NS(id=f"device-{n}")
    nodes = {}
    codes = [CODE, CODE[:13] + "L" + CODE[14:]] if extra else [CODE]
    for n, code in enumerate(codes, 1):
        keeper.rows.append(
            Record(f"Light {n}", "test", code, node=n, uid=str(n), metadata_pending=True)
        )
        nodes[n] = dict(key=KEY[:2], uid=str(n), online=True, name="Generic", area="")
    keeper.inventory = lambda: nodes
    dev = Mock()
    monkeypatch.setattr(review.dr, "async_get", lambda h: dev)
    return nodes, dev


@pytest.mark.parametrize(
    "reason",
    [
        "disabled",
        "global",
        "busy",
        "offline",
        "changed_uid",
        "forgotten",
        "renamed",
        "moved",
        "reloaded",
        "occupied",
        "altered",
        "lost_area",
    ],
)
async def test_review_stale_or_unavailable(keeper, monkeypatch, reason):
    nodes, dev = reviewed(keeper, monkeypatch)
    await keeper.save()
    row = keeper.rows[0]

    def ticket():
        return keeper.status()["saved"][0]["review"]["token"]

    token = ticket()
    assert ticket() == token
    if reason == "global":
        await keeper.change({"action": "pause", "value": True})
    if reason == "disabled":
        await keeper.change({"action": "enabled", "id": row.id, "value": False})
    if reason == "busy":
        keeper.busy = "pairing"
    if reason == "offline":
        nodes[1]["online"] = False
    if reason == "changed_uid":
        nodes[1]["uid"] = "other"
    if reason == "forgotten":
        await keeper.change({"action": "forget", "id": row.id})
    if reason == "renamed":
        nodes[1]["name"] = "User edit"
        assert ticket() != token
    if reason == "moved":
        nodes[1]["area"] = "test"
    if reason == "reloaded":
        await keeper.open()
        assert ticket() != token
    if reason == "occupied":
        keeper.device = lambda *a: NS(id="other")
    if reason == "altered":
        token = "x" * 32
    if reason == "lost_area":
        keeper.areas = lambda: {}
    for action in ["approve", "keep"]:
        with pytest.raises(Rejected):
            await keeper.change({"action": action, "tokens": [token]})
    dev.async_update_device.assert_not_called()


async def test_batch_input_and_replay(keeper, monkeypatch):
    _, dev = reviewed(keeper, monkeypatch, extra=True)
    first, second = [x["review"]["token"] for x in keeper.status()["saved"]]
    for tokens in [None, [], {}, first, [{}], [first] * 257, [first, first], [first, "x" * 32]]:
        with pytest.raises(Rejected):
            await keeper.change({"action": "approve", "tokens": tokens})
    with pytest.raises(Rejected):
        await keeper.change({"action": "keep", "tokens": [first, second]})
    with pytest.raises(Rejected):
        await keeper.change({"action": "approve", "tokens": [first], "entity_id": "light.custom"})
    dev.async_update_device.assert_not_called()
    assert await keeper.change({"action": "approve", "tokens": [second]}) == {"applied": 1}
    with pytest.raises(Rejected):
        await keeper.change({"action": "approve", "tokens": [second]})
    dev.async_update_device.assert_called_once_with(
        "device-2", name_by_user="Light 2", area_id="test"
    )
    await keeper.open()
    assert [r.metadata_pending for r in keeper.rows] == [True, False]


async def test_partial_batch_error_keeps_pending_and_hides_detail(keeper, monkeypatch):
    _, dev = reviewed(keeper, monkeypatch, extra=True)
    tokens = [x["review"]["token"] for x in keeper.status()["saved"]]
    dev.async_update_device.side_effect = [None, ValueError(CODE)]
    with pytest.raises(Rejected, match="Applied 1 of 2") as exc:
        await keeper.change({"action": "approve", "tokens": tokens})
    assert CODE not in str(exc.value)
    await keeper.open()
    await keeper.tick()
    assert [r.metadata_pending for r in keeper.rows] == [False, True]
    assert dev.async_update_device.call_count == 2


async def test_same_settings_need_no_approval(keeper, monkeypatch):
    nodes, dev = reviewed(keeper, monkeypatch)
    nodes[1].update(name="Light 1", area="test")
    await keeper.tick()
    assert not keeper.rows[0].metadata_pending
    dev.async_update_device.assert_not_called()


async def test_unplaced_room_only(keeper, monkeypatch):
    row = await enroll(keeper, auto=True, area="test")
    await keeper.tick()
    client = keeper.connection()[1]
    keeper.connection = lambda: (NS(entry_id="m"), client)
    keeper.device = lambda *a: NS(id="device")
    keeper.inventory = lambda: {7: dict(online=True, key=KEY[:2], uid="stable", name="Generic")}
    dev = Mock()
    monkeypatch.setattr(review.dr, "async_get", lambda h: dev)
    await keeper.tick()
    item = keeper.status()["saved"][0]
    assert item["ready_to_place"] and row.metadata_pending
    assert item["review"]["changes"] == [dict(label="Area", before="", after="Test")]
    dev.async_update_device.assert_not_called()
    await keeper.change({"action": "approve", "tokens": [item["review"]["token"]]})
    dev.async_update_device.assert_called_once_with("device", area_id="test")
    assert row.unplaced and not row.metadata_pending
