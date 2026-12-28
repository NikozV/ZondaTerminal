"""La bandeja de agentes: quién terminó y quién pide permiso, de todas las sesiones, y un clic a su panel."""

import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import REPO as REPO_ZONDA  # noqa: E402
from apoyo import Escenario  # noqa: E402

from zonda.ui.gtk import Gdk, Gtk, primario  # noqa: E402


def foto(ventana, nombre):
    import cairo

    while Gtk.events_pending():
        Gtk.main_iteration()
    sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, ventana.get_allocated_width(), ventana.get_allocated_height())
    ventana.draw(cairo.Context(sup))
    sup.write_to_png(str(REPO_ZONDA / "tests" / "salida" / nombre))


def pasos(e):
    app = e.app
    web, api = app.proyectos
    b = app.bandeja

    def tecla():
        ev = SimpleNamespace(state=primario() | Gdk.ModifierType.SHIFT_MASK, keyval=Gdk.KEY_J)
        e.verificar(app._atajos(app.win, ev), "Ctrl+Shift+J")
        e.bombear(0.4)

    def lista():
        return [(f.grupo, f.panel, f.cuando.get_text()) for f in b.lista.get_children()]

    app.ir_a(api)  # los abre a los dos
    api.agregar_panel("codex")
    e.esperar(lambda: len(api.paneles) == 3 and all(x.pid for x in api.paneles), "abre los agentes de una sesión")
    app.ir_a(web)
    e.esperar(lambda: len(web.paneles) == 2 and all(x.pid for x in web.paneles), "y los de la otra")
    claude_web, (_, claude_api, codex_api) = web.paneles[1], api.paneles
    todos = (claude_web, claude_api, codex_api)
    for panel in todos:
        panel.leer_evento = lambda: False  # los agentes son falsos: acá los estados los pone la prueba
        panel.agente_vivo = lambda: True
        panel._al_cambiar_titulo = lambda _t: False
        panel.poner_estado("inactivo")
    app.win.is_active = lambda: True
    b.actualizar()
    e.verificar(not b.boton.get_visible(), "sin nada para mostrar, no está")
    tecla()
    e.verificar(not b.pop.get_visible(), "y el atajo no abre nada")

    e.seccion("El número es cuántos te esperan")
    claude_web.poner_estado("trabajando")
    b.actualizar()
    e.verificar(b.boton.get_visible() and not b.cuantos.get_visible(), "uno trabajando: aparece, sin número")
    claude_api.poner_estado("trabajando")
    codex_api.poner_estado("trabajando")
    codex_api.poner_estado("listo")
    claude_api.poner_estado("atencion", "Claude quiere correr: npm install")
    claude_web.poner_estado("listo")  # este lo estás viendo
    b.actualizar()
    e.verificar(
        b.cuantos.get_visible() and b.cuantos.get_text() == "2", "el que terminó a la vista no cuenta", b.cuantos.get_text()
    )
    e.verificar(b.boton.get_tooltip_text().startswith("2 agentes te esperan"), "y lo explica")

    e.seccion("Quién, qué y hace cuánto")
    claude_api.desde -= 200
    codex_api.desde -= 4000
    tecla()
    esperado = [
        ("permiso", claude_api, "necesita tu permiso hace 3 min"),
        ("termino", codex_api, "terminó hace 1 h 6 min"),
        ("visto", claude_web, "terminó recién"),
    ]
    e.verificar(b.pop.get_visible() and lista() == esperado, "primero el que pide permiso", lista())
    textos = [w.get_text() for w in e.widgets(b.lista, Gtk.Label)]
    e.verificar("Claude" in textos and "Codex" in textos, "con el nombre de cada uno")
    e.verificar("api  ·  Trabajo" in textos, "con su proyecto y su sesión", textos)
    e.verificar("Claude quiere correr: npm install" in textos, "y qué permiso pide")
    foto(b.pop.get_child().get_toplevel(), "bandeja.png")
    foto(b.pop, "bandeja-globo.png")
    fila = b.lista.get_children()[1]
    claude_api.desde -= 60
    b.actualizar()
    e.verificar(lista()[0][2].endswith("4 min") and b.lista.get_children()[1] is fila, "los minutos pasan sin rehacer la lista")

    e.seccion("Un clic lleva a su panel")
    api.zoom = api.paneles[0]
    api.reconstruir()
    api.mostrar_vista("terminales")
    b.lista.emit("row-activated", fila)
    e.bombear(0.5)
    e.verificar(app.sesion_actual == "Trabajo" and app.seleccionado() is api, "a su sesión y su proyecto")
    e.verificar(api.zoom is codex_api and api.ultimo_foco is codex_api, "a su panel, aunque hubiera otro maximizado")
    e.verificar(not b.pop.get_visible(), "y se cierra")
    b.actualizar()
    e.verificar(b.cuantos.get_text() == "1", "ese ya no te espera", b.cuantos.get_text())
    claude_api.poner_estado("trabajando")
    b.actualizar()
    e.verificar(not b.cuantos.get_visible() and claude_api.mensaje is None, "al darle permiso, tampoco el otro")

    e.seccion("Lo que cambia mientras está abierta")
    tecla()
    api.cerrar_panel(codex_api)
    b.actualizar()
    e.verificar(codex_api not in [p for _, p, _ in lista()], "un panel que se cierra sale de la lista", lista())
    b.ir(codex_api)
    e.verificar(app.seleccionado() is api, "y tocarlo justo entonces no rompe nada")


sys.exit(Escenario().correr(pasos))
