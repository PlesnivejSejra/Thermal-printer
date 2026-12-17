import re
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from .settings import options_schema
from .const import DOMAIN

class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return PrinterOptionsFlow()

    async def async_step_bluetooth(self, discovery_info):
        self._address = discovery_info.address.upper()
        await self.async_set_unique_id(self._address)
        self._abort_if_unique_id_configured()
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title='MX06', data={'address': self._address})
        return self.async_show_form(step_id='confirm', description_placeholders={'address': self._address})

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            address = user_input['address'].strip().upper()
            if not re.fullmatch(r'(?:[0-9A-F]{2}:){5}[0-9A-F]{2}', address):
                errors['address'] = 'invalid_address'
            else:
                await self.async_set_unique_id(address)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title='MX06', data={'address': address})
        return self.async_show_form(step_id='user', data_schema=vol.Schema({vol.Required('address'): str}), errors=errors)

class PrinterOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self,user_input=None):
        if user_input is not None:
            return self.async_create_entry(title='',data=options_schema({})(user_input))
        return self.async_show_form(step_id='init',data_schema=options_schema(self.config_entry.options))
