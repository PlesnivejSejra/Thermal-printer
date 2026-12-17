"""Local MX06 text printing through Home Assistant's Bluetooth adapters."""
import asyncio
import logging
from functools import partial
import voluptuous as vol
from bleak import BleakClient
from homeassistant.components import bluetooth
from homeassistant.const import Platform
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv, device_registry as dr
from .const import DOMAIN
from .settings import DEFAULTS, VALIDATORS
from .protocol import RX_UUID, TX_UUID, FlowControl, make_job, render_text, send_job

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.BUTTON]
SCHEMA = vol.Schema({
    vol.Required('address'): cv.string,
    vol.Required('text'): vol.All(cv.string, vol.Length(min=1, max=4000)),
    **{vol.Optional(key):validator for key,validator in VALIDATORS.items()},
})

class Printer:
    def __init__(self, hass, entry):
        self.hass, self.entry, self.address = hass, entry, entry.data['address']
        self.lock = asyncio.Lock()

    async def print_text(self, text, **overrides):
        if self.lock.locked():
            raise HomeAssistantError('Printer is busy; wait for the current job')
        async with self.lock:
            try:
                settings = {**DEFAULTS, **self.entry.options, **overrides}
                energy, feed = settings.pop('energy'), settings.pop('feed_rows')
                image = await self.hass.async_add_executor_job(partial(render_text,text,**settings))
                job = await self.hass.async_add_executor_job(make_job,image,energy,feed)
                device = bluetooth.async_ble_device_from_address(self.hass,self.address,connectable=True)
                if device is None:
                    raise HomeAssistantError('Printer not found. Wake it near the Bluetooth proxy and close Fun Print.')
                # HA supplies the remote proxy backend through this BLEDevice.
                # Never retry the whole job: it may already be partially printed.
                async with asyncio.timeout(180):
                    async with BleakClient(device, timeout=30) as client:
                        tx = client.services.get_characteristic(TX_UUID)
                        rx = client.services.get_characteristic(RX_UUID)
                        if tx is None or rx is None:
                            raise HomeAssistantError('Printer does not expose the MX06 print characteristics')
                        flow = FlowControl()
                        await client.start_notify(rx,flow.notification)
                        async def write(data):
                            await client.write_gatt_char(tx,data,response=False)
                        await send_job(write,job,flow,min(200,tx.max_write_without_response_size))
                        await asyncio.sleep(3)
                # Delivery is known; these printers do not reliably acknowledge paper completion.
                self.hass.bus.async_fire('mx06_printer_job_sent', {'address':self.address,'bytes':len(job)})
            except HomeAssistantError:
                raise
            except Exception as error:
                _LOGGER.debug('MX06 print failed',exc_info=True)
                raise HomeAssistantError(f'Print failed: {error}. Check the paper before retrying; the job may be partial.') from error

async def async_setup(hass, config):
    async def print_text(call):
        address = call.data['address'].strip().upper()
        printer = next((p for p in hass.data.get(DOMAIN,{}).values() if p.address == address),None)
        if printer is None:
            raise HomeAssistantError('Add this printer in Settings > Devices & services first')
        await printer.print_text(call.data['text'],**{key:call.data[key] for key in VALIDATORS if key in call.data})
    hass.services.async_register(DOMAIN,'print_text',print_text,schema=SCHEMA)
    return True

async def async_setup_entry(hass, entry):
    printer = Printer(hass,entry)
    hass.data.setdefault(DOMAIN,{})[entry.entry_id] = printer
    @callback
    def discovered(info, change):
        pass
    entry.async_on_unload(bluetooth.async_register_callback(hass,discovered,
        {'address':printer.address,'connectable':True},bluetooth.BluetoothScanningMode.ACTIVE))
    dr.async_get(hass).async_get_or_create(config_entry_id=entry.entry_id,
        identifiers={(DOMAIN,printer.address)}, connections={(dr.CONNECTION_BLUETOOTH,printer.address)},
        name='MX06 Thermal Printer', manufacturer='IZOXIS / Fun Print',model='MX06')
    await hass.config_entries.async_forward_entry_setups(entry,PLATFORMS)
    return True

async def async_unload_entry(hass,entry):
    if hass.data[DOMAIN][entry.entry_id].lock.locked():
        return False
    if await hass.config_entries.async_unload_platforms(entry,PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id)
        return True
    return False
