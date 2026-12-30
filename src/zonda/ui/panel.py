"""Un panel: una terminal (o un agente) dentro de un proyecto."""

import json
import logging
import math
import os
import re
import shlex
import signal
import sys
import termios
import time
import uuid
from pathlib import Path

from zonda import config, cuentas, opencode
from zonda.agentes import (
    AGENTES,
    abierto_a_mano,
    agente_corriendo,
    agente_de,
    conversacion_codex,
    estado_por_titulo,
    notify_codex_original,
    tipo_de,
)
from zonda.archivos import nombre_visible
from zonda.colores import colores_terminal, tono
from zonda.config import (
    DIR,
    EVENTOS,
    GEMINI_SETTINGS,
    HOME,
    HOOKS,
    LINEAS_GUARDADAS,
    OPCIONES,
    SCROLL,
    carpeta_privada,
    leer_json,
)
from zonda.contexto import archivo_codex, descripcion, desde_codex, final_de, valido
from zonda.hooks import evento_valido
from zonda.idioma import tr
from zonda.plataforma import BANDERA_SHELL, ES_MAC, SHELL_ABIERTA, carpeta_de, comando_de, procesos_de_sesion, teclas
from zonda.sistema import SHELL, guarda_claves, proceso_al_frente, programa_al_frente
from zonda.textos import URL, bonita, plural
from zonda.ui import atajos, rueda
from zonda.ui.comandos import menu_comandos
from zonda.ui.gtk import Gdk, Gio, GLib, Gtk, Pango, Vte, primario
from zonda.ui.pedidos import menu_pedidos
from zonda.ui.tema import pintar

log = logging.getLogger(__name__)

PCRE2_MULTILINE = 0x00000400
PCRE2_CASELESS = 0x00000008


# ---------------------------------------------------------------------------
# Un panel = una terminal dentro de un proyecto o tarea
# ---------------------------------------------------------------------------


REABRIR = tr("Reabrir el panel cerrado   (Ctrl+Shift+R)")
PENDIENTE = tr("⏎ Enter para correr:")  # un comando restaurado que espera que lo corras
# Las que escribe Zonda, en cualquiera de los dos idiomas: no se guardan como si fueran de la terminal
PROPIAS = ("── restaurado de la sesión", "── restored from the session", "⏎ Enter para correr:", "⏎ Enter to run:")
RECUERDA = 10  # segundos que se recuerda un agente abierto a mano que ya no está: al apagar puede irse antes que Zonda
ESPERA_KILL = 3  # segundos que tiene lo de un panel cerrado para irse solo, antes del SIGKILL
ESPERA_OPENCODE = 20  # segundos que un mensaje espera a que OpenCode avise que ya cargó


def rematar(sesion):
    """SIGKILL a lo que siga vivo en la sesión de un panel ya cerrado: un programa que ignoró SIGHUP y SIGTERM (un
    agente colgado) quedaba corriendo sin terminal. Se vuelve a listar la sesión (no los pids de antes): si un pid se
    reusó, ya no está en ella."""
    try:
        pids = procesos_de_sesion(sesion)
    except OSError:
        return
    for pid in pids:
        if guarda_claves(pid):
            continue
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
        else:
            log.info("el proceso %s no se cerró con SIGTERM: SIGKILL", pid)


def rematar_al_salir(cerrados, espera=ESPERA_KILL):
    """Al salir de Zonda no hay después: se espera hasta `espera` segundos (solo si algo sigue vivo) y se remata.
    cerrados: lo que devolvió Panel.matar de cada panel, (shell, pids). La shell no cuenta: es hija de Zonda y queda
    como zombi hasta que se la recoja, aunque ya haya terminado."""
    otros = [pid for shell, pids in cerrados for pid in pids if pid != shell]
    limite = time.monotonic() + espera
    while otros and time.monotonic() < limite:
        time.sleep(0.05)
        otros = [pid for pid in otros if _existe(pid)]
    if otros:
        for shell, _ in cerrados:
            rematar(shell)


