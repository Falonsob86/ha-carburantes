"""Cálculo de la tendencia de precios a partir del historial diario."""
from datetime import timedelta


def _precio(historial, fecha, id_est):
    return (historial.get(fecha) or {}).get(id_est)


def calcular(historial, id_est, actual, hoy):
    """Indicadores de una gasolinera. Los cambios van en céntimos."""
    hoy_s = hoy.isoformat()
    ayer = (hoy - timedelta(days=1)).isoformat()
    hace7 = (hoy - timedelta(days=7)).isoformat()
    mes = hoy.strftime("%Y-%m")

    p_ayer = _precio(historial, ayer, id_est)
    p_semana = _precio(historial, hace7, id_est)

    # Precios del mes en curso (sin hoy), más el precio actual
    serie = [
        _precio(historial, f, id_est)
        for f in sorted(historial)
        if f.startswith(mes) and f != hoy_s
    ]
    serie = [p for p in serie if p is not None]
    if actual is not None:
        serie.append(actual)

    datos = {
        "vs_ayer": (
            round((actual - p_ayer) * 100, 1)
            if actual is not None and p_ayer is not None
            else None
        ),
        "vs_semana": (
            round((actual - p_semana) * 100, 1)
            if actual is not None and p_semana is not None
            else None
        ),
        "min_mes": min(serie) if serie else None,
    }

    if len(serie) >= 2:
        cambios = [round((b - a) * 100, 1) for a, b in zip(serie, serie[1:])]
        racha = 0
        for c in reversed(cambios):
            if c != 0:
                break
            racha += 1
        subidas = [c for c in cambios if c > 0]
        bajadas = [c for c in cambios if c < 0]
        datos.update(
            {
                "var_mes": round((serie[-1] - serie[0]) * 100, 1),
                "subidas_mes": round(sum(subidas), 1),
                "bajadas_mes": round(-sum(bajadas), 1),
                "racha_sin_cambio": racha,
                "mayor_subida_mes": max(subidas) if subidas else 0,
                "mayor_bajada_mes": round(-min(bajadas), 1) if bajadas else 0,
            }
        )
    return datos


def serie_diaria(historial, estaciones, hoy, dias=30):
    """Serie de los últimos días para un gráfico: fechas y precios por estación."""
    hoy_s = hoy.isoformat()
    desde = (hoy - timedelta(days=dias)).isoformat()
    fechas = sorted(f for f in historial if desde <= f <= hoy_s)
    return {
        "fechas": fechas,
        "nombres": {id_est: nombre for id_est, (nombre, _) in estaciones.items()},
        "estaciones": {
            id_est: [(historial[f] or {}).get(id_est) for f in fechas]
            for id_est in estaciones
        },
    }
