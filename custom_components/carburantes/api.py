"""Listas del Ministerio para el asistente de configuración."""
import aiohttp

from .const import URL_MINISTERIO, URL_MUNICIPIOS, URL_PROVINCIAS


async def _get_json(session, url):
    async with session.get(url, timeout=aiohttp.ClientTimeout(total=20)) as resp:
        return await resp.json(content_type=None)


async def provincias(session):
    """Devuelve {id_provincia: nombre}, ordenado por nombre."""
    datos = await _get_json(session, URL_PROVINCIAS)
    resultado = {}
    for d in datos:
        # La API escribe "IDPovincia" (sin la r) en este listado
        id_prov = d.get("IDPovincia") or d.get("IDProvincia")
        if id_prov:
            resultado[id_prov] = d.get("Provincia", id_prov).title()
    return dict(sorted(resultado.items(), key=lambda x: x[1]))


async def municipios(session, provincia):
    """Devuelve {id_municipio: nombre}, ordenado por nombre."""
    datos = await _get_json(session, URL_MUNICIPIOS.format(provincia=provincia))
    resultado = {d["IDMunicipio"]: d["Municipio"] for d in datos}
    return dict(sorted(resultado.items(), key=lambda x: x[1]))


async def estaciones(session, municipio, campo=None):
    """Devuelve {id_estacion: {"rotulo", "direccion"}} de un municipio."""
    datos = await _get_json(session, URL_MINISTERIO.format(municipio=municipio))
    resultado = {}
    for est in datos.get("ListaEESSPrecio") or []:
        if campo and not est.get(campo):
            continue
        resultado[est["IDEESS"]] = {
            "rotulo": (est.get("Rótulo") or "?").strip(),
            "direccion": (est.get("Dirección") or "?").strip(),
        }
    return dict(
        sorted(
            resultado.items(),
            key=lambda x: (x[1]["rotulo"], x[1]["direccion"]),
        )
    )
