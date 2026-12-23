"""Selector de gasolinera para registrar repostajes."""
from homeassistant.components.select import SelectEntity
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.util import slugify

from .const import CONF_COMBUSTIBLE
from .sensor import NOMBRES_COMBUSTIBLE, _dispositivo


async def async_setup_entry(hass, entry, async_add_entities):
    clave = entry.data[CONF_COMBUSTIBLE]
    combustible = NOMBRES_COMBUSTIBLE.get(clave, clave)
    async_add_entities([SelectorGasolinera(entry.runtime_data, entry, combustible)])


class SelectorGasolinera(SelectEntity, RestoreEntity):
    """Gasolinera en la que se ha repostado."""

    _attr_has_entity_name = False
    _attr_should_poll = False
    _attr_icon = "mdi:gas-station"

    def __init__(self, coordinator, entry, combustible):
        self._coordinator = coordinator
        self._attr_name = f"{combustible} gasolinera del repostaje"
        self._attr_unique_id = f"{entry.entry_id}_sel_gasolinera"
        self._attr_device_info = _dispositivo(entry)
        self.entity_id = f"select.{slugify(combustible)}_gasolinera_repostaje"
        nombres = [nombre for nombre, _ in coordinator.estaciones.values()]
        self._ids = {
            (nombre if nombres.count(nombre) == 1 else f"{nombre} ({id_est})"): id_est
            for id_est, (nombre, _) in coordinator.estaciones.items()
        }
        self._attr_options = list(self._ids)
        self._attr_current_option = None

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        anterior = await self.async_get_last_state()
        if anterior and anterior.state in self._ids:
            self._elegir(anterior.state)

    async def async_select_option(self, option):
        self._elegir(option)
        self.async_write_ha_state()

    def _elegir(self, opcion):
        self._attr_current_option = opcion
        self._coordinator.repostaje_gasolinera = self._ids[opcion]
