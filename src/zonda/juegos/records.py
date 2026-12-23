"""Los récords de los juegos del descanso, en tus datos de Zonda (descanso.json, solo para ti)."""

import json
import logging

from zonda.archivos import escribir_texto
from zonda.config import DIR

log = logging.getLogger(__name__)


def archivo():
    return DIR / "descanso.json"


def leer():
    try:
        datos = json.loads(archivo().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in datos.items() if isinstance(k, str) and isinstance(v, int)} if isinstance(datos, dict) else {}


def anotar(juego, valor):
    """Guarda `valor` si supera el récord de ese juego. True si es récord nuevo."""
    records = leer()
    if valor <= records.get(juego, 0):
        return False
    records[juego] = int(valor)
    try:
        DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
        escribir_texto(archivo(), json.dumps(records, indent=2) + "\n", privado=True)
    except OSError:
        log.exception("No se pudo guardar el récord")
    return True
