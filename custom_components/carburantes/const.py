"""Constantes de Carburantes."""

DOMAIN = "carburantes"

URL_MINISTERIO = (
    "https://energia.serviciosmin.gob.es/ServiciosRestCarburantes/"
    "PreciosCarburantes/EstacionesTerrestres/FiltroMunicipio/{municipio}"
)
URL_GEOPORTAL = "https://geoportalgasolineras.es/geoportal/rest/busquedaEstaciones"

# Catálogo de combustibles: clave -> (campo de precio del Ministerio, idProducto del Geoportal)
COMBUSTIBLES = {
    "gasolina_95": ("Precio Gasolina 95 E5", 1),
    "gasolina_95_e10": ("Precio Gasolina 95 E10", 23),
    "gasolina_95_premium": ("Precio Gasolina 95 E5 Premium", 20),
    "gasolina_98": ("Precio Gasolina 98 E5", 3),
    "gasoleo_a": ("Precio Gasoleo A", 4),
    "gasoleo_premium": ("Precio Gasoleo Premium", 5),
    "glp": ("Precio Gases licuados del petróleo", 17),
    "gnc": ("Precio Gas Natural Comprimido", 18),
    "adblue": ("Precio Adblue", 26),
    "gasolina_98_e10": ("Precio Gasolina 98 E10", 21),
    "gasolina_95_e85": ("Precio Gasolina 95 E85", 25),
}

# Listados del Ministerio para el asistente de configuración
URL_PROVINCIAS = (
    "https://energia.serviciosmin.gob.es/ServiciosRestCarburantes/"
    "PreciosCarburantes/Listados/Provincias/"
)
URL_MUNICIPIOS = (
    "https://energia.serviciosmin.gob.es/ServiciosRestCarburantes/"
    "PreciosCarburantes/Listados/MunicipiosPorProvincia/{provincia}"
)

# Claves de la configuración guardada
CONF_PROVINCIA = "provincia"
CONF_COMBUSTIBLE = "combustible"
CONF_MUNICIPIOS = "municipios"
CONF_ESTACIONES = "estaciones"

# Nombre corto del combustible para los nombres de los sensores
NOMBRES_COMBUSTIBLE = {
    "gasolina_95": "Gasolina 95",
    "gasolina_95_e10": "Gasolina 95 E10",
    "gasolina_95_premium": "Gasolina 95 Premium",
    "gasolina_98": "Gasolina 98",
    "gasoleo_a": "Gasóleo A",
    "gasoleo_premium": "Gasóleo Premium",
    "glp": "GLP",
    "gnc": "GNC",
    "adblue": "AdBlue",
    "gasolina_98_e10": "Gasolina 98 E10",
    "gasolina_95_e85": "Gasolina 95 E85",
}

# Unidad del precio: por defecto €/L; el GNC se vende por kilo
UNIDADES = {"gnc": "€/kg"}
UNIDAD_DEFECTO = "€/L"

# Horas tras las que un dato se considera viejo y la más barata lo ignora
HORAS_DATO_VIEJO = 24

# Descuento fijo en céntimos por litro, por gasolinera: {id_estacion: cts}
CONF_DESCUENTOS = "descuentos"
