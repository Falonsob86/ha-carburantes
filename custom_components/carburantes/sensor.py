"""Sensores de Carburantes."""
from datetime import timedelta

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import (
    CONF_COMBUSTIBLE,
    CONF_DESCUENTOS,
    DOMAIN,
    HORAS_DATO_VIEJO,
    NOMBRES_COMBUSTIBLE,
    UNIDAD_DEFECTO,
    UNIDADES,
)
from .horario import esta_abierta
from .tendencia import calcular, serie_diaria


def _dispositivo(entry):
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=entry.title,
        entry_type=DeviceEntryType.SERVICE,
    )


def _dispositivo_gasolinera(entry, id_est, nombre):
    return DeviceInfo(
        identifiers={(DOMAIN, f"{entry.entry_id}_{id_est}")},
        name=nombre,
        entry_type=DeviceEntryType.SERVICE,
    )


def _dato_reciente(coordinator, id_est):
    """False si la última lectura buena es de hace más de HORAS_DATO_VIEJO horas."""
    lectura = dt_util.parse_datetime(coordinator.ultima_lectura.get(id_est) or "")
    if lectura is None:
        return True
    return dt_util.utcnow() - lectura < timedelta(hours=HORAS_DATO_VIEJO)


def _descuento(coordinator, id_est):
    """Descuento en céntimos por litro configurado para la gasolinera (0 si no hay)."""
    descuentos = coordinator.config_entry.data.get(CONF_DESCUENTOS, {})
    return float(descuentos.get(id_est) or 0)


def _con_descuento(coordinator, id_est, precio):
    """Precio de surtidor menos el descuento de la gasolinera."""
    return round(precio - _descuento(coordinator, id_est) / 100, 3)


def _abierta(coordinator, id_est):
    """True/False según el horario de la gasolinera; None si no se sabe."""
    return esta_abierta(coordinator.horarios.get(id_est), dt_util.now())


class _RefrescaHorario:
    """Vuelve a escribir el estado cada 5 minutos para actualizar «abierta»."""

    async def async_added_to_hass(self):
        await super().async_added_to_hass()

        @callback
        def refrescar(_ahora):
            self.async_write_ha_state()

        self.async_on_remove(
            async_track_time_change(
                self.hass, refrescar, minute=range(0, 60, 5), second=0
            )
        )


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = entry.runtime_data
    clave = entry.data[CONF_COMBUSTIBLE]
    combustible = NOMBRES_COMBUSTIBLE.get(clave, clave)
    unidad = UNIDADES.get(clave, UNIDAD_DEFECTO)
    entidades = [
        SensorPrecio(coordinator, entry, id_est, nombre, combustible, unidad)
        for id_est, (nombre, _) in coordinator.estaciones.items()
    ]
    entidades.append(SensorMasBarata(coordinator, entry, combustible, unidad))
    entidades.append(SensorTendencia(coordinator, entry, combustible))
    entidades.append(SensorAhorroMes(coordinator, entry, combustible))
    entidades.append(SensorRepostajesMes(coordinator, entry, combustible))
    entidades.append(SensorUltimoDato(coordinator, entry, combustible))
    async_add_entities(entidades)


class SensorPrecio(_RefrescaHorario, CoordinatorEntity, SensorEntity):
    """Precio de un combustible en una estación."""

    _attr_has_entity_name = False
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:gas-station"

    def __init__(self, coordinator, entry, id_est, nombre, combustible, unidad):
        super().__init__(coordinator)
        self._id_est = id_est
        self._attr_name = f"{combustible} {nombre}"
        self._attr_unique_id = f"{entry.entry_id}_{id_est}"
        self._attr_native_unit_of_measurement = unidad
        self._attr_device_info = _dispositivo_gasolinera(entry, id_est, nombre)

    @property
    def native_value(self):
        return (self.coordinator.data or {}).get(self._id_est)

    @property
    def extra_state_attributes(self):
        precio = (self.coordinator.data or {}).get(self._id_est)
        atributos = {
            "direccion": self.coordinator.direcciones.get(self._id_est, ("", ""))[0],
            "localidad": self.coordinator.direcciones.get(self._id_est, ("", ""))[1],
            "horario": self.coordinator.horarios.get(self._id_est),
            "abierta": _abierta(self.coordinator, self._id_est),
            "ultima_lectura": self.coordinator.ultima_lectura.get(self._id_est),
            "descuento_cts": _descuento(self.coordinator, self._id_est),
            "precio_con_descuento": (
                _con_descuento(self.coordinator, self._id_est, precio)
                if precio
                else None
            ),
        }
        atributos.update(
            calcular(
                self.coordinator.historial,
                self._id_est,
                precio,
                dt_util.now().date(),
            )
        )
        return atributos


