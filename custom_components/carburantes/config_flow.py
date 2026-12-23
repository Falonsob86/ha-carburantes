"""Asistente de configuración de Carburantes."""
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from . import api
from .const import (
    COMBUSTIBLES,
    NOMBRES_COMBUSTIBLE,
    CONF_COMBUSTIBLE,
    CONF_DESCUENTOS,
    CONF_ESTACIONES,
    CONF_MUNICIPIOS,
    CONF_PROVINCIA,
    DOMAIN,
)


def _select(opciones, multiple=False, custom_value=False):
    return SelectSelector(
        SelectSelectorConfig(
            options=[{"value": k, "label": v} for k, v in opciones.items()],
            multiple=multiple,
            custom_value=custom_value,
            mode=SelectSelectorMode.DROPDOWN,
        )
    )


class CarburantesConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Asistente: provincia -> municipios -> estaciones -> nombres -> descuentos."""

    VERSION = 1

    def __init__(self):
        self._provincias = {}
        self._provincia = None
        self._combustible = None
        self._municipios = {}
        # id -> {"rotulo", "direccion", "municipio_id", "municipio"}
        self._estaciones = {}
        self._elegidas = []
        # id -> [nombre, municipio_id] de las elegidas, entre nombres y descuentos
        self._nombres = {}
        # Solo al reconfigurar: la entrada y sus estaciones actuales
        self._entrada = None
        self._actuales = {}  # id -> [nombre, municipio_id]

    def _etiqueta(self, id_est):
        e = self._estaciones[id_est]
        return f"{e['rotulo']} - {e['direccion']} ({e['municipio']})"

    def _sugerencia(self, id_est):
        if id_est in self._actuales:
            return self._actuales[id_est][0]
        e = self._estaciones[id_est]
        rotulo, mun = e["rotulo"], e["municipio"]
        if rotulo.lower().endswith(mun.lower()):
            return rotulo[: len(rotulo) - len(mun)] + mun
        if mun.lower() in rotulo.lower():
            return rotulo
        return f"{rotulo} {mun}"

    def _normalizar_provincia(self, valor):
        """Devuelve el id de provincia a partir de lo elegido o escrito."""
        if valor in self._provincias:
            return valor
        buscado = (valor or "").strip().lower()
        for id_prov, nombre in self._provincias.items():
            if nombre.lower() == buscado:
                return id_prov
        return None

    def _quitar_entidades(self, entrada, ids):
        """Borra del registro los sensores de las estaciones que se quitan."""
        registro = er.async_get(self.hass)
        for id_est in ids:
            entidad = registro.async_get_entity_id(
                "sensor", DOMAIN, f"{entrada.entry_id}_{id_est}"
            )
            if entidad:
                registro.async_remove(entidad)

    async def async_step_user(self, user_input=None):
        errors = {}
        session = async_get_clientsession(self.hass)
        if not self._provincias:
            try:
                self._provincias = await api.provincias(session)
            except Exception:  # noqa: BLE001
                return self.async_abort(reason="cannot_connect")

        if user_input is not None:
            provincia = self._normalizar_provincia(user_input.get(CONF_PROVINCIA))
            if provincia is None:
                errors["base"] = "provincia_no_valida"
            else:
                self._provincia = provincia
                self._combustible = user_input[CONF_COMBUSTIBLE]
                await self.async_set_unique_id(
                    f"{self._provincia}_{self._combustible}"
                )
                self._abort_if_unique_id_configured()
                try:
                    self._municipios = await api.municipios(session, self._provincia)
                except Exception:  # noqa: BLE001
                    return self.async_abort(reason="cannot_connect")
                return await self.async_step_municipios()

        combustibles = {
            k: NOMBRES_COMBUSTIBLE.get(k, k) for k in COMBUSTIBLES
        }
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Optional(CONF_PROVINCIA): _select(
                        {n: n for n in self._provincias.values()}, custom_value=True
                    ),
                    vol.Required(
                        CONF_COMBUSTIBLE, default=next(iter(combustibles))
                    ): _select(combustibles),
                }
            ),
            errors=errors,
        )

    async def async_step_reconfigure(self, user_input=None):
        """Cambiar las gasolineras de una entrada ya creada."""
        self._entrada = self._get_reconfigure_entry()
        self._provincia = self._entrada.data[CONF_PROVINCIA]
        self._combustible = self._entrada.data[CONF_COMBUSTIBLE]
        self._actuales = dict(self._entrada.data[CONF_ESTACIONES])
        session = async_get_clientsession(self.hass)
        try:
            self._municipios = await api.municipios(session, self._provincia)
        except Exception:  # noqa: BLE001
            return self.async_abort(reason="cannot_connect")
        return await self.async_step_municipios()

    async def async_step_municipios(self, user_input=None):
        errors = {}
        if user_input is not None:
            if not user_input[CONF_MUNICIPIOS]:
                errors["base"] = "sin_seleccion"
            else:
                session = async_get_clientsession(self.hass)
                self._estaciones = {}
                try:
                    for id_mun in user_input[CONF_MUNICIPIOS]:
                        nombre_mun = self._municipios.get(id_mun, id_mun)
                        lista = await api.estaciones(session, id_mun, COMBUSTIBLES[self._combustible][0])
                        for id_est, datos in lista.items():
                            self._estaciones[id_est] = {
                                "rotulo": datos["rotulo"],
                                "direccion": datos["direccion"],
                                "municipio_id": id_mun,
                                "municipio": nombre_mun,
                            }
                except Exception:  # noqa: BLE001
                    return self.async_abort(reason="cannot_connect")
                # Al reconfigurar, las ya configuradas no se pierden aunque hoy no salgan
                for id_est, (nombre, id_mun) in self._actuales.items():
                    if (
                        id_est not in self._estaciones
                        and id_mun in user_input[CONF_MUNICIPIOS]
                    ):
                        self._estaciones[id_est] = {
                            "rotulo": nombre,
                            "direccion": "ya configurada",
                            "municipio_id": id_mun,
                            "municipio": self._municipios.get(id_mun, id_mun),
                        }
                if not self._estaciones:
                    return self.async_abort(reason="sin_estaciones")
                return await self.async_step_estaciones()

        previos = [
            m
            for m in dict.fromkeys(v[1] for v in self._actuales.values())
            if m in self._municipios
        ]
        return self.async_show_form(
            step_id="municipios",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_MUNICIPIOS, default=previos): _select(
                        self._municipios, multiple=True
                    )
                }
            ),
            errors=errors,
        )

    async def async_step_estaciones(self, user_input=None):
        errors = {}
        if user_input is not None:
            if not user_input[CONF_ESTACIONES]:
                errors["base"] = "sin_seleccion"
            else:
                self._elegidas = list(user_input[CONF_ESTACIONES])
                return await self.async_step_nombres()

        opciones = {i: self._etiqueta(i) for i in self._estaciones}
        previas = [i for i in self._actuales if i in self._estaciones]
        return self.async_show_form(
            step_id="estaciones",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ESTACIONES, default=previas): _select(
                        opciones, multiple=True
                    )
                }
            ),
            errors=errors,
        )

    async def async_step_nombres(self, user_input=None):
        if user_input is not None:
            elegidas = {}
            for id_est in self._elegidas:
                nombre = (user_input.get(id_est) or "").strip()
                if not nombre:
                    nombre = self._sugerencia(id_est)
                elegidas[id_est] = [nombre, self._estaciones[id_est]["municipio_id"]]
            self._nombres = elegidas
            return await self.async_step_descuentos()

        esquema = vol.Schema(
            {
                vol.Required(id_est, default=self._sugerencia(id_est)): str
                for id_est in self._elegidas
            }
        )
        lista = "\n".join(
            f"- **{id_est}**: {self._etiqueta(id_est)}" for id_est in self._elegidas
        )
        return self.async_show_form(
            step_id="nombres",
            data_schema=esquema,
            description_placeholders={"lista": lista},
        )

    async def async_step_descuentos(self, user_input=None):
        """Descuento fijo en céntimos por litro, por gasolinera (0 = ninguno)."""
        if user_input is not None:
            descuentos = {
                id_est: round(float(user_input.get(id_est) or 0), 1)
                for id_est in self._nombres
            }
            if self._entrada is not None:
                self._quitar_entidades(
                    self._entrada, set(self._actuales) - set(self._nombres)
                )
                return self.async_update_reload_and_abort(
                    self._entrada,
                    data_updates={
                        CONF_ESTACIONES: self._nombres,
                        CONF_DESCUENTOS: descuentos,
                    },
                )
            return self.async_create_entry(
                title=f"{NOMBRES_COMBUSTIBLE.get(self._combustible, self._combustible)} ({self._provincias[self._provincia]})",
                data={
                    CONF_PROVINCIA: self._provincia,
                    CONF_COMBUSTIBLE: self._combustible,
                    CONF_ESTACIONES: self._nombres,
                    CONF_DESCUENTOS: descuentos,
                },
            )

        previos = self._entrada.data.get(CONF_DESCUENTOS, {}) if self._entrada else {}
        selector = NumberSelector(
            NumberSelectorConfig(
                min=0,
                max=50,
                step=0.1,
                unit_of_measurement="cts",
                mode=NumberSelectorMode.BOX,
            )
        )
        esquema = vol.Schema(
            {
                vol.Required(id_est, default=previos.get(id_est, 0)): selector
                for id_est in self._nombres
            }
        )
        lista = "\n".join(
            f"- **{id_est}**: {self._nombres[id_est][0]}" for id_est in self._nombres
        )
        return self.async_show_form(
            step_id="descuentos",
            data_schema=esquema,
            description_placeholders={"lista": lista},
        )
