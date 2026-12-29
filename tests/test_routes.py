"""Exercise Home Assistant's actual HTTP dispatch and Matter client data shapes."""

import asyncio
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock

from aiohttp import web
from homeassistant.components import frontend
from homeassistant.components.matter.helpers import get_node_device_identifier
from homeassistant.helpers import network
from homeassistant.helpers.http import KEY_AUTHENTICATED, KEY_HASS

from custom_components.matter_keeper import Admin
from custom_components.matter_keeper.manager import Manager, ar, bluetooth, dr
from custom_components.matter_keeper.model import SERVICE
from custom_components.matter_keeper.vault import Vault

CODE = "MT:Y.K9042C00KA0648G00"


async def test_icon_served_as_a_single_uncached_asset():
    from custom_components import matter_keeper as component

    http = NS(async_register_static_paths=AsyncMock(), register_view=Mock())
    assert await component.async_setup(NS(http=http), {})
    paths = http.async_register_static_paths.call_args.args[0]
    icon_url = component.ICON_URL.split("?")[0]
    [icon] = [item for item in paths if item.url_path == icon_url]
    assert Path(icon.path) == Path(component.__file__).with_name("icon.js")
    assert not icon.cache_headers


async def test_passive_listener_and_timer_lifecycle(tmp_path, monkeypatch):
    from homeassistant.helpers import event

    from custom_components import matter_keeper as component

    modules = frontend.UrlManager(Mock(), ["/other.js"])
    hass = NS(
        config=NS(path=lambda _: tmp_path),
        data={frontend.DATA_EXTRA_MODULE_URL: modules},
        async_add_executor_job=asyncio.to_thread,
    )
    tasks = []
    entry = NS(
        async_on_unload=Mock(),
        async_create_background_task=lambda hass, coro, name: tasks.append(
            asyncio.create_task(coro)
        ),
    )
    register = Mock()
    interval = Mock()
    monkeypatch.setattr(bluetooth, "async_register_callback", register)
    monkeypatch.setattr(event, "async_track_time_interval", interval)
    monkeypatch.setattr(component.panel_custom, "async_register_panel", AsyncMock())
    monkeypatch.setattr(component.frontend, "async_remove_panel", Mock())
    monkeypatch.setattr(Manager, "connection", Mock())
    monkeypatch.setattr(Manager, "tick", AsyncMock())
    assert await component.async_setup_entry(hass, entry)
    await asyncio.gather(*tasks)
    keeper = entry.runtime_data
    panel = component.panel_custom.async_register_panel.call_args.kwargs
    assert panel["sidebar_icon"] == "matter-keeper:keeper-check"
    assert panel["require_admin"] and panel["module_url"] == component.PANEL_URL
    assert modules.urls == {"/other.js", component.ICON_URL}
    register.assert_called_once_with(
        hass,
        keeper.advertised,
        {"service_data_uuid": SERVICE, "connectable": True},
        bluetooth.BluetoothScanningMode.PASSIVE,
    )
    assert interval.call_args.args[2].total_seconds() == 30
    entry.async_on_unload.assert_any_call(register.return_value)
    entry.async_on_unload.assert_any_call(interval.return_value)
    keeper.wake()
    timer = keeper.timer
    keeper.busy = "pairing"
    assert not await component.async_unload_entry(hass, entry)
    assert not timer.cancelled()
    assert component.ICON_URL in modules.urls
    keeper.busy = ""
    assert await component.async_unload_entry(hass, entry)
    # Core runs entry callbacks only after a successful unload.
    for call in reversed(entry.async_on_unload.call_args_list):
        call.args[0]()
    assert modules.urls == {"/other.js"}
    assert timer.cancelled() and keeper.closed and component.DOMAIN not in hass.data


