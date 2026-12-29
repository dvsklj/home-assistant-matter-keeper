"""Matter Keeper. No services, no public event listeners and no secret read API."""

import json
from datetime import timedelta
from functools import partial
from pathlib import Path

from aiohttp import web
from homeassistant.components import bluetooth, frontend, panel_custom
from homeassistant.components.http import (
    KEY_HASS,
    HomeAssistantView,
    StaticPathConfig,
    require_admin,
)
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv

from .manager import DOMAIN, Manager
from .model import SERVICE, Rejected
from .vault import Vault

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

SLUG = "matter-keeper"
ASSETS = "/matter_keeper_static"
VERSION = "1.6.0"
ICON_URL = f"{ASSETS}/icon.js?v={VERSION}"
PANEL_URL = f"{ASSETS}/panel.js?v={VERSION}"
HEADERS = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}


class Admin(HomeAssistantView):
    url = "/api/matter_keeper"
    name = "api:matter_keeper"
    requires_auth = True
    max_body_size = 12288  # Up to 256 opaque review tickets.

    @require_admin
    async def get(self, request):
        return self.reply(request)

    @require_admin
    async def post(self, request):
        origin = request.headers.get("Origin")
        if origin is not None and origin != str(request.url.origin()):
            raise web.HTTPForbidden()
        if request.content_type != "application/json" or request.query:
            raise web.HTTPBadRequest()
        try:
            raw = await request.read()
            body = json.loads(raw)
        except ValueError, RecursionError:
            raise web.HTTPBadRequest() from None
        if not isinstance(body, dict):
            raise web.HTTPBadRequest()
        if len(raw) > 4096 and body.get("action") != "approve":
            raise web.HTTPRequestEntityTooLarge(max_size=4096, actual_size=len(raw))
        keeper = self.current(request)
        try:
            result = await keeper.change(body)
        except Rejected as err:
            return web.json_response({"error": str(err)}, headers=HEADERS, status=400)
        return web.json_response(result or {"saved": True}, headers=HEADERS)

    def current(self, request):
        runtime = request.app[KEY_HASS].data.get(DOMAIN)
        if runtime is None or runtime.closed:
            raise web.HTTPServiceUnavailable()
        return runtime

    def reply(self, request):
        try:
            state = self.current(request).status()
        except Rejected as err:
            return web.json_response({"error": str(err)}, headers=HEADERS, status=503)
        return web.json_response(state, headers=HEADERS)


async def async_setup(hass, config):
    directory = Path(__file__).parent
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(f"{ASSETS}/{file}", str(directory / file), False)
            for file in ("icon.js", "panel.js", "qr.js", "scanner.js", "reader.js", "reader.wasm")
        ]
    )
    hass.http.register_view(Admin())
    return True


async def async_setup_entry(hass, entry):
    from homeassistant.helpers.event import async_track_time_interval

    keeper = Manager(hass, entry, Vault(hass.config.path(DOMAIN)))
    try:
        await keeper.open()
        keeper.connection()
    except Exception:
        raise ConfigEntryNotReady("Check the vault files and Matter Server connection.") from None
    # The sidebar renders before the admin panel is opened. Load only the icon globally.
    frontend.add_extra_js_url(hass, ICON_URL)
    entry.async_on_unload(partial(frontend.remove_extra_js_url, hass, ICON_URL))
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=SLUG,
        webcomponent_name="matter-keeper-panel",
        sidebar_title="Matter Keeper",
        sidebar_icon="matter-keeper:keeper-check",
        require_admin=True,
        module_url=PANEL_URL,
        config_panel_domain=DOMAIN,
    )
    hass.data[DOMAIN] = entry.runtime_data = keeper
    entry.async_on_unload(
        bluetooth.async_register_callback(
            hass,
            keeper.advertised,
            {"service_data_uuid": SERVICE, "connectable": True},
            bluetooth.BluetoothScanningMode.PASSIVE,
        )
    )
    entry.async_on_unload(async_track_time_interval(hass, keeper.tick, timedelta(seconds=30)))
    entry.async_create_background_task(hass, keeper.tick(), "Matter Keeper initial check")
    return True


async def async_unload_entry(hass, entry):
    keeper = entry.runtime_data
    if keeper.lock.locked() or keeper.busy:
        return False
    keeper.close()
    hass.data.pop(DOMAIN, None)
    frontend.async_remove_panel(hass, SLUG)
    return True
