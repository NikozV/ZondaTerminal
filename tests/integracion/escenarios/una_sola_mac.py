"""En Mac, abrir Zonda otra vez trae al frente la que ya está, y la segunda termina."""

import ctypes
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import REPO, Escenario  # noqa: E402
from teclado_mac import al_frente, app, mandar  # noqa: E402

from zonda import unica  # noqa: E402
from zonda.ui.gtk import Gdk  # noqa: E402


def adelante():
    return mandar(app(), "isActive", ctypes.c_bool)


def pasos(e):
    ventana = e.app.win
    al_frente()
    e.esperar(lambda: adelante() and ventana.is_active(), "la primera está adelante", 5)

    def otra_vez(que):
        segunda = subprocess.Popen([sys.executable, str(REPO / "bin" / "zonda")])
        e.esperar(lambda: segunda.poll() is not None, f"{que}: la segunda termina sola", 10)
        e.verificar(segunda.returncode == 0, f"{que}: sin error", segunda.returncode)
        e.esperar(lambda: adelante() and ventana.is_active(), f"{que}: la primera viene al frente", 5)

    e.seccion("Detrás de otra app")
    mandar(app(), "hide:", None, ctypes.c_void_p(None))
    e.esperar(lambda: not adelante(), "queda atrás", 5)
    otra_vez("escondida")

    e.seccion("Minimizada")
    ventana.iconify()
    e.esperar(lambda: ventana.get_window().get_state() & Gdk.WindowState.ICONIFIED, "se minimiza", 5)
    e.bombear(0.8)
    otra_vez("minimizada")
    e.verificar(not ventana.get_window().get_state() & Gdk.WindowState.ICONIFIED, "deja de estar minimizada")
    e.verificar(len(e.app.get_windows()) == 1, "sigue habiendo una sola ventana", len(e.app.get_windows()))


if not unica.tomar():  # como al abrirla con bin/zonda
    sys.exit("ya había una con esta carpeta de datos")
sys.exit(Escenario().correr(pasos))
