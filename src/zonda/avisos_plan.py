"""Cuándo avisar que te queda poco del plan: al pasar el 80 % y el 95 % de cada período (la sesión, la semana…), una vez
por período. Lo avisado se guarda: si no, cada vez que abres Zonda volvería a avisar."""

import logging

from zonda.config import DIR, escribir_json, leer_json

log = logging.getLogger(__name__)

ARCHIVO = DIR / "avisos-plan.json"
UMBRALES = (95, 80)
MARGEN = 3600  # segundos: la hora de reinicio puede correrse un poco entre una consulta y otra, y es el mismo período


def clave(cuenta, ventana):
    """cuenta: el id que usa ui/uso.py (None, la de siempre de Claude; ("codex", id), una de Codex)."""
    agente, ident = cuenta if isinstance(cuenta, tuple) else ("claude", cuenta)
    return f"{agente}:{ident or ''}:{ventana['clave']}"


def por_avisar(cuenta, ventanas, avisado, ahora):
    """Las ventanas de una cuenta que pasaron un umbral del que todavía no se avisó. Lo anota en `avisado`
    ({clave: [umbral, reinicio]})."""
    nuevas = []
    for v in ventanas:
        umbral = next((u for u in UMBRALES if v["usado"] >= u), None)
        if umbral is None:
            continue
        reinicio = v["reinicio"].timestamp() if v["reinicio"] else ahora
        antes = avisado.get(clave(cuenta, v))
        if antes and abs(antes[1] - reinicio) < MARGEN and antes[0] >= umbral:
            continue
        avisado[clave(cuenta, v)] = [umbral, reinicio]
        nuevas.append(v)
    return nuevas


def cargar(ahora):
    """Lo ya avisado de los períodos que siguen corriendo."""
    guardado = leer_json(ARCHIVO, {})
    if not isinstance(guardado, dict):
        return {}

    def vale(dato):
        numeros = isinstance(dato, list) and len(dato) == 2 and all(isinstance(x, (int, float)) for x in dato)
        return numeros and dato[1] > ahora - MARGEN

    return {k: dato for k, dato in guardado.items() if vale(dato)}


def guardar(avisado):
    try:
        escribir_json(ARCHIVO, avisado)
    except OSError:  # sin lugar en el disco: a lo sumo, vuelve a avisar
        log.warning("no pude guardar lo avisado del plan", exc_info=True)
