"""Integración Carburantes."""
import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store

from .const import CONF_COMBUSTIBLE, CONF_ESTACIONES, CONF_PROVINCIA, DOMAIN
from .coordinator import STORAGE_VERSION, CarburantesCoordinator
from .repostajes import Repostajes

PLATFORMS = ["sensor", "select", "number", "button"]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
ESQUEMA_REPOSTAJE = vol.Schema(
    {
        vol.Required("gasolinera"): cv.entity_id,
        vol.Required("litros"): vol.All(vol.Coerce(float), vol.Range(min=1, max=200)),
    }
)


async def async_setup(hass: HomeAssistant, config) -> bool:
    """Registra las acciones de la integración."""

    async def registrar_repostaje(call: ServiceCall):
        entidad = er.async_get(hass).async_get(call.data["gasolinera"])
        if entidad is not None and entidad.platform == DOMAIN:
            entry = hass.config_entries.async_get_entry(entidad.config_entry_id)
            if entry is not None and entry.state is ConfigEntryState.LOADED:
                coordinator = entry.runtime_data
                id_est = entidad.unique_id.removeprefix(f"{entry.entry_id}_")
                if id_est in coordinator.estaciones:
                    resultado = await coordinator.repostajes.async_registrar(
                        coordinator, id_est, call.data["litros"]
                    )
                    coordinator.async_update_listeners()
                    return resultado
        raise ServiceValidationError(
            "Elige el sensor de precio de una gasolinera de Carburantes"
        )

    hass.services.async_register(
        DOMAIN,
        "registrar_repostaje",
        registrar_repostaje,
        schema=ESQUEMA_REPOSTAJE,
        supports_response=SupportsResponse.OPTIONAL,
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    estaciones = {
        id_est: (datos[0], datos[1])
        for id_est, datos in entry.data[CONF_ESTACIONES].items()
    }
    coordinator = CarburantesCoordinator(
        hass,
        estaciones,
        entry.data[CONF_COMBUSTIBLE],
        entry.data[CONF_PROVINCIA],
        entry,
    )
    await coordinator.async_config_entry_first_refresh()
    coordinator.repostajes = Repostajes(
        hass, entry.data[CONF_PROVINCIA], entry.data[CONF_COMBUSTIBLE]
    )
    await coordinator.repostajes.async_cargar()
    entry.runtime_data = coordinator
    registro = dr.async_get(hass)
    validos = {entry.entry_id} | {f"{entry.entry_id}_{id_est}" for id_est in estaciones}
    for disp in dr.async_entries_for_config_entry(registro, entry.entry_id):
        if not any(d == DOMAIN and v in validos for d, v in disp.identifiers):
            registro.async_remove_device(disp.id)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Al eliminar la integración, borra sus ficheros de .storage."""
    sufijo = f"{entry.data[CONF_PROVINCIA]}_{entry.data[CONF_COMBUSTIBLE]}"
    for nombre in ("precios", "historial", "repostajes"):
        await Store(hass, STORAGE_VERSION, f"{DOMAIN}_{nombre}_{sufijo}").async_remove()
