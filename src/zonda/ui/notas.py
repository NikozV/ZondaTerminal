"""La vista del Vault: leer y editar las notas de Obsidian."""

import json
import logging
import os
import re
import secrets
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlencode

import zonda.ui.atajos as atajos
from zonda.agentes import nombre_agente
from zonda.archivos import NoEsUtf8, es_utf8, escribir_texto, leer_texto
from zonda.colores import MODO, TEMA, TEMAS, color_notas, tono, tono_css
from zonda.config import OPCIONES, leer_json
from zonda.idioma import segun, tr
from zonda.notas.boveda import Boveda, Indice
from zonda.notas.markdown import CSS_NOTA, JS_NOTA, Markdown, politica_nota
from zonda.notas.obsidian import CACHE, bibliotecas_obsidian, vaults_obsidian
from zonda.notas.texto import (
    EXT_IMAGEN,
    RE_CERCADO,
    RE_ITEM,
    RE_TAG,
    RE_TITULO,
    RE_VALLA,
    _attr,
    _esc,
    _sangria,
    _slug,
    enlace_en,
    momento,
    reescribir_enlaces,
    url_md,
)
from zonda.plataforma import teclas
from zonda.textos import URL, bonita, plural
from zonda.ui.elegir import elegir_carpeta
from zonda.ui.gtk import Gdk, Gio, GLib, Gtk, Pango, WebKit2, primario
from zonda.ui.iconos import icono_archivo, icono_material, imagen_archivo
from zonda.ui.tema import etiqueta_color, pintar, tematizar

log = logging.getLogger(__name__)


