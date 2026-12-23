"""Botón para registrar un repostaje."""
from homeassistant.components import persistent_notification
from homeassistant.components.button import ButtonEntity
from homeassistant.exceptions import ServiceValidationError
from homeassistant.util import slugify

from .const import CONF_COMBUSTIBLE
from .sensor import NOMBRES_COMBUSTIBLE, _dispositivo


async def async_setup_entry(hass, entry, async_add_entities):
    clave = entry.data[CONF_COMBUSTIBLE]
    combustible = NOMBRES_COMBUSTIBLE.get(clave, clave)
    async_add_entities([BotonRepostado(entry.runtime_data, entry, combustible)])


class BotonRepostado(ButtonEntity):
    """Registra el repostaje con la gasolinera y los litros elegidos."""

    _attr_has_entity_name = False
    _attr_icon = "mdi:gas-station-in-use"

    def __init__(self, coordinator, entry, combustible):
        self._coordinator = coordinator
        self._attr_name = f"{combustible} repostado"
        self._attr_unique_id = f"{entry.entry_id}_boton_repostado"
        self._attr_device_info = _dispositivo(entry)
        self.entity_id = f"button.{slugify(combustible)}_repostado"

    async def async_press(self):
        coordinator = self._coordinator
        id_est = getattr(coordinator, "repostaje_gasolinera", None)
        litros = getattr(coordinator, "repostaje_litros", None)
        if id_est not in coordinator.estaciones or not litros:
            raise ServiceValidationError("Elige la gasolinera y los litros antes de pulsar")

        r = await coordinator.repostajes.async_registrar(coordinator, id_est, litros)
        coordinator.async_update_listeners()
        persistent_notification.async_create(
            self.hass,
            f"{r['litros']:.2f} L en {r['gasolinera']} a {r['precio_pagado']} €/L. "
            f"Media: {r['precio_medio']} €/L. Ahorro de este repostaje: {r['ahorro']} €. "
            f"Acumulado del mes: {r['ahorro_mes']} €.",
            title="Repostaje registrado",
            notification_id="repostaje_registrado",
        )
