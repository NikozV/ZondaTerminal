"""Al abrir Zonda, el explorador aparece como quedó la última vez, sin importar la columna de git de Cambios."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402

from zonda import config  # noqa: E402

ABIERTO, GIT = (x == "True" for x in sys.argv[1:3])


def pasos(e):
    app = e.app
    e.verificar(app.explorador.visible == ABIERTO, f"el explorador arranca {'abierto' if ABIERTO else 'cerrado'}")
    e.verificar(app.boton_explorador.get_active() == ABIERTO, "y su botón lo refleja")
    e.verificar(app.git_cambios["visible"] == GIT, "la columna de git conserva lo suyo", app.git_cambios)
    app.guardar()
    ventana = config.leer_json(config.SESION, {})["ventana"]
    e.verificar(ventana["explorador"] == {"visible": ABIERTO, "ancho": 320}, "se guarda igual", ventana["explorador"])


sys.exit(Escenario().correr(pasos))
