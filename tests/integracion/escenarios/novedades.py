"""Novedades: al abrir Zonda después de actualizarla, el cartel con lo que cambió desde la versión que tenías.

La prueba deja anotado (novedades.json) que la última vez se abrió la versión de antes de esta.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import REPO, Escenario  # noqa: E402

from zonda import __version__, novedades  # noqa: E402
from zonda.config import leer_json  # noqa: E402
from zonda.ui.gtk import Gtk  # noqa: E402

ANTERIOR = sys.argv[1]


def textos(e, ventana):
    return [w.get_text() for w in e.widgets(ventana.d, Gtk.Label) if w.get_visible()]


def foto(ventana, nombre):
    import cairo

    while Gtk.events_pending():
        Gtk.main_iteration()
    a = ventana.d.get_allocation()
    sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, a.width, a.height)
    ventana.d.draw(cairo.Context(sup))
    sup.write_to_png(str(REPO / "tests" / "salida" / nombre))


def pasos(e):
    app = e.app
    fuente = novedades.leer_fuente()
    esta = next(s for s in fuente if s.version == __version__)

    e.seccion("Al abrir después de actualizar")
    e.esperar(lambda: app.ventana_novedades, "aparece el cartel", 10)
    v = app.ventana_novedades
    e.verificar(v.d.get_visible() and v.d.get_modal() and v.d.get_transient_for() is app.win, "es un cartel sobre la ventana")
    t = textos(e, v)
    e.verificar(f"se actualizó a la versión {__version__}" in t[0], "dice a qué versión", t[0])
    e.verificar(t[1] == f"Tenías la {ANTERIOR}. Esto es lo que cambió:", "y de cuál venías", t[1])
    e.verificar([s.version for s in v.secciones] == [__version__], "solo lo de esta versión", [s.version for s in v.secciones])
    e.verificar(f"Versión {__version__}" in " ".join(t), "con su título", t)
    grupos = [titulo.upper() for titulo, _ in esta.grupos]
    e.verificar(all(g in t for g in grupos), "por grupos", grupos)
    primera = esta.grupos[0][1][0].replace("**", "").replace("`", "")
    e.verificar(primera in t, "con cada cambio", primera)
    e.verificar(v.b_todas.get_visible(), "ofrece ver todas las versiones")
    e.verificar(leer_json(novedades.VISTAS, {}).get("version") == __version__, "anota que ya te lo contó")
    foto(v, "novedades.png")

    e.seccion("Ver todas las versiones")
    v.d.response(1)
    e.bombear(0.3)
    tienes = novedades.las_que_tienes(fuente, __version__, False)
    e.verificar([s.version for s in v.secciones] == [s.version for s in tienes], "muestra todas", len(v.secciones))
    e.verificar(None not in [s.version for s in v.secciones], "sin lo de develop: la estable no lo tiene")
    e.verificar(textos(e, v)[0] == "Novedades de Zonda Terminal", "cambia el título", textos(e, v)[0])
    e.verificar(not v.b_todas.get_visible(), "ya no ofrece verlas")
    v.d.response(Gtk.ResponseType.CLOSE)
    e.bombear(0.3)
    e.verificar(not v.d.get_visible(), "«Listo» lo cierra")

    e.seccion("☰ → Novedades")
    menu = next(b for b in app.cabecera.get_children() if isinstance(b, Gtk.MenuButton)).get_popup()
    item = next(i for i in menu.get_children() if isinstance(i, Gtk.MenuItem) and i.get_label() == "Novedades")
    item.activate()
    e.bombear(0.3)
    v = app.ventana_novedades
    e.verificar(v.d.get_visible() and len(v.secciones) == len(tienes), "abre el historial entero")
    e.verificar(textos(e, v)[1].startswith(f"Tienes la versión {__version__}"), "dice qué versión tienes", textos(e, v)[1])
    v.d.response(Gtk.ResponseType.CLOSE)

    e.seccion("La próxima vez que abras, nada")
    from zonda.ui import novedades as ui_novedades

    e.verificar(ui_novedades.al_abrir(app, False) is None, "ya te lo contó")


sys.exit(Escenario().correr(pasos))