class SensorMasBarata(_RefrescaHorario, CoordinatorEntity, SensorEntity):
    """Precio más bajo (con descuento) de las estaciones de la entrada y cuál es."""

    _attr_has_entity_name = False
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:gas-station-outline"
    _unrecorded_attributes = frozenset({"ranking"})

    def __init__(self, coordinator, entry, combustible, unidad):
        super().__init__(coordinator)
        self._attr_name = f"{combustible} más barata"
        self._attr_unique_id = f"{entry.entry_id}_mas_barata"
        self._attr_native_unit_of_measurement = unidad
        self._attr_device_info = _dispositivo(entry)

    def _precios(self):
        """Precio con descuento de las estaciones con dato reciente."""
        c = self.coordinator
        return {
            i: _con_descuento(c, i, p)
            for i, p in (c.data or {}).items()
            if p and p > 0 and i in c.estaciones and _dato_reciente(c, i)
        }

    def _sin_dato_reciente(self):
        """Nombres de las gasolineras con precio pero con el dato demasiado viejo."""
        return [
            self.coordinator.estaciones[i][0]
            for i, p in (self.coordinator.data or {}).items()
            if p
            and p > 0
            and i in self.coordinator.estaciones
            and not _dato_reciente(self.coordinator, i)
        ]

    @property
    def native_value(self):
        precios = self._precios()
        return min(precios.values()) if precios else None

    @property
    def extra_state_attributes(self):
        precios = self._precios()
        antiguas = self._sin_dato_reciente()
        if not precios:
            return {"gasolinera": None, "sin_dato_reciente": antiguas}
        c = self.coordinator
        id_est = min(precios, key=precios.get)
        minimo = precios[id_est]
        media = sum(precios.values()) / len(precios)
        ranking = [
            {
                "estacion": c.estaciones[i][0],
                "precio": p,
                "diferencia": round(p - minimo, 3),
                "precio_surtidor": c.data[i],
                "descuento_cts": _descuento(c, i),
                "abierta": _abierta(c, i),
            }
            for i, p in sorted(precios.items(), key=lambda x: x[1])
        ]
        return {
            "gasolinera": c.estaciones[id_est][0],
            "id_estacion": id_est,
            "horario": c.horarios.get(id_est),
            "abierta": _abierta(c, id_est),
            "ultima_lectura": c.ultima_lectura.get(id_est),
            "precio_surtidor": c.data[id_est],
            "descuento_cts": _descuento(c, id_est),
            "precio_medio": round(media, 3),
            "ahorro_vs_media_cts": round((media - minimo) * 100, 1),
            "estaciones_con_precio": len(precios),
            "sin_dato_reciente": antiguas,
            "ranking": ranking,
        }


class SensorTendencia(CoordinatorEntity, SensorEntity):
    """Historial diario de precios, pensado para gráficos."""

    _attr_has_entity_name = False
    _attr_icon = "mdi:chart-line"
    _unrecorded_attributes = frozenset({"serie"})

    def __init__(self, coordinator, entry, combustible):
        super().__init__(coordinator)
        self._attr_name = f"{combustible} tendencia"
        self._attr_unique_id = f"{entry.entry_id}_tendencia"
        self._attr_device_info = _dispositivo(entry)

    @property
    def native_value(self):
        return len(self.coordinator.historial)

    @property
    def extra_state_attributes(self):
        return {
            "dias_historial": len(self.coordinator.historial),
            "serie": serie_diaria(
                self.coordinator.historial,
                self.coordinator.estaciones,
                dt_util.now().date(),
            ),
        }


class _SensorRepostajes(CoordinatorEntity, SensorEntity):
    """Base de los sensores del mes: se ponen a cero al cambiar de mes."""

    _attr_has_entity_name = False
    _attr_state_class = SensorStateClass.TOTAL

    def __init__(self, coordinator, entry, clave):
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_{clave}"
        self._attr_device_info = _dispositivo(entry)

    @property
    def last_reset(self):
        return dt_util.start_of_local_day(dt_util.now().replace(day=1))


class SensorAhorroMes(_SensorRepostajes):
    """Ahorro acumulado este mes."""

    _attr_icon = "mdi:piggy-bank-outline"
    _attr_native_unit_of_measurement = "€"
    _attr_suggested_display_precision = 2

    def __init__(self, coordinator, entry, combustible):
        super().__init__(coordinator, entry, "ahorro_mes")
        self._attr_name = f"{combustible} ahorro del mes"

    @property
    def native_value(self):
        return self.coordinator.repostajes.ahorro


class SensorRepostajesMes(_SensorRepostajes):
    """Número de repostajes este mes."""

    _attr_icon = "mdi:counter"

    def __init__(self, coordinator, entry, combustible):
        super().__init__(coordinator, entry, "repostajes_mes")
        self._attr_name = f"{combustible} repostajes del mes"

    @property
    def native_value(self):
        return self.coordinator.repostajes.numero


class SensorUltimoDato(CoordinatorEntity, SensorEntity):
    """Lectura buena más antigua entre las gasolineras configuradas."""

    _attr_has_entity_name = False
    _attr_device_class = "timestamp"
    _attr_icon = "mdi:clock-check-outline"

    def __init__(self, coordinator, entry, combustible):
        from homeassistant.util import slugify

        super().__init__(coordinator)
        self._attr_name = f"{combustible} último dato bueno"
        self._attr_unique_id = f"{entry.entry_id}_ultimo_dato"
        self._attr_device_info = _dispositivo(entry)
        self.entity_id = f"sensor.{slugify(combustible)}_ultimo_dato_bueno"

    @property
    def native_value(self):
        lecturas = [
            dt_util.parse_datetime(self.coordinator.ultima_lectura.get(i) or "")
            for i in self.coordinator.estaciones
        ]
        return min((l for l in lecturas if l), default=None)
