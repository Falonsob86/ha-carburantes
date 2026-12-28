"""Interpreta el campo «Horario» del Ministerio."""
import re

DIAS = "LMXJVSD"
_BLOQUE = re.compile(r"^([LMXJVSD])(?:-([LMXJVSD]))?\s*:\s*(.+)$")
_TRAMO = re.compile(r"^(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})$")


def _minutos(hora, minuto):
    total = int(hora) * 60 + int(minuto)
    if int(minuto) > 59 or total > 24 * 60:
        raise ValueError(f"hora no válida: {hora}:{minuto}")
    return total


def _semana(texto):
    """Devuelve {día (0=lunes): [(inicio, fin)]} en minutos. ValueError si no se entiende."""
    semana = {}
    for bloque in texto.upper().split(";"):
        partes = _BLOQUE.match(bloque.strip())
        if not partes:
            raise ValueError(f"bloque no válido: {bloque}")
        primero, ultimo, horas = partes.groups()
        inicio = DIAS.index(primero)
        fin = DIAS.index(ultimo or primero)
        tramos = []
        for tramo in re.split(r"\s+Y\s+", horas.strip()):
            if tramo == "24H":
                tramos.append((0, 24 * 60))
                continue
            t = _TRAMO.match(tramo)
            if not t:
                raise ValueError(f"tramo no válido: {tramo}")
            abre, cierra = _minutos(*t.group(1, 2)), _minutos(*t.group(3, 4))
            if abre == cierra:
                raise ValueError(f"tramo ambiguo: {tramo}")
            if cierra < abre:  # cierra pasada la medianoche
                cierra += 24 * 60
            tramos.append((abre, cierra))
        for paso in range((fin - inicio) % 7 + 1):
            semana.setdefault((inicio + paso) % 7, []).extend(tramos)
    return semana


def esta_abierta(texto, ahora):
    """True o False según el horario en la hora local «ahora»; None si no se entiende.

    Los días que el horario no menciona se consideran cerrados. No sabe de festivos.
    """
    if not texto:
        return None
    try:
        semana = _semana(texto)
    except ValueError:
        return None
    hoy = ahora.weekday()
    minuto = ahora.hour * 60 + ahora.minute
    if any(a <= minuto < c for a, c in semana.get(hoy, [])):
        return True
    # Tramos de ayer que pasan de la medianoche
    return any(minuto + 24 * 60 < c for _, c in semana.get((hoy - 1) % 7, []))
