"""Litros del repostaje que se va a registrar."""
from homeassistant.components.number import NumberMode, RestoreNumber
from homeassistant.util import slugify

from .const import CONF_COMBUSTIBLE
from .sensor import NOMBRES_COMBUSTIBLE, _dispositivo


async def async_setup_entry(hass, entry, async_add_entities):
    clave = entry.data[CONF_COMBUSTIBLE]
    combustible = NOMBRES_COMBUSTIBLE.get(clave, clave)
    async_add_entities([LitrosRepostaje(entry.runtime_data, entry, combustible)])


class LitrosRepostaje(RestoreNumber):
    """Litros repostados; recuerda el último valor."""

    _attr_has_entity_name = False
    _attr_should_poll = False
    _attr_icon = "mdi:fuel"
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 1
    _attr_native_max_value = 200
    _attr_native_step = 0.01
    _attr_native_unit_of_measurement = "L"

    def __init__(self, coordinator, entry, combustible):
        self._coordinator = coordinator
        self._attr_name = f"{combustible} litros del repostaje"
        self._attr_unique_id = f"{entry.entry_id}_litros_repostaje"
        self._attr_device_info = _dispositivo(entry)
        self.entity_id = f"number.{slugify(combustible)}_litros_repostaje"
        self._attr_native_value = None

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        anterior = await self.async_get_last_number_data()
        if anterior and anterior.native_value is not None:
            self._attr_native_value = anterior.native_value
            self._coordinator.repostaje_litros = anterior.native_value

    async def async_set_native_value(self, value):
        self._attr_native_value = value
        self._coordinator.repostaje_litros = value
        self.async_write_ha_state()
