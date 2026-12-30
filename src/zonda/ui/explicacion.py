"""La ventana con la explicación del agente sobre un commit o una rama."""

import re

from zonda.idioma import tr
from zonda.ui.gtk import Gdk, Gtk, Pango
from zonda.ui.tema import etiqueta_color


def markdown_simple(buf, texto):
    """Markdown liviano en un TextBuffer: títulos, **negrita**, `código`, viñetas y bloques de código."""
    en_codigo = False
    for linea in texto.splitlines():
        if linea.strip().startswith("```"):
            en_codigo = not en_codigo
            continue
        if en_codigo:
            buf.insert_with_tags_by_name(buf.get_end_iter(), linea + "\n", "codigo")
            continue
        m = re.match(r"^\s*(#{1,6})\s+(.*)", linea)
        if m:
            buf.insert_with_tags_by_name(buf.get_end_iter(), m.group(2).replace("**", "") + "\n", "titulo")
            continue
        linea = re.sub(r"^(\s*)[-*+]\s+", r"\1• ", linea)
        for trozo in re.split(r"(\*\*[^*]+\*\*|`[^`]+`)", linea):
            if trozo.startswith("**") and trozo.endswith("**") and len(trozo) > 4:
                buf.insert_with_tags_by_name(buf.get_end_iter(), trozo[2:-2], "negrita")
            elif trozo.startswith("`") and trozo.endswith("`") and len(trozo) > 2:
                buf.insert_with_tags_by_name(buf.get_end_iter(), trozo[1:-1], "codigo")
            else:
                buf.insert(buf.get_end_iter(), trozo)
        buf.insert(buf.get_end_iter(), "\n")


class VentanaExplicacion:
    """La explicación del agente sobre un commit o una rama: aparece al toque y se llena cuando contesta."""

    def __init__(self, app, titulo, agente):
        self.app, self.cerrada, self.salida = app, False, ""
        d = self.d = Gtk.Dialog(title=f"✨ {titulo}", transient_for=app.win, modal=False, use_header_bar=True)
        d.set_default_size(720, 560)
        self.btn_copiar = d.add_button(tr("Copiar"), 1)
        self.btn_copiar.set_sensitive(False)
        d.add_button(tr("Cerrar"), Gtk.ResponseType.CLOSE)
        d.connect("response", self._respuesta)
        d.connect("destroy", lambda *_: setattr(self, "cerrada", True))
        caja = d.get_content_area()
        self.cargando = Gtk.Box(spacing=10, margin=16)
        spinner = Gtk.Spinner()
        spinner.start()
        self.cargando.pack_start(spinner, False, False, 0)
        self.cargando.pack_start(Gtk.Label(label=tr("{agente} lo está leyendo…", agente=agente), xalign=0), False, False, 0)
        self.texto = Gtk.TextView(
            editable=False,
            cursor_visible=False,
            wrap_mode=Gtk.WrapMode.WORD_CHAR,
            left_margin=16,
            right_margin=16,
            top_margin=12,
            bottom_margin=12,
        )
        buf = self.texto.get_buffer()
        buf.create_tag("titulo", weight=Pango.Weight.BOLD, scale=1.15, pixels_above_lines=8)
        buf.create_tag("negrita", weight=Pango.Weight.BOLD)
        etiqueta_color(buf, "codigo", family="monospace", background="#24252e")
        desplazable = Gtk.ScrolledWindow(vexpand=True)
        desplazable.add(self.texto)
        caja.pack_start(self.cargando, False, False, 0)
        caja.pack_start(desplazable, True, True, 0)
        d.show_all()

    def mostrar(self, ok, salida):
        if self.cerrada:
            return
        self.cargando.hide()
        buf = self.texto.get_buffer()
        buf.set_text("")
        texto = (salida or "").strip()
        if not ok or not texto:
            buf.insert(buf.get_end_iter(), tr("No se pudo obtener la explicación.\n\n") + (texto or tr("Sin respuesta.")))
            return
        self.salida = texto
        markdown_simple(buf, texto)
        self.btn_copiar.set_sensitive(True)

    def _respuesta(self, d, respuesta):
        if respuesta == 1:
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(self.salida, -1)
        else:
            d.destroy()
