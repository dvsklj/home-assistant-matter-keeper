"""Single local instance. Codes never enter a config flow."""

import probatio as vol
from homeassistant.config_entries import ConfigFlow

from .manager import DOMAIN


class KeeperFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if user_input is None:
            return self.async_show_form(step_id="user", data_schema=vol.Schema({}))
        return self.async_create_entry(title="Matter Keeper", data={})
