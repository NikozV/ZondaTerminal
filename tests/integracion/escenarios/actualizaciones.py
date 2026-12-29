"""Actualizaciones: el aviso de versión nueva, «Más tarde», buscar a mano, instalar y reiniciar.

«GitHub» es un repo local con el tag v99.0.0 (ZONDA_REPO_ACTUALIZACIONES), y su instalar.sh solo deja una marca:
nada sale a internet ni se instala en tu máquina.
"""

import os
import subprocess
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402

from zonda import actualizar  # noqa: E402
from zonda.ui import actualizacion  # noqa: E402
from zonda.ui.gtk import Gtk  # noqa: E402

MARCA = sys.argv[1]
actualizar.instalada = lambda: True  # la prueba corre desde el repo: se hace como si fuera la Zonda instalada
lanzados = []  # lo que reiniciar abriría (no se abre de verdad)
actualizacion.subprocess = SimpleNamespace(Popen=lambda argv, **_: lanzados.append(argv), DEVNULL=subprocess.DEVNULL)


def pasos(e):
    app = e.app
    a = app.actualizaciones

    e.seccion("Aviso de versión nueva")
    e.esperar(lambda: a.barra.get_visible(), "aparece el aviso al rato de abrir", 15)
    e.verificar("99.0.0" in a.texto.get_text(), "dice qué versión hay", a.texto.get_text())
    e.verificar(a.b_instalar.get_visible() and a.b_cambios.get_visible(), "ofrece instalarla y ver qué cambió")
    e.verificar(not a.b_reiniciar.get_visible(), "todavía no ofrece reiniciar")

    e.seccion("Más tarde")
    a.barra.response(Gtk.ResponseType.CLOSE)
    e.bombear(0.2)
    e.verificar(not a.barra.get_visible(), "«×» lo cierra")
    menu = app.boton_menu.get_popup()
    item = next(i for i in menu.get_children() if isinstance(i, Gtk.MenuItem) and i.get_label() == "Buscar actualizaciones")
    item.activate()
    e.esperar(lambda: a.barra.get_visible(), "☰ → Buscar actualizaciones lo vuelve a mostrar", 15)

    e.seccion("Instalar")
    a.barra.response(2)
    e.verificar(not a.b_instalar.get_sensitive(), "mientras instala, el botón queda apagado")
    e.esperar(lambda: a.instalada_lista, "termina de instalar", 60)
    with open(MARCA) as f:
        e.verificar(f.read().strip() == 'instalada __version__ = "99.0.0"', "corrió el instalador de esa versión")
    e.verificar(a.b_reiniciar.get_visible() and "quedó instalada" in a.texto.get_text(), "ofrece reiniciar")

    e.seccion("Reiniciar")
    a.barra.response(3)  # pregunta antes (la prueba responde que sí) y cierra Zonda guardando todo
    esperado = ["zonda-reinicio", str(os.getpid())]
    e.verificar(lanzados and lanzados[0][3:5] == esperado, "vuelve a abrir Zonda al cerrarse", lanzados)
    e.verificar(app.saliendo, "se cierra para reiniciar")
    e.verificar(any("Reiniciar" in (t or "") for t in e.dialogos), "antes preguntó", e.dialogos)


sys.exit(Escenario().correr(pasos))
