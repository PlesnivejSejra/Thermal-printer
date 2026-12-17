from homeassistant.components.button import ButtonEntity
from homeassistant.helpers.entity import DeviceInfo
from .const import DOMAIN, TEST_TEXT

async def async_setup_entry(hass,entry,async_add_entities):
    async_add_entities([TestPrintButton(hass.data[DOMAIN][entry.entry_id])])

class TestPrintButton(ButtonEntity):
    _attr_has_entity_name = True
    _attr_name = 'Test print'
    _attr_icon = 'mdi:printer'
    def __init__(self,printer):
        self.printer = printer
        self._attr_unique_id = f'{printer.address}_test_print'
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN,printer.address)})
    async def async_press(self):
        await self.printer.print_text(TEST_TEXT)