async def test_real_route_permissions_and_inventory(tmp_path, monkeypatch, aiohttp_client):
    @web.middleware
    async def simulate_login(request, handler):
        role = request.headers.get("Test-Role")
        request[KEY_AUTHENTICATED] = bool(role)
        if role:
            request["hass_user"] = NS(is_admin=role == "admin")
        return await handler(request)

    app = web.Application(middlewares=[simulate_login])
    attrs = {"0/40/2": 65521, "0/40/4": 32768, "0/40/18": "stable"}
    node = NS(node_id=23, node_data=NS(attributes=attrs, is_bridge=False), available=False)
    info = NS(
        compressed_fabric_id=42,
        bluetooth_enabled=True,
        ble_proxy_enabled=True,
        wifi_credentials_set=True,
        thread_credentials_set=False,
    )
    client = NS(
        connection=NS(connected=True),
        get_nodes=lambda: nodes,
        server_info=info,
        commission_with_code=AsyncMock(return_value=NS(node_id=24, attributes=attrs)),
    )
    nodes = [node]
    entry = NS(entry_id="matter_test", runtime_data=NS(adapter=NS(matter_client=client)))
    hass = NS(
        is_stopping=False,
        config_entries=NS(async_loaded_entries=lambda _: [entry]),
        async_add_executor_job=asyncio.to_thread,
    )
    reg = Mock()
    reg.async_get_device_by_identifier.return_value = NS(
        name_by_user="Lamp", area_id="room", id="new"
    )
    monkeypatch.setattr(dr, "async_get", lambda h: reg)
    monkeypatch.setattr(
        ar, "async_get", lambda h: NS(async_list_areas=lambda: [NS(id="room", name="Room")])
    )
    monkeypatch.setattr(bluetooth, "async_discovered_service_info", lambda h, connectable: [])
    monkeypatch.setattr(network, "get_url", lambda *a, **kw: "https://example.test")
    manager = Manager(hass, None, Vault(tmp_path))
    await manager.open()
    hass.data = {"matter_keeper": manager}
    app[KEY_HASS] = hass
    admin = Admin()
    admin.register(hass, app, app.router)
    http = await aiohttp_client(app)
    url = "/api/matter_keeper"
    auth = {"Test-Role": "admin"}
    body = {"action": "add", "node": 23, "qr": CODE, "recovery": True}
    for hdr in ({}, {"Test-Role": "regular"}):
        assert (await http.get(url, headers=hdr)).status == 401
        assert (await http.post(url, headers=hdr, json=body)).status == 401
    assert (await http.post(url, headers=auth, data="x")).status == 400
    assert (
        await http.post(url, headers=auth, json={"action": "add", "qr": "X" * 6000})
    ).status == 413
    assert (
        await http.post(url, headers={**auth, "Origin": "https://unrelated.example"}, json=body)
    ).status == 403
    state = await (await http.get(url, headers=auth)).json()
    assert state["available"][0]["name"] == "Lamp"
    reg.async_get_device_by_identifier.assert_called_with(
        get_node_device_identifier(info, 23), "matter_test"
    )
    assert (
        await http.post(
            url, headers={**auth, "Origin": str(http.make_url(url).origin())}, json=body
        )
    ).status == 200
    assert (
        await http.post(url, headers=auth, json={"action": "pause", "value": False})
    ).status == 200
    response = await http.get(url, headers=auth)
    assert response.headers["Cache-Control"] == "no-store" and CODE not in await response.text()
    assert (await response.json())["saved"][0]["state"] == "Watching for reset"
    await manager.tick()
    client.commission_with_code.assert_not_awaited()
    manager.observe = lambda: {3840: {"a": (65521, 32768, 3840)}}
    await manager.tick()
    client.commission_with_code.assert_awaited_once()
    nodes.append(NS(node_id=24, node_data=node.node_data, available=True))
    reg.async_get_device_by_identifier.return_value = NS(
        name="Generic", name_by_user=None, area_id=None, id="new"
    )
    await manager.tick()
    reg.async_update_device.assert_not_called()
    state = await (await http.get(url, headers=auth)).json()
    item = state["saved"][0]
    assert item["metadata_pending"] and not item["review_issue"]
    token = item["review"]["token"]
    assert item["review"]["changes"] == [
        {"label": "Device name", "before": "Generic", "after": "Lamp"},
        {"label": "Area", "before": "", "after": "Room"},
    ]
    links = {"action": "references", "id": item["id"]}
    for hdr in ({}, {"Test-Role": "regular"}):
        assert (await http.post(url, headers=hdr, json=links)).status == 401
    assert (
        await http.post(url, headers={**auth, "Origin": "https://other.invalid"}, json=links)
    ).status == 403
    # No hardware evidence is available on these simulated nodes.
    assert (await http.post(url, headers=auth, json=links)).status == 400
    approve = {"action": "approve", "tokens": [token]}
    for hdr in ({}, {"Test-Role": "regular"}):
        assert (await http.post(url, headers=hdr, json=approve)).status == 401
    assert (
        await http.post(url, headers={**auth, "Origin": "https://other.invalid"}, json=approve)
    ).status == 403
    assert (await http.post(url, headers=auth, json={**approve, "name": "Override"})).status == 400
    assert (
        await http.post(
            url,
            headers=auth,
            json={"action": "approve", "tokens": [f"{i:032x}" for i in range(256)]},
        )
    ).status == 400
    assert (
        await http.post(url, headers=auth, json={"action": "approve", "tokens": ["a" * 13000]})
    ).status == 413
    reg.async_update_device.assert_not_called()
    assert await (await http.post(url, headers=auth, json=approve)).json() == {"applied": 1}
    assert (await http.post(url, headers=auth, json=approve)).status == 400
    reg.async_update_device.assert_called_once_with("new", name_by_user="Lamp", area_id="room")
    manager.closed = True
    assert (await http.get(url, headers=auth)).status == 503