class Notas:
    """La vista de Notas: tu vault de Obsidian para leer y editar, en lugar de las terminales o al costado."""

    def __init__(self, app):
        self.app = app
        self.boveda = None
        self.vault_guardado = None
        self.mano_editor = False  # el puntero es una manito: está sobre un enlace con Ctrl (⌘) apretado
        self.rel = None  # archivo abierto (relativo al vault)
        self.disco = None  # (mtime, texto) de la nota tal como está en el disco
        self.editando = False
        self.sucio = False  # hay cambios del editor que todavía no se escribieron
        self.cargando = False
        self.sincronizando = False
        self.aceptando = False
        self.historial, self.adelante = [], []
        self.posiciones = {}  # nota → hasta dónde la leíste (fracción del scroll)
        self.frac = 0.0
        self.llevando = None  # la parte de la nota a la que está yendo el editor (_llevar_editor)
        self.seleccion = ""
        self.ultimo_md = None
        self.recientes = []
        self.expandidas = set()
        self.filas = {}  # ruta → camino en el árbol
        self.pila_deshacer, self.pila_rehacer = [], []
        self.aplicando = False
        self.t_guardar = self.t_resaltar = self.t_buscar = None
        self.gen_busqueda = 0
        self.escaneando = False
        self.preparado = False
        self.libs = {}
        self.web = None
        self.uri_doc = None
        self.resaltar_al_cargar = None
        self.modo, self.modo_previo = "oculto", "completo"
        self.arbol_en = {"completo": True, "costado": False}
        self.ancho_arbol = 260
        self.pos_costado = None
        self.pendiente = None  # nota que se abre cuando termina de leer el vault
        self.editar_al_abrir = False
        self._crear_widgets()

    # --- widgets ---
    @staticmethod
    def _icono(nombre, ayuda, al_clic):
        b = Gtk.Button.new_from_icon_name(nombre, Gtk.IconSize.BUTTON)
        b.set_tooltip_text(ayuda)
        b.set_relief(Gtk.ReliefStyle.NONE)
        b.connect("clicked", al_clic)
        return b

    def _crear_widgets(self):
        self.caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.caja.get_style_context().add_class("notas")
        self.caja.set_no_show_all(True)

        barra = Gtk.Box(spacing=4)
        barra.get_style_context().add_class("barra-proyecto")
        self.btn_arbol = Gtk.ToggleButton(
            image=Gtk.Image.new_from_icon_name("view-list-symbolic", Gtk.IconSize.BUTTON),
            active=True,
            tooltip_text=tr("Mostrar u ocultar la lista de notas"),
        )
        self.btn_arbol.connect("toggled", lambda b: self._poner_arbol(b.get_active()))
        self.btn_atras = self._icono("go-previous-symbolic", teclas(tr("Atrás (Alt+←)")), lambda *_: self.navegar(-1))
        self.btn_adelante = self._icono("go-next-symbolic", teclas(tr("Adelante (Alt+→)")), lambda *_: self.navegar(1))
        self.lbl_ruta = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.START, margin_start=6)
        self.lbl_estado = Gtk.Label(margin_end=4)
        self.lbl_estado.get_style_context().add_class("info-git")
        modos = Gtk.Box()
        modos.get_style_context().add_class("linked")
        self.btn_leer = Gtk.RadioButton.new_with_label_from_widget(None, tr("Leer"))
        self.btn_editar = Gtk.RadioButton.new_with_label_from_widget(self.btn_leer, tr("Editar"))
        for b, ayuda in (
            (self.btn_leer, teclas(tr("Ver la nota con formato (Ctrl+E)"))),
            (self.btn_editar, teclas(tr("Editar el texto (Ctrl+E). Se guarda solo."))),
        ):
            b.set_mode(False)
            b.set_tooltip_text(ayuda)
            modos.pack_start(b, False, False, 0)
        self.btn_editar.connect("toggled", lambda b: self.sincronizando or self.poner_edicion(b.get_active()))
        tematizar(self.btn_leer, "view-reveal-symbolic")
        tematizar(self.btn_editar, "document-edit-symbolic")
        self.btn_claude = Gtk.Button(
            label=tr("✨ Al agente"),
            tooltip_text=tr("Pasarle esta nota (o lo que marcaste) a un agente abierto (Claude, Codex, Gemini u OpenCode)"),
        )
        self.btn_claude.connect("clicked", self._menu_agente)
        self.btn_nueva = Gtk.Button(label=tr("+ Nota"), tooltip_text=teclas(tr("Nueva nota (Ctrl+N)")))
        self.btn_nueva.connect("clicked", lambda *_: self.dialogo_nueva())
        tematizar(self.btn_claude, glifo="✨")
        tematizar(self.btn_nueva, "document-new-symbolic")
        self.btn_mas = Gtk.Button(
            image=Gtk.Image.new_from_icon_name("view-more-symbolic", Gtk.IconSize.BUTTON), tooltip_text=tr("Más opciones")
        )
        self.btn_mas.connect("clicked", self._menu_mas)
        self.btn_esquema = self._icono("view-list-bullet-symbolic", tr("Esquema: los títulos de la nota"), self._mostrar_esquema)
        self.btn_buscar_nota = self._icono(
            "edit-find-symbolic", teclas(tr("Buscar en esta nota (Ctrl+F)")), lambda *_: self.abrir_busqueda_nota()
        )
        self.btn_costado = Gtk.ToggleButton(
            image=Gtk.Image.new_from_icon_name("view-dual-symbolic", Gtk.IconSize.BUTTON),
            tooltip_text=tr("Notas al costado de las terminales, o en toda la ventana"),
        )
        self.btn_costado.connect(
            "toggled",
            lambda b: self.sincronizando or self.modo == "oculto" or self.poner_modo("costado" if b.get_active() else "completo"),
        )
        cerrar = self._icono(
            "window-close-symbolic", teclas(tr("Volver a las terminales (Ctrl+Shift+M)")), lambda *_: self.poner_modo("oculto")
        )
        for w in (self.btn_arbol, self.btn_atras, self.btn_adelante):
            barra.pack_start(w, False, False, 0)
        barra.pack_start(self.lbl_ruta, True, True, 0)
        for w in (
            cerrar,
            self.btn_costado,
            self.btn_mas,
            self.btn_nueva,
            self.btn_claude,
            modos,
            self.btn_buscar_nota,
            self.btn_esquema,
            self.lbl_estado,
        ):
            barra.pack_end(w, False, False, 0)
        self.caja.pack_start(barra, False, False, 0)
        # Angosta (al costado de las terminales): los botones se achican para que se vea el nombre de la nota
        self.compacta = False
        self.caja.connect("size-allocate", lambda w, a: self._ajustar_barra(a.width))

        # Izquierda: buscador + árbol del vault (o resultados de la búsqueda)
        self.lateral = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.lateral.get_style_context().add_class("lateral-notas")
        self.lateral.set_size_request(170, -1)
        self.buscar = Gtk.SearchEntry(placeholder_text=tr("Buscar notas…  (#etiqueta)"), margin=6)
        self.buscar.connect("search-changed", self._al_buscar)
        self.buscar.connect("activate", lambda *_: self._abrir_resultado())
        self.buscar.connect("stop-search", lambda e: e.set_text(""))
        self.buscar.connect("key-press-event", self._tecla_buscar)
        self.lado = Gtk.Stack(hhomogeneous=False)
        self.modelo = Gtk.TreeStore(Gio.Icon, str, str, bool)  # icono, nombre (markup), ruta relativa, es carpeta
        self.arbol = Gtk.TreeView(model=self.modelo, headers_visible=False, enable_search=False)
        columna = Gtk.TreeViewColumn()
        icono = Gtk.CellRendererPixbuf()
        texto = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END)
        columna.pack_start(icono, False)
        columna.pack_start(texto, True)
        columna.add_attribute(icono, "gicon", 0)
        columna.add_attribute(texto, "markup", 1)
        self.arbol.append_column(columna)
        self.arbol.connect("button-press-event", self._click_arbol)
        self.arbol.connect("row-activated", self._fila_activada)
        self.arbol.connect("row-expanded", lambda a, it, p: self._abrir_carpeta(it, True))
        self.arbol.connect("row-collapsed", lambda a, it, p: self._abrir_carpeta(it, False))
        scroll = Gtk.ScrolledWindow()
        scroll.add(self.arbol)
        self.lado.add_named(scroll, "arbol")
        self.resultados = Gtk.ListBox(activate_on_single_click=True)
        self.resultados.connect("row-activated", lambda lista, fila: self._abrir_resultado(fila))
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.add(self.resultados)
        self.lado.add_named(scroll, "resultados")
        self.lbl_cuenta = Gtk.Label(xalign=0, margin=6, ellipsize=Pango.EllipsizeMode.END)
        self.lbl_cuenta.get_style_context().add_class("info-git")
        self.lateral.pack_start(self.buscar, False, False, 0)
        self.lateral.pack_start(self.lado, True, True, 0)
        self.lateral.pack_start(self.lbl_cuenta, False, False, 0)

        # Derecha: la nota (con formato o en el editor). Sin animación: si la ventana no está a la vista
        # (Wayland no le da cuadros), una transición queda a medias y la nota se ve en blanco.
        self.vistas = Gtk.Stack(hhomogeneous=False)
        vacio = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, valign=Gtk.Align.CENTER, halign=Gtk.Align.CENTER)
        self.lbl_vacio = Gtk.Label(justify=Gtk.Justification.CENTER, wrap=True)
        self.lbl_vacio.get_style_context().add_class("vacio")
        self.btn_elegir_vault = Gtk.Button(label=tr("Elegir la carpeta de notas…"))
        self.btn_elegir_vault.connect("clicked", lambda *_: self.elegir_vault())
        self.btn_elegir_vault.set_no_show_all(True)
        vacio.pack_start(self.lbl_vacio, False, False, 0)
        vacio.pack_start(self.btn_elegir_vault, False, False, 0)
        self.vistas.add_named(vacio, "vacio")
        self.zona_leer = Gtk.Box()  # el visor web se crea la primera vez que hace falta
        self.vistas.add_named(self.zona_leer, "leer")
        self.texto = Gtk.TextView(
            wrap_mode=Gtk.WrapMode.WORD_CHAR,
            left_margin=34,
            right_margin=34,
            top_margin=22,
            bottom_margin=80,
            pixels_below_lines=3,
        )
        self.texto.get_style_context().add_class("editor-nota")
        self.scroll_editor = Gtk.ScrolledWindow()
        self.scroll_editor.add(self.texto)
        self.vistas.add_named(self.scroll_editor, "editar")

        self.division = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        self.division.pack1(self.lateral, False, False)
        self.barra_buscar = Gtk.Box(spacing=4)
        self.barra_buscar.get_style_context().add_class("barra-busqueda")
        self.barra_buscar.set_no_show_all(True)
        self.e_buscar_nota = Gtk.SearchEntry(placeholder_text=tr("Buscar en esta nota"), width_chars=26)
        self.e_buscar_nota.connect("search-changed", lambda e: self._buscar_en_nota(0))
        self.e_buscar_nota.connect("activate", lambda e: self._buscar_en_nota(1))
        self.e_buscar_nota.connect("stop-search", lambda e: self.cerrar_busqueda_nota())
        self.e_buscar_nota.connect("key-press-event", self._tecla_buscar_nota)
        self.lbl_buscar_nota = Gtk.Label(margin_start=4)
        self.lbl_buscar_nota.get_style_context().add_class("info-git")
        self.barra_buscar.pack_start(self.e_buscar_nota, False, False, 0)
        self.barra_buscar.pack_start(
            self._icono("go-up-symbolic", tr("Anterior (Shift+Enter)"), lambda *_: self._buscar_en_nota(-1)), False, False, 0
        )
        self.barra_buscar.pack_start(
            self._icono("go-down-symbolic", tr("Siguiente (Enter)"), lambda *_: self._buscar_en_nota(1)), False, False, 0
        )
        self.barra_buscar.pack_start(self.lbl_buscar_nota, False, False, 0)
        self.barra_buscar.pack_end(
            self._icono("window-close-symbolic", tr("Cerrar (Esc)"), lambda *_: self.cerrar_busqueda_nota()), False, False, 0
        )
        derecha = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        derecha.pack_start(self.barra_buscar, False, False, 0)
        derecha.pack_start(self.vistas, True, True, 0)
        self.division.pack2(derecha, True, False)
        self.caja.pack_start(self.division, True, True, 0)
        self._preparar_editor()

    def _ajustar_barra(self, ancho):
        compacta = ancho < 780 if not self.compacta else ancho < 840  # con margen, para que no titile
        if compacta != self.compacta:
            self.compacta = compacta
            GLib.idle_add(self._poner_barra_compacta, compacta)

    def _poner_barra_compacta(self, compacta):
        self.lbl_estado.set_visible(not compacta)
        if TEMA["actual"] == "brisa":
            return False  # en Brisa ya son íconos
        self.btn_claude.set_label("✨" if compacta else tr("✨ Al agente"))
        self.btn_nueva.set_label("+" if compacta else tr("+ Nota"))
        self.lbl_estado.set_visible(not compacta)
        return False

    def aplicar_tema(self):
        if self.boveda and getattr(self.boveda, "i", None) and getattr(self, "modo_iconos", MODO["actual"]) != MODO["actual"]:
            self._llenar_arbol()
        # pintar() ya pasa los colores por el modo: va el del tema tal cual (con el ya pasado, en claro se invertía)
        pintar(self.texto, self.css_editor.replace("FONDO", TEMAS[TEMA["actual"]]["notas"]))
        if self.web:
            color = Gdk.RGBA()
            color.parse(color_notas())
            self.web.set_background_color(color)
            if self.rel and not self.editando and self.disco:
                self.render(frac=self.frac)
        self._poner_barra_compacta(self.compacta)

    def _preparar_editor(self):
        fuente = Pango.FontDescription.from_string(self.app.fuente)
        familia = fuente.get_family() or "Monospace"
        tam = max(9, fuente.get_size() // Pango.SCALE) if fuente.get_size() else 11
        self.css_editor = (
            f'textview {{ font-family: "{familia}"; font-size: {tam}pt; }} '
            "textview text { background-color: FONDO; color: #dcdde3; caret-color: #a48cf7; }"
        )
        pintar(self.texto, self.css_editor.replace("FONDO", TEMAS[TEMA["actual"]]["notas"]))
        buf = self.texto.get_buffer()
        for nivel, escala in zip(range(1, 7), (1.45, 1.28, 1.15, 1.06, 1.0, 1.0), strict=False):
            etiqueta_color(buf, f"h{nivel}", weight=Pango.Weight.BOLD, scale=escala, foreground="#f3f3f8")
        buf.create_tag("negrita", weight=Pango.Weight.BOLD)
        buf.create_tag("cursiva", style=Pango.Style.ITALIC)
        buf.create_tag("tachado", strikethrough=True)
        etiqueta_color(buf, "resaltado", background="#4a3f1e")
        etiqueta_color(buf, "codigo", foreground="#f5c2e7", background="#24252e")
        etiqueta_color(buf, "bloque", foreground="#c6c8d1", paragraph_background="#202129")
        etiqueta_color(buf, "enlace", foreground="#a48cf7")
        etiqueta_color(buf, "url", foreground="#8ab4f8", underline=Pango.Underline.SINGLE)
        etiqueta_color(buf, "etiqueta", foreground="#a48cf7")
        etiqueta_color(buf, "marca", foreground="#a48cf7", weight=Pango.Weight.BOLD)
        etiqueta_color(buf, "cita", foreground="#b8bac4", style=Pango.Style.ITALIC)
        etiqueta_color(buf, "hecha", foreground="#7c7f8c", strikethrough=True)
        etiqueta_color(buf, "tenue", foreground="#7c7f8c")
        etiqueta_color(buf, "encontrado", background="#6b5414")
        buf.connect("changed", self._al_cambiar)
        buf.connect("insert-text", self._al_insertar)
        buf.connect("delete-range", self._al_borrar)
        for evento in ("key-press-event", "button-press-event", "scroll-event"):  # si tocas algo, ya no te mueve
            self.texto.connect(evento, self._soltar_editor)
        self.texto.connect("key-press-event", self._tecla_editor)
        self.texto.connect("button-press-event", self._clic_editor)
        self.texto.connect("motion-notify-event", self._mouse_editor)
        self.texto.set_has_tooltip(True)
        self.texto.connect("query-tooltip", self._ayuda_editor)
        # Al escribir [[ aparece una lista de notas para enlazar
        self.pop_enlace = Gtk.Popover(relative_to=self.texto, modal=False, position=Gtk.PositionType.BOTTOM)
        self.lista_enlace = Gtk.ListBox(selection_mode=Gtk.SelectionMode.BROWSE, can_focus=False)
        self.lista_enlace.connect("row-activated", lambda lista, fila: self._aceptar_enlace(fila.rel))
        self.pop_enlace.add(self.lista_enlace)

    def _asegurar_web(self):
        """El visor de notas (WebKit). Se crea recién cuando hace falta."""
        if self.web or not WebKit2:
            return self.web
        contexto = WebKit2.WebContext.get_default()
        try:
            contexto.set_cache_model(WebKit2.CacheModel.DOCUMENT_VIEWER)
            if contexto.get_sandbox_enabled():
                for ruta in (self.boveda.raiz if self.boveda else None, str(CACHE)):
                    if ruta:
                        contexto.add_path_to_sandbox(ruta, True)
        except (AttributeError, GLib.Error):
            pass
        self.ucm = WebKit2.UserContentManager()
        self.ucm.connect("script-message-received::orq", self._mensaje_web)
        self.ucm.register_script_message_handler("orq")
        self.web = WebKit2.WebView.new_with_user_content_manager(self.ucm)
        ajustes = self.web.get_settings()
        # Solo corre lo nuestro: el HTML de las notas se limpia antes y la página lleva una política (CSP) que no deja
        # correr otros scripts ni conectarse a nada. Las imágenes y bibliotecas locales cargan igual sin acceso a
        # archivos desde JavaScript: así un script colado tampoco podría leer tus archivos.
        ajustes.set_enable_javascript(True)
        ajustes.set_allow_file_access_from_file_urls(False)
        ajustes.set_allow_universal_access_from_file_urls(False)
        ajustes.set_enable_developer_extras(False)
        ajustes.set_enable_write_console_messages_to_stdout(False)
        fondo = Gdk.RGBA()
        fondo.parse(color_notas())
        self.web.set_background_color(fondo)
        self.web.connect("decide-policy", self._politica)
        self.web.connect("context-menu", self._menu_web)
        self.web.connect("load-changed", self._al_cargar)
        self.web.connect("button-press-event", self._botones_raton)
        self.zona_leer.pack_start(self.web, True, True, 0)
        self.web.show()
        return self.web

    # --- mostrar / ocultar ---
    def poner_modo(self, modo):
        """oculto: solo terminales · completo: las notas ocupan todo · costado: notas al lado de las terminales."""
        if modo == self.modo:
            return
        if self.modo == "costado":
            self.pos_costado = self.app.principal.get_position()
        if modo == "oculto":
            self.guardar_nota()
            self.pop_enlace.hide()
            self.caja.hide()
            self.app.cuerpo.show()
            self.modo = modo
        else:
            self.modo = self.modo_previo = modo
            self._preparar()
            self.caja.show()
            self.app.cuerpo.set_visible(modo == "costado")
            if modo == "costado":
                ancho = self.app.principal.get_allocated_width()
                self.app.principal.set_position(self.pos_costado or max(300, int(ancho * 0.55)))
            self._aplicar_arbol()
        self.sincronizando = True
        self.app.boton_notas.set_active(modo != "oculto")
        self.btn_costado.set_active(modo == "costado")
        self.sincronizando = False
        self.app.sesion_cambiada()

    def alternar(self):
        if self.modo != "oculto":
            return self.poner_modo("oculto")
        self.poner_modo(self.modo_previo)
        self.enfocar()

    def ir_a(self, rel):
        """Muestra esa nota, aunque el Vault esté oculto o todavía no se haya leído."""
        if not self.preparado:
            self.pendiente, self.editar_al_abrir = rel, False
        if self.modo == "oculto":
            self.poner_modo(self.modo_previo)
        if self.boveda and self.filas:
            self.abrir(rel)
        else:
            self.pendiente = rel  # se abre cuando termina de leer el vault
        self.enfocar()

    def enfocar(self):
        if self.editando:
            self.texto.grab_focus()
        elif self.rel and self.web:
            self.web.grab_focus()
        else:
            self.enfocar_busqueda()

    def enfocar_busqueda(self):
        if not self.lateral.get_visible():
            self.btn_arbol.set_active(True)
        self.buscar.grab_focus()
        self.buscar.select_region(0, -1)

    def _poner_arbol(self, visible):
        if self.sincronizando:
            return
        if self.modo in self.arbol_en:
            self.arbol_en[self.modo] = visible
        self.lateral.set_visible(visible)
        self.app.sesion_cambiada()

    def _aplicar_arbol(self):
        visible = self.arbol_en.get(self.modo, True)
        self.sincronizando = True
        self.btn_arbol.set_active(visible)
        self.sincronizando = False
        self.lateral.set_visible(visible)

    def tiene_foco(self):
        foco = self.app.win.get_focus() if self.app.win else None
        return self.modo != "oculto" and foco is not None and (foco is self.caja or foco.is_ancestor(self.caja))

    def _preparar(self):
        """La primera vez que se muestran las notas: lee el vault y prepara Mermaid y Prism."""
        if self.preparado:
            return
        self.preparado = True
        self.caja.set_no_show_all(False)
        self.caja.show_all()
        self.division.set_position(self.ancho_arbol)
        threading.Thread(target=lambda: GLib.idle_add(self._libs_listas, bibliotecas_obsidian()), daemon=True).start()
        raiz = self.vault_guardado if self.vault_guardado and os.path.isdir(self.vault_guardado) else None
        raiz = raiz or next(iter(vaults_obsidian()), None)
        if raiz:
            self.usar_vault(raiz, abrir=self.pendiente)
        else:
            self._actualizar_cabecera()
            self._mostrar_vacio(
                tr("No encontré un vault de Obsidian.\nElige la carpeta donde tienes tus notas (.md)."), elegir=True
            )

    def _libs_listas(self, libs):
        self.libs = libs
        md = self.ultimo_md
        if self.rel and not self.editando and md and (md.usa_mermaid or md.usa_codigo):
            self.render(frac=self.frac)  # ahora sí con diagramas y colores
        return False

    # --- el vault ---
    def usar_vault(self, raiz, abrir=None):
        if not self.guardar_nota():
            return
        self.boveda = Boveda(raiz)
        self.vault_guardado = self.boveda.raiz
        self.rel = self.disco = None
        self.historial.clear()
        self.adelante.clear()
        self.modelo.clear()
        self.filas = {}
        self.pendiente = abrir
        self._actualizar_cabecera()
        self._mostrar_vacio(tr("Leyendo tus notas…"))
        self.lbl_cuenta.set_text(tr("Leyendo el vault…"))
        self.escanear()
        self.app.sesion_cambiada()

    def elegir_vault(self):
        if ruta := elegir_carpeta(tr("La carpeta de tus notas"), self.app.win, self.boveda and self.boveda.raiz):
            self.usar_vault(ruta)

    def escanear(self):
        if self.escaneando or not self.boveda:
            return
        self.escaneando = True
        boveda = self.boveda

        def trabajo():
            try:
                nuevo = boveda.escanear()
            except Exception:
                log.exception("no pude leer el vault %s", boveda.raiz)
                nuevo = None
            GLib.idle_add(self._escaneado, boveda, nuevo)

        threading.Thread(target=trabajo, daemon=True).start()

    def escanear_ya(self):
        """Lo mismo pero sin hilo: para justo después de crear o borrar una nota."""
        self.boveda.i = self.boveda.escanear()
        self._llenar_arbol()
        self._contar()

    def _escaneado(self, boveda, nuevo):
        self.escaneando = False
        if boveda is not self.boveda or nuevo is None:
            return False
        antes = boveda.i
        boveda.i = nuevo
        if nuevo.firma != antes.firma or not self.filas:
            self._llenar_arbol()
        self._contar()
        if self.pendiente:
            rel, self.pendiente = self.pendiente, None
            if os.path.exists(boveda.ruta(rel)):
                self.abrir(rel, historial=False)
                if self.editar_al_abrir and self.es_nota():
                    self.btn_editar.set_active(True)
            else:
                self._mostrar_vacio(tr("Elige una nota de la lista, o busca arriba."))
        elif not self.rel:
            self._mostrar_vacio(tr("Elige una nota de la lista, o busca arriba."))
        elif self.es_nota() and not self.editando and antes.entrantes.get(self.rel) != nuevo.entrantes.get(self.rel):
            self.render(frac=self.frac)  # cambió quién enlaza a esta nota
        self.editar_al_abrir = False
        return False

    def _contar(self):
        if self.boveda and not self.buscar.get_text().strip():
            self.lbl_cuenta.set_text(
                tr("{notas} en {vault}", notas=plural(len(self.boveda.i.notas), "nota"), vault=self.boveda.nombre)
            )

    def tic(self, segundos):
        """Cada segundo, desde la app: mira si la nota cambió afuera y, de vez en cuando, relee el vault."""
        if self.modo == "oculto" or not self.boveda:
            return
        if segundos % 2 == 0:
            self.vigilar()
        if segundos % 30 == 0:
            self.escanear()

    # --- el árbol ---
    def _abrir_carpeta(self, it, abierta):
        ruta = self.modelo[it][2]
        (self.expandidas.add if abierta else self.expandidas.discard)(ruta)
        icono = icono_material(os.path.basename(ruta), True, abierta)
        if icono:
            self.modelo[it][0] = icono

    def _llenar_arbol(self):
        self.modo_iconos = MODO["actual"]
        i = self.boveda.i
        expandidas = set(self.expandidas)
        self.modelo.clear()
        self.filas = {}
        hijos = {}
        for c in i.carpetas:
            hijos.setdefault(os.path.dirname(c), ([], []))[0].append(c)
        for r in list(i.notas) + i.otros:
            hijos.setdefault(os.path.dirname(r), ([], []))[1].append(r)

        def llenar(carpeta, padre):
            subcarpetas, archivos = hijos.get(carpeta, ([], []))
            for c in sorted(subcarpetas, key=lambda x: os.path.basename(x).lower()):
                icono = icono_material(os.path.basename(c), True) or Gio.ThemedIcon.new("folder-symbolic")
                it = self.modelo.append(padre, [icono, _esc(os.path.basename(c)), c, True])
                self.filas[c] = self.modelo.get_path(it).to_string()
                llenar(c, it)
            for r in sorted(archivos, key=lambda x: os.path.basename(x).lower()):
                nombre = os.path.basename(r)
                marca = _esc(nombre[:-3]) if r.lower().endswith(".md") else f'<span alpha="50%">{_esc(nombre)}</span>'
                icono = icono_material(nombre) or Gio.ThemedIcon.new(icono_archivo(r))
                it = self.modelo.append(padre, [icono, marca, r, False])
                self.filas[r] = self.modelo.get_path(it).to_string()

        llenar("", None)
        self.expandidas = expandidas

        def recorrer(it):
            while it:
                if self.modelo[it][3] and self.modelo[it][2] in expandidas:
                    self.arbol.expand_row(self.modelo.get_path(it), False)
                    recorrer(self.modelo.iter_children(it))
                it = self.modelo.iter_next(it)

        recorrer(self.modelo.get_iter_first())
        if self.rel:
            self._marcar_en_arbol(self.rel)

    def _marcar_en_arbol(self, rel):
        camino = self.filas.get(rel)
        if not camino:
            return
        tp = Gtk.TreePath.new_from_string(camino)
        if tp.get_depth() > 1:
            padre = tp.copy()
            padre.up()
            self.arbol.expand_to_path(padre)
        self.arbol.get_selection().select_path(tp)
        self.arbol.scroll_to_cell(tp, None, False, 0, 0)

    def _click_arbol(self, arbol, ev):
        if ev.type != Gdk.EventType.BUTTON_PRESS:
            return False
        hit = arbol.get_path_at_pos(int(ev.x), int(ev.y))
        if not hit:
            return False
        camino = hit[0]
        fila = self.modelo[self.modelo.get_iter(camino)]
        rel, carpeta = fila[2], fila[3]
        if ev.button == 3:
            arbol.get_selection().select_path(camino)
            self._menu_arbol(ev, rel, carpeta)
            return True
        if ev.button == 1:
            if carpeta:
                if arbol.row_expanded(camino):
                    arbol.collapse_row(camino)
                else:
                    arbol.expand_row(camino, False)
                arbol.get_selection().select_path(camino)
                return True
            GLib.idle_add(lambda: self.abrir(rel) and False)
        return False

    def _fila_activada(self, arbol, camino, columna):
        fila = self.modelo[self.modelo.get_iter(camino)]
        if fila[3]:
            arbol.collapse_row(camino) if arbol.row_expanded(camino) else arbol.expand_row(camino, False)
        elif fila[2] != self.rel:
            self.abrir(fila[2])

    def _menu_arbol(self, ev, rel, carpeta):
        menu = Gtk.Menu()

        def item(texto, fn, activo=True):
            i = Gtk.MenuItem(label=texto)
            i.set_sensitive(activo)
            i.connect("activate", lambda *_: fn())
            menu.append(i)
            return i

        ruta = self.boveda.ruta(rel)
        if carpeta:
            item(tr("Nueva nota en esta carpeta…"), lambda: self.dialogo_nueva(carpeta=rel))
            item(tr("Abrir la carpeta"), lambda: self.abrir_externo(Path(ruta).as_uri()))
        else:
            es_md = rel.lower().endswith(".md")
            item(tr("Abrir"), lambda: self.abrir(rel))
            if es_md:
                sub = Gtk.Menu()
                destinos = self._destinos_agente()
                for p, panel in destinos:
                    i = Gtk.MenuItem(
                        label=tr("{agente} de {proyecto}", agente=nombre_agente(panel.agente), proyecto=self._nombre_proyecto(p))
                    )
                    i.connect("activate", lambda _i, p=p, panel=panel: self.pasar_al_agente(p, panel, None, rel))
                    sub.append(i)
                mencionar = item(tr("Mencionar a un agente"), lambda: None, bool(destinos))
                if destinos:
                    mencionar.set_submenu(sub)
                item(tr("Abrir en Obsidian"), lambda: self.abrir_en_obsidian(rel))
            item(tr("Copiar la ruta"), lambda: self._copiar(ruta))
            if rel.lower().endswith(".md"):
                item(tr("Renombrar o mover…"), lambda: self.dialogo_renombrar(rel))
            menu.append(Gtk.SeparatorMenuItem())
            item(tr("Mover a la papelera…"), lambda: self.borrar(rel))
        menu.show_all()
        menu.attach_to_widget(self.arbol, None)
        menu.popup_at_pointer(ev)
        self.menu = menu

    # --- abrir y mostrar notas ---
    def es_nota(self, rel=None):
        rel = rel or self.rel
        return bool(rel) and rel.lower().endswith(".md")

    def _ruta(self):
        return self.boveda.ruta(self.rel)

    def abrir(self, rel, ancla="", historial=True, resaltar=None, desde_enlace=False):
        if not self.boveda or not rel:
            return
        ext = os.path.splitext(rel)[1].lower()
        if ext != ".md" and (ext not in EXT_IMAGEN or not WebKit2):  # sin WebKitGTK, las imágenes también van afuera
            if ext == ".canvas":
                return self.abrir_en_obsidian(rel)
            uri = Path(self.boveda.ruta(rel)).as_uri()
            return self.app.abrir_enlace(uri) if desde_enlace else self.abrir_externo(uri)
        if rel == self.rel and not ancla and not resaltar and self.disco:
            return
        if rel == self.rel and ancla and self.editando:
            return self._ir_al_ancla(ancla)
        if not self.guardar_nota():
            return
        self.pop_enlace.hide()
        if self.rel and rel != self.rel:
            self.posiciones[self.rel] = self._frac_editor() if self.editando else self.frac
            if historial:
                self.historial.append(self.rel)
                self.adelante.clear()
        self.rel = rel
        self.frac = self.posiciones.get(rel, 0.0)
        self.seleccion = ""
        self.cerrar_busqueda_nota()
        self.recientes = [rel] + [r for r in self.recientes if r != rel][:19]
        if not self._cargar_disco():
            self._actualizar_cabecera()
            if self.es_nota() and self.boveda.afuera(rel):
                return self._mostrar_vacio(tr("Esta nota es un enlace a un archivo de afuera del vault: Zonda no la abre."))
            return self._mostrar_vacio(tr("Esta nota ya no existe."))
        if self.editando and self.es_nota() and not es_utf8(self._ruta()):
            self.editando = False  # guardarla cambiaría lo que no entiende por �: se lee, y no se edita
            self._estado(tr("no está en UTF-8: solo para leer"), aviso=True)
        if self.editando and self.es_nota():
            self._cargar_editor()
            self.vistas.set_visible_child_name("editar")
            if ancla:
                self.llevando = None
                GLib.timeout_add(60, self._ir_al_ancla, ancla)
            else:
                self._llevar_editor(self.frac)
        else:
            self.editando = False
            self.render(ancla=ancla, frac=None if ancla else self.frac, resaltar=resaltar)
        self._actualizar_cabecera()
        self._marcar_en_arbol(rel)
        self.app.sesion_cambiada()

    def _cargar_disco(self):
        if not self.es_nota():
            self.disco = (0, "")
            return os.path.exists(self._ruta())
        if self.boveda.afuera(self.rel):
            self.disco = None
            return False
        try:
            self.disco = (os.stat(self._ruta()).st_mtime, leer_texto(self._ruta()))
        except OSError:
            self.disco = None
            return False
        self.sucio = False
        self._estado("")
        return True

    def _actualizar_cabecera(self):
        if self.rel:
            carpeta, nombre = os.path.split(self.rel)
            nombre = nombre[:-3] if self.es_nota() else nombre
            self.lbl_ruta.set_markup(
                (f'<span alpha="55%">{_esc(carpeta)} / </span>' if carpeta else "") + f"<b>{_esc(nombre)}</b>"
            )
        else:
            self.lbl_ruta.set_markup(f"<b>{_esc(self.boveda.nombre)}</b>" if self.boveda else "")
        self.btn_atras.set_sensitive(bool(self.historial))
        self.btn_adelante.set_sensitive(bool(self.adelante))
        nota = self.es_nota() and self.disco is not None
        for b in (self.btn_leer, self.btn_editar, self.btn_claude):
            b.set_sensitive(nota)
        self.btn_nueva.set_sensitive(bool(self.boveda))
        self.sincronizando = True
        (self.btn_editar if self.editando else self.btn_leer).set_active(True)
        self.sincronizando = False

    def _mostrar_vacio(self, texto, elegir=False):
        self.lbl_vacio.set_text(texto)
        self.btn_elegir_vault.set_visible(elegir)
        self.vistas.set_visible_child_name("vacio")

    def _estado(self, texto, aviso=False):
        self.lbl_estado.set_text(texto)
        ctx = self.lbl_estado.get_style_context()
        (ctx.add_class if aviso else ctx.remove_class)("estado-atencion")

    def render(self, ancla="", frac=None, resaltar=None):
        """Muestra la nota con formato, como en Obsidian."""
        if not self.rel or not self.disco:
            return
        if not self._asegurar_web():
            return self._sin_webkit()
        if self.es_nota():
            md = Markdown(self.boveda, self.rel)
            cuerpo = md.documento(self.disco[1])
            self.ultimo_md = md
            self.codigos = md.codigos
            titulo = os.path.basename(self.rel)[:-3]
        else:
            md = self.ultimo_md = None
            cuerpo = f'<div class="imagen-sola"><img src="{_attr(Path(self._ruta()).as_uri())}"></div>'
            titulo = os.path.basename(self.rel)
        html = self._pagina(titulo, cuerpo, md, ancla, frac)
        self.uri_doc = Path(self._ruta()).as_uri()
        self.resaltar_al_cargar = resaltar
        self.web.get_find_controller().search_finish()
        self.web.load_html(html, self.uri_doc)
        self.vistas.set_visible_child_name("leer")

    def _pagina(self, titulo, cuerpo, md, ancla, frac):
        mono = Pango.FontDescription.from_string(self.app.fuente).get_family() or "monospace"
        pie = ""
        entrantes = sorted(self.boveda.i.entrantes.get(self.rel, ()), key=lambda r: os.path.basename(r).lower())
        if entrantes:
            enlaces = "".join(
                f'<a class="wiki" href="{_attr("orq:nota?" + urlencode({"r": r}))}">{_esc(os.path.basename(r)[:-3])}'
                f'<span class="carpeta">{_esc(os.path.dirname(r))}</span></a>'
                for r in entrantes
            )
            pie = tr(
                '<section class="entrantes"><h4>Enlazan a esta nota ({n})</h4>{enlaces}</section>',
                n=len(entrantes),
                enlaces=enlaces,
            )
        nonce = secrets.token_urlsafe(16)
        scripts = ""
        if md and md.usa_codigo and "prism.min.js" in self.libs:
            scripts += (
                f'<script nonce="{nonce}">window.Prism={{manual:true}};</script>'
                f'<script src="{_attr(self.libs["prism.min.js"].as_uri())}"></script>'
            )
        if md and md.usa_mermaid and "mermaid.min.js" in self.libs:
            scripts += f'<script src="{_attr(self.libs["mermaid.min.js"].as_uri())}"></script>'
        datos = f' data-ancla="{_attr(_slug(ancla) if ancla else "")}" data-frac="{round(frac, 5) if frac else ""}"'
        estilo = tono_css(CSS_NOTA.replace("MONO", mono).replace("--fondo:#1b1b22", "--fondo:" + TEMAS[TEMA["actual"]]["notas"]))
        return (
            f'<!doctype html><html data-modo="{MODO["actual"]}"><head><meta charset="utf-8">'
            f'<meta http-equiv="Content-Security-Policy" content="{politica_nota(nonce, OPCIONES["imagenes_remotas"])}">'
            f"<style>{estilo}</style></head>"
            f'<body{datos}><article><h1 class="titulo-nota">{_esc(titulo)}</h1>{cuerpo}</article>{pie}'
            f'{scripts}<script nonce="{nonce}">{JS_NOTA}</script></body></html>'
        )

    def _sin_webkit(self):
        self._mostrar_vacio(
            tr(
                "Para ver las notas con formato falta WebKitGTK (paquete gir1.2-webkit2-4.1).\nMientras tanto se "
                "abren para editar."
            )
        )
        if self.es_nota():
            self.btn_editar.set_active(True)

    def _al_cargar(self, web, evento):
        if evento == WebKit2.LoadEvent.FINISHED and self.resaltar_al_cargar:
            opciones = WebKit2.FindOptions.CASE_INSENSITIVE | WebKit2.FindOptions.WRAP_AROUND
            web.get_find_controller().search(self.resaltar_al_cargar, opciones, 1000)
            self.resaltar_al_cargar = None

    def _mensaje_web(self, ucm, resultado):
        try:
            valor = resultado.get_js_value() if hasattr(resultado, "get_js_value") else resultado
            datos = json.loads(valor.to_string())
        except Exception:  # un mensaje raro de la página no tiene que cortar nada
            log.debug("mensaje de la página que no se entendió", exc_info=True)
            return
        if datos.get("t") == "y":
            self.frac = max(0.0, min(1.0, float(datos.get("f") or 0)))
        elif datos.get("t") == "sel":
            self.seleccion = datos.get("s") or ""
        elif datos.get("t") == "mermaid":
            self.mermaid_ok = bool(datos.get("ok"))
        elif datos.get("t") == "listo":
            self.cargas = getattr(self, "cargas", 0) + 1

    def _politica(self, web, decision, tipo):
        if tipo not in (WebKit2.PolicyDecisionType.NAVIGATION_ACTION, WebKit2.PolicyDecisionType.NEW_WINDOW_ACTION):
            return False
        accion = decision.get_navigation_action()
        uri = accion.get_request().get_uri()
        if (
            tipo == WebKit2.PolicyDecisionType.NAVIGATION_ACTION
            and accion.get_navigation_type() != WebKit2.NavigationType.LINK_CLICKED
        ):
            if self.uri_doc and uri.split("#")[0] == self.uri_doc:
                return False  # la carga de la propia nota (o ir a uno de sus títulos)
            decision.ignore()  # nada más navega solo: ni redirecciones ni scripts
            return True
        if self.uri_doc and "#" in uri and uri.split("#")[0] == self.uri_doc:
            return False  # un enlace a un título de la misma nota
        decision.ignore()
        GLib.idle_add(lambda: self.seguir_enlace(uri) and False)
        return True

    def seguir_enlace(self, uri):
        if uri.startswith("orq:"):
            accion, _, consulta = uri[4:].partition("?")
            q = {k: v[0] for k, v in parse_qs(consulta, keep_blank_values=True).items()}
            if accion == "nota" and self._rel_del_vault(q.get("r")):
                self.abrir(self._rel_del_vault(q["r"]), q.get("a", ""), desde_enlace=True)
            elif accion == "crear" and q.get("n"):
                self.crear_desde_enlace(q["n"], q.get("desde"))
            elif accion == "tarea" and self._rel_del_vault(q.get("r")):
                self.marcar_tarea(self._rel_del_vault(q["r"]), int(q.get("l", -1)))
            elif accion == "tag" and q.get("t"):
                self.enfocar_busqueda()
                self.buscar.set_text("#" + q["t"])
            elif accion == "copiar":
                i = int(q.get("i", -1))
                if 0 <= i < len(self.codigos):
                    self._copiar(self.codigos[i])
                    self._estado(tr("código copiado"))
        elif uri.startswith("file:"):
            ruta = Gio.File.new_for_uri(uri.split("#")[0]).get_path()
            rel = self.boveda.rel_de(ruta) if ruta else None
            if rel and rel.lower().endswith(".md"):
                self.abrir(rel, unquote(uri.partition("#")[2]))
            elif rel and os.path.splitext(rel)[1].lower() in EXT_IMAGEN:
                self.abrir(rel)
            else:
                self.app.abrir_enlace(uri)
        else:
            self.app.abrir_enlace(uri)

    def _rel_del_vault(self, rel):
        """La ruta de un enlace orq: si queda dentro del vault; None si se sale (por ejemplo, con ../)."""
        if not self.boveda or not rel or os.path.isabs(rel):
            return None
        return self.boveda.rel_de(self.boveda.ruta(rel))

    def abrir_externo(self, uri):
        """Abrir algo que pediste tú (una carpeta, el vault en Obsidian). Lo que viene de una nota va por
        App.abrir_enlace, que pregunta antes de abrir algo que podría ejecutar un programa."""
        try:
            Gtk.show_uri_on_window(self.app.win, uri, Gdk.CURRENT_TIME)
        except GLib.Error as e:
            self.app.aviso(tr("No se pudo abrir"), f"{uri}\n\n{e.message}")

    def abrir_en_obsidian(self, rel=None):
        rel = rel or self.rel
        if self.boveda and rel:
            self.abrir_externo("obsidian://open?" + urlencode({"vault": self.boveda.nombre, "file": rel}, quote_via=quote))

    def _menu_web(self, web, menu, evento, hit):
        acciones = WebKit2.ContextMenuAction
        fuera = {
            getattr(acciones, n, None)
            for n in (
                "RELOAD",
                "GO_BACK",
                "GO_FORWARD",
                "STOP",
                "OPEN_LINK",
                "OPEN_LINK_IN_NEW_WINDOW",
                "DOWNLOAD_LINK_TO_DISK",
                "OPEN_IMAGE_IN_NEW_WINDOW",
                "DOWNLOAD_IMAGE_TO_DISK",
                "OPEN_FRAME_IN_NEW_WINDOW",
                "INSPECT_ELEMENT",
                "OPEN_VIDEO_IN_NEW_WINDOW",
                "OPEN_AUDIO_IN_NEW_WINDOW",
                "DOWNLOAD_VIDEO_TO_DISK",
                "DOWNLOAD_AUDIO_TO_DISK",
            )
        }
        for item in list(menu.get_items()):
            if item.get_stock_action() in fuera:
                menu.remove(item)
        return menu.get_n_items() == 0

    def _botones_raton(self, widget, ev):
        if ev.button in (8, 9):  # los botones de atrás / adelante del mouse
            self.navegar(-1 if ev.button == 8 else 1)
            return True
        return False

    def navegar(self, delta):
        if delta < 0 and self.historial:
            destino = self.historial.pop()
            self.adelante.append(self.rel)
        elif delta > 0 and self.adelante:
            destino = self.adelante.pop()
            self.historial.append(self.rel)
        else:
            return
        self.abrir(destino, historial=False)

    def vigilar(self):
        """Si la nota cambió afuera (Obsidian, git, Claude), se actualiza sola."""
        if not self.es_nota() or not self.disco:
            return
        try:
            mtime = os.stat(self._ruta()).st_mtime
        except OSError:
            return self._estado(tr("esta nota ya no existe en el disco"), aviso=True)
        if self.boveda.afuera(self.rel):  # la cambiaron por un enlace mientras la tenías abierta
            return self._estado(tr("ahora es un enlace a un archivo de afuera del vault: no se lee"), aviso=True)
        if mtime == self.disco[0]:
            return
        try:
            texto = leer_texto(self._ruta())
        except OSError:
            return
        if texto == self.disco[1]:
            self.disco = (mtime, texto)
        elif not self.editando:
            self.disco = (mtime, texto)
            self.render(frac=self.frac)
        elif not self.sucio:
            buf = self.texto.get_buffer()
            cursor = buf.get_iter_at_mark(buf.get_insert()).get_offset()
            valor = self.scroll_editor.get_vadjustment().get_value()
            self.disco = (mtime, texto)
            self._cargar_editor(min(cursor, len(texto)))
            GLib.idle_add(lambda: self.scroll_editor.get_vadjustment().set_value(valor) and False)
            self._estado(tr("actualizada desde afuera"))
        else:
            self._estado(tr("cambió afuera: al guardar te pregunto"), aviso=True)

    def marcar_tarea(self, rel, linea):
        """Tildar o destildar una tarea (- [ ]) desde la vista con formato: se cambia esa línea del archivo."""
        ruta = self.boveda.ruta(rel)
        try:
            texto = leer_texto(ruta, estricto=True)
        except NoEsUtf8 as e:
            return self.app.aviso(tr("No se puede tildar acá"), str(e))
        except OSError:
            return
        lineas = texto.split("\n")
        if not 0 <= linea < len(lineas):
            return
        m = re.match(r"^((?:\s*>)*\s*(?:[-*+]|\d+[.)])\s+\[)(.)(\].*)$", lineas[linea], re.S)
        if not m:
            return self.render(frac=self.frac)  # la nota cambió: se muestra como está ahora
        lineas[linea] = m.group(1) + (" " if m.group(2) != " " else "x") + m.group(3)
        escribir_texto(ruta, "\n".join(lineas))
        self.boveda.refrescar(rel)
        if rel == self.rel:
            self._cargar_disco()
        self.render(frac=self.frac)  # también si la tarea era de otra nota (una lista TASK de Dataview)

    # --- esquema ---
    def _titulos(self):
        """Los títulos de la nota: (nivel, texto, id en la vista con formato, línea en el editor)."""
        if self.editando:
            buf = self.texto.get_buffer()
            titulos, valla = [], None
            for n, linea in enumerate(buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True).split("\n")):
                m = RE_VALLA.match(linea)
                if m:
                    valla = None if valla and m.group(2).startswith(valla) else (valla or m.group(2)[:3])
                    continue
                m = None if valla else RE_TITULO.match(linea)
                if m and m.group(2):
                    titulos.append((len(m.group(1)), re.sub(r"[*_`=~]|\[\[(?:[^\]|]*\|)?|\]\]", "", m.group(2)), None, n))
            return titulos
        md = self.ultimo_md
        return [(nivel, texto, ident, None) for nivel, texto, ident in (md.titulos if md else [])]

    def _mostrar_esquema(self, boton):
        titulos = self._titulos()
        pop = Gtk.Popover(relative_to=boton)
        if not titulos:
            pop.add(Gtk.Label(label=tr("Esta nota no tiene títulos."), margin=12))
        else:
            minimo = min(t[0] for t in titulos)
            lista = Gtk.ListBox(activate_on_single_click=True)
            for nivel, texto, ident, linea in titulos:
                fila = Gtk.ListBoxRow()
                fila.destino = (ident, linea)
                etiqueta = Gtk.Label(
                    label=texto,
                    xalign=0,
                    ellipsize=Pango.EllipsizeMode.END,
                    max_width_chars=50,
                    margin_start=8 + 16 * (nivel - minimo),
                    margin_end=8,
                    margin_top=3,
                    margin_bottom=3,
                )
                if nivel == minimo:
                    etiqueta.set_markup(f"<b>{_esc(texto)}</b>")
                fila.add(etiqueta)
                lista.add(fila)
            lista.connect("row-activated", lambda _lista, f: (pop.popdown(), self.ir_a_titulo(*f.destino)))
            scroll = Gtk.ScrolledWindow(
                hscrollbar_policy=Gtk.PolicyType.NEVER,
                propagate_natural_height=True,
                max_content_height=520,
                min_content_width=280,
            )
            scroll.add(lista)
            pop.add(scroll)
        pop.get_child().show_all()
        pop.popup()
        self.pop_esquema = pop

    def ir_a_titulo(self, ident, linea):
        if self.editando and linea is not None:
            buf = self.texto.get_buffer()
            buf.place_cursor(buf.get_iter_at_line(linea))
            # A una marca, y no a un iter: si GTK todavía no midió los renglones, espera a tenerlos
            self.texto.scroll_to_mark(buf.get_insert(), 0, True, 0, 0.05)
            self.texto.grab_focus()
        elif ident and self.web:
            self.web.evaluate_javascript(
                f"var e=document.getElementById({json.dumps(ident)});if(e)e.scrollIntoView();", -1, None, None, None, None, None
            )

    def _ir_al_ancla(self, ancla):
        """En el editor, a la parte de [[Nota#Título]] o [[Nota#^bloque]]."""
        if ancla.startswith("^"):
            buf = self.texto.get_buffer()
            lineas = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True).split("\n")
            marca = re.compile(r"(?:^|\s)" + re.escape(ancla) + r"\s*$")
            linea = next((n for n, s in enumerate(lineas) if marca.search(s)), None)
        else:
            linea = next((n for _nivel, texto, _id, n in self._titulos() if _slug(texto) == _slug(ancla)), None)
        if linea is None:
            self._estado(tr("no encuentro «{ancla}» en esta nota", ancla=ancla.lstrip("^")), aviso=True)
        else:
            self.ir_a_titulo(None, linea)
        return False

    # --- buscar dentro de la nota ---
    def abrir_busqueda_nota(self):
        if not self.rel:
            return
        self.barra_buscar.set_no_show_all(False)
        self.barra_buscar.show_all()
        self.e_buscar_nota.grab_focus()
        self.e_buscar_nota.select_region(0, -1)
        if self.e_buscar_nota.get_text():
            self._buscar_en_nota(0)

    def cerrar_busqueda_nota(self):
        if not self.barra_buscar.get_visible():
            return
        self.barra_buscar.hide()
        if self.web:
            self.web.get_find_controller().search_finish()
        buf = self.texto.get_buffer()
        buf.remove_tag_by_name("encontrado", buf.get_start_iter(), buf.get_end_iter())
        self.enfocar()

    def _tecla_buscar_nota(self, entrada, ev):
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and ev.state & Gdk.ModifierType.SHIFT_MASK:
            self._buscar_en_nota(-1)
            return True
        return False

    def _buscar_en_nota(self, delta):
        texto = self.e_buscar_nota.get_text()
        if self.editando:
            return self._buscar_en_editor(texto, delta)
        if not self.web:
            return
        fc = self.web.get_find_controller()
        if not getattr(self, "_fc_conectado", False):
            fc.connect("counted-matches", lambda c, n: self._contar_en_nota(n))
            fc.connect("failed-to-find-text", lambda c: self._contar_en_nota(0))
            self._fc_conectado = True
        if not texto:
            fc.search_finish()
            self.lbl_buscar_nota.set_text("")
            return
        opciones = WebKit2.FindOptions.CASE_INSENSITIVE | WebKit2.FindOptions.WRAP_AROUND
        if delta == 0 or fc.get_search_text() != texto:
            fc.search(texto, opciones, 10000)
            fc.count_matches(texto, opciones, 10000)
        elif delta > 0:
            fc.search_next()
        else:
            fc.search_previous()

    def _contar_en_nota(self, n):
        self.lbl_buscar_nota.set_text(plural(n, "coincidencia") if n else tr("sin resultados"))
        ctx = self.lbl_buscar_nota.get_style_context()
        (ctx.remove_class if n else ctx.add_class)("estado-atencion")

    def _buscar_en_editor(self, texto, delta):
        buf = self.texto.get_buffer()
        buf.remove_tag_by_name("encontrado", buf.get_start_iter(), buf.get_end_iter())
        if not texto:
            self.lbl_buscar_nota.set_text("")
            return
        hallados, it = [], buf.get_start_iter()
        while len(hallados) < 5000:
            r = it.forward_search(texto, Gtk.TextSearchFlags.CASE_INSENSITIVE, None)
            if not r:
                break
            buf.apply_tag_by_name("encontrado", r[0], r[1])
            hallados.append((r[0].get_offset(), r[1].get_offset()))
            it = r[1]
        self._contar_en_nota(len(hallados))
        if not hallados:
            return
        cursor = buf.get_iter_at_mark(buf.get_insert()).get_offset()
        if delta > 0:
            k = next((i for i, (a, _) in enumerate(hallados) if a >= cursor), 0)
        elif delta < 0:
            antes = [i for i, (_, b) in enumerate(hallados) if b < cursor]
            k = antes[-1] if antes else len(hallados) - 1
        else:
            k = next((i for i, (a, _) in enumerate(hallados) if a >= cursor - len(texto)), 0)
        a, b = hallados[k]
        if delta < 0 and len(hallados) > 1 and buf.get_has_selection() and buf.get_selection_bounds()[0].get_offset() == a:
            k = (k - 1) % len(hallados)
            a, b = hallados[k]
        buf.select_range(buf.get_iter_at_offset(b), buf.get_iter_at_offset(a))
        self.texto.scroll_to_iter(buf.get_iter_at_offset(a), 0.1, False, 0, 0)
        self.lbl_buscar_nota.set_text(tr("{cual} de {n}", cual=k + 1, n=len(hallados)))

    # --- editar ---
    def poner_edicion(self, editar):
        if editar == self.editando or not self.es_nota() or not self.disco:
            return self._actualizar_cabecera()
        if editar and not es_utf8(self._ruta()):
            self._actualizar_cabecera()
            return self.app.aviso(tr("Esta nota no se puede editar acá"), str(NoEsUtf8(self._ruta())))
        if editar:
            self.editando = True
            self._cargar_editor()
            self.vistas.set_visible_child_name("editar")
            self._llevar_editor(self.frac)
            self.texto.grab_focus()
        else:
            if not self.guardar_nota():
                return self._actualizar_cabecera()
            frac = self._frac_editor()
            self.editando = False
            self.pop_enlace.hide()
            self.frac = frac
            self.render(frac=frac)
            if self.web:
                self.web.grab_focus()
        self._actualizar_cabecera()
        self.app.sesion_cambiada()

    def _frac_editor(self):
        """Por qué parte de la nota va el editor, de 0 a 1."""
        if self.llevando is not None:
            return self.llevando  # todavía no llegó
        adj = self.scroll_editor.get_vadjustment()
        return adj.get_value() / max(1, adj.get_upper() - adj.get_page_size())

    def _llevar_editor(self, frac):
        """Lleva el editor más o menos a la misma parte que estabas leyendo.

        GTK mide los renglones de a poco: mientras no termina, el alto de la nota cambia y esa parte queda en otro lado. Se
        repite hasta que el alto se queda quieto, con prioridad de idle: corre recién cuando GTK no tiene nada que medir."""
        if frac <= 0:
            self.llevando = None
            self.scroll_editor.get_vadjustment().set_value(0)
            return
        self.llevando = frac
        vuelta = self.vuelta_editor = object()  # si se abre otra nota, la vuelta anterior no sigue
        buf = self.texto.get_buffer()
        anterior = [None, buf.props.cursor_position, 50]  # el alto, dónde quedó el cursor y cuántas veces más

        def poner():
            if self.vuelta_editor is not vuelta or self.llevando is None:
                return False
            if buf.props.cursor_position != anterior[1]:
                self.llevando = None  # el cursor ya está en otra parte (una búsqueda, un título)
                return False
            adj = self.scroll_editor.get_vadjustment()
            alto = adj.get_upper() - adj.get_page_size()
            adj.set_value(frac * max(0, alto))
            _, y = self.texto.window_to_buffer_coords(Gtk.TextWindowType.WIDGET, 0, 0)
            ok, it = self.texto.get_iter_at_location(0, y + 4)
            if ok:
                buf.place_cursor(it)
            listo = alto == anterior[0]
            anterior[:] = [alto, buf.props.cursor_position, anterior[2] - 1]
            if listo or not anterior[2]:
                self.llevando = None
                return False
            esperar()
            return False

        def esperar():
            GLib.timeout_add(60, lambda: GLib.idle_add(poner) and False)

        esperar()

    def _soltar_editor(self, *_):
        self.llevando = None
        return False

    def _cargar_editor(self, cursor=None):
        self.cargando = True
        buf = self.texto.get_buffer()
        buf.set_text(self.disco[1] if self.disco else "")
        self.cargando = False
        self.sucio = False
        self.pila_deshacer.clear()
        self.pila_rehacer.clear()
        buf.place_cursor(buf.get_iter_at_offset(cursor) if cursor is not None else buf.get_start_iter())
        self._resaltar()

    def _al_cambiar(self, buf):
        if self.cargando:
            return
        self.sucio = True
        self._estado(tr("sin guardar…"))
        if self.t_guardar:
            GLib.source_remove(self.t_guardar)
        self.t_guardar = GLib.timeout_add(900, self._autoguardar)
        if not self.t_resaltar:
            self.t_resaltar = GLib.timeout_add(180, self._resaltar)
        if not self.aceptando:
            self._revisar_enlace()

    def _autoguardar(self):
        self.t_guardar = None
        self.guardar_nota()
        return False

    def guardar_nota(self, preguntar=True):
        """Escribe lo que editaste. Si mientras tanto la nota cambió afuera, pregunta. False = no seguir."""
        if self.t_guardar:
            GLib.source_remove(self.t_guardar)
            self.t_guardar = None
        if not self.sucio or not self.rel or not self.boveda:
            return True
        ruta = self._ruta()
        buf = self.texto.get_buffer()
        nuevo = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True)
        try:
            afuera = None if self.boveda.afuera(self.rel) else leer_texto(ruta)
        except OSError:
            afuera = None
        if afuera is not None and self.disco and afuera != self.disco[1] and afuera != nuevo:
            if not preguntar:
                # Saliendo de la app: no se pisa lo de afuera; lo tuyo queda en una copia al lado
                base, _ = os.path.splitext(ruta)
                escribir_texto(tr("{base} (copia de Zonda).md", base=base), nuevo)
                self.sucio = False
                return True
            d = Gtk.MessageDialog(
                transient_for=self.app.win,
                modal=True,
                message_type=Gtk.MessageType.WARNING,
                buttons=Gtk.ButtonsType.NONE,
                text=tr("«{rel}» cambió afuera mientras la editabas", rel=os.path.basename(self.rel)[:-3]),
            )
            d.format_secondary_text(tr("Puede haber sido Obsidian, git o un agente. ¿Con qué versión te quedas?"))
            d.add_button(tr("Cancelar"), Gtk.ResponseType.CANCEL)
            d.add_button(tr("Usar la de afuera"), 1)
            d.add_button(tr("Guardar la mía"), 2).get_style_context().add_class("suggested-action")
            r = d.run()
            d.destroy()
            if r == 1:
                self.disco = (os.stat(ruta).st_mtime, afuera)
                self._cargar_editor(min(buf.get_iter_at_mark(buf.get_insert()).get_offset(), len(afuera)))
                self._estado(tr("se usó la versión de afuera"))
                return True
            if r != 2:
                return False
        try:
            escribir_texto(ruta, nuevo)
        except OSError as e:
            self._estado(tr("no se pudo guardar"), aviso=True)
            self.app.aviso(tr("No se pudo guardar la nota"), str(e))
            return False
        self.disco = (os.stat(ruta).st_mtime, nuevo)
        self.sucio = False
        self._estado(tr("guardado"))
        self.boveda.refrescar(self.rel)
        self.escanear()  # por si cambiaron los enlaces
        return True

    def _resaltar(self):
        """Colores de Markdown en el editor: títulos, negritas, código, [[enlaces]], tareas…"""
        self.t_resaltar = None
        buf = self.texto.get_buffer()
        inicio, fin = buf.get_bounds()
        buf.remove_all_tags(inicio, fin)
        texto = buf.get_text(inicio, fin, True)
        if len(texto) > 400_000:
            return False

        def poner(tag, a, b):
            if b > a:
                buf.apply_tag_by_name(tag, buf.get_iter_at_offset(a), buf.get_iter_at_offset(b))

        ocupado = []
        m = re.match(r"---\n.*?\n---(?:\n|$)", texto, re.S)
        if m:
            poner("tenue", 0, m.end())
            ocupado.append((0, m.end()))
        for m in RE_CERCADO.finditer(texto):
            poner("bloque", m.start(), m.end())
            ocupado.append((m.start(), m.end()))
        for m in re.finditer(r"%%.*?%%", texto, re.S):
            poner("tenue", m.start(), m.end())
            ocupado.append((m.start(), m.end()))

        def libre(i):
            return not any(a <= i < b for a, b in ocupado)

        pos = 0
        for linea in texto.split("\n"):
            if libre(pos):
                m = re.match(r"^(#{1,6}) ", linea)
                if m:
                    poner(f"h{len(m.group(1))}", pos, pos + len(linea))
                    poner("marca", pos, pos + len(m.group(1)))
                elif linea.lstrip().startswith(">"):
                    poner("cita", pos, pos + len(linea))
                m = re.match(r"^((?:\s*>)*\s*)([-*+]|\d+[.)])(\s+\[(.)\])?(?=\s|$)", linea)
                if m:
                    poner("marca", pos + m.start(2), pos + m.end(3 if m.group(3) else 2))
                    if m.group(4) in ("x", "X"):
                        poner("hecha", pos + m.end(), pos + len(linea))
            pos += len(linea) + 1
        reglas = [
            ("codigo", r"`[^`\n]+`"),
            ("negrita", r"\*\*[^*\n]+\*\*|__[^_\n]+__"),
            ("cursiva", r"(?<![*\w])\*[^*\s][^*\n]*\*(?!\*)|(?<!\w)_[^_\s][^_\n]*_(?!\w)"),
            ("tachado", r"~~[^~\n]+~~"),
            ("resaltado", r"==[^=\n]+=="),
            ("enlace", r"!?\[\[[^\]\n]+\]\]"),
            ("url", URL),
            ("enlace", r"\[[^\]\n]+\]\([^)\n]+\)"),
            ("etiqueta", RE_TAG.pattern),
        ]
        for tag, patron in reglas:
            for m in re.finditer(patron, texto, re.M):
                if libre(m.start()):
                    poner(tag, m.start(), m.end())
        return False

    # deshacer / rehacer (GtkTextView no lo trae)
    def _al_insertar(self, buf, it, texto, largo):
        if self.cargando or self.aplicando:
            return
        pos, ahora = it.get_offset(), time.time()
        ult = self.pila_deshacer[-1] if self.pila_deshacer else None
        if (
            ult
            and ult[0] == "i"
            and ult[1] + len(ult[2]) == pos
            and len(texto) == 1
            and texto not in " \n\t"
            and ahora - ult[3] < 1.5
            and ult[2][-1:] not in (" ", "\n", "\t")
        ):
            self.pila_deshacer[-1] = ("i", ult[1], ult[2] + texto, ahora)
        else:
            self.pila_deshacer.append(("i", pos, texto, ahora))
        del self.pila_deshacer[:-400]
        self.pila_rehacer.clear()

    def _al_borrar(self, buf, a, b):
        if self.cargando or self.aplicando:
            return
        texto, pos, ahora = buf.get_text(a, b, True), a.get_offset(), time.time()
        ult = self.pila_deshacer[-1] if self.pila_deshacer else None
        if ult and ult[0] == "b" and len(texto) == 1 and ahora - ult[3] < 1.5 and ult[1] == b.get_offset():
            self.pila_deshacer[-1] = ("b", pos, texto + ult[2], ahora)  # Retroceso varias veces
        elif ult and ult[0] == "b" and len(texto) == 1 and ahora - ult[3] < 1.5 and ult[1] == pos:
            self.pila_deshacer[-1] = ("b", pos, ult[2] + texto, ahora)  # Suprimir varias veces
        else:
            self.pila_deshacer.append(("b", pos, texto, ahora))
        del self.pila_deshacer[:-400]
        self.pila_rehacer.clear()

    def deshacer(self):
        if self.pila_deshacer:
            op = self.pila_deshacer.pop()
            self._aplicar(op, invertir=True)
            self.pila_rehacer.append(op)

    def rehacer(self):
        if self.pila_rehacer:
            op = self.pila_rehacer.pop()
            self._aplicar(op, invertir=False)
            self.pila_deshacer.append(op)

    def _aplicar(self, op, invertir):
        tipo, pos, texto, _ = op
        buf = self.texto.get_buffer()
        self.aplicando = True
        if (tipo == "b") == invertir:
            buf.insert(buf.get_iter_at_offset(pos), texto)
            buf.place_cursor(buf.get_iter_at_offset(pos + len(texto)))
        else:
            buf.delete(buf.get_iter_at_offset(pos), buf.get_iter_at_offset(pos + len(texto)))
            buf.place_cursor(buf.get_iter_at_offset(pos))
        self.aplicando = False
        self.texto.scroll_mark_onscreen(buf.get_insert())

    def _tecla_editor(self, vista, ev):
        ctrl, shift = primario(), Gdk.ModifierType.SHIFT_MASK
        mods = ev.state & (ctrl | shift | Gdk.ModifierType.MOD1_MASK)
        k = ev.keyval
        buf = vista.get_buffer()
        if self.pop_enlace.get_visible():
            filas = [f for f in self.lista_enlace.get_children()]
            actual = self.lista_enlace.get_selected_row()
            i = filas.index(actual) if actual in filas else 0
            if k in (Gdk.KEY_Down, Gdk.KEY_Up) and filas:
                self.lista_enlace.select_row(filas[(i + (1 if k == Gdk.KEY_Down else -1)) % len(filas)])
                return True
            if k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_Tab) and filas:
                self._aceptar_enlace(filas[i].rel)
                return True
            if k == Gdk.KEY_Escape:
                self.pop_enlace.hide()
                return True
        if mods == Gdk.ModifierType.MOD1_MASK and k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            it = buf.get_iter_at_mark(buf.get_insert())
            if self._seguir_del_editor(it):
                return True
            return not it.starts_line() and it.backward_char() and self._seguir_del_editor(it)  # justo después del enlace
        kl = Gdk.keyval_to_lower(k)
        if mods == ctrl and kl == Gdk.KEY_z:
            self.deshacer()
            return True
        if (mods == ctrl | shift and kl == Gdk.KEY_z) or (mods == ctrl and kl == Gdk.KEY_y):
            self.rehacer()
            return True
        if mods == ctrl and kl in (Gdk.KEY_b, Gdk.KEY_i):
            self._envolver("**" if kl == Gdk.KEY_b else "*")
            return True
        it = buf.get_iter_at_mark(buf.get_insert())
        inicio = it.copy()
        inicio.set_line_offset(0)
        antes = buf.get_text(inicio, it, True)
        if k in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and not mods and not buf.get_has_selection():
            # Enter en una lista sigue la lista; Enter en un ítem vacío la termina
            m = re.match(r"^((?:\s*>)*\s*)([-*+]|(\d+)([.)]))(\s+)(\[.\]\s+)?(.*)$", antes)
            if m:
                if not m.group(7).strip():
                    buf.delete(inicio, it)
                    return True
                marca = m.group(2) if not m.group(3) else f"{int(m.group(3)) + 1}{m.group(4)}"
                buf.insert_at_cursor("\n" + m.group(1) + marca + m.group(5) + ("[ ] " if m.group(6) else ""))
                vista.scroll_mark_onscreen(buf.get_insert())
                return True
        if k in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab) and not (mods & ctrl):
            fin = inicio.copy()
            fin.forward_to_line_end()
            if RE_ITEM.match(buf.get_text(inicio, fin, True).expandtabs(4)):
                if k == Gdk.KEY_ISO_Left_Tab or mods & shift:
                    linea = buf.get_text(inicio, fin, True)
                    quitar = 1 if linea.startswith("\t") else min(4, _sangria(linea))
                    if quitar:
                        hasta = inicio.copy()
                        hasta.forward_chars(quitar)
                        buf.delete(inicio, hasta)
                else:
                    buf.insert(inicio, "\t")
                return True
        return False

    def _envolver(self, marca):
        buf = self.texto.get_buffer()
        if buf.get_has_selection():
            a, b = buf.get_selection_bounds()
            texto = buf.get_text(a, b, True)
            buf.begin_user_action()
            buf.delete(a, b)
            buf.insert(a, f"{marca}{texto}{marca}")
            buf.end_user_action()
        else:
            buf.insert_at_cursor(marca * 2)
            it = buf.get_iter_at_mark(buf.get_insert())
            it.backward_chars(len(marca))
            buf.place_cursor(it)

    def _seleccion_editor(self):
        buf = self.texto.get_buffer()
        if not buf.get_has_selection():
            return ""
        a, b = buf.get_selection_bounds()
        return buf.get_text(a, b, True)

    # Seguir los enlaces desde el editor, como en Obsidian: Ctrl+clic (⌘ en Mac), o Alt+Enter con el cursor encima
    def _lugar(self, x, y, ventana=Gtk.TextWindowType.TEXT):
        """El lugar del texto que está en ese punto, o None si ahí no hay nada escrito."""
        hay, it = self.texto.get_iter_at_location(*self.texto.window_to_buffer_coords(ventana, int(x), int(y)))
        return it if hay else None

    def _enlace_del_editor(self, it):
        buf = self.texto.get_buffer()
        if not self.boveda or it.has_tag(buf.get_tag_table().lookup("bloque")):  # en un bloque de código es un ejemplo
            return None
        inicio, fin = it.copy(), it.copy()
        inicio.set_line_offset(0)
        if not fin.ends_line():
            fin.forward_to_line_end()
        return enlace_en(buf.get_text(inicio, fin, True), it.get_line_offset())

    def _seguir_del_editor(self, it):
        """Abre el enlace que hay en ese lugar. False si no hay ninguno."""
        que = self._enlace_del_editor(it)
        if not que:
            return False
        uri = Markdown(self.boveda, self.rel).destino(*que)
        if not uri:  # un javascript: no se abre, pero tampoco sigue la tecla: Alt+Enter partía el enlace en dos
            destino = que[1] if len(que[1]) <= 60 else que[1][:59] + "…"
            self._estado(tr("no abro «{destino}»", destino=destino), aviso=True)
            return True
        if re.match(r"[a-z][a-z0-9+.-]*:", uri, re.I):
            GLib.idle_add(lambda: self.seguir_enlace(uri) and False)
        else:
            self._estado(tr("no encuentro «{uri}»", uri=unquote(uri)), aviso=True)
        return True

    def _clic_editor(self, _vista, ev):
        self.pop_enlace.hide()  # la lista de [[ es de donde estabas escribiendo
        if ev.type != Gdk.EventType.BUTTON_PRESS or ev.button != 1 or not atajos.solo_cmd(ev.state):
            return False
        it = self._lugar(ev.x, ev.y)
        return bool(it) and self._seguir_del_editor(it)

    def _mouse_editor(self, vista, ev):
        """Con Ctrl (⌘) apretado, la manito sobre un enlace."""
        it = self._lugar(ev.x, ev.y) if atajos.solo_cmd(ev.state) else None
        mano = bool(it and self._enlace_del_editor(it))
        if mano or self.mano_editor:
            cursor = Gdk.Cursor.new_from_name(vista.get_display(), "pointer" if mano else "text")
            vista.get_window(Gtk.TextWindowType.TEXT).set_cursor(cursor)
        self.mano_editor = mano
        return False

    def _ayuda_editor(self, _vista, x, y, con_teclado, ayuda):
        it = None if con_teclado else self._lugar(x, y, Gtk.TextWindowType.WIDGET)
        if not it or not self._enlace_del_editor(it):
            return False
        ayuda.set_text(teclas(tr("Ctrl+clic para abrir")))
        return True

    # [[ para enlazar otra nota
    def _revisar_enlace(self):
        if not self.boveda or not self.editando:
            return
        buf = self.texto.get_buffer()
        it = buf.get_iter_at_mark(buf.get_insert())
        inicio = it.copy()
        inicio.set_line_offset(0)
        m = re.search(r"\[\[([^\[\]|#]*)$", buf.get_text(inicio, it, True))
        if not m:
            self.pop_enlace.hide()
            return
        q = m.group(1).lower().strip()
        notas = self.boveda.i.notas
        if q:
            candidatas = sorted(
                (r for r in notas if q in r.lower()),
                key=lambda r: (not os.path.basename(r).lower().startswith(q), q not in os.path.basename(r).lower(), len(r)),
            )[:8]
        else:
            candidatas = [r for r in self.recientes if r in notas and r != self.rel][:8]
        if not candidatas:
            self.pop_enlace.hide()
            return
        for f in self.lista_enlace.get_children():
            f.destroy()
        for rel in candidatas:
            fila = Gtk.ListBoxRow(can_focus=False)
            fila.rel = rel
            caja = Gtk.Box(spacing=8, margin_start=6, margin_end=6, margin_top=2, margin_bottom=2)
            nombre = Gtk.Label(label=os.path.basename(rel)[:-3], xalign=0)
            carpeta = Gtk.Label(label=os.path.dirname(rel), xalign=0, ellipsize=Pango.EllipsizeMode.START, max_width_chars=40)
            carpeta.get_style_context().add_class("info-git")
            caja.pack_start(nombre, False, False, 0)
            caja.pack_start(carpeta, True, True, 0)
            fila.add(caja)
            self.lista_enlace.add(fila)
        self.lista_enlace.show_all()
        self.lista_enlace.select_row(self.lista_enlace.get_row_at_index(0))
        lugar = self.texto.get_iter_location(it)
        x, y = self.texto.buffer_to_window_coords(Gtk.TextWindowType.WIDGET, lugar.x, lugar.y)
        rect = Gdk.Rectangle()
        rect.x, rect.y, rect.width, rect.height = x, y, 1, lugar.height
        self.pop_enlace.set_pointing_to(rect)
        self.pop_enlace.show()
        if not self.texto.has_focus():
            self.texto.grab_focus()

    def _aceptar_enlace(self, rel):
        buf = self.texto.get_buffer()
        it = buf.get_iter_at_mark(buf.get_insert())
        inicio = it.copy()
        inicio.set_line_offset(0)
        m = re.search(r"\[\[([^\[\]|#]*)$", buf.get_text(inicio, it, True))
        self.pop_enlace.hide()
        if not m:
            return
        nombre = os.path.basename(rel)[:-3]
        if len(self.boveda.i.por_nombre.get(nombre.lower(), [])) > 1:
            nombre = rel[:-3]  # hay otra nota con el mismo nombre: va la ruta
        self.aceptando = True
        desde = it.copy()
        desde.backward_chars(len(m.group(1)))
        buf.delete(desde, it)
        buf.insert(desde, nombre)
        sig = desde.copy()
        sig.forward_chars(2)
        if buf.get_text(desde, sig, True) == "]]":
            desde = sig
        else:
            buf.insert(desde, "]]")
        buf.place_cursor(desde)
        self.aceptando = False

    # --- buscar ---
    def _al_buscar(self, entrada):
        q = entrada.get_text().strip()
        self.gen_busqueda += 1
        if self.t_buscar:
            GLib.source_remove(self.t_buscar)
            self.t_buscar = None
        for f in self.resultados.get_children():
            f.destroy()
        if not q or not self.boveda:
            self.lado.set_visible_child_name("arbol")
            self._contar()
            return
        self.lado.set_visible_child_name("resultados")
        i = self.boveda.i
        if q.startswith("#") and len(q) > 1:
            hallados = sorted(i.con_etiqueta(q[1:]), key=lambda r: os.path.basename(r).lower())
            self.lbl_cuenta.set_text(tr("{notas} con {q}", notas=plural(len(hallados), "nota"), q=q))
            for r in hallados[:300]:
                self.resultados.add(self._fila_resultado(r))
            return
        palabras = q.lower().split()
        nombres = [r for r in i.notas if all(p in r.lower() for p in palabras)]
        nombres.sort(
            key=lambda r: (
                not os.path.basename(r).lower().startswith(palabras[0]),
                palabras[0] not in os.path.basename(r).lower(),
                len(r),
            )
        )
        if nombres:
            self.resultados.add(self._cabecera_resultados(tr("Por nombre")))
        for r in nombres[:50]:
            self.resultados.add(self._fila_resultado(r))
        self.lbl_cuenta.set_text(tr("Buscando en el contenido…"))
        gen = self.gen_busqueda
        self.t_buscar = GLib.timeout_add(220, self._buscar_contenido, q, gen, set(nombres[:50]))

    def _buscar_contenido(self, q, gen, ya):
        self.t_buscar = None
        boveda, rels = self.boveda, list(self.boveda.i.notas)
        palabras = q.lower().split()

        def trabajo():
            hallados = []
            for rel in rels:
                if gen != self.gen_busqueda:
                    return
                if rel in ya:
                    continue
                try:
                    texto = leer_texto(boveda.ruta(rel))
                except OSError:
                    continue
                bajo = texto.lower()
                if all(p in bajo for p in palabras):
                    k = bajo.find(palabras[0])
                    trozo = re.sub(r"\s+", " ", texto[max(0, k - 50) : k + 90])
                    hallados.append((rel, trozo, bajo.count(palabras[0])))
                    if len(hallados) >= 200:
                        break
            hallados.sort(key=lambda h: -h[2])
            GLib.idle_add(self._mostrar_contenido, gen, palabras[0], hallados)

        threading.Thread(target=trabajo, daemon=True).start()
        return False

    def _mostrar_contenido(self, gen, palabra, hallados):
        if gen != self.gen_busqueda:
            return False
        if hallados:
            self.resultados.add(self._cabecera_resultados(tr("En el contenido")))
        for rel, trozo, _ in hallados:
            self.resultados.add(self._fila_resultado(rel, trozo, palabra))
        total = sum(1 for f in self.resultados.get_children() if f.rel)
        self.lbl_cuenta.set_text(plural(total, "resultado") if total else tr("Nada por aquí"))
        return False

    def _cabecera_resultados(self, texto):
        fila = Gtk.ListBoxRow(activatable=False, selectable=False)
        fila.rel = None
        etiqueta = Gtk.Label(xalign=0, margin_start=8, margin_top=6, margin_bottom=2)
        etiqueta.set_markup(f"<small><b>{_esc(texto)}</b></small>")
        etiqueta.get_style_context().add_class("info-git")
        fila.add(etiqueta)
        fila.show_all()
        return fila

    def _fila_resultado(self, rel, trozo=None, palabra=None):
        fila = Gtk.ListBoxRow()
        fila.rel, fila.resaltar = rel, palabra
        caja = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL, spacing=1, margin_start=10, margin_end=8, margin_top=4, margin_bottom=4
        )
        nombre = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END)
        nombre.set_markup(f"<b>{_esc(os.path.basename(rel)[:-3])}</b>")
        carpeta = Gtk.Label(label=os.path.dirname(rel) or self.boveda.nombre, xalign=0, ellipsize=Pango.EllipsizeMode.START)
        carpeta.get_style_context().add_class("info-git")
        caja.pack_start(nombre, False, False, 0)
        caja.pack_start(carpeta, False, False, 0)
        if trozo:
            t = Gtk.Label(xalign=0, wrap=True, lines=2, ellipsize=Pango.EllipsizeMode.END, max_width_chars=36)
            marcado = _esc(trozo)
            if palabra:
                marcado = re.sub(
                    re.escape(_esc(palabra)),
                    lambda m: f'<span foreground="{tono("#e3b341")}"><b>{m.group(0)}</b></span>',
                    marcado,
                    flags=re.I,
                )
            t.set_markup(marcado)
            t.get_style_context().add_class("info-git")
            caja.pack_start(t, False, False, 0)
        img = imagen_archivo(os.path.basename(rel))
        if img:
            fila_h = Gtk.Box(spacing=0)
            img.set_valign(Gtk.Align.START)
            img.set_margin_start(10)
            img.set_margin_top(6)
            caja.set_margin_start(6)
            fila_h.pack_start(img, False, False, 0)
            fila_h.pack_start(caja, True, True, 0)
            fila.add(fila_h)
        else:
            fila.add(caja)
        fila.show_all()
        return fila

    def _abrir_resultado(self, fila=None):
        if fila is None:
            fila = next((f for f in self.resultados.get_children() if f.rel), None)
            if self.lado.get_visible_child_name() != "resultados" or not fila:
                return
        if fila.rel:
            self.abrir(fila.rel, resaltar=fila.resaltar)

    def _tecla_buscar(self, entrada, ev):
        if ev.keyval == Gdk.KEY_Down and self.lado.get_visible_child_name() == "resultados":
            fila = next((f for f in self.resultados.get_children() if f.rel), None)
            if fila:
                self.resultados.select_row(fila)
                fila.grab_focus()
                return True
        return False

    # --- crear y borrar ---
    def _carpeta_config(self, archivo, defecto):
        cfg = leer_json(os.path.join(self.boveda.raiz, ".obsidian", archivo), {})
        carpeta = (cfg.get("folder") or defecto).strip("/")
        if carpeta in self.boveda.i.carpetas:
            return carpeta, cfg
        # En Linux importan las mayúsculas: si la carpeta configurada no existe así, se busca sin distinguirlas
        return {c.lower(): c for c in self.boveda.i.carpetas}.get(carpeta.lower(), carpeta), cfg

    def plantillas(self):
        carpeta, _ = self._carpeta_config("templates.json", "templates")
        return sorted(r for r in self.boveda.i.notas if r.startswith(carpeta + "/"))

    def _aplicar_plantilla(self, rel, titulo):
        try:
            texto = leer_texto(self.boveda.ruta(rel))
        except OSError:
            return ""
        _, cfg = self._carpeta_config("templates.json", "templates")
        ahora = time.localtime()
        texto = re.sub(r"\{\{\s*title\s*\}\}", lambda m: titulo, texto)
        texto = re.sub(
            r"\{\{\s*date(?::([^}]*))?\s*\}\}",
            lambda m: momento(m.group(1) or cfg.get("dateFormat") or "YYYY-MM-DD", ahora),
            texto,
        )
        return re.sub(
            r"\{\{\s*time(?::([^}]*))?\s*\}\}", lambda m: momento(m.group(1) or cfg.get("timeFormat") or "HH:mm", ahora), texto
        )

    def dialogo_nueva(self, nombre="", carpeta=None):
        if not self.boveda:
            return
        if self.modo == "oculto":
            self.poner_modo(self.modo_previo)
        pop = Gtk.Popover(relative_to=self.btn_nueva)
        grid = Gtk.Grid(row_spacing=6, column_spacing=8, margin=10)
        e_nombre = Gtk.Entry(text=nombre, placeholder_text=tr("Nombre de la nota"), width_chars=30)
        if carpeta is None:
            carpeta = os.path.dirname(self.rel) if self.rel else ""
        e_carpeta = Gtk.Entry(text=carpeta, placeholder_text=tr("(raíz del vault)"))
        carpetas = Gtk.ListStore(str)
        for c in sorted(self.boveda.i.carpetas, key=str.lower):
            carpetas.append([c])
        completar = Gtk.EntryCompletion(model=carpetas, text_column=0, minimum_key_length=1)
        completar.set_match_func(lambda comp, clave, it: clave.lower() in carpetas[it][0].lower())
        e_carpeta.set_completion(completar)
        plantilla = Gtk.ComboBoxText()
        plantilla.append("", tr("Ninguna"))
        for rel in self.plantillas():
            plantilla.append(rel, os.path.basename(rel)[:-3])
        plantilla.set_active_id("")
        error = Gtk.Label(xalign=0, wrap=True, max_width_chars=40)
        error.get_style_context().add_class("estado-atencion")
        crear = Gtk.Button(label=tr("Crear y editar"))
        crear.get_style_context().add_class("suggested-action")

        def hacer(*_):
            problema = self.crear_nota(e_nombre.get_text(), e_carpeta.get_text(), plantilla.get_active_id() or None)
            if problema:
                error.set_text(problema)
            else:
                pop.popdown()

        crear.connect("clicked", hacer)
        e_nombre.connect("activate", hacer)
        for fila, (texto, w) in enumerate(((tr("Nombre"), e_nombre), (tr("Carpeta"), e_carpeta), (tr("Plantilla"), plantilla))):
            grid.attach(Gtk.Label(label=texto, xalign=1), 0, fila, 1, 1)
            grid.attach(w, 1, fila, 1, 1)
        grid.attach(error, 0, 3, 2, 1)
        grid.attach(crear, 1, 4, 1, 1)
        pop.add(grid)
        grid.show_all()
        pop.popup()
        e_nombre.grab_focus()
        self.pop_nueva = pop

    def crear_nota(self, nombre, carpeta="", plantilla=None, editar=True):
        """Crea la nota (si no existe) y la abre. Devuelve un texto con el problema, o None si salió bien."""
        nombre = nombre.strip()
        if nombre.lower().endswith(".md"):
            nombre = nombre[:-3]
        if not nombre:
            return tr("Ponle un nombre.")
        if re.search(r'[\\/:*?"<>|#^\[\]]', nombre) or nombre.startswith("."):
            return tr('El nombre no puede tener \\ / : * ? " < > | # ^ [ ] ni empezar con un punto.')
        destino = os.path.realpath(os.path.join(self.boveda.raiz, (carpeta or "").strip().strip("/")))
        if destino != self.boveda.raiz and not destino.startswith(self.boveda.raiz + os.sep):
            return tr("La carpeta tiene que estar dentro del vault.")
        ruta = os.path.join(destino, nombre + ".md")
        rel = os.path.relpath(ruta, self.boveda.raiz)
        if not os.path.exists(ruta):
            try:
                os.makedirs(destino, exist_ok=True)
                with open(ruta, "x", encoding="utf-8") as f:
                    f.write(self._aplicar_plantilla(plantilla, nombre) if plantilla else "")
            except OSError as e:
                return tr("No se pudo crear: {e}", e=e)
            self.escanear_ya()
        self.abrir(rel)
        if editar and self.rel == rel:
            self.btn_editar.set_active(True)
            buf = self.texto.get_buffer()
            buf.place_cursor(buf.get_end_iter())
            self.texto.grab_focus()
        return None

    def crear_desde_enlace(self, nombre, desde):
        """Clic en un [[enlace]] a una nota que no existe: se crea, donde Obsidian la crearía.
        Si en esa ruta no está pero hay una nota con ese nombre en otra carpeta (la movieron), se ofrece abrir esa."""
        parecidas = self.boveda.i.por_nombre.get(os.path.basename(nombre.split("#")[0]).lower().removesuffix(".md"), [])
        if parecidas:
            otra = Indice._cercana(parecidas, desde)
            d = Gtk.MessageDialog(
                transient_for=self.app.win,
                modal=True,
                message_type=Gtk.MessageType.QUESTION,
                buttons=Gtk.ButtonsType.NONE,
                text=tr("«{nombre}» no existe en esa ruta", nombre=nombre),
            )
            d.format_secondary_text(
                tr("Pero hay una nota con ese nombre en:\n{otra}\n\nQuizás la movieron de carpeta.", otra=otra[:-3])
            )
            d.add_button(tr("Cancelar"), Gtk.ResponseType.CANCEL)
            d.add_button(tr("Crear una nueva"), 1)
            d.add_button(tr("Abrir esa"), 2).get_style_context().add_class("suggested-action")
            d.set_default_response(2)
            r = d.run()
            d.destroy()
            if r == 2:
                return self.abrir(otra)
            if r != 1:
                return
        carpeta = ""
        if "/" in nombre:
            carpeta, nombre = nombre.rsplit("/", 1)
        else:
            lugar = self.boveda.config.get("newFileLocation", "root")
            if lugar == "current":
                carpeta = os.path.dirname(desde or "")
            elif lugar == "folder":
                carpeta = self.boveda.config.get("newFileFolderPath", "")
        problema = self.crear_nota(nombre.split("#")[0], carpeta)
        if problema:
            self.app.aviso(tr("No pude crear la nota"), problema)

    def borrar(self, rel=None):
        rel = rel or self.rel
        if not rel:
            return
        nombre = os.path.basename(rel)
        if not self.app.confirmar(
            tr("¿Mover «{nombre}» a la papelera?", nombre=nombre),
            tr(
                "La puedes recuperar desde la papelera del sistema. Los enlaces que apuntan a ella van a quedar "
                "como notas por crear."
            ),
            tr("Mover a la papelera"),
        ):
            return
        if rel == self.rel:
            self.guardar_nota()
        try:
            Gio.File.new_for_path(self.boveda.ruta(rel)).trash(None)
        except GLib.Error as e:
            return self.app.aviso(tr("No se pudo mover a la papelera"), e.message)
        self.historial = [r for r in self.historial if r != rel]
        self.adelante = [r for r in self.adelante if r != rel]
        self.recientes = [r for r in self.recientes if r != rel]
        if rel == self.rel:
            self.rel = self.disco = None
            self.editando = self.sucio = False
            self._mostrar_vacio(tr("«{nombre}» está en la papelera.", nombre=nombre))
        self.escanear_ya()
        self._actualizar_cabecera()

    # --- renombrar y mover ---
    def _resolver_md(self, url, desde):
        """[x](url.md) escrito en la nota «desde» → (nota a la que apunta, si era relativo a la nota)."""
        limpio = unquote(url)
        relativa = os.path.normpath(os.path.join(os.path.dirname(desde), limpio))
        if not relativa.startswith("..") and relativa in self.boveda.i.notas:
            return relativa, True
        raiz = os.path.normpath(limpio.lstrip("/"))
        return (raiz, False) if raiz in self.boveda.i.notas else (None, True)

    def dialogo_renombrar(self, rel=None):
        rel = rel or self.rel
        if not self.boveda or not rel or not self.es_nota(rel):
            return
        if not self.guardar_nota():
            return
        self.boveda.i = self.boveda.escanear()  # los enlaces al día antes de decidir qué cambiar
        entrantes = self.boveda.i.entrantes.get(rel, set())
        d = Gtk.Dialog(title=tr("Renombrar o mover la nota"), transient_for=self.app.win, modal=True, use_header_bar=True)
        d.add_button(tr("Cancelar"), Gtk.ResponseType.CANCEL)
        ok = d.add_button(tr("Renombrar"), Gtk.ResponseType.OK)
        ok.get_style_context().add_class("suggested-action")
        d.set_default_response(Gtk.ResponseType.OK)
        caja = d.get_content_area()
        caja.set_spacing(8)
        caja.set_border_width(14)
        caja.add(Gtk.Label(label=tr("Carpeta y nombre dentro del vault (sin .md):"), xalign=0))
        entrada = Gtk.Entry(text=rel[:-3], activates_default=True, width_chars=60)
        caja.add(entrada)
        aviso = Gtk.Label(xalign=0, wrap=True, max_width_chars=70)
        aviso.get_style_context().add_class("info-git")
        aviso.set_text(
            tr("Se actualizan los enlaces en {notas} que apuntan a esta.", notas=plural(len(entrantes), "nota"))
            if entrantes
            else tr("Ninguna nota enlaza a esta.")
        )
        caja.add(aviso)
        error = Gtk.Label(xalign=0, wrap=True)
        error.get_style_context().add_class("estado-atencion")
        caja.add(error)
        d.show_all()
        entrada.grab_focus()
        while d.run() == Gtk.ResponseType.OK:
            problema = self.renombrar(rel, entrada.get_text())
            if not problema:
                break
            error.set_text(problema)
        d.destroy()

    @staticmethod
    def _misma(a, b):
        try:
            return os.path.samefile(a, b)
        except OSError:
            return False

    def renombrar(self, viejo, destino):
        """Renombra o mueve una nota y arregla los enlaces que apuntan a ella (como Obsidian). Devuelve el problema o None."""
        destino = destino.strip().strip("/")
        if destino.lower().endswith(".md"):
            destino = destino[:-3]
        nombre = os.path.basename(destino)
        if not nombre:
            return tr("Ponle un nombre.")
        if re.search(r'[\\:*?"<>|#^\[\]]', nombre) or nombre.startswith("."):
            return tr('El nombre no puede tener \\ : * ? " < > | # ^ [ ] ni empezar con un punto.')
        b, i = self.boveda, self.boveda.i
        nuevo = os.path.relpath(os.path.realpath(os.path.join(b.raiz, destino + ".md")), b.raiz)
        if nuevo.startswith(".."):
            return tr("Tiene que quedar dentro del vault.")
        if nuevo == viejo:
            return None
        # Cambiar solo mayúsculas (ideas → Ideas) se deja si el destino es la misma nota (un disco que no distingue
        # mayúsculas). En Linux ideas.md e Ideas.md pueden ser dos notas: renombrar pisaba la otra sin avisar.
        if os.path.lexists(b.ruta(nuevo)) and not (nuevo.lower() == viejo.lower() and self._misma(b.ruta(nuevo), b.ruta(viejo))):
            return tr("Ya hay una nota con ese nombre en esa carpeta.")
        unico = not any(os.path.basename(r)[:-3].lower() == nombre.lower() for r in i.notas if r != viejo)
        cambios, total = {}, 0
        for nota in set(i.entrantes.get(viejo, ())) | {viejo}:
            carpeta_nueva = os.path.dirname(nuevo if nota == viejo else nota)

            def cambio(dest, es_md, nota=nota, carpeta_nueva=carpeta_nueva):
                if es_md:
                    objetivo, relativo = self._resolver_md(dest, nota)
                    if objetivo is None or (objetivo != viejo and nota != viejo) or not relativo and objetivo != viejo:
                        return None
                    final = nuevo if objetivo == viejo else objetivo
                    return url_md(os.path.relpath(final, carpeta_nueva) if relativo else final, dest)
                if i.resolver(dest, nota) != viejo:
                    return None
                con_md = dest.lower().endswith(".md")
                texto = nuevo[:-3] if ("/" in dest or not unico) else nombre
                return texto + (".md" if con_md else "")

            try:
                original = leer_texto(b.ruta(nota), estricto=True)  # una que no es UTF-8 no se reescribe
            except OSError:
                continue
            texto, n = reescribir_enlaces(original, cambio)
            if n or nota == viejo:
                cambios[nota] = (original, texto)
                total += n
        try:
            os.makedirs(os.path.dirname(b.ruta(nuevo)), exist_ok=True)
            os.rename(b.ruta(viejo), b.ruta(nuevo))
            for nota, (original, texto) in cambios.items():
                if texto != original:
                    escribir_texto(b.ruta(nuevo if nota == viejo else nota), texto)
        except OSError as e:
            return tr("No se pudo: {e}", e=e)
        # La historia, las recientes y lo que estabas leyendo pasan al nombre nuevo
        reemplazar = lambda r: nuevo if r == viejo else r
        self.historial = [reemplazar(r) for r in self.historial]
        self.adelante = [reemplazar(r) for r in self.adelante]
        self.recientes = [reemplazar(r) for r in self.recientes]
        if viejo in self.posiciones:
            self.posiciones[nuevo] = self.posiciones.pop(viejo)
        self.expandidas.add(os.path.dirname(nuevo))
        abierta = self.rel == viejo
        if abierta:
            self.rel = None
        self.escanear_ya()
        if abierta:
            self.abrir(nuevo, historial=False)
        elif self.rel in cambios:
            self._cargar_disco()
            self.render(frac=self.frac) if not self.editando else self._cargar_editor()
        notas = len([n for n, (o, t) in cambios.items() if o != t and n != viejo])
        self._estado(
            segun(
                total,
                "renombrada · {n} enlace actualizado en {notas}",
                "renombrada · {n} enlaces actualizados en {notas}",
                notas=plural(notas, "nota"),
            )
            if total
            else tr("renombrada")
        )
        self.app.sesion_cambiada()
        return None

    # --- enlaces rotos de notas que se movieron ---
    def enlaces_rotos(self):
        """Enlaces que ya no llevan a ninguna nota pero hay una sola nota con ese nombre (seguramente se movió).
        → [(nota, destino escrito, nota nueva, es_md)]"""
        i = self.boveda.i
        plantillas, _ = self._carpeta_config("templates.json", "templates")
        propuestas = []
        for rel in sorted(i.notas, key=str.lower):
            if rel.startswith(plantillas + "/"):
                continue
            try:
                texto = leer_texto(self.boveda.ruta(rel))
            except OSError:
                continue

            def mirar(dest, es_md, rel=rel):
                if es_md:
                    if self._resolver_md(dest, rel)[0]:
                        return None
                    base = os.path.normpath(unquote(dest)).lstrip("./")
                elif not dest or i.resolver(dest, rel) or i.adjunto(dest, rel):
                    return None
                else:
                    base = dest
                candidatas = i.por_nombre.get(os.path.basename(base).lower().removesuffix(".md"), [])
                if len(candidatas) > 1:
                    prefijo = os.path.dirname(base).lower()
                    candidatas = [c for c in candidatas if prefijo and c.lower().startswith(prefijo + "/")]
                if len(candidatas) == 1 and candidatas[0] != rel:
                    propuestas.append((rel, dest, candidatas[0], es_md))
                return None

            reescribir_enlaces(texto, mirar)
        return propuestas

    def dialogo_reparar(self):
        if not self.boveda or not self.guardar_nota():
            return
        self.boveda.i = self.boveda.escanear()
        propuestas = self.enlaces_rotos()
        if not propuestas:
            return self.app.aviso(
                tr("No hay enlaces para reparar"),
                tr("No encontré enlaces rotos que apunten a una nota que se haya movido de carpeta."),
            )
        d = Gtk.Dialog(
            title=tr("Reparar enlaces a notas que se movieron"),
            transient_for=self.app.win,
            modal=True,
            use_header_bar=True,
            default_width=980,
            default_height=560,
        )
        d.add_button(tr("Cancelar"), Gtk.ResponseType.CANCEL)
        ok = d.add_button(tr("Reparar {enlaces}", enlaces=plural(len(propuestas), "enlace")), Gtk.ResponseType.OK)
        ok.get_style_context().add_class("suggested-action")
        caja = d.get_content_area()
        caja.set_spacing(8)
        caja.set_border_width(12)
        explicacion = Gtk.Label(xalign=0, wrap=True)
        explicacion.set_text(
            tr(
                "Estos enlaces apuntan a una ruta donde ya no está la nota, pero hay una sola nota con ese "
                "nombre en otra carpeta. Destilda los que no quieras cambiar."
            )
        )
        caja.add(explicacion)
        modelo = Gtk.ListStore(bool, str, str, str, int)
        for k, (rel, dest, nueva, _es_md) in enumerate(propuestas):
            modelo.append([True, rel[:-3], dest, nueva[:-3], k])
        vista = Gtk.TreeView(model=modelo)
        marca = Gtk.CellRendererToggle()

        def alternar(_r, camino):
            modelo[camino][0] = not modelo[camino][0]
            ok.set_label(tr("Reparar {enlaces}", enlaces=plural(sum(1 for f in modelo if f[0]), "enlace")))

        marca.connect("toggled", alternar)
        vista.append_column(Gtk.TreeViewColumn("", marca, active=0))
        for titulo, col in ((tr("En la nota"), 1), (tr("Enlace roto"), 2), (tr("Pasa a apuntar a"), 3)):
            celda = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.START)
            columna = Gtk.TreeViewColumn(titulo, celda, text=col)
            columna.set_resizable(True)
            columna.set_expand(True)
            vista.append_column(columna)
        scroll = Gtk.ScrolledWindow(vexpand=True)
        scroll.add(vista)
        caja.add(scroll)
        d.show_all()
        r = d.run()
        elegidas = [propuestas[f[4]] for f in modelo if f[0]]
        d.destroy()
        if r == Gtk.ResponseType.OK and elegidas:
            notas, total = self.reparar(elegidas)
            en = plural(notas, "nota")
            self._estado(segun(total, "{n} enlace reparado en {notas}", "{n} enlaces reparados en {notas}", notas=en))

    def reparar(self, propuestas):
        por_nota = {}
        for rel, dest, nueva, es_md in propuestas:
            por_nota.setdefault(rel, {})[(dest, es_md)] = nueva
        total = 0
        for rel, arreglos in por_nota.items():

            def cambio(dest, es_md, rel=rel, arreglos=arreglos):
                nueva = arreglos.get((dest, es_md))
                if not nueva:
                    return None
                if es_md:
                    return url_md(os.path.relpath(nueva, os.path.dirname(rel)), dest)
                return nueva[:-3] + (".md" if dest.lower().endswith(".md") else "")

            try:
                original = leer_texto(self.boveda.ruta(rel), estricto=True)  # una que no es UTF-8 no se reescribe
                texto, n = reescribir_enlaces(original, cambio)
                if n:
                    escribir_texto(self.boveda.ruta(rel), texto)
                    total += n
            except OSError:
                continue
        self.escanear_ya()
        if self.rel in por_nota:
            self._cargar_disco()
            self.render(frac=self.frac) if not self.editando else self._cargar_editor()
        return len(por_nota), total

    # --- pasarle notas a un agente ---
    @staticmethod
    def _nombre_proyecto(p):
        return f"{p.padre.nombre} › {p.nombre}" if p.padre else p.nombre

    def _destinos_agente(self):
        """Los proyectos (y tareas) que tienen un agente corriendo: el que tienes elegido primero."""
        elegido = self.app.seleccionado()
        destinos = []
        for p in sorted(self.app.todos(), key=lambda p: p is not elegido):
            if not p.abierto:
                continue
            panel = p.panel_agente()
            if panel:
                destinos.append((p, panel))
        return destinos

    def _menu_agente(self, boton):
        menu = Gtk.Menu()
        destinos = self._destinos_agente()
        seleccion = (self._seleccion_editor() if self.editando else self.seleccion).strip()
        if not destinos:
            item = Gtk.MenuItem(label=tr("No hay ningún agente abierto en tus proyectos"))
            item.set_sensitive(False)
            menu.append(item)
        for p, panel in destinos:
            item = Gtk.MenuItem(
                label=tr(
                    "Mencionar esta nota a {nombre_agente} en {nombre_proyecto}",
                    nombre_agente=nombre_agente(panel.agente),
                    nombre_proyecto=self._nombre_proyecto(p),
                )
            )
            item.connect("activate", lambda _i, p=p, panel=panel: self.pasar_al_agente(p, panel, None))
            menu.append(item)
        if destinos and seleccion:
            menu.append(Gtk.SeparatorMenuItem())
            for p, panel in destinos:
                item = Gtk.MenuItem(
                    label=tr(
                        "Pasar lo que marcaste a {nombre_agente} en {nombre_proyecto}",
                        nombre_agente=nombre_agente(panel.agente),
                        nombre_proyecto=self._nombre_proyecto(p),
                    )
                )
                item.connect("activate", lambda _i, p=p, panel=panel: self.pasar_al_agente(p, panel, seleccion))
                menu.append(item)
        menu.show_all()
        menu.attach_to_widget(boton, None)
        menu.popup_at_widget(boton, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)
        self.menu = menu

    def pasar_al_agente(self, p, panel, seleccion, rel=None):
        """Escribe @nota (o lo que marcaste, citado) en ese agente, sin enviarlo: tú agregas qué quieres que haga."""
        if panel.estado == "atencion":
            return self.app.aviso(
                tr("{nombre_agente} está esperando que le des un permiso", nombre_agente=nombre_agente(panel.agente)),
                tr("Respóndele primero en su terminal y vuelve a intentar."),
            )
        ruta = self.boveda.ruta(rel or self.rel)
        referencia = f'@"{ruta}"' if " " in ruta else f"@{ruta}"
        if seleccion:
            cita = "\n".join("> " + linea for linea in seleccion.splitlines())
            texto = f"{cita}\n(de {referencia})\n"
        else:
            texto = referencia + " "
        self.guardar_nota()
        if self.modo == "completo":
            self.poner_modo("oculto")
        self.app.lista.select_row(p.fila)
        p.mostrar_vista("terminales")
        panel.term.paste_text(texto)
        GLib.idle_add(panel.enfocar)

    # --- menú ⋯ ---
    def _menu_mas(self, boton):
        menu = Gtk.Menu()

        def item(texto, fn, activo=True, en=menu):
            i = Gtk.MenuItem(label=texto)
            i.set_sensitive(activo)
            i.connect("activate", lambda *_: fn())
            en.append(i)
            return i

        nota = self.es_nota()
        item(tr("Abrir en Obsidian"), self.abrir_en_obsidian, nota)
        item(tr("Mostrar en la carpeta"), lambda: self.abrir_externo(Path(self._ruta()).parent.as_uri()), bool(self.rel))
        item(tr("Copiar la ruta"), lambda: self._copiar(self._ruta()), bool(self.rel))
        item(tr("Copiar el enlace [[…]]"), lambda: self._copiar(f"[[{os.path.basename(self.rel)[:-3]}]]"), nota)
        item(tr("Renombrar o mover…"), lambda: self.dialogo_renombrar(), nota)
        menu.append(Gtk.SeparatorMenuItem())
        recientes = Gtk.Menu()
        for rel in [r for r in self.recientes if r != self.rel][:12]:
            item(
                os.path.basename(rel)[:-3] if rel.endswith(".md") else os.path.basename(rel),
                lambda rel=rel: self.abrir(rel),
                True,
                recientes,
            )
        item(tr("Recientes"), lambda: None, len(recientes.get_children()) > 0).set_submenu(recientes)
        menu.append(Gtk.SeparatorMenuItem())
        for raiz in vaults_obsidian():
            actual = bool(self.boveda) and os.path.realpath(raiz) == self.boveda.raiz
            i = item(("● " if actual else "    ") + f"Vault {os.path.basename(raiz)}", lambda raiz=raiz: self.usar_vault(raiz))
            i.set_tooltip_text(bonita(raiz))
        item(tr("Elegir otra carpeta de notas…"), self.elegir_vault)
        item(tr("Volver a leer el vault"), self.escanear, bool(self.boveda))
        item(tr("Reparar enlaces a notas movidas…"), self.dialogo_reparar, bool(self.boveda))
        menu.append(Gtk.SeparatorMenuItem())
        item(tr("Mover esta nota a la papelera…"), lambda: self.borrar(), nota)
        menu.show_all()
        menu.attach_to_widget(boton, None)
        menu.popup_at_widget(boton, Gdk.Gravity.SOUTH_EAST, Gdk.Gravity.NORTH_EAST, None)
        self.menu = menu

    def _copiar(self, texto):
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(texto, -1)

    # --- atajos y sesión ---
    def atajo(self, mods, k):
        ctrl, shift, alt = primario(), Gdk.ModifierType.SHIFT_MASK, Gdk.ModifierType.MOD1_MASK
        if mods == ctrl and k == Gdk.KEY_e and self.es_nota():
            (self.btn_leer if self.editando else self.btn_editar).set_active(True)
            return True
        if mods == ctrl and k == Gdk.KEY_s:
            self.guardar_nota()
            return True
        if mods == ctrl and k == Gdk.KEY_n:
            self.dialogo_nueva()
            return True
        if mods == ctrl and k == Gdk.KEY_f and self.rel:
            self.abrir_busqueda_nota()
            return True
        if (mods == ctrl and k in (Gdk.KEY_o, Gdk.KEY_p, Gdk.KEY_f)) or (mods == ctrl | shift and k == Gdk.KEY_f):
            self.enfocar_busqueda()
            return True
        if mods == alt and k in (Gdk.KEY_Left, Gdk.KEY_Right):
            self.navegar(-1 if k == Gdk.KEY_Left else 1)
            return True
        return False

    def atajo_mac(self, mods, k):
        """Los del Vault en Mac: los mismos con Cmd, y además ⌘[ y ⌘] (atrás y adelante) y ⌘W, que cierra el Vault y no
        la terminal que quedó detrás."""
        if mods == primario() and k in (Gdk.KEY_bracketleft, Gdk.KEY_bracketright):
            self.navegar(-1 if k == Gdk.KEY_bracketleft else 1)
            return True
        if mods == primario() and k == Gdk.KEY_w:
            self.poner_modo("oculto")
            return True
        return self.atajo(mods, k)

    def usa_el_editor(self, mods, k):
        """¿Es ⌘B (negrita) escribiendo una nota? En Mac es también «Nueva tarea», y ahí gana el editor."""
        return self.texto.has_focus() and mods == primario() and k == Gdk.KEY_b

    def a_sesion(self):
        posiciones = dict(list(self.posiciones.items())[-40:])
        if self.rel:
            posiciones[self.rel] = self.frac
        return {
            "modo": self.modo,
            "previo": self.modo_previo,
            "vault": self.boveda.raiz if self.boveda else self.vault_guardado,
            "nota": self.rel or self.pendiente,
            "editando": self.editando,
            "arbol": dict(self.arbol_en),
            "ancho_arbol": self.division.get_position() if self.preparado else self.ancho_arbol,
            "costado": self.app.principal.get_position() if self.modo == "costado" else self.pos_costado,
            "expandidas": sorted(self.expandidas)[:400],
            "posiciones": {k: round(v, 4) for k, v in posiciones.items()},
            "recientes": self.recientes[:20],
        }

    def restaurar(self, datos):
        self.vault_guardado = datos.get("vault")
        self.pendiente = datos.get("nota")
        self.editar_al_abrir = bool(datos.get("editando"))
        self.modo_previo = datos.get("previo") if datos.get("previo") in ("completo", "costado") else "completo"
        for modo, visible in (datos.get("arbol") or {}).items():
            if modo in self.arbol_en:
                self.arbol_en[modo] = bool(visible)
        self.ancho_arbol = int(datos.get("ancho_arbol") or 260)
        self.pos_costado = datos.get("costado")
        self.expandidas = set(datos.get("expandidas") or [])
        self.posiciones = {k: float(v) for k, v in (datos.get("posiciones") or {}).items()}
        self.recientes = list(datos.get("recientes") or [])
        if datos.get("modo") in ("completo", "costado"):
            self.poner_modo(datos["modo"])
