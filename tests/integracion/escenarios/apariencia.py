"""Temas (Rústico, Brisa y los retro), modo claro / oscuro, el botón «Agregar proyecto», el manual y «Acerca de»."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cairo  # noqa: E402
from apoyo import REPO, Escenario  # noqa: E402

import zonda  # noqa: E402
from zonda import colores, config  # noqa: E402
from zonda.manual import PDF  # noqa: E402
from zonda.ui.gtk import Gdk, Gtk  # noqa: E402
from zonda.ui.retro import css_retro, variables  # noqa: E402


def hexa(rgba):
    return "#" + "".join(f"{round(x * 255):02x}" for x in (rgba.red, rgba.green, rgba.blue))


def foto(ventana, nombre):
    """Una captura en tests/salida, para mirarla."""
    sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, ventana.get_allocated_width(), ventana.get_allocated_height())
    ventana.draw(cairo.Context(sup))
    sup.write_to_png(str(REPO / "tests" / "salida" / nombre))


def pasos(e):
    app = e.app
    p = app.proyectos[0]
    app.lista.select_row(p.fila)
    e.esperar(lambda: p.paneles and p.paneles[0].pid, "abre la terminal del proyecto")
    panel = p.paneles[0]
    ajustes = Gtk.Settings.get_default()

    e.seccion("Agregar proyecto")
    e.verificar(app.boton_agregar.get_visible(), "«Agregar proyecto» está al final de la lista")
    e.verificar(app.boton_agregar.get_parent() is app.lista.get_parent(), "en la misma columna que los proyectos")

    e.seccion("Temas")
    app.aplicar_tema("brisa")
    e.bombear(0.3)
    e.verificar(app.win.get_style_context().has_class("brisa"), "Brisa marca la ventana")
    e.verificar(hexa(panel.term.get_color_background_for_draw()) == "#15151c", "terminal con el fondo de Brisa")
    menu = panel.menu_contextual()  # sin nada marcado, «Copiar» está apagado
    texto = [i.get_child() for i in menu.get_children()[:2]]
    copiar, pegar = (t.get_style_context().get_color(t.get_state_flags()) for t in texto)
    apagado = copiar.alpha < 0.6 and pegar.alpha == 1
    e.verificar(apagado, "en los menús, lo que no se puede elegir se ve apagado", (copiar.to_string(), pegar.to_string()))
    app.aplicar_tema("rustico")
    e.bombear(0.3)
    e.verificar(not app.win.get_style_context().has_class("brisa"), "Rústico la desmarca")

    e.seccion("Temas retro")
    preferencias = app.abrir_ajustes()
    temas = list(preferencias.radios_tema)
    e.verificar(temas == list(colores.TEMAS), "están en ☰ → Ajustes → Apariencia", temas)
    nombres = [w.get_text() for w in e.widgets(preferencias.pila.get_child_by_name("apariencia"), Gtk.Label)]
    e.verificar("Solaris · retro" in nombres and "Brisa" in nombres, "los retro, marcados como retro", nombres[:12])

    def fondo_ventana():
        return hexa(app.win.get_style_context().get_property("background-color", Gtk.StateFlags.NORMAL))

    errores = []
    for clave in ("solaris", "fosforo", "ambar", "turbo"):
        for modo in ("claro", "oscuro"):
            prueba = Gtk.CssProvider()
            prueba.connect("parsing-error", lambda _p, _s, error, c=clave: errores.append((c, error.message)))
            prueba.load_from_data(css_retro(clave, modo))
    e.verificar(not errores, "GTK entiende su CSS, en claro y en oscuro", errores)
    for clave in ("solaris", "fosforo", "ambar", "turbo"):
        e.clic(preferencias.radios_tema[clave])
        e.bombear(0.3)
        ctx = app.win.get_style_context()
        e.verificar(
            colores.TEMA["actual"] == clave and ctx.has_class("retro") and not ctx.has_class("brisa"),
            f"{colores.TEMAS[clave]['nombre']} se elige en Ajustes",
        )
        e.verificar(
            hexa(panel.term.get_color_background_for_draw()) == colores.TEMAS[clave]["fondo"],
            "con su terminal",
            hexa(panel.term.get_color_background_for_draw()),
        )
        e.verificar(fondo_ventana() == variables(clave, "oscuro")["fondo"], "y su ventana", fondo_ventana())
        e.verificar(preferencias.win.get_style_context().has_class("retro"), "y Ajustes también")
    preferencias.cerrar()
    app.alternar_modo()
    e.bombear(0.3)
    e.verificar(hexa(panel.term.get_color_background_for_draw()) == "#c0c0c0", "Turbo claro: los diálogos grises")
    e.verificar(fondo_ventana() == "#aaaaaa", "y la ventana también", fondo_ventana())
    # «Sesión 34 %» va sobre la barra de título azul: antes salía negro (el color de los botones planos) y no se leía
    color_sesion = hexa(app.uso_plan.etiqueta.get_style_context().get_color(Gtk.StateFlags.NORMAL))
    color_titulo = hexa(app.uso_plan.titulo.get_style_context().get_color(Gtk.StateFlags.NORMAL))
    colores_sesion = (color_sesion, color_titulo)
    e.verificar(color_sesion == color_titulo == "#ffffff", "«Sesión 34 %» en blanco sobre la barra azul", colores_sesion)
    app.alternar_modo()
    app.aplicar_tema("rustico")
    e.bombear(0.3)
    e.verificar(
        not app.win.get_style_context().has_class("retro") and getattr(app, "proveedor_tema", None) is None,
        "Rústico vuelve al aspecto de tu escritorio",
    )

    e.seccion("Modo claro / oscuro")
    tema_sistema = ajustes.get_property("gtk-theme-name")
    app.alternar_modo()
    e.bombear(0.3)
    e.verificar(
        colores.MODO["actual"] == "claro" and not ajustes.get_property("gtk-application-prefer-dark-theme"), "pasa a claro"
    )
    e.verificar(
        not ajustes.get_property("gtk-theme-name").lower().endswith("-dark"),
        "usa la variante clara del tema de GTK",
        ajustes.get_property("gtk-theme-name"),
    )
    e.verificar(hexa(panel.term.get_color_background_for_draw()) == "#ffffff", "terminal clara")
    e.verificar(app.boton_modo.get_tooltip_text() == "Pasar a modo oscuro", "el botón ofrece volver")
    app.aplicar_tema("brisa")
    e.bombear(0.3)
    e.verificar(hexa(panel.term.get_color_background_for_draw()) == "#fbfbfe", "Brisa claro")
    app.guardar()
    ventana = config.leer_json(config.SESION, {})["ventana"]
    e.verificar((ventana.get("modo"), ventana.get("tema")) == ("claro", "brisa"), "se guarda en la sesión")
    app.alternar_modo()
    e.bombear(0.3)
    e.verificar(
        ajustes.get_property("gtk-theme-name") == tema_sistema and ajustes.get_property("gtk-application-prefer-dark-theme"),
        "en oscuro vuelve tu tema de GTK",
    )
    e.verificar(hexa(panel.term.get_color_background_for_draw()) == "#15151c", "terminal oscura de nuevo")
    app.aplicar_tema("rustico")

    e.seccion("Manual y «Acerca de»")
    menu = next(b for b in app.cabecera.get_children() if isinstance(b, Gtk.MenuButton)).get_popup()
    textos = [i.get_label() for i in menu.get_children() if isinstance(i, Gtk.MenuItem) and i.get_label()]
    e.verificar("Manual de uso" in textos and "Acerca de Zonda" in textos, "están en el menú ☰", textos[-2:])
    abiertos = []
    app.abrir_con_el_sistema = abiertos.append  # en la prueba no se abre tu visor de PDF: se anota qué abriría
    tecla = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
    tecla.keyval, tecla.state, tecla.window = Gdk.KEY_F1, 0, app.win.get_window()
    app.win.emit("key-press-event", tecla)
    e.bombear(0.3)
    e.verificar(abiertos == [PDF], "F1 abre el manual en PDF", abiertos)
    e.verificar(PDF.read_bytes()[:5] == b"%PDF-", "es un PDF de verdad")
    acerca = app.acerca_de()
    e.esperar(lambda: "buscando" not in acerca.texto(), "las versiones de los agentes")
    e.verificar(f"Zonda: {zonda.__version__}" in acerca.texto(), "«Acerca de» dice la versión", zonda.__version__)
    enlaces, abrir_enlace = [], app.abrir_enlace
    app.abrir_enlace = enlaces.append
    e.clic(acerca.cafecito)
    app.abrir_enlace = abrir_enlace
    e.verificar(enlaces == [zonda.CAFECITO], "«Invítame un cafecito» abre su página", enlaces)
    acerca._respuesta(acerca.d, 2)
    e.verificar(abiertos == [PDF, PDF], "su botón «Manual de uso» también abre el PDF")

    e.seccion("El gorrito de las fiestas")

    def icono_ventana():
        return Gtk.Window.get_default_icon_list()[0].get_pixels()

    siempre = icono_ventana()
    del_dock, modulo = [], sys.modules[type(app).__module__]
    antes = modulo.ES_MAC, modulo.poner_icono_dock
    modulo.ES_MAC, modulo.poner_icono_dock = True, del_dock.append  # como en Mac, también en Linux
    os.environ["ZONDA_HOY"] = "2026-12-24"
    app._icono_de_hoy()
    e.verificar(icono_ventana() != siempre, "en las fiestas, la ventana lleva el ícono con gorrito")
    e.verificar(del_dock[-1][:4] == b"\x89PNG", "y en Mac, el Dock también", del_dock[-1][:4])
    acerca = app.acerca_de()
    e.bombear(0.5)
    foto(acerca.d, "acerca-navidad.png")
    acerca.d.response(Gtk.ResponseType.CLOSE)
    os.environ["ZONDA_HOY"] = "2027-01-07"
    app._icono_de_hoy()
    e.verificar(icono_ventana() == siempre, "y después de Reyes vuelve el de siempre")
    e.verificar(del_dock[-1] is None, "también en el Dock de Mac")
    modulo.ES_MAC, modulo.poner_icono_dock = antes


sys.exit(Escenario().correr(pasos))
