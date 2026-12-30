"""El visor de archivos: lo que abres desde el árbol del explorador, al costado de las terminales del proyecto.

- Código y texto: con números de línea y colores (codigo.py), en la letra de tus terminales.
- Markdown: con el formato de las notas del Vault (README, documentación…); «Código» muestra el texto tal cual.
- Imágenes: tal cual, achicadas si no entran.
- Binarios o enormes: un botón para abrirlos con su programa.

Si el archivo cambia (lo edita el agente, por ejemplo), se vuelve a cargar solo, en el mismo lugar.
"""

import os
import secrets
import threading
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

from zonda import codigo
from zonda.archivos import leer_para_mostrar
from zonda.colores import MODO, TEMA, TEMAS, color_notas, tono_css
from zonda.config import OPCIONES
from zonda.idioma import tr
from zonda.notas.markdown import CSS_NOTA, Markdown, politica_nota
from zonda.textos import bonita, plural
from zonda.ui.gtk import Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango, WebKit2
from zonda.ui.iconos import icono_material
from zonda.ui.tema import etiqueta_color, pintar


class _Carpeta:
    """Lo que el Markdown de las notas necesita de un vault, para los .md del proyecto: sus enlaces relativos e
    imágenes se buscan en la carpeta del proyecto. Sin wikilinks ni Dataview (eso es de los vaults de Obsidian)."""

    def __init__(self, raiz):
        self.raiz = str(raiz)
        self.i = SimpleNamespace(resolver=lambda *_: None, adjunto=lambda *_: None, notas={}, entrantes={}, otros=[], carpetas=[])

    def ruta(self, rel):
        return os.path.join(self.raiz, rel)


