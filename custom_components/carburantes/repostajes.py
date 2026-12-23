"""Registro de repostajes y ahorro acumulado del mes."""
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import STORAGE_VERSION
from .sensor import _con_descuento, _dato_reciente


class Repostajes:
    """Totales del mes, guardados en disco."""

    def __init__(self, hass, provincia, combustible):
        self._store = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}_repostajes_{provincia}_{combustible}"
        )
        self._datos = {}

    async def async_cargar(self):
        self._datos = await self._store.async_load() or {}

    def _mes_actual(self):
        """Totales del mes en curso; a cero si lo guardado es de otro mes."""
        mes = dt_util.now().strftime("%Y-%m")
        if self._datos.get("mes") != mes:
            return {"mes": mes, "ahorro": 0.0, "repostajes": 0}
        return self._datos

    @property
    def ahorro(self):
        return self._mes_actual()["ahorro"]

    @property
    def numero(self):
        return self._mes_actual()["repostajes"]

    async def async_registrar(self, coordinator, id_est, litros):
        """Suma un repostaje. Ahorro: media de surtidor menos tu precio con descuento."""
        precio = (coordinator.data or {}).get(id_est)
        recientes = [
            p
            for i, p in (coordinator.data or {}).items()
            if p and p > 0 and i in coordinator.estaciones and _dato_reciente(coordinator, i)
        ]
        if not precio or not recientes:
            raise ServiceValidationError("No hay precios suficientes para registrar el repostaje")

        pagado = _con_descuento(coordinator, id_est, precio)
        media = sum(recientes) / len(recientes)
        ahorro = round(litros * (media - pagado), 2)

        actual = self._mes_actual()
        self._datos = {
            "mes": actual["mes"],
            "ahorro": round(actual["ahorro"] + ahorro, 2),
            "repostajes": actual["repostajes"] + 1,
        }
        await self._store.async_save(self._datos)

        return {
            "gasolinera": coordinator.estaciones[id_est][0],
            "litros": litros,
            "precio_surtidor": precio,
            "precio_pagado": pagado,
            "precio_medio": round(media, 3),
            "ahorro": ahorro,
            "ahorro_mes": self._datos["ahorro"],
            "repostajes_mes": self._datos["repostajes"],
        }