def _existe(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        pass
    return True


class Panel:
    def __init__(self, proyecto, datos):
        self.proyecto = proyecto
        self.app = proyecto.app
        self.id = datos.get("id") or uuid.uuid4().hex[:12]
        self.cmd = datos.get("cmd", "")
        self.tipo = tipo_de(self.cmd)
        self.agente = agente_de(self.cmd)
        self.cuenta = self._cuenta_inicial(datos)
        self.cwd = datos.get("cwd") or proyecto.ruta
        self.sesion_agente = datos.get("sesion") or datos.get("claude_session")
        self.transcript = datos.get("transcript")
        self.continuar = bool(datos.get("continuar"))
        # Era una terminal donde abriste el agente a mano: cuando sales de él, vuelve a serlo (ver _volver_a_terminal)
        self.a_mano = bool(datos.get("a_mano")) and self.tipo == "agente"
        self.inicial = datos.get("inicial")  # se usa solo la primera vez: instrucción para el agente o comando de preparación
        self.estado = "inactivo"
        self.pid = None
        self.terminado = False
        self.sucio = False
        self.inicio = 0.0
        archivo = EVENTOS / f"{self.id}.json"
        self.mtime_evento = archivo.stat().st_mtime if archivo.exists() else 0
        self.contexto = None  # cuánto contexto usa el agente (contexto.py): el anillo junto a la lupa
        self._mtime_contexto = None
        self.por_enviar = None  # un mensaje que espera a que el agente termine de cargar (OpenCode)
        self._codex = (None, None, 0.0)  # (conversación, su archivo, cuándo se buscó)
        self._visto_a_mano = (None, 0.0)  # (el agente abierto a mano en esta terminal, cuándo se vio)
        self._apretado = None  # dónde empezó el arrastre del mouse (para elegir_como_terminal)
        self._con_rueda = False  # mientras se le da a la terminal un gesto del trackpad (solo en Mac)
        self._con_option = False  # mientras se le da a la terminal una tecla con Option (solo en Mac)
        self._repitiendo = False
        self._eleccion_repetida = False
        self._crear_widgets()

    # --- widgets ---
    def _crear_widgets(self):
        self.caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.caja.get_style_context().add_class("panel")

        cabecera = self.cabecera = Gtk.Box(spacing=6)
        cabecera.get_style_context().add_class("cabecera-panel")
        self.titulo = Gtk.Label(xalign=0)
        self.titulo.set_ellipsize(Pango.EllipsizeMode.END)
        zona_titulo = Gtk.EventBox(tooltip_text=tr("Doble clic: maximizar / restaurar"))
        zona_titulo.add(self.titulo)
        zona_titulo.connect("button-press-event", self._click_cabecera)
        # Para la bandeja (ui/bandeja.py): desde cuándo está así, si terminó y no lo viste, y qué permiso pide
        self.desde, self.por_ver, self.mensaje = time.time(), False, None
        self.estado_lbl = Gtk.Label()
        self.estado_lbl.get_style_context().add_class("estado")
        cerrar = Gtk.Button.new_from_icon_name("window-close-symbolic", Gtk.IconSize.MENU)
        cerrar.set_relief(Gtk.ReliefStyle.NONE)
        cerrar.set_tooltip_text(teclas(tr("Cerrar este panel (Ctrl+Shift+W)")))
        cerrar.connect("clicked", lambda *_: self.proyecto.cerrar_panel(self))
        menu = Gtk.Menu()
        self.item_comandos = Gtk.MenuItem(label=tr("Comandos"))  # su submenú se arma al abrir: tus comandos pueden cambiar
        menu.append(self.item_comandos)
        self.item_pedidos = Gtk.MenuItem(label=tr("Pedidos al agente"))
        menu.append(self.item_pedidos)
        menu.append(Gtk.SeparatorMenuItem())
        for texto, fn in [
            (teclas(tr("Buscar…   (Ctrl+Shift+F)")), lambda *_: self.abrir_busqueda()),
            (None, None),
            (teclas(tr("Terminal al lado   (Ctrl+Shift+E)")), lambda *_: self.proyecto.dividir(self, "h")),
            (teclas(tr("Terminal abajo   (Ctrl+Shift+O)")), lambda *_: self.proyecto.dividir(self, "v")),
            (tr("Agente al lado"), lambda *_: self.proyecto.dividir(self, "h", self.proyecto.cmd_agente())),
            (tr("Agente abajo"), lambda *_: self.proyecto.dividir(self, "v", self.proyecto.cmd_agente())),
            (None, None),
            (teclas(tr("Maximizar / restaurar   (Ctrl+Shift+X)")), lambda *_: self.proyecto.alternar_zoom(self)),
            (teclas(tr("Cerrar panel   (Ctrl+Shift+W)")), lambda *_: self.proyecto.cerrar_panel(self)),
            (teclas(REABRIR), lambda *_: self.app.reabrir_panel()),
        ]:
            item = Gtk.SeparatorMenuItem() if texto is None else Gtk.MenuItem(label=texto)
            if fn:
                item.connect("activate", fn)
            menu.append(item)
        menu.show_all()
        self.item_reabrir = menu.get_children()[-1]
        self.items_agente = [i for i in menu.get_children() if i.get_label() in (tr("Agente al lado"), tr("Agente abajo"))]
        self.nombrar_agente()
        mas = self.boton_mas = Gtk.MenuButton(
            popup=menu,
            relief=Gtk.ReliefStyle.NONE,
            tooltip_text=tr("Tus comandos y pedidos, dividir, maximizar, cerrar"),
            image=Gtk.Image.new_from_icon_name("view-more-symbolic", Gtk.IconSize.MENU),
        )
        mas.connect("toggled", self._al_abrir_menu)
        self.lupa = Gtk.Button.new_from_icon_name("edit-find-symbolic", Gtk.IconSize.MENU)
        self.lupa.set_relief(Gtk.ReliefStyle.NONE)
        self.lupa.set_tooltip_text(teclas(tr("Buscar en esta terminal (Ctrl+Shift+F)")))
        self.lupa.connect(
            "clicked", lambda *_: self.cerrar_busqueda() if self.buscador.get_reveal_child() else self.abrir_busqueda()
        )
        cabecera.pack_start(zona_titulo, True, True, 0)
        cabecera.pack_end(cerrar, False, False, 0)
        cabecera.pack_end(mas, False, False, 0)
        # El contexto que usa el agente: un anillo que se va llenando, como en Claude desktop. El detalle, al pasar
        # el mouse. Solo en los paneles de agente, y cuando el agente lo informa (Claude Code, Codex).
        self.anillo = Gtk.DrawingArea(valign=Gtk.Align.CENTER)
        self.anillo.set_size_request(16, 16)
        self.anillo.set_no_show_all(True)
        self.anillo.connect("draw", self._dibujar_anillo)
        cabecera.pack_end(self.lupa, False, False, 0)
        cabecera.pack_end(self.anillo, False, False, 2)
        cabecera.pack_end(self.estado_lbl, False, False, 0)
        self.pintar_cabecera(self.proyecto.color_efectivo())

        t = self.term = Vte.Terminal()
        t.set_scrollback_lines(10000)
        t.set_font(Pango.FontDescription(self.app.fuente))
        t.set_font_scale(self.app.escala)
        self.aplicar_colores()
        t.set_mouse_autohide(True)
        t.set_allow_hyperlink(True)
        try:
            t.match_add_regex(Vte.Regex.new_for_match(URL, -1, PCRE2_MULTILINE), 0)
        except GLib.Error:
            pass
        t.connect("child-exited", self._al_terminar)
        t.connect("contents-changed", self._al_cambiar)
        t.connect("bell", lambda *_: time.time() - self.inicio > 8 and self.proyecto.marcar_actividad(campana=True))
        t.connect("focus-in-event", self._al_enfocar)
        t.connect("key-press-event", self._tecla)
        t.connect("button-press-event", self._click)
        t.connect("button-release-event", self._soltar)
        if ES_MAC:
            t.connect("scroll-event", self._rueda)
        if hasattr(Vte, "TERMPROP_XTERM_TITLE"):
            t.connect(
                "termprop-changed",
                lambda term, nombre: (
                    nombre == Vte.TERMPROP_XTERM_TITLE and self._al_cambiar_titulo(term.get_termprop_string(nombre)[0])
                ),
            )
        else:
            t.connect("window-title-changed", lambda term: self._al_cambiar_titulo(term.get_window_title()))

        cuerpo = Gtk.Box()
        cuerpo.pack_start(t, True, True, 0)
        cuerpo.pack_start(Gtk.Scrollbar(orientation=Gtk.Orientation.VERTICAL, adjustment=t.get_vadjustment()), False, False, 0)
        self.caja.pack_start(cabecera, False, False, 0)
        self.caja.pack_start(self._crear_busqueda(), False, False, 0)
        self.caja.pack_start(cuerpo, True, True, 0)
        self.actualizar_cabecera()

    # --- buscar en la terminal (Ctrl+Shift+F) ---
    def _crear_busqueda(self):
        self.buscador = Gtk.Revealer(transition_type=Gtk.RevealerTransitionType.SLIDE_DOWN, transition_duration=120)
        caja = Gtk.Box(spacing=4)
        caja.get_style_context().add_class("barra-busqueda")
        # Mínimo chico (se estira si hay lugar): si no, cada terminal exige ~450 px aunque la búsqueda esté cerrada
        self.entrada_busqueda = Gtk.SearchEntry(placeholder_text=tr("Buscar en esta terminal"), width_chars=6)
        self.entrada_busqueda.connect("search-changed", lambda *_: self._programar_busqueda())
        self.entrada_busqueda.connect("key-press-event", self._tecla_busqueda)
        self.lbl_coincidencias = Gtk.Label(margin_start=4, margin_end=4, ellipsize=Pango.EllipsizeMode.END)
        self.lbl_coincidencias.get_style_context().add_class("info-git")
        anterior = Gtk.Button.new_from_icon_name("go-up-symbolic", Gtk.IconSize.MENU)
        anterior.set_tooltip_text(tr("Anterior, más arriba (Enter)"))
        anterior.connect("clicked", lambda *_: self.buscar(-1))
        siguiente = Gtk.Button.new_from_icon_name("go-down-symbolic", Gtk.IconSize.MENU)
        siguiente.set_tooltip_text(tr("Siguiente, más abajo (Shift+Enter)"))
        siguiente.connect("clicked", lambda *_: self.buscar(1))
        self.btn_mayusculas = Gtk.ToggleButton(label="Aa", tooltip_text=tr("Distinguir mayúsculas y minúsculas"))
        self.btn_regex = Gtk.ToggleButton(label=".*", tooltip_text=tr("Expresión regular"))
        for b in (self.btn_mayusculas, self.btn_regex):
            b.connect("toggled", lambda *_: self._buscar_ahora())
        cerrar = Gtk.Button.new_from_icon_name("window-close-symbolic", Gtk.IconSize.MENU)
        cerrar.set_relief(Gtk.ReliefStyle.NONE)
        cerrar.set_tooltip_text(tr("Cerrar la búsqueda (Esc)"))
        cerrar.connect("clicked", lambda *_: self.cerrar_busqueda())
        # Todo menos la «×» va en algo que se puede recortar: abierta, la barra pedía 356 px y el panel empujaba a los de
        # al lado hasta dejarlos en 160. Ahora, en un panel angosto, se corta por la derecha (Enter y Shift+Enter igual
        # buscan) y cerrar queda siempre a la vista.
        interior = Gtk.Box(spacing=4)
        interior.pack_start(self.entrada_busqueda, True, True, 0)
        interior.pack_start(self.lbl_coincidencias, False, False, 0)
        for w in (anterior, siguiente, self.btn_mayusculas, self.btn_regex):
            interior.pack_start(w, False, False, 0)
        recorte = Gtk.ScrolledWindow(
            hscrollbar_policy=Gtk.PolicyType.EXTERNAL, vscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True
        )
        recorte.add(interior)
        caja.pack_start(recorte, True, True, 0)
        caja.pack_end(cerrar, False, False, 0)
        self.buscador.add(caja)
        # Cerrada, la barra se oculta del todo: un Revealer cerrado igual pide el ancho de lo que tiene adentro, y
        # cada terminal exigiría ~300 px (con dos al lado y el visor de archivos, la ventana se agrandaba)
        caja.show_all()
        self.buscador.set_no_show_all(True)
        self.buscador.connect("notify::child-revealed", lambda r, _: r.get_child_revealed() or r.hide())
        self._busqueda_pendiente = None
        return self.buscador

    def abrir_busqueda(self):
        self.proyecto.mostrar_vista("terminales")
        if self.proyecto.zoom and self.proyecto.zoom is not self:
            self.proyecto.alternar_zoom(self)  # otro estaba maximizado: se maximiza este, que es donde buscas
        self.buscador.show()
        self.buscador.set_reveal_child(True)
        self.entrada_busqueda.grab_focus()
        if self.entrada_busqueda.get_text():
            self.entrada_busqueda.select_region(0, -1)
            self._buscar_ahora()

    def cerrar_busqueda(self):
        self.buscador.set_reveal_child(False)
        self.term.search_set_regex(None, 0)
        self.enfocar()

    def _programar_busqueda(self):
        # Espera a que termines de escribir un poquito antes de buscar
        if self._busqueda_pendiente:
            GLib.source_remove(self._busqueda_pendiente)
        self._busqueda_pendiente = GLib.timeout_add(150, self._buscar_ahora)

    def _patron(self):
        texto = self.entrada_busqueda.get_text()
        return texto if self.btn_regex.get_active() else re.escape(texto)

    def _buscar_ahora(self):
        self._busqueda_pendiente = None
        texto = self.entrada_busqueda.get_text()
        ctx = self.entrada_busqueda.get_style_context()
        ctx.remove_class("error")
        if not texto:
            self.term.search_set_regex(None, 0)
            self.lbl_coincidencias.set_text("")
            return False
        mayus = self.btn_mayusculas.get_active()
        try:
            regex = Vte.Regex.new_for_search(self._patron(), -1, PCRE2_MULTILINE | (0 if mayus else PCRE2_CASELESS))
        except GLib.Error:
            ctx.add_class("error")
            self.lbl_coincidencias.set_text(tr("expresión no válida"))
            return False
        self.term.search_set_regex(regex, 0)
        self.term.search_set_wrap_around(True)
        n = self._contar(mayus)
        if n == 0:
            ctx.add_class("error")
            self.lbl_coincidencias.set_text(tr("sin resultados"))
            return False
        self.lbl_coincidencias.set_text("" if n is None else (f"{n}+" if n >= 9999 else plural(n, "resultado")))
        if self.term.get_realized():  # en una terminal que no está en pantalla, VTE aborta todo Zonda al marcar
            self.term.unselect_all()
            self.term.search_find_previous()  # el más reciente: desde abajo hacia arriba
        return False

    def _contar(self, mayus):
        try:
            patron = re.compile(self._patron(), 0 if mayus else re.IGNORECASE)
            flujo = Gio.MemoryOutputStream.new_resizable()
            self.term.write_contents_sync(flujo, Vte.WriteFlags.DEFAULT, None)
            flujo.close()
            texto = flujo.steal_as_bytes().get_data().decode("utf-8", "replace")
        except (re.error, GLib.Error):
            return None  # p. ej. una regex que entiende VTE pero no Python: se busca igual, sin contar
        n = 0
        for _ in patron.finditer(texto):
            n += 1
            if n >= 9999:
                break
        return n

    def buscar(self, direccion):
        if not self.entrada_busqueda.get_text():
            return
        if not self.term.search_get_regex():
            self._buscar_ahora()
            return
        if not self.term.get_realized():
            return
        encontrado = self.term.search_find_previous() if direccion < 0 else self.term.search_find_next()
        if not encontrado:
            self.entrada_busqueda.get_style_context().add_class("error")

    def _tecla_busqueda(self, entrada, ev):
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.buscar(1 if ev.state & Gdk.ModifierType.SHIFT_MASK else -1)
            return True
        if ev.keyval == Gdk.KEY_Escape:
            self.cerrar_busqueda()
            return True
        return False

    def aplicar_colores(self):
        texto, fondo, paleta = colores_terminal()
        self.term.set_colors(self.app.color(texto), self.app.color(fondo), [self.app.color(c) for c in paleta])

    def pintar_cabecera(self, color):
        pintar(
            self.cabecera,
            f".cabecera-panel {{ background: alpha({color}, 0.16); }}"
            f".panel.activo .cabecera-panel {{ background: alpha({color}, 0.42); }}"
            if color
            else None,
        )

    def _click_cabecera(self, widget, ev):
        if ev.type == Gdk.EventType._2BUTTON_PRESS and ev.button == 1:
            self.proyecto.alternar_zoom(self)
            return True
        return False

    def _cuenta_inicial(self, datos):
        """Con qué cuenta de su agente corre (cuentas.py). Se guarda con el panel: su conversación vive en la carpeta
        de esa cuenta, aunque después cambies la del proyecto."""
        if not self.agente:
            return None
        if "cuenta" in datos:
            return datos["cuenta"] if isinstance(datos["cuenta"], str) and datos["cuenta"] else None
        if datos.get("sesion") or datos.get("claude_session"):
            return None  # una conversación de antes de elegir cuenta: es de la carpeta de siempre
        # La del proyecto es de su agente: un Codex abierto al lado de un proyecto de Claude usa la de siempre
        return self.proyecto.cuenta if self.agente == self.proyecto.agente else None

    def carpeta_cuenta(self):
        """La carpeta de su cuenta, o None si usa la de siempre."""
        return cuentas.carpeta(self.cuenta, agente=self.agente)

    def nombrar_agente(self):
        """Los ítems «Claude al lado / abajo» del menú dicen el agente del proyecto."""
        nombre = self.proyecto.nombre_agente()
        for item, donde in zip(self.items_agente, (tr("al lado"), tr("abajo")), strict=False):
            item.set_label(f"{nombre} {donde}")

    def actualizar_cabecera(self):
        if self.tipo == "agente":
            nombre = cuentas.nombre(self.cuenta, agente=self.agente) or AGENTES[self.agente]["nombre"]
            nombre = f"{AGENTES[self.agente]['glifo']} {nombre}"
        else:
            nombre = tr("terminal") if self.tipo == "terminal" else self.cmd
        carpeta = nombre_visible(bonita(self.cwd_actual()))
        maximizado = tr("⤢ maximizado   ·   ") if self.proyecto.zoom is self else ""
        self.titulo.set_text(f"{maximizado}{nombre}   ·   {carpeta}")
        textos = {"trabajando": tr("trabajando…"), "atencion": tr("necesita permiso"), "listo": tr("listo")}
        ctx = self.estado_lbl.get_style_context()
        for e in ("trabajando", "atencion", "listo"):
            ctx.remove_class(f"estado-{e}")
        if self.tipo == "agente" and self.estado in textos:
            ctx.add_class(f"estado-{self.estado}")
            self.estado_lbl.set_text("● " + textos[self.estado])
        else:
            self.estado_lbl.set_text("")

    # --- proceso ---
    def argv(self):
        inicial, self.inicial = self.inicial, None
        if self.tipo == "terminal":
            if inicial:
                return [SHELL, BANDERA_SHELL, f"{inicial}; exec {shlex.join([SHELL, *SHELL_ABIERTA])}"]
            return [SHELL, *SHELL_ABIERTA]
        if self.tipo == "agente":
            linea = self._linea_agente(inicial)
            self.continuar = self.continuar and self.a_mano  # el que abriste a mano se vuelve a guardar para retomarlo
        else:
            linea = self.cmd
        # -i carga tu ~/.bashrc (nvm, PATH, proxies). Al terminar queda una terminal abierta.
        return [SHELL, BANDERA_SHELL, f"{linea}; exec {shlex.join([SHELL, *SHELL_ABIERTA])}"]

    def _linea_agente(self, inicial):
        """El comando que abre el agente: retomando su conversación si había una, o con una instrucción inicial."""
        try:
            partes = shlex.split(self.cmd)
        except ValueError:
            partes = self.cmd.split()
        exe, resto = shlex.quote(partes[0]), "".join(" " + shlex.quote(x) for x in partes[1:])
        sid = self.sesion_agente
        if self.agente == "codex":
            # notify: Codex avisa al terminar cada turno (y así sabemos su id para retomarla después)
            opciones = (
                resto + " -c " + shlex.quote("notify=" + json.dumps([sys.executable, str(config.SCRIPT), "--hook", "codex"]))
            )
            prompt = f" {shlex.quote(inicial)}" if inicial else ""
            if sid and conversacion_codex(sid, self.carpeta_cuenta()):
                return f"{exe} resume{opciones} {shlex.quote(sid)}{prompt}"
            if self.continuar and not inicial:
                return f"{exe} resume --last{opciones}"  # si no había ninguna ahí, empieza una nueva
            return f"{exe}{opciones}{prompt}"
        if self.agente == "gemini":
            base = exe + resto
            prompt = f" --prompt-interactive {shlex.quote(inicial)}" if inicial else ""
            if sid and (not self.transcript or Path(self.transcript).exists()):
                return f"{base} --resume {shlex.quote(sid)}{prompt}"
            if self.continuar and not inicial:
                return f"{base} --resume latest || {{ clear; {base}; }}"
            return base + prompt
        if self.agente == "opencode":
            base = exe + resto
            self.por_enviar = inicial  # sin --prompt: ver opencode.py
            if not opencode.sesion_valida(sid):
                return base  # sin «la última que tenías»: ídem
            return f"{base} --session {shlex.quote(sid)} || {{ clear; {base}; }}"  # si la borraste, una nueva
        base = f"{exe}{resto} --settings {shlex.quote(str(HOOKS))}"
        prompt = f" {shlex.quote(inicial)}" if inicial else ""
        if sid and self.transcript and Path(self.transcript).exists():
            return f"{base} --resume {shlex.quote(sid)}{prompt}"
        if inicial or not self.continuar:
            return base + prompt
        # Primera vez en este proyecto: retoma la última conversación que tenías ahí.
        return f"{base} --continue || {{ clear; {base}; }}"

    def arrancar(self, restaurado=False):
        """restaurado: lo abre la sesión guardada (al abrir Zonda o un proyecto), no tú. Con la opción apagada, un
        panel de comando (npm run dev…) no corre solo: muestra el comando y espera un Enter."""
        if self.tipo != "agente" or self.a_mano:
            self._restaurar_pantalla()
        if restaurado and self.tipo == "comando" and not OPCIONES["correr_comandos"]:
            self.term.feed(f"\r\n\x1b[1m{PENDIENTE}\x1b[0m {self.cmd}\r\n".encode())
            self.terminado = True  # el Enter de _tecla lo arranca
            self.actualizar_cabecera()
            return
        ruta = self.proyecto.ruta
        cwd = self.cwd if os.path.isdir(self.cwd) else (ruta if os.path.isdir(ruta) else str(HOME))
        while nombre_visible(cwd) != cwd:  # VTE no abre en una carpeta que no es UTF-8: en la de más arriba que sí lo sea
            cwd = os.path.dirname(cwd)
        env = [f"ZONDA_PANE={self.id}", f"ZONDA_PROYECTO={self.proyecto.clave}", f"ZONDA_DATOS={DIR}"]
        if self.agente:
            env += [f"{k}={v}" for k, v in cuentas.entorno(self.cuenta, agente=self.agente).items()]
        if self.agente == "gemini":
            env.append(f"GEMINI_CLI_SYSTEM_SETTINGS_PATH={GEMINI_SETTINGS}")
        elif self.agente == "codex" and notify_codex_original(self.carpeta_cuenta()):
            env.append("ZONDA_NOTIFY_CODEX=" + json.dumps(notify_codex_original(self.carpeta_cuenta())))
        if self.agente == "opencode" or self.tipo == "terminal":  # en una terminal, por si lo abres a mano
            env += [f"{k}={v}" for k, v in opencode.entorno().items()]
        self.terminado = False
        self.inicio = time.time()
        self.term.spawn_async(
            Vte.PtyFlags.DEFAULT, cwd, self.argv(), env, GLib.SpawnFlags.DEFAULT, None, None, -1, None, self._al_arrancar, None
        )

    def tiene_agente(self):
        """¿Hay un agente corriendo acá, el del panel o uno que abriste a mano en la terminal?"""
        return self.agente_vivo() or bool(self._ver_a_mano(False, con_archivo=False))

    def enviar(self, mensaje, enviar=True):
        """Le pega un mensaje al agente y lo envía (o lo deja escrito, para que lo completes)."""
        self.term.paste_text(mensaje)
        if not enviar:
            return
        GLib.timeout_add(500, lambda: self.term.feed_child(b"\r") and False)

    def _enviar_pendiente(self):
        """El mensaje que esperaba a que OpenCode terminara de cargar. Si ya no corre no se envía: la terminal que
        queda en el panel lo tomaría como un comando."""
        mensaje, self.por_enviar = self.por_enviar, None
        if mensaje and self.agente_vivo():
            self.enviar(mensaje)
        return False

    def _al_arrancar(self, term, pid, error, *_):
        if error:
            term.feed(tr("\r\n[zonda] No se pudo arrancar: {message}\r\n", message=error.message).encode())
            return
        self.pid = pid
        if self.por_enviar:  # si no avisa que está listo (sin el plugin), se envía igual
            GLib.timeout_add_seconds(ESPERA_OPENCODE, self._enviar_pendiente)

    def _restaurar_pantalla(self):
        if not OPCIONES["guardar_pantallas"]:
            return
        archivo = SCROLL / f"{self.id}.txt"
        try:
            texto = archivo.read_text(encoding="utf-8").rstrip()
        except OSError:
            return
        if not texto:
            return
        cuando = time.strftime(tr("%d/%m %H:%M"), time.localtime(archivo.stat().st_mtime))
        bloque = texto.replace("\r", "").replace("\n", "\r\n")
        aviso = tr("── restaurado de la sesión del {cuando} ──", cuando=cuando)
        self.term.feed(f"\x1b[2m{bloque}\x1b[0m\r\n\x1b[2;3m{aviso}\x1b[0m\r\n".encode())

    def guardar_pantalla(self, forzar=False):
        self._volver_a_terminal()
        if self.tipo == "agente" or not (self.sucio or forzar) or not OPCIONES["guardar_pantallas"]:
            return
        try:
            flujo = Gio.MemoryOutputStream.new_resizable()
            self.term.write_contents_sync(flujo, Vte.WriteFlags.DEFAULT, None)
            flujo.close()
            texto = flujo.steal_as_bytes().get_data().decode("utf-8", "replace")
        except GLib.Error:
            return
        lineas = [linea for linea in texto.rstrip().split("\n") if not linea.startswith(PROPIAS)]
        lineas = lineas[-LINEAS_GUARDADAS:]
        carpeta_privada(SCROLL)  # puede haber claves o tokens que pasaron por la pantalla: solo para ti
        archivo = SCROLL / f"{self.id}.txt"
        archivo.write_text("\n".join(lineas) + "\n", encoding="utf-8")
        os.chmod(archivo, 0o600)
        self.sucio = False

    def cwd_actual(self):
        if self.pid:
            self.cwd = carpeta_de(self.pid) or self.cwd
        return self.cwd

    def leer_evento(self):
        """Lee lo último que reportó el agente de este panel (hooks o notify). Devuelve True si cambió."""
        archivo = EVENTOS / f"{self.id}.json"
        try:
            mtime = archivo.stat().st_mtime
        except OSError:
            return False
        if mtime == self.mtime_evento:
            return False
        self.mtime_evento = mtime
        info = evento_valido(leer_json(archivo, {}))
        if info is None:
            return False
        if info.get("agente", "claude") != self.agente:
            return False  # lo dejó otro agente que corrió en este panel
        if info.get("session_id"):
            self.sesion_agente = info["session_id"]
            self.transcript = info.get("transcript")
        evento, nuevo = info.get("evento"), self.estado
        if evento in ("UserPromptSubmit", "PostToolUse", "BeforeAgent"):
            nuevo = "trabajando"
        elif evento in ("Stop", "AfterAgent", "agent-turn-complete"):
            nuevo = "listo"
        elif evento == "Notification":
            esperando = info.get("tipo") == "idle_prompt" or "waiting for your input" in (info.get("mensaje") or "")
            nuevo = "listo" if esperando else "atencion"
        elif evento in ("SessionStart", "SessionEnd"):
            nuevo = "inactivo"
        self.poner_estado(nuevo, info.get("mensaje"))
        if self.por_enviar and nuevo in ("inactivo", "listo"):
            self._enviar_pendiente()
        self.actualizar_cabecera()
        return True

    def leer_contexto(self):
        """Lee cuánto contexto usa el agente, si cambió (lo llama el reloj de cada segundo)."""
        if self.tipo != "agente":
            return
        if self.agente == "claude":
            ruta = EVENTOS / f"{self.id}.contexto.json"  # lo escribe la barra de estado (zonda --hook estado)
        elif self.agente == "codex":
            sid, ruta, cuando = self._codex
            if sid != self.sesion_agente or (ruta is None and time.time() - cuando > 10):
                ruta = archivo_codex(self.sesion_agente)  # buscarlo cuesta: a lo sumo cada 10 s si no está
                self._codex = (self.sesion_agente, ruta, time.time())
        else:
            return
        try:
            mtime = ruta.stat().st_mtime if ruta else None
        except OSError:
            mtime = None
        if mtime == self._mtime_contexto:
            return
        self._mtime_contexto = mtime
        info = None
        if mtime is not None:
            try:
                info = leer_json(ruta, None) if self.agente == "claude" else desde_codex(final_de(ruta))
            except OSError:
                info = None
        self.poner_contexto(info if valido(info) else None)

    def poner_contexto(self, info):
        self.contexto = info
        if info:
            self.anillo.set_tooltip_text(descripcion(info))
            self.anillo.show()
            self.anillo.queue_draw()
        else:
            self.anillo.hide()

    def _dibujar_anillo(self, area, cr):
        if not self.contexto:
            return False
        a = area.get_allocation()
        cx, cy, r = a.width / 2, a.height / 2, min(a.width, a.height) / 2 - 2
        texto = area.get_style_context().get_color(area.get_state_flags())  # el color del texto de la cabecera
        parte = self.contexto["porcentaje"] / 100
        cr.set_line_width(2.4)
        cr.set_source_rgba(texto.red, texto.green, texto.blue, 0.28)
        cr.arc(cx, cy, r, 0, 2 * math.pi)
        cr.stroke()
        color = texto
        if parte >= 0.7:  # casi lleno: amarillo, y rojo al final
            color = Gdk.RGBA()
            color.parse(tono("#e5534b" if parte >= 0.9 else "#e3b341"))
        cr.set_source_rgba(color.red, color.green, color.blue, 1)
        cr.set_line_cap(1)  # redondeado
        cr.arc(cx, cy, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * max(parte, 0.02))
        cr.stroke()
        return False

    def poner_estado(self, nuevo, mensaje=None):
        if nuevo == self.estado:
            return False
        anterior, self.estado = self.estado, nuevo
        self.desde, self.mensaje = time.time(), mensaje if nuevo == "atencion" else None
        self.por_ver = nuevo == "listo" and anterior in ("trabajando", "atencion") and not self.proyecto.visible()
        self.proyecto.cambio_estado_agente(self, anterior, mensaje)
        self.actualizar_cabecera()
        return True

    def _al_cambiar_titulo(self, titulo):
        """Codex y Gemini dicen en el título de la terminal si están trabajando o esperando un permiso. En el de OpenCode va
        el nombre de la conversación, y cambia mientras trabaja: no dice nada de eso."""
        if self.tipo != "agente" or self.agente not in ("codex", "gemini") or self.terminado:
            return False
        nuevo = estado_por_titulo(titulo)
        if nuevo == "quieto":
            nuevo = "listo" if self.estado in ("trabajando", "atencion") else None
        if nuevo:
            self.poner_estado(nuevo)
        return False

    def _volvio_la_terminal(self):
        """¿Ya terminó lo que abrió este panel y quedó su terminal? (argv: el shell que lo corría se vuelve uno común)."""
        return bool(self.pid) and comando_de(self.pid) == [SHELL, *SHELL_ABIERTA]

    def _volver_a_terminal(self):
        """Un panel que era una terminal donde abriste el agente a mano: si ya saliste de él, es una terminal otra vez. Si
        no, cada vez que reabrías Zonda volvía el agente, y lo que hiciste después en la terminal no se guardaba."""
        if not self.a_mano or not self._volvio_la_terminal():
            return
        if self._visto_a_mano[0] is None:  # se fue antes de que se lo viera: vale con lo que se abrió
            self._visto_a_mano = (self._datos_propios(), time.monotonic())
        self.poner_estado("inactivo")
        self.a_mano, self.continuar, self.cmd, self.tipo = False, False, "", "terminal"
        self.agente = self.cuenta = self.sesion_agente = self.transcript = None
        self._mtime_contexto = None
        self.poner_contexto(None)
        self.sucio = True
        self.actualizar_cabecera()
        self.proyecto.refrescar_fila()

    def _ver_a_mano(self, recordar, con_archivo=True):
        """El agente que abriste a mano en esta terminal, como datos de un panel, o None. recordar: si ya no está, vale el
        que se vio hace unos segundos."""
        self._volver_a_terminal()
        pty = self.term.get_pty() if (self.tipo == "terminal" or self.a_mano) and self.pid else None
        pid = proceso_al_frente(pty.get_fd()) if pty else None
        datos = abierto_a_mano(pid, con_archivo)
        if datos:
            datos["cwd"] = carpeta_de(pid) or self.cwd
            if agente_de(datos["cmd"]) == "opencode":
                datos["sesion"] = opencode.sesion_de(self.id, pid)
            if self.a_mano and self.sesion_agente and not datos["sesion"] and agente_de(datos["cmd"]) == self.agente:
                # Cuál es ya lo dijo el agente (sus avisos): no hace falta «la última de la carpeta»
                datos.update(sesion=self.sesion_agente, transcript=self.transcript, continuar=False)
            if con_archivo:
                self._visto_a_mano = (datos, time.monotonic())
        elif recordar and time.monotonic() - self._visto_a_mano[1] < RECUERDA:
            datos = self._visto_a_mano[0]
        return datos

    def _agente_a_mano(self, recordar):
        """Si en esta terminal abriste un agente a mano, con qué datos se guarda el panel para retomarlo al reabrir:
        como uno de agente. {} si no hay ninguno (o si saliste de él): sigue siendo una terminal."""
        datos = self._ver_a_mano(recordar)
        if not datos:
            return {}
        if datos["sesion"] and self._otro_tiene(datos["sesion"], recordar):
            # Esa conversación ya vuelve en otro panel: dos agentes escribiendo la misma la mezclan
            return {"cmd": "", "sesion": None, "transcript": None, "continuar": False, "a_mano": False}
        if datos["continuar"] and self._otro_la_retoma(datos, recordar):
            datos = {**datos, "continuar": False}
        return datos

    def _otro_tiene(self, sesion, recordar):
        """¿Otro panel del proyecto vuelve a esa conversación? El de un agente, o una terminal que está antes que esta."""
        antes = True
        for p in self.proyecto.paneles:
            if p is self:
                antes = False
                continue
            otro = p._ver_a_mano(recordar, con_archivo=False)
            if p.tipo == "agente" and not p.a_mano:
                if p.sesion_agente == sesion:
                    return True
            elif antes and otro and otro["sesion"] == sesion:
                return True
        return False

    def _otro_la_retoma(self, datos, recordar):
        """¿Otro panel del proyecto puede retomar «la última conversación de la carpeta»? Uno del mismo agente (con la
        misma cuenta y en la misma carpeta), o una terminal donde también lo abriste: de esas, le toca a la primera.
        Dos agentes en la misma la mezclarían."""

        def cual(agente, cuenta, carpeta):
            return agente, cuenta, os.path.realpath(carpeta)

        buscada = cual(agente_de(datos["cmd"]), datos["cuenta"], datos["cwd"])
        antes = True
        for p in self.proyecto.paneles:
            if p is self:
                antes = False
                continue
            otro = p._ver_a_mano(recordar, con_archivo=False)
            if p.tipo == "agente" and not p.a_mano:
                if cual(p.agente, p.cuenta, p.cwd_actual()) == buscada:
                    return True
            elif otro and cual(agente_de(otro["cmd"]), otro["cuenta"], otro["cwd"]) == buscada:
                if antes or not otro["continuar"]:
                    return True
        return False

    def a_dict(self, recordar=False):
        """Lo que se guarda del panel. recordar: un agente abierto a mano que se acaba de ir todavía cuenta. Al apagar la
        PC, el sistema cierra todo a la vez y el agente puede terminar antes de que Zonda guarde."""
        a_mano = self._agente_a_mano(recordar)  # primero: puede volver a ser una terminal
        return {**self._datos_propios(), **a_mano}

    def _datos_propios(self):
        return {
            "id": self.id,
            "cmd": self.cmd,
            "cwd": self.cwd_actual(),
            "sesion": self.sesion_agente,
            "transcript": self.transcript,
            "continuar": self.continuar,
            "inicial": self.inicial or self.por_enviar,  # si cierras antes de que salga, se envía al reabrir
            **({"cuenta": self.cuenta} if self.agente else {}),  # None también: la de siempre, a propósito
            **({"a_mano": True} if self.a_mano else {}),
        }

    def agente_vivo(self):
        """¿Hay un agente corriendo en este panel? (si salió de él, ahí hay una terminal normal)."""
        if not self.pid or self.terminado or not self.agente:
            return False
        nombre = AGENTES[self.agente]["bin"]
        nombres = {nombre, nombre + ".js", nombre + ".mjs"}  # los de npm corren como `node …/codex.js`
        try:
            pids = procesos_de_sesion(self.pid)
        except OSError:  # no se pueden ver: se lo da por vivo, como a un panel recién abierto
            return True
        for pid in pids:
            if any(os.path.basename(a) in nombres for a in comando_de(pid)[:3]):
                return True
        return False

    def matar(self):
        """Cierra todo lo que corre en este panel. Los agentes ignoran el cierre de la terminal, así que hay que avisarles.
        No falla nunca: si no se pueden ver los procesos del panel, se cierra al menos su shell. Devuelve (shell, pids)
        para rematar lo que no se cierre (ver rematar)."""
        if not self.pid:
            return None
        shell, self.pid = self.pid, None
        try:
            pids = procesos_de_sesion(shell)
        except OSError as e:  # por ejemplo, un sistema sin /proc
            log.warning("no pude ver los procesos del panel %s (%s): cierro solo su shell", self.id, e)
            pids = [shell]
        for pid in pids:
            if guarda_claves(pid):
                continue  # la caché de claves de git (o ssh-agent) sigue para tus otras terminales
            for sig in (signal.SIGHUP, signal.SIGTERM):
                try:
                    os.kill(pid, sig)
                except OSError:
                    pass
        return shell, pids

    def destruir(self):
        """Cierra el panel. La terminal se saca de la ventana aunque falle algo al cerrar sus procesos: si quedara a
        la vista, sería un panel que el proyecto ya no tiene (sin atajos, y Ctrl+Shift+W no lo cierra)."""
        try:
            cerrado = self.matar()
            if cerrado:
                GLib.timeout_add_seconds(ESPERA_KILL, rematar, cerrado[0])
        finally:
            self.caja.destroy()

    # --- eventos de la terminal ---
    def _al_terminar(self, term, estado):
        self.pid = None
        if self.app.saliendo:
            return
        self.terminado = True
        self.estado = "inactivo"
        self.actualizar_cabecera()
        term.feed(
            (
                "\r\n\x1b[2m"
                + teclas(tr("[el proceso terminó · Enter para reiniciar · Ctrl+Shift+W para cerrar el panel]"))
                + "\x1b[0m\r\n"
            ).encode()
        )
        self.proyecto.refrescar_fila()

    def _al_cambiar(self, *_):
        self.sucio = True
        # Lo que sale al arrancar (bashrc, pantalla restaurada, primeras líneas) no cuenta como novedad.
        if time.time() - self.inicio > 8 and self.tipo != "agente":
            self.proyecto.marcar_actividad()

    def enfocar(self):
        """Marca este panel como el activo (aunque la ventana no tenga el foco del escritorio) y le da el teclado."""
        self.proyecto.ultimo_foco = self
        self.app.marcar_panel_activo(self)
        self.term.grab_focus()
        return False

    def con_teclado(self):
        """¿Estás escribiendo en este panel (en su terminal o en su buscador)?"""
        foco = self.app.win.get_focus()
        return foco is not None and foco.is_ancestor(self.caja)

    def _al_enfocar(self, *_):
        self.proyecto.ultimo_foco = self
        self.app.marcar_panel_activo(self)
        return False

    def _tecla(self, term, ev):
        if ES_MAC and ev.state & primario():
            # Las que no son un atajo de Zonda no siguen: para VTE, Cmd es como Meta, y ⌘S le mandaba Esc y una «s»
            if codigo := atajos.por_linea(ev.state, ev.keyval):
                term.feed_child(codigo)
            elif atajos.solo_cmd(ev.state) and Gdk.keyval_to_lower(ev.keyval) == Gdk.KEY_k:
                self.limpiar()
            return True
        if self.terminado and ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            term.reset(True, True)
            self.arrancar()
            return True
        if atajos.es_otra_linea(ev.state, ev.keyval) and self._agente_al_frente():
            term.feed_child(atajos.OTRA_LINEA)
            return True
        if ES_MAC and not self._con_option and (nuevo := atajos.con_option(ev, OPCIONES["option_meta"])):
            self._con_option = True
            try:
                term.event(nuevo)
            finally:
                self._con_option = False
            return True
        return False

    def _rueda(self, term, ev):
        if self._con_rueda or not (nuevo := rueda.en_vueltas(ev, term)):
            return False
        self._con_rueda = True
        try:
            term.event(nuevo)
        finally:
            self._con_rueda = False
        return True

    def limpiar(self):
        """⌘K en Mac: vacía la terminal, también lo que quedó arriba. A un shell (o a otra máquina por ssh) se le pide que
        se dibuje de nuevo, con Ctrl+L, así conserva lo que estabas escribiendo; un programa que solo imprime no lo
        entendería, y se borra sin avisarle. Con un agente no hace nada: dibuja su propia pantalla, y quedaría rota."""
        pty = self.term.get_pty()
        if not pty or self.terminado or self._agente_al_frente():
            return
        try:
            imprime = termios.tcgetattr(pty.get_fd())[3] & termios.ICANON
        except termios.error:
            return
        if imprime:
            self.term.feed(b"\x1b[H\x1b[2J\x1b[3J")
            return

        def dibujado(term):
            term.disconnect(manejador)
            term.feed(b"\x1b[3J")  # lo que quedó arriba, recién cuando el shell ya limpió: lo que saca va a parar ahí

        def cansado():
            if self.term.handler_is_connected(manejador):  # no contestó: que no borre lo que salga después
                self.term.disconnect(manejador)
            return False

        manejador = self.term.connect("contents-changed", dibujado)
        self.term.feed_child(b"\x0c")
        GLib.timeout_add_seconds(2, cansado)

    def _click(self, term, ev):
        if self._repitiendo:
            return False
        if ev.button == 1 and ev.type == Gdk.EventType.BUTTON_PRESS:
            if self._eleccion_repetida:
                # Con un clic el agente borra lo que había marcado; la terminal no se entera, así que se borra acá
                self._eleccion_repetida = False
                term.unselect_all()
            sin_teclas = not ev.state & (Gdk.ModifierType.SHIFT_MASK | Gdk.ModifierType.CONTROL_MASK | primario())
            self._apretado = ev.copy() if sin_teclas else None
        if ev.button == 1 and ev.state & primario():
            uri = term.hyperlink_check_event(ev) or term.match_check_event(ev)[0]
            if uri:
                # Un enlace de la terminal (OSC 8) puede mostrar un texto y apuntar a otra cosa: se abre con cuidado
                self.app.abrir_enlace(uri, ev.time)
                return True
        if ev.button == 3 and ev.type == Gdk.EventType.BUTTON_PRESS:
            self.term.grab_focus()
            self.menu_derecho = self.menu_contextual()
            self.menu_derecho.attach_to_widget(term, None)
            self.menu_derecho.popup_at_pointer(ev)
            return True
        return False

    def _soltar(self, term, ev):
        apretado, self._apretado = self._apretado, None
        if self._repitiendo or ev.button != 1 or apretado is None or term.get_has_selection():
            return False
        arrastre = term.drag_check_threshold(int(apretado.x), int(apretado.y), int(ev.x), int(ev.y))
        if arrastre and self._agente_al_frente():
            GLib.idle_add(self._elegir_como_terminal, apretado, ev.copy())
        return False

    def _agente_al_frente(self):
        """¿Corre un agente en esta terminal? El de un panel de agente (mientras no salgas de él), o uno que abriste
        escribiendo `claude` en una terminal. Con otros programas que usan el mouse (vim, mc) no se toca nada."""
        if self.tipo == "agente" and not self._volvio_la_terminal():
            return True
        pty = self.term.get_pty()
        return bool(pty and agente_corriendo(programa_al_frente(pty.get_fd())))

    def _elegir_como_terminal(self, apretado, soltado):
        """Claude (y los otros agentes) en pantalla completa se quedan con el mouse, en su panel o en una terminal: lo
        que marcas con un arrastre lo marca el agente, la terminal no lo ve y «Copiar» quedaba apagado. El agente lo
        copia con una secuencia (OSC 52) que esta terminal no atiende. Se repite el mismo arrastre con Shift, que en
        cualquier terminal elige por encima del programa: la terminal marca el mismo tramo, el agente no se entera, y
        se copia como siempre."""
        t = self.term
        if t.get_has_selection() or not t.get_realized():
            return False
        shift, boton = Gdk.ModifierType.SHIFT_MASK, Gdk.ModifierType.BUTTON1_MASK
        mover = Gdk.Event.new(Gdk.EventType.MOTION_NOTIFY)
        m = mover.motion
        m.window, m.send_event, m.time = soltado.window, False, soltado.time
        m.x, m.y, m.x_root, m.y_root = soltado.x, soltado.y, soltado.x_root, soltado.y_root
        m.state = shift | boton
        mover.set_device(soltado.get_device())
        mover.set_source_device(soltado.get_source_device())
        apretado.button.state |= shift
        soltado.button.state |= shift | boton
        self._repitiendo = True
        try:
            for ev in (apretado, mover, soltado):
                Gtk.main_do_event(ev)
        finally:
            self._repitiendo = False
        self._eleccion_repetida = t.get_has_selection()
        return False

    def _al_abrir_menu(self, boton):
        """El menú ⋮: tus comandos, tus pedidos y si hay algo para reabrir pueden haber cambiado."""
        if boton.get_active():
            self.item_comandos.set_submenu(menu_comandos(self))
            self.item_pedidos.set_submenu(menu_pedidos(self))
            self.item_reabrir.set_sensitive(self.app.se_puede_reabrir())

    def menu_contextual(self):
        """El menú del clic derecho en la terminal: copiar y pegar, tus comandos, y dividir o cerrar el panel."""
        menu = Gtk.Menu()
        copiar = Gtk.MenuItem(label=teclas(tr("Copiar   (Ctrl+Shift+C)")))
        copiar.set_sensitive(self.term.get_has_selection())
        copiar.connect("activate", lambda *_: self.term.copy_clipboard_format(Vte.Format.TEXT))
        pegar = Gtk.MenuItem(label=teclas(tr("Pegar   (Ctrl+Shift+V)")))
        pegar.connect("activate", lambda *_: self.term.paste_clipboard())
        comandos = Gtk.MenuItem(label=tr("Comandos"))
        comandos.set_submenu(menu_comandos(self))
        pedidos = Gtk.MenuItem(label=tr("Pedidos al agente"))
        pedidos.set_submenu(menu_pedidos(self))
        for item in (copiar, pegar, Gtk.SeparatorMenuItem(), comandos, pedidos, Gtk.SeparatorMenuItem()):
            menu.append(item)
        for texto, fn in [
            (teclas(tr("Buscar…   (Ctrl+Shift+F)")), lambda *_: self.abrir_busqueda()),
            (teclas(tr("Terminal al lado   (Ctrl+Shift+E)")), lambda *_: self.proyecto.dividir(self, "h")),
            (teclas(tr("Terminal abajo   (Ctrl+Shift+O)")), lambda *_: self.proyecto.dividir(self, "v")),
            (teclas(tr("Maximizar / restaurar   (Ctrl+Shift+X)")), lambda *_: self.proyecto.alternar_zoom(self)),
            (teclas(tr("Cerrar panel   (Ctrl+Shift+W)")), lambda *_: self.proyecto.cerrar_panel(self)),
            (teclas(REABRIR), lambda *_: self.app.reabrir_panel()),
        ]:
            item = Gtk.MenuItem(label=texto)
            item.connect("activate", fn)
            menu.append(item)
        item.set_sensitive(self.app.se_puede_reabrir())  # el último: reabrir
        menu.show_all()
        return menu
