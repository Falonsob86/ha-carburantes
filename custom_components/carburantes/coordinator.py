"""Coordinador de Carburantes."""
import logging
from datetime import timedelta

import aiohttp

from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import COMBUSTIBLES, DOMAIN, URL_GEOPORTAL, URL_MINISTERIO

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1
INTERVALO = timedelta(hours=1)
INTERVALO_REINTENTO = timedelta(minutes=5)
MAX_REINTENTOS = 3
DIAS_HISTORIAL = 400
LIMITE_AVISO = timedelta(hours=24)


class CarburantesCoordinator(DataUpdateCoordinator):
    """Consulta al Ministerio (y al Geoportal de respaldo) y reparte precios."""

    def __init__(self, hass, estaciones, combustible, provincia, config_entry=None):
        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name="carburantes",
            update_interval=INTERVALO,
        )
        self.estaciones = estaciones
        self.provincia = provincia
        self.campo_precio, self.id_producto = COMBUSTIBLES[combustible]
        self.precios = {}
        self.ultima_lectura = {}
        self.direcciones = {}
        self.horarios = {}
        self.historial = {}
        self._store = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}_precios_{provincia}_{combustible}"
        )
        self._store_historial = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}_historial_{provincia}_{combustible}"
        )
        self._cargado = False
        self._reintentos = 0
        self._arranque = dt_util.utcnow()

    async def _cargar_almacen(self):
        """Carga los últimos precios buenos y el historial guardados en disco."""
        try:
            guardado = await self._store.async_load() or {}
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("No se pudo leer el almacén: %s", err)
            guardado = {}
        for id_est, dato in guardado.items():
            if id_est in self.estaciones and isinstance(dato, dict):
                try:
                    self.precios[id_est] = float(dato["precio"])
                    self.ultima_lectura[id_est] = dato.get("lectura")
                except (KeyError, TypeError, ValueError):
                    continue

        try:
            historial = await self._store_historial.async_load() or {}
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("No se pudo leer el historial: %s", err)
            historial = {}
        if isinstance(historial, dict):
            self.historial = {
                fecha: dia for fecha, dia in historial.items() if isinstance(dia, dict)
            }
        self._cargado = True

    async def _guardar_almacen(self):
        await self._store.async_save(
            {
                id_est: {
                    "precio": precio,
                    "lectura": self.ultima_lectura.get(id_est),
                }
                for id_est, precio in self.precios.items()
            }
        )

    async def _registrar_historial(self, frescos):
        """Anota los precios frescos de hoy (el último del día es el que queda)."""
        hoy = dt_util.now().date().isoformat()
        actuales = self.historial.setdefault(hoy, {})
        actuales.update({i: p for i, p in frescos.items() if i in self.estaciones})
        for fecha in sorted(self.historial)[:-DIAS_HISTORIAL]:
            del self.historial[fecha]
        await self._store_historial.async_save(self.historial)

    async def _ministerio(self, session, municipio):
        """Devuelve {id_estacion: precio} de un municipio, o {} si falla."""
        url = URL_MINISTERIO.format(municipio=municipio)
        try:
            async with session.get(
                url, timeout=aiohttp.ClientTimeout(total=20)
            ) as resp:
                datos = await resp.json(content_type=None)
        except Exception as err:  # noqa: BLE001
            _LOGGER.info("Ministerio municipio %s falló: %s", municipio, err)
            return {}
        if not isinstance(datos, dict):
            return {}
        encontrados = {}
        for est in datos.get("ListaEESSPrecio") or []:
            id_est = est.get("IDEESS")
            texto = est.get(self.campo_precio)
            self.direcciones[id_est] = (est.get("Dirección"), est.get("Localidad"))
            self.horarios[id_est] = est.get("Horario")
            if id_est not in self.estaciones or not texto:
                continue
            try:
                encontrados[id_est] = float(texto.replace(",", "."))
            except ValueError:
                continue
        return encontrados

    async def _geoportal(self, session, pendientes):
        """Devuelve {id_estacion: precio} solo de las pendientes, o {}."""
        cuerpo = {
            "tipoEstacion": "EESS",
            "idProvincia": int(self.provincia),
            "idMunicipio": None,
            "idProducto": self.id_producto,
        }
        try:
            async with session.post(
                URL_GEOPORTAL,
                json=cuerpo,
                headers={"Accept": "application/json"},
                timeout=aiohttp.ClientTimeout(total=30),
            ) as resp:
                datos = await resp.json(content_type=None)
        except Exception as err:  # noqa: BLE001
            _LOGGER.info("Geoportal falló: %s", err)
            return {}
        if not isinstance(datos, dict):
            return {}
        encontrados = {}
        for item in datos.get("estaciones") or []:
            est = item.get("estacion") or {}
            id_est = str(est.get("id"))
            precio = item.get("precio")
            if id_est not in pendientes or precio is None:
                continue
            try:
                encontrados[id_est] = float(precio)
            except (TypeError, ValueError):
                continue
        return encontrados

    def _programar_reintento(self, hay_atrasadas):
        """Reintenta pronto si falta algún dato, sin insistir más de unas veces."""
        if hay_atrasadas and self._reintentos < MAX_REINTENTOS:
            self._reintentos += 1
            _LOGGER.info(
                "Faltan datos; reintento en %s (intento %s de %s)",
                INTERVALO_REINTENTO,
                self._reintentos,
                MAX_REINTENTOS,
            )
            self.update_interval = INTERVALO_REINTENTO
            return
        if not hay_atrasadas:
            self._reintentos = 0
        self.update_interval = INTERVALO

    async def _async_update_data(self):
        if not self._cargado:
            await self._cargar_almacen()

        session = async_get_clientsession(self.hass)
        frescos = {}
        municipios = {m for _, m in self.estaciones.values()}
        for municipio in municipios:
            frescos.update(await self._ministerio(session, municipio))

        pendientes = [i for i in self.estaciones if i not in frescos]
        if pendientes:
            _LOGGER.info("Ministerio sin datos de %s; probando Geoportal", pendientes)
            frescos.update(await self._geoportal(session, pendientes))

        ahora = dt_util.utcnow().isoformat()
        for id_est, precio in frescos.items():
            self.precios[id_est] = precio
            self.ultima_lectura[id_est] = ahora
        if frescos:
            await self._guardar_almacen()
        if frescos:
            await self._registrar_historial(frescos)

        atrasadas = [i for i in self.estaciones if i not in frescos]
        if atrasadas:
            _LOGGER.warning("Sin dato nuevo para %s; se mantiene el último", atrasadas)
        self._programar_reintento(bool(atrasadas))
        self._revisar_avisos()
        return dict(self.precios)

    def _revisar_avisos(self):
        """Crea o quita los avisos de Reparaciones según la edad de cada dato."""
        ahora = dt_util.utcnow()
        viejas = []
        for id_est in self.estaciones:
            lectura = dt_util.parse_datetime(self.ultima_lectura.get(id_est) or "")
            if ahora - (lectura or self._arranque) > LIMITE_AVISO:
                viejas.append(id_est)
        todas = len(viejas) == len(self.estaciones)
        nombres = ", ".join(str(self.estaciones[i][0]) for i in viejas)
        avisos = (
            ("sin_datos", bool(viejas) and todas),
            ("gasolineras_sin_datos", bool(viejas) and not todas),
        )
        for clave, activo in avisos:
            aviso_id = f"{clave}_{self.config_entry.entry_id}"
            if activo:
                ir.async_create_issue(
                    self.hass,
                    DOMAIN,
                    aviso_id,
                    is_fixable=False,
                    severity=ir.IssueSeverity.WARNING,
                    translation_key=clave,
                    translation_placeholders={"nombres": nombres},
                )
            else:
                ir.async_delete_issue(self.hass, DOMAIN, aviso_id)
