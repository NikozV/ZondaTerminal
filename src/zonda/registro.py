"""El registro de Zonda: errores que no deben cortar la app pero conviene poder ver después.

Va a ~/.config/zonda/zonda.log (o $ZONDA_DIR), y rota solo al llegar a 1 MB.
Cada módulo usa su propio logger: logging.getLogger(__name__).
"""

import logging
import os
from logging.handlers import RotatingFileHandler

from zonda.config import DIR, carpeta_privada

_ESTADO = {"listo": False}


def preparar(nivel=logging.INFO):
    if _ESTADO["listo"]:
        return
    _ESTADO["listo"] = True
    raiz = logging.getLogger("zonda")
    raiz.setLevel(nivel)
    try:
        carpeta_privada(DIR)
        manejador = RotatingFileHandler(DIR / "zonda.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8")
        os.chmod(DIR / "zonda.log", 0o600)  # las copias viejas (.1, .2) salen de renombrarlo: quedan igual
    except OSError:
        return
    manejador.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    raiz.addHandler(manejador)
