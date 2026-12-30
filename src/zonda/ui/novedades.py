"""El cartel de novedades: al abrir Zonda después de actualizarla, de qué versión venías y qué cambió, por grupos
(lo nuevo, las mejoras, los arreglos). Lo que se cuenta y cuándo lo decide zonda.novedades.

«Ver todas las versiones» (y ☰ → Novedades) muestra el historial entero.
"""

import html
import logging
import os

from zonda import BETA, COMMIT, NOMBRE, VERSION_VISIBLE, __version__, fiestas, novedades
from zonda.colores import tono
from zonda.config import PROYECTOS, SESION, escribir_json, leer_json
from zonda.idioma import tr
from zonda.plataforma import teclas
from zonda.ui.gtk import GdkPixbuf, Gtk

log = logging.getLogger(__name__)
VER_TODAS = 1


def habia_datos():
    """¿Ya usabas Zonda antes de esta vez? Hay que preguntarlo al empezar a abrirla, antes de que guarde nada. Con
    ZONDA_DIR (las pruebas, las capturas) una carpeta sin novedades.json cuenta como recién instalada."""
    return not os.environ.get("ZONDA_DIR") and (PROYECTOS.exists() or SESION.exists())


def encabezado(guardado):
    """(título, detalle) del cartel después de actualizar."""
    guardado = guardado if isinstance(guardado, dict) else {}
    if BETA:
        antes = guardado.get("commit") if isinstance(guardado.get("commit"), str) else ""
        detalle = (
            tr("Ahora tienes lo de develop hasta {commit}", commit=COMMIT[:7])
            if COMMIT
            else tr("Ahora tienes lo último de develop")
        )
        if antes[:7] and antes != COMMIT:
            detalle += tr(" (tenías {antes})", antes=antes[:7])
        return tr("{nombre} se actualizó", nombre=NOMBRE), detalle + tr(". Esto es lo nuevo:")
    previa = guardado.get("version") if isinstance(guardado.get("version"), str) else None
    titulo = tr("{nombre} se actualizó a la versión {version}", nombre=NOMBRE, version=__version__)
    if novedades.tupla(previa) and novedades.tupla(previa) < novedades.tupla(__version__):
        return titulo, tr("Tenías la {previa}. Esto es lo que cambió:", previa=previa)
    return titulo, tr("Esto es lo nuevo:")


def al_abrir(app, habia):
    """Si esta Zonda trae algo que no te contó, el cartel (y anota que ya lo viste). Devuelve la ventana, o None."""
    guardado = leer_json(novedades.VISTAS, None)
    contar, nuevo = novedades.pendientes(novedades.leer_fuente(), guardado, __version__, BETA, COMMIT, habia)
    if nuevo != guardado:
        try:
            escribir_json(novedades.VISTAS, nuevo)
        except OSError:
            log.warning("no pude anotar qué novedades viste", exc_info=True)
    if not contar:
        return None
    return VentanaNovedades(app, contar, *encabezado(guardado))


def todas(app):
    """☰ → Novedades: el historial entero de lo que trae esta Zonda."""
    return VentanaNovedades(
        app,
        None,
        tr("Novedades de {nombre}", nombre=NOMBRE),
        tr("Tienes la versión {version_visible}.", version_visible=VERSION_VISIBLE),
    )


class VentanaNovedades:
    def __init__(self, app, secciones, titulo, detalle):
        """secciones None: todas las versiones."""
        self.app = app
        d = self.d = Gtk.Dialog(title=tr("Novedades de {nombre}", nombre=NOMBRE), transient_for=app.win, modal=True)
        d.set_default_size(620, 580)
        caja = d.get_content_area()

        cabeza = Gtk.Box(spacing=16, margin=20, margin_bottom=14)
        icono = Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(str(fiestas.icono()), 56, 56))
        textos = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, valign=Gtk.Align.CENTER)
        self.titulo = Gtk.Label(xalign=0, wrap=True)
        self.detalle = Gtk.Label(xalign=0, wrap=True)
        self.detalle.get_style_context().add_class("dim-label")
        textos.pack_start(self.titulo, False, False, 0)
        textos.pack_start(self.detalle, False, False, 0)
        cabeza.pack_start(icono, False, False, 0)
        cabeza.pack_start(textos, True, True, 0)

        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        self.lista = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=22, margin=22, margin_top=14)
        scroll.add(self.lista)
        caja.pack_start(cabeza, False, False, 0)
        caja.pack_start(Gtk.Separator(), False, False, 0)
        caja.pack_start(scroll, True, True, 0)

        self.b_todas = d.add_button(tr("Ver todas las versiones"), VER_TODAS)
        listo = d.add_button(tr("Listo"), Gtk.ResponseType.CLOSE)
        listo.get_style_context().add_class("suggested-action")
        listo.set_can_default(True)
        d.set_default_response(Gtk.ResponseType.CLOSE)
        d.connect("response", self._respuesta)
        self.poner(secciones, titulo, detalle)
        d.show_all()
        self.b_todas.set_visible(secciones is not None)
        listo.grab_focus()

    def poner(self, secciones, titulo, detalle):
        if secciones is None:
            secciones = novedades.las_que_tienes(novedades.leer_fuente(), __version__, BETA)
        self.secciones = secciones
        self.titulo.set_markup(f"<span size='x-large' weight='bold'>{html.escape(titulo, quote=False)}</span>")
        self.detalle.set_text(detalle)
        for w in self.lista.get_children():
            w.destroy()
        for s in secciones:
            self.lista.pack_start(self._seccion(s), False, False, 0)
        if not secciones:
            self.lista.pack_start(Gtk.Label(label=tr("No hay novedades anotadas."), xalign=0), False, False, 0)
        self.lista.show_all()

    def _seccion(self, s):
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        nombre, cuando = (
            (tr("Versión {version}", version=s.version), s.fecha) if s.version else (tr("En develop"), tr("todavía sin publicar"))
        )
        cabeza = Gtk.Label(xalign=0, margin_bottom=2)
        cuando = f"   <span alpha='60%'>{html.escape(cuando, quote=False)}</span>" if cuando else ""
        cabeza.set_markup(f"<span size='large' weight='bold'>{nombre}</span>{cuando}")
        caja.pack_start(cabeza, False, False, 0)
        for titulo, lineas in s.grupos:
            color = tono(novedades.COLORES.get(titulo, "#8b949e"))
            grupo = Gtk.Label(xalign=0, margin_top=6)
            grupo.set_markup(
                f"<span foreground='{color}' weight='bold' size='small' letter_spacing='800'>"
                f"{html.escape(novedades.TITULOS.get(titulo, titulo).upper(), quote=False)}</span>"
            )
            caja.pack_start(grupo, False, False, 0)
            for linea in lineas:
                fila = Gtk.Box(spacing=10, margin_start=2)
                punto = Gtk.Label(valign=Gtk.Align.START)
                punto.set_markup(f"<span foreground='{color}'>•</span>")
                texto = Gtk.Label(xalign=0, wrap=True, max_width_chars=64)
                texto.set_markup(novedades.markup(teclas(novedades.en_tu_idioma(linea))))
                fila.pack_start(punto, False, False, 0)
                fila.pack_start(texto, True, True, 0)
                caja.pack_start(fila, False, False, 0)
        return caja

    def _respuesta(self, d, respuesta):
        if respuesta == VER_TODAS:
            self.poner(
                None,
                tr("Novedades de {nombre}", nombre=NOMBRE),
                tr("Tienes la versión {version_visible}.", version_visible=VERSION_VISIBLE),
            )
            self.b_todas.hide()
            return
        d.destroy()
