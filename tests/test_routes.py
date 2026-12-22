"""Exercise Home Assistant's actual HTTP dispatch and Matter client data shapes."""

import asyncio
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock

from aiohttp import web
from homeassistant.components.matter.helpers import get_node_device_identifier
from homeassistant.helpers import network
from homeassistant.helpers.http import KEY_AUTHENTICATED, KEY_HASS

from custom_components.matter_keeper import Admin
from custom_components.matter_keeper.manager import Manager, ar, bluetooth, dr
from custom_components.matter_keeper.vault import Vault

CODE = "MT:Y.K9042C00KA0648G00"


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
        get_nodes=lambda: [node],
        server_info=info,
        commission_with_code=AsyncMock(return_value=NS(node_id=24, attributes=attrs)),
    )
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
    node.node_id = 24
    node.available = True
    await manager.tick()
    reg.async_update_device.assert_called_once_with("new", name_by_user="Lamp", area_id="room")
    manager.closed = True
    assert (await http.get(url, headers=auth)).status == 503