class Visor:
    def __init__(self, proyecto):
        self.p = proyecto
        self.app = proyecto.app
        self.ruta = None
        self.tipo = None
        self.codificacion = "UTF-8"
        self.mtime = None
        self.web = None
        self.linea = None  # la que se busca y queda marcada (desde el buscador)
        self.generacion = 0  # para descartar un coloreado viejo si abriste otro archivo mientras tanto

        self.caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.caja.get_style_context().add_class("visor")
        self.caja.set_no_show_all(True)
        cabecera = self.cabecera = Gtk.Box(spacing=6)
        cabecera.get_style_context().add_class("cabecera-panel")
        self.icono = Gtk.Image()
        self.nombre = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.START)
        self.info = Gtk.Label(ellipsize=Pango.EllipsizeMode.END)
        self.info.get_style_context().add_class("info-git")
        cabecera.pack_start(self.icono, False, False, 0)
        cabecera.pack_start(self.nombre, True, True, 0)
        cabecera.pack_start(self.info, False, False, 0)
        # Markdown: con formato o el texto tal cual (un botón que alterna)
        self.b_codigo = Gtk.ToggleButton(relief=Gtk.ReliefStyle.NONE, tooltip_text=tr("Ver el texto tal cual"))
        self.b_codigo.add(Gtk.Image.new_from_icon_name("text-x-generic-symbolic", Gtk.IconSize.MENU))
        self.b_codigo.connect("toggled", lambda b: self._mostrar())
        cabecera.pack_start(self.b_codigo, False, False, 0)
        # Lo menos usado, en ⋮: la cabecera queda angosta y el visor puede ser angosto
        menu = Gtk.Menu()
        for texto, fn in (
            (tr("Mencionarlo al agente (@archivo)"), lambda *_: self._mencionar()),
            (tr("Copiar la ruta"), lambda *_: self._copiar_ruta()),
            (tr("Abrir con su programa"), lambda *_: self.abrir_afuera()),
        ):
            item = Gtk.MenuItem(label=texto)
            item.connect("activate", fn)
            menu.append(item)
        menu.show_all()
        mas = Gtk.MenuButton(
            popup=menu,
            relief=Gtk.ReliefStyle.NONE,
            tooltip_text=tr("Mencionarlo al agente, copiar la ruta, abrirlo con su programa"),
            image=Gtk.Image.new_from_icon_name("view-more-symbolic", Gtk.IconSize.MENU),
        )
        cerrar = Gtk.Button.new_from_icon_name("window-close-symbolic", Gtk.IconSize.MENU)
        cerrar.set_relief(Gtk.ReliefStyle.NONE)
        cerrar.set_tooltip_text(tr("Cerrar el visor"))
        cerrar.connect("clicked", lambda *_: self.cerrar())
        cabecera.pack_start(mas, False, False, 0)
        cabecera.pack_start(cerrar, False, False, 0)
        self.caja.pack_start(cabecera, False, False, 0)

        self.pila = Gtk.Stack()
        # Código: los números de línea y el texto, uno al lado del otro y con el mismo desplazamiento
        self.numeros = Gtk.TextView(editable=False, cursor_visible=False, monospace=True, right_margin=8, left_margin=8)
        self.numeros.get_style_context().add_class("numeros")
        self.texto = Gtk.TextView(editable=False, monospace=True, left_margin=10, wrap_mode=Gtk.WrapMode.NONE)
        fila = Gtk.Box()
        fila.pack_start(self.numeros, False, False, 0)
        fila.pack_start(self.texto, True, True, 0)
        self.desliza = Gtk.ScrolledWindow()
        self.desliza.add(fila)
        self.pila.add_named(self.desliza, "codigo")
        buf = self.texto.get_buffer()
        for estilo, color in codigo.ESTILOS.items():
            etiqueta_color(
                buf, estilo, foreground=color, style=Pango.Style.ITALIC if estilo == "comentario" else Pango.Style.NORMAL
            )
        etiqueta_color(self.numeros.get_buffer(), "tenue", foreground="#7f849c")
        etiqueta_color(self.numeros.get_buffer(), "buscada", foreground="#a78bfa", weight=Pango.Weight.BOLD)
        etiqueta_color(buf, "buscada", paragraph_background="#3a3358")
        # Imagen
        self.imagen = Gtk.Image()
        desliza_img = Gtk.ScrolledWindow()
        desliza_img.add(self.imagen)
        self.pila.add_named(desliza_img, "imagen")
        # Lo que no se muestra acá
        aviso = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, valign=Gtk.Align.CENTER)
        self.aviso = Gtk.Label(justify=Gtk.Justification.CENTER, wrap=True)
        self.aviso.get_style_context().add_class("vacio")
        self.b_afuera = Gtk.Button(label=tr("Abrir con su programa"), halign=Gtk.Align.CENTER)
        self.b_afuera.get_style_context().add_class("suggested-action")
        self.b_afuera.connect("clicked", lambda *_: self.abrir_afuera())
        aviso.pack_start(self.aviso, False, False, 0)
        aviso.pack_start(self.b_afuera, False, False, 0)
        self.pila.add_named(aviso, "aviso")
        self.caja.pack_start(self.pila, True, True, 0)
        # La caja no se muestra con show_all() de la ventana (no_show_all): se muestra su contenido acá y la caja
        # al abrir un archivo (show_all() sobre una caja así no hace nada)
        self.cabecera.show_all()
        self.pila.show_all()
        self.aplicar_tema()

    # --- abrir y cerrar ---
    def abrir(self, ruta, linea=None):
        """Muestra el archivo (lo deja visible al costado de las terminales). linea: la marca y va hasta ella."""
        self.ruta, self.linea = str(ruta), linea
        self.tipo = codigo.tipo(self.ruta)
        self.mtime = self._mtime()
        rel = self.relativa()
        carpeta, nombre = os.path.split(rel)
        self.nombre.set_markup(
            f"<b>{GLib.markup_escape_text(nombre)}</b>"
            + (f"  <small>{GLib.markup_escape_text(carpeta)}</small>" if carpeta else "")
        )
        self.nombre.set_tooltip_text(bonita(self.ruta))
        pixbuf = icono_material(nombre)
        if pixbuf:
            self.icono.set_from_gicon(pixbuf, Gtk.IconSize.MENU)
        else:
            self.icono.set_from_icon_name("text-x-generic-symbolic", Gtk.IconSize.MENU)
        markdown = self.tipo == "markdown" and WebKit2 is not None
        self.b_codigo.set_visible(markdown)
        self.b_codigo.set_active(bool(linea))  # un Markdown abre con formato, salvo que busques una línea
        self.p.mostrar_visor(True)
        self._mostrar()
        if not getattr(self, "_vigilando", False):
            self._vigilando = True
            GLib.timeout_add_seconds(1, self._vigilar)
        self.app.sesion_cambiada()

    def cerrar(self):
        self.ruta = None
        self.generacion += 1
        self.p.mostrar_visor(False)
        self.app.sesion_cambiada()

    def relativa(self):
        if not self.ruta:
            return ""
        rel = os.path.relpath(self.ruta, self.p.ruta)
        return self.ruta if rel.startswith("..") else rel

    def _mtime(self):
        try:
            return os.stat(self.ruta).st_mtime
        except (OSError, TypeError):
            return None

    def _vigilar(self):
        """Cada segundo: si el archivo cambió (lo editó el agente), se vuelve a mostrar en el mismo lugar."""
        if not self.ruta or self.p.app.saliendo:
            self._vigilando = False
            return False
        mtime = self._mtime()
        if mtime != self.mtime and self.caja.get_mapped():
            self.mtime = mtime
            self.tipo = codigo.tipo(self.ruta)
            self._mostrar(conservar=True)
        return True

    # --- mostrar ---
    def _mostrar(self, conservar=False):
        if not self.ruta:
            return
        if self.tipo == "imagen":
            return self._mostrar_imagen()
        if self.tipo in ("binario", "grande", "especial", "sin_permiso", "falta"):
            if self.tipo == "grande":
                texto = tr("Es muy grande para mostrarlo acá ({getsize} MB).", getsize=os.path.getsize(self.ruta) // 1_000_000)
            elif self.tipo == "binario":
                texto = tr("Es un archivo binario: no se puede mostrar acá.")
            elif self.tipo == "especial":
                texto = tr("No es un archivo común (es una tubería, un dispositivo o algo así): no se puede mostrar acá.")
            elif self.tipo == "sin_permiso":
                texto = tr("No tienes permiso para leerlo.")
            else:
                texto = tr("Ya no está: lo borraron o lo movieron.")
            self.aviso.set_text(texto)
            self.b_afuera.set_visible(self.tipo in ("binario", "grande"))  # una tubería o algo que ya no está, no
            self.info.set_text("")
            self.pila.set_visible_child_name("aviso")
            return
        if self.tipo == "markdown" and WebKit2 is not None and not self.b_codigo.get_active():
            return self._mostrar_markdown()
        self._mostrar_codigo(conservar)

    def _mostrar_codigo(self, conservar):
        self.pila.set_visible_child_name("codigo")
        if conservar:
            self.linea = None  # el archivo cambió: te quedas donde estabas, y esa línea ya puede ser otra
        posicion = self.desliza.get_vadjustment().get_value() if conservar else 0
        try:
            texto, self.codificacion = leer_para_mostrar(self.ruta)
        except OSError as e:
            self.tipo = "sin_permiso" if isinstance(e, PermissionError) else "falta"
            return self._mostrar()
        self.generacion += 1
        generacion, nombre = self.generacion, os.path.basename(self.ruta)
        lineas = texto.count("\n") + (0 if texto.endswith("\n") or not texto else 1)
        self.numeros.get_buffer().set_text("")
        buf = self.numeros.get_buffer()
        buf.insert_with_tags_by_name(buf.get_start_iter(), "\n".join(str(i) for i in range(1, lineas + 1)), "tenue")
        self.texto.get_buffer().set_text(texto)  # primero sin colores: se ve enseguida
        self.info.set_text(self._info(lineas))
        self._ubicar(posicion)

        def colorear():  # en un hilo: un archivo grande tarda
            lenguaje, partes = codigo.partes(texto, nombre)
            GLib.idle_add(self._poner_colores, generacion, lenguaje, partes, lineas, posicion)

        threading.Thread(target=colorear, daemon=True).start()

    def _info(self, lineas, lenguaje=None):
        """«12 líneas · Python», y la codificación si no es UTF-8 (para que sepas por qué se ve así)."""
        partes = [plural(lineas, "línea"), lenguaje, None if self.codificacion == "UTF-8" else self.codificacion]
        return " · ".join(p for p in partes if p)

    def _poner_colores(self, generacion, lenguaje, partes, lineas, posicion):
        if generacion != self.generacion or not any(estilo for estilo, _ in partes):
            if generacion == self.generacion and lenguaje:
                self.info.set_text(self._info(lineas, lenguaje))
            return False
        buf = self.texto.get_buffer()
        buf.set_text("")
        fin = buf.get_end_iter()
        for estilo, fragmento in partes:
            if estilo:
                buf.insert_with_tags_by_name(fin, fragmento, estilo)
            else:
                buf.insert(fin, fragmento)
        self.info.set_text(self._info(lineas, lenguaje))
        self._ubicar(posicion)
        return False

    def _ubicar(self, posicion):
        """Después de poner el texto: va a la línea buscada, si hay una, o a donde estabas."""
        if not self.linea:
            GLib.idle_add(lambda: self.desliza.get_vadjustment().set_value(posicion) and False)
            return
        generacion, i = self.generacion, min(self.linea, self.texto.get_buffer().get_line_count()) - 1
        for vista in (self.texto, self.numeros):
            buf = vista.get_buffer()
            ini, fin = buf.get_iter_at_line(i), buf.get_iter_at_line(i)
            fin.forward_line()
            buf.apply_tag_by_name("buscada", ini, fin)

        def ir():
            if generacion == self.generacion and self.linea:
                y, alto = self.texto.get_line_yrange(self.texto.get_buffer().get_iter_at_line(i))
                ajuste = self.desliza.get_vadjustment()
                ajuste.set_value(y - (ajuste.get_page_size() - alto) / 3)
            return False

        GLib.idle_add(ir)
        GLib.timeout_add(150, ir)  # GTK mide los renglones de a poco: en un archivo largo, el alto se sabe un rato después

    def _mostrar_imagen(self):
        ancho = max(200, self.pila.get_allocated_width() - 24)
        try:
            original = GdkPixbuf.Pixbuf.get_file_info(self.ruta)
            w, h = original[1], original[2]
            pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(self.ruta, min(w, ancho) if w else ancho, -1, True)
        except (GLib.Error, TypeError):
            self.tipo = "binario"
            return self._mostrar()
        self.imagen.set_from_pixbuf(pixbuf)
        self.info.set_text(f"{w} × {h}" if w else "")
        self.pila.set_visible_child_name("imagen")

    def _mostrar_markdown(self):
        if self.web is None:
            self._crear_web()
        try:
            texto, self.codificacion = leer_para_mostrar(self.ruta)
        except OSError as e:
            self.tipo = "sin_permiso" if isinstance(e, PermissionError) else "falta"
            return self._mostrar()
        rel = self.relativa()
        cuerpo = Markdown(_Carpeta(self.p.ruta), rel).documento(texto)
        mono = Pango.FontDescription.from_string(self.app.fuente).get_family() or "monospace"
        estilo = tono_css(CSS_NOTA.replace("MONO", mono).replace("--fondo:#1b1b22", "--fondo:" + TEMAS[TEMA["actual"]]["notas"]))
        csp = politica_nota(secrets.token_urlsafe(8), OPCIONES["imagenes_remotas"])  # sin scripts: nadie tiene el nonce
        pagina = (
            f'<!doctype html><html data-modo="{MODO["actual"]}"><head><meta charset="utf-8">'
            f'<meta http-equiv="Content-Security-Policy" content="{csp}"><style>{estilo}</style></head>'
            f"<body><article>{cuerpo}</article></body></html>"
        )
        self.uri_doc = Path(self.ruta).as_uri()
        self.web.load_html(pagina, self.uri_doc)
        self.info.set_text("Markdown" if self.codificacion == "UTF-8" else f"Markdown · {self.codificacion}")
        self.pila.set_visible_child_name("web")

    def _crear_web(self):
        self.web = WebKit2.WebView()
        ajustes = self.web.get_settings()
        ajustes.set_enable_javascript(False)  # una página fija: no hace falta, y así nada de un repo ajeno corre
        ajustes.set_allow_file_access_from_file_urls(False)
        ajustes.set_enable_developer_extras(False)
        color = Gdk.RGBA()
        color.parse(color_notas())
        self.web.set_background_color(color)
        self.web.connect("decide-policy", self._politica)
        self.web.connect("context-menu", lambda *_: False)
        self.pila.add_named(self.web, "web")
        self.web.show()

    def _politica(self, web, decision, tipo):
        if tipo not in (WebKit2.PolicyDecisionType.NAVIGATION_ACTION, WebKit2.PolicyDecisionType.NEW_WINDOW_ACTION):
            return False
        uri = decision.get_navigation_action().get_request().get_uri()
        if uri.split("#")[0] == getattr(self, "uri_doc", None):
            return False  # la propia página o uno de sus títulos
        decision.ignore()
        accion = decision.get_navigation_action()
        if (
            accion.get_navigation_type() == WebKit2.NavigationType.LINK_CLICKED
            or tipo != WebKit2.PolicyDecisionType.NAVIGATION_ACTION
        ):
            GLib.idle_add(lambda: self._seguir(uri) and False)
        return True

    def _seguir(self, uri):
        """Un enlace del Markdown: otro archivo del proyecto se abre acá; lo de afuera, con cuidado (abrir_enlace)."""
        if uri.startswith("orq:nota?"):
            rel = parse_qs(urlparse(uri).query).get("r", [""])[0]
            destino = os.path.realpath(os.path.join(self.p.ruta, rel))
            if destino.startswith(os.path.realpath(self.p.ruta) + os.sep) and os.path.isfile(destino):
                return self.abrir(destino)
            return None
        if uri.startswith("file:"):
            destino = os.path.realpath(Gio.File.new_for_uri(uri.split("#")[0]).get_path() or "")
            if destino.startswith(os.path.realpath(self.p.ruta) + os.sep) and codigo.tipo(destino) in (
                "texto",
                "markdown",
                "imagen",
            ):
                return self.abrir(destino)
        return self.app.abrir_enlace(uri)

    # --- acciones ---
    def abrir_afuera(self):
        if self.ruta:
            self.app.abrir_enlace(Path(self.ruta).as_uri())

    def _copiar_ruta(self):
        if self.ruta:
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(self.relativa(), -1)

    def _mencionar(self):
        if self.ruta:
            self.app.explorador.mencionar(self.relativa())

    def aplicar_tema(self):
        """La letra de las terminales; el fondo, el de las notas del tema (los colores del código siguen solos)."""
        fuente = Pango.FontDescription.from_string(self.app.fuente)
        familia = fuente.get_family() or "monospace"
        tam = max(9, fuente.get_size() // Pango.SCALE) if fuente.get_size() else 11
        fondo = TEMAS[TEMA["actual"]]["notas"]
        css = f'textview {{ font-family: "{familia}"; font-size: {tam}pt; }} textview text {{ background-color: {fondo}; }}'
        pintar(self.texto, css)
        pintar(self.numeros, css)
        if self.web:
            color = Gdk.RGBA()
            color.parse(color_notas())
            self.web.set_background_color(color)
        if self.ruta and self.tipo == "markdown" and not self.b_codigo.get_active():
            self._mostrar()
