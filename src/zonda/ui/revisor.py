"""La vista Cambios: diff, comentarios, commit y resolver conflictos."""

import logging
import os
import re
import subprocess
import threading
from pathlib import Path

from zonda import cuentas
from zonda.agentes import carpeta_pedidos, nombre_agente, pedido_agente, ruta_agente
from zonda.archivos import escribir_texto, leer_texto
from zonda.colores import COLORES_ESTADO, tono
from zonda.conflictos import partes_conflicto, unir_partes
from zonda.git import (
    NOMBRES_ESTADO,
    OPERACIONES,
    ErrorGit,
    arbol_vacio,
    estado_index,
    git,
    git_ok,
    huella,
    leer_estado,
    operacion_git,
    parsear_cambios,
    ref_sin_commitear,
    salida_de,
)
from zonda.idioma import tr
from zonda.plataforma import teclas
from zonda.revision import mensaje_revision, referencia
from zonda.textos import plural
from zonda.ui.gtk import Gdk, GLib, Gtk, Pango, primario
from zonda.ui.iconos import imagen_archivo
from zonda.ui.panel_git import PanelGit
from zonda.ui.selector_ramas import SelectorRamas
from zonda.ui.tema import etiqueta_color

log = logging.getLogger(__name__)


class Revisor:
    MAX_LINEAS = 4000

    def __init__(self, proyecto):
        self.p = proyecto
        self.app = proyecto.app
        self.ref = "HEAD"
        self.indice = {}  # estado de git status de cada archivo con cambios sin commitear
        self.archivo = None  # ruta del archivo que se está viendo
        self.lineas = []  # por cada línea del diff: (archivo, nro_viejo, nro_nuevo, signo, texto) o None
        self.op, self.conflictos = None, set()  # merge/cherry-pick/… a medias y los archivos que chocan
        self.firma = None  # lo que se ve en la lista: si cambia, se rearma
        self.huella = None  # ver git.huella: si no cambió, no se piden los diffs
        self._lectura = 0  # si se vuelve a leer mientras un hilo leía, lo del hilo ya es viejo
        self._leyendo = False
        self._ancho_puesto = None  # para qué ancho de la vista ya se puso el de la columna de git
        self._crear_widgets()
        self.nombrar_agente()

    def nombrar_agente(self):
        """Los botones dicen el agente del proyecto (Claude, Codex, Gemini u OpenCode)."""
        nombre = nombre_agente(self.p.agente)
        self.btn_enviar.set_label(tr("Enviar a {nombre}", nombre=nombre))
        self.btn_claude.set_label(tr("✨ Mensaje con {nombre}", nombre=nombre))
        quien = {"claude": "Claude (Haiku)", "gemini": "Gemini (Flash)"}.get(self.p.agente, nombre)
        gasto = tr("Usa tu modelo de siempre.") if self.p.agente == "opencode" else tr("Gasta muy poco.")
        self.btn_claude.set_tooltip_text(
            tr(
                "{quien} escribe el mensaje mirando los cambios marcados.\nLo puedes corregir antes de confirmar. {gasto}",
                quien=quien,
                gasto=gasto,
            )
        )

    def _crear_widgets(self):
        self.paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)

        izquierda = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        cabecera = Gtk.Box(spacing=6, margin=8)
        self.lbl_total = Gtk.Label(xalign=0)
        self.lbl_total.set_ellipsize(Pango.EllipsizeMode.END)
        refrescar = Gtk.Button.new_from_icon_name("view-refresh-symbolic", Gtk.IconSize.BUTTON)
        refrescar.set_tooltip_text(tr("Actualizar"))
        refrescar.connect("clicked", lambda *_: self.actualizar())
        self.chk_todos = Gtk.CheckButton(tooltip_text=tr("Incluir o quitar todos los archivos del próximo commit"))
        self.id_todos = self.chk_todos.connect("toggled", self._marcar_todos)
        cabecera.pack_start(self.chk_todos, False, False, 0)
        cabecera.pack_start(self.lbl_total, True, True, 0)
        cabecera.pack_end(refrescar, False, False, 0)
        self.lista = Gtk.ListBox(selection_mode=Gtk.SelectionMode.BROWSE)
        self.lista.connect("row-selected", self._al_elegir)
        lateral = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        lateral.add(self.lista)
        izquierda.pack_start(cabecera, False, False, 0)
        izquierda.pack_start(lateral, True, True, 0)
        izquierda.pack_start(self._crear_commit(), False, False, 0)

        derecha = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        barra = Gtk.Box(spacing=6)
        barra.get_style_context().add_class("barra-proyecto")
        self.lbl_archivo = Gtk.Label(xalign=0)
        self.lbl_archivo.set_ellipsize(Pango.EllipsizeMode.START)
        self.lbl_ayuda = Gtk.Label(
            label=tr("Selecciona líneas y pulsa Comentar (o doble clic)"), xalign=1, ellipsize=Pango.EllipsizeMode.END
        )
        self.lbl_ayuda.get_style_context().add_class("info-git")
        comentar = Gtk.Button(
            label=tr("Comentar"),
            image=Gtk.Image.new_from_icon_name("document-edit-symbolic", Gtk.IconSize.BUTTON),
            always_show_image=True,
            tooltip_text=tr("Comentar las líneas seleccionadas (Enter)"),
        )
        comentar.connect("clicked", lambda *_: self.comentar())
        self.btn_comentar = comentar
        # Para un archivo en conflicto: quedarse con una versión entera, o marcarlo resuelto
        self.caja_resolver = Gtk.Box(spacing=4)
        for texto, fn, ayuda in (
            (tr("◀ Todo lo de acá"), lambda *_: self._todo("ours"), tr("Queda tu versión del archivo entera")),
            (tr("Todo lo que llega ▶"), lambda *_: self._todo("theirs"), tr("Queda la versión que llega, entera")),
            (
                tr("Marcar resuelto"),
                lambda *_: self._marcar_resuelto(),
                tr("Ya quedó como quieres (por ejemplo, lo arreglaste en tu editor): git add"),
            ),
        ):
            b = Gtk.Button(label=texto, tooltip_text=ayuda)
            b.connect("clicked", fn)
            self.caja_resolver.pack_start(b, False, False, 0)
        self.caja_resolver.set_no_show_all(True)
        abrir = Gtk.Button.new_from_icon_name("document-open-symbolic", Gtk.IconSize.BUTTON)
        abrir.set_tooltip_text(tr("Abrir el archivo"))
        abrir.connect("clicked", lambda *_: self._abrir_archivo())
        self.btn_historial = Gtk.ToggleButton(
            label=tr("Historial"), tooltip_text=tr("Mostrar u ocultar la columna de las ramas, lo guardado aparte y el historial")
        )
        self.btn_historial.connect("toggled", self._alternar_git)
        barra.pack_start(self.lbl_archivo, True, True, 0)
        barra.pack_end(self.btn_historial, False, False, 0)
        barra.pack_end(abrir, False, False, 0)
        barra.pack_end(comentar, False, False, 0)
        barra.pack_end(self.caja_resolver, False, False, 0)
        barra.pack_end(self.lbl_ayuda, False, False, 6)

        self.vista = Gtk.TextView(
            editable=False,
            cursor_visible=True,
            monospace=True,
            wrap_mode=Gtk.WrapMode.NONE,
            left_margin=4,
            top_margin=4,
            bottom_margin=4,
        )
        self.vista.connect("key-press-event", self._tecla)
        self.vista.connect("button-press-event", self._click)
        buf = self.vista.get_buffer()
        etiqueta_color(buf, "gutter", foreground="#6c7086")
        etiqueta_color(buf, "mas", paragraph_background="#163521")
        etiqueta_color(buf, "menos", paragraph_background="#3a1b20")
        etiqueta_color(buf, "hunk", foreground="#89b4fa", paragraph_background="#1b2133")
        etiqueta_color(buf, "info", foreground="#a6adc8", style=Pango.Style.ITALIC)
        etiqueta_color(buf, "comentado", paragraph_background="#4a3d12")
        etiqueta_color(buf, "llega", paragraph_background="#1b2133")
        etiqueta_color(buf, "titulo-bloque", foreground="#a6adc8", weight=Pango.Weight.BOLD)
        self.desplazable_diff = desplazable = Gtk.ScrolledWindow()
        desplazable.get_style_context().add_class("diff")
        desplazable.add(self.vista)

        self.zona = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.zona.get_style_context().add_class("zona-comentarios")
        cab = Gtk.Box(spacing=6, margin=6)
        self.lbl_comentarios = Gtk.Label(xalign=0, margin_start=4)
        enviar = self.btn_enviar = Gtk.Button(
            label=tr("Enviar"),
            image=Gtk.Image.new_from_icon_name("mail-send-symbolic", Gtk.IconSize.BUTTON),
            always_show_image=True,
            tooltip_text=tr("Le pega los comentarios al agente de este proyecto y los envía"),
        )
        enviar.get_style_context().add_class("suggested-action")
        enviar.connect("clicked", lambda *_: self.enviar())
        descartar = Gtk.Button(label=tr("Descartar"))
        descartar.connect("clicked", lambda *_: self._descartar())
        cab.pack_start(self.lbl_comentarios, True, True, 0)
        cab.pack_end(enviar, False, False, 0)
        cab.pack_end(descartar, False, False, 0)
        self.lista_comentarios = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.lista_comentarios.connect("row-activated", lambda _l, fila: self.ir_a(fila.comentario))
        lista = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, max_content_height=150, propagate_natural_height=True)
        lista.add(self.lista_comentarios)
        self.zona.pack_start(cab, False, False, 0)
        self.zona.pack_start(lista, False, False, 0)
        self.zona.set_no_show_all(True)

        derecha.pack_start(barra, False, False, 0)
        derecha.pack_start(desplazable, True, True, 0)
        derecha.pack_start(self.zona, False, False, 0)
        self.paned.pack1(izquierda, False, False)
        self.paned.pack2(derecha, True, False)
        self.paned.set_position(290)

        # Aviso de arriba cuando algo quedó a medias con conflictos
        self.aviso_conflicto = Gtk.Box(spacing=8)
        self.aviso_conflicto.get_style_context().add_class("aviso-conflicto")
        self.lbl_conflicto = Gtk.Label(xalign=0, wrap=True)
        self.btn_conflicto_agente = Gtk.Button(
            label=tr("✨ Que lo resuelva el agente"),
            tooltip_text=tr(
                "Le pide al agente del proyecto que resuelva los conflictos y los marque como resueltos (sin hacer commit)"
            ),
        )
        self.btn_conflicto_agente.connect("clicked", lambda *_: self._resolver_con_agente())
        self.btn_terminar = Gtk.Button(label=tr("Terminar"))
        self.btn_terminar.get_style_context().add_class("suggested-action")
        self.btn_terminar.connect("clicked", lambda *_: self._terminar())
        self.btn_abortar = Gtk.Button(label=tr("Cancelar"))
        self.btn_abortar.connect("clicked", lambda *_: self._abortar())
        self.aviso_conflicto.pack_start(self.lbl_conflicto, True, True, 0)
        for b in (self.btn_terminar, self.btn_abortar, self.btn_conflicto_agente):
            self.aviso_conflicto.pack_end(b, False, False, 0)
        self.aviso_conflicto.set_no_show_all(True)
        # A la derecha, la columna de git: ramas, guardados aparte e historial
        self.panel_git = PanelGit(self.p)
        self.division_git = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        self.division_git.pack1(self.paned, True, False)
        self.division_git.pack2(self.panel_git.caja, False, False)
        self.division_git.connect("size-allocate", self._ubicar_git)
        self.division_git.connect("button-release-event", self._ancho_git_soltado)

        self.caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.caja.pack_start(self.aviso_conflicto, False, False, 0)
        self.caja.pack_start(self.division_git, True, True, 0)
        self.caja.show_all()
        self.panel_git.caja.set_no_show_all(True)
        self.btn_historial.set_active(self.app.git_cambios["visible"])
        self.panel_git.caja.set_visible(self.app.git_cambios["visible"])

    # --- la columna de git ---
    def _alternar_git(self, boton):
        visible = boton.get_active()
        if visible != self.app.git_cambios["visible"]:
            self.app.git_cambios["visible"] = visible  # vale para todos los proyectos
            self.app.sesion_cambiada()
        self.panel_git.caja.set_visible(visible)
        if visible:
            self._ancho_puesto = None
            self.panel_git.actualizar()

    def _aplicar_git(self):
        """Como dice la app: si en otro proyecto ocultaste o mostraste la columna, acá también."""
        if self.btn_historial.get_active() != self.app.git_cambios["visible"]:
            self.btn_historial.set_active(self.app.git_cambios["visible"])  # → _alternar_git
        elif self.app.git_cambios["visible"]:
            self.panel_git.actualizar()

    def _ubicar_git(self, paned, alloc):
        """El ancho guardado de la columna, cuando la vista toma su tamaño (y cada vez que cambia)."""
        if alloc.width < 500 or not self.panel_git.caja.get_visible() or self._ancho_puesto == alloc.width:
            return
        self._ancho_puesto = alloc.width
        paned.set_position(max(300, alloc.width - self.app.git_cambios["ancho"]))

    def _ancho_git_soltado(self, paned, _ev):
        """Si arrastras el borde, ese ancho queda para la próxima (y para los otros proyectos). Solo al soltarlo: si la
        ventana se achica y la columna no entra, el ancho que elegiste no se pierde."""
        if not self.panel_git.caja.get_visible():
            return False
        ancho = paned.get_allocated_width() - paned.get_position()
        if 220 <= ancho <= 1200 and ancho != self.app.git_cambios["ancho"]:
            self.app.git_cambios["ancho"] = ancho
            self._ancho_puesto = paned.get_allocated_width()
            self.app.sesion_cambiada()
        return False

    # --- commit, push y pull ---
    def _crear_commit(self):
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin=8)
        caja.get_style_context().add_class("zona-commit")

        sync = Gtk.Box(spacing=4)
        self.selector = SelectorRamas(self.p, ancho=14)
        self.btn_pull = Gtk.Button(label="↓ Pull", tooltip_text=tr("Traer los cambios nuevos de la rama remota"))
        self.btn_push = Gtk.Button(label="↑ Push", tooltip_text=tr("Subir tus commits a la rama remota"))
        self.btn_fetch = Gtk.Button(
            label="Fetch", tooltip_text=tr("Consultar si hay cambios nuevos en el remoto (sin tocar tu carpeta)")
        )
        self.btn_pull.connect("clicked", lambda *_: self._sincronizar(self.p.git_pull))
        self.btn_push.connect("clicked", lambda *_: self._sincronizar(self.p.git_push))
        self.btn_fetch.connect("clicked", lambda *_: self._sincronizar(self.p.git_fetch))
        sync.pack_start(self.selector.boton, False, False, 0)
        for b in (self.btn_fetch, self.btn_push, self.btn_pull):
            sync.pack_end(b, False, False, 0)

        self.mensaje = Gtk.TextView(
            wrap_mode=Gtk.WrapMode.WORD_CHAR, top_margin=6, bottom_margin=6, left_margin=6, right_margin=6, accepts_tab=False
        )
        self.mensaje.connect("key-press-event", self._tecla_mensaje)
        marco = Gtk.ScrolledWindow(
            min_content_height=70, max_content_height=160, propagate_natural_height=True, hscrollbar_policy=Gtk.PolicyType.NEVER
        )
        marco.add(self.mensaje)
        marco.set_shadow_type(Gtk.ShadowType.IN)
        capa = Gtk.Overlay()
        capa.add(marco)
        pista = Gtk.Label(
            label=teclas(tr("Mensaje del commit  (Ctrl+Enter para confirmar)")),
            xalign=0,
            yalign=0,
            margin_start=9,
            margin_top=7,
            halign=Gtk.Align.START,
            valign=Gtk.Align.START,
        )
        pista.get_style_context().add_class("info-git")
        capa.add_overlay(pista)
        capa.set_overlay_pass_through(pista, True)
        self.mensaje.get_buffer().connect("changed", lambda b: pista.set_visible(b.get_char_count() == 0))

        botones = Gtk.Box(spacing=6)
        self.btn_claude = Gtk.Button(label=tr("✨ Mensaje"))
        self.btn_claude.connect("clicked", lambda *_: self.generar_mensaje())
        commit = Gtk.Box()
        commit.get_style_context().add_class("linked")
        self.btn_commit = Gtk.Button(label="Commit", tooltip_text=teclas(tr("Confirmar los archivos marcados (Ctrl+Enter)")))
        self.btn_commit.get_style_context().add_class("suggested-action")
        self.btn_commit.connect("clicked", lambda *_: self.commit())
        menu = Gtk.Menu()
        item = Gtk.MenuItem(label=tr("Commit y push"))
        item.connect("activate", lambda *_: self.commit(y_push=True))
        menu.append(item)
        item = Gtk.MenuItem(label=tr("Guardar aparte (stash)…"))
        item.set_tooltip_text(
            tr("Saca tus cambios sin commitear y los guarda en una lista; la carpeta queda como el último commit")
        )
        item.connect("activate", lambda *_: self.p.acciones.guardar_aparte())
        menu.append(item)
        menu.show_all()
        self.btn_commit_mas = Gtk.MenuButton(popup=menu, tooltip_text=tr("Más opciones"))
        self.btn_commit_mas.get_style_context().add_class("suggested-action")
        commit.pack_start(self.btn_commit, False, False, 0)
        commit.pack_start(self.btn_commit_mas, False, False, 0)
        self.girando = Gtk.Spinner()
        botones.pack_start(self.btn_claude, False, False, 0)
        botones.pack_start(self.girando, False, False, 0)
        botones.pack_end(commit, False, False, 0)

        self.lbl_resultado = Gtk.Label(xalign=0, wrap=True, max_width_chars=40)
        self.lbl_resultado.get_style_context().add_class("info-git")

        caja.pack_start(sync, False, False, 0)
        caja.pack_start(capa, False, False, 0)
        caja.pack_start(botones, False, False, 0)
        caja.pack_start(self.lbl_resultado, False, False, 0)
        return caja

    def _tecla_mensaje(self, vista, ev):
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and ev.state & primario():
            self.commit()
            return True
        return False

    def _texto_mensaje(self):
        b = self.mensaje.get_buffer()
        return b.get_text(b.get_start_iter(), b.get_end_iter(), False).strip()

    def _ocupado(self, ocupado, texto=""):
        for b in (self.btn_commit, self.btn_commit_mas, self.btn_claude, self.btn_pull, self.btn_push, self.btn_fetch):
            b.set_sensitive(not ocupado)
        (self.girando.start if ocupado else self.girando.stop)()
        if texto or ocupado:
            self.lbl_resultado.set_text(texto)

    def actualizar_sync(self, e=None):
        e = e or self.p.estado_remoto()
        if not e:
            return
        self.selector.actualizar()
        self.btn_push.set_tooltip_text(
            tr("Subir tus commits a {upstream}", upstream=e["upstream"])
            if e["upstream"]
            else tr("Esta rama todavía no está publicada: la sube al remoto y la deja vinculada")
        )
        self.btn_pull.set_label(f"↓ Pull {e['atras']}" if e["atras"] else "↓ Pull")
        if e["upstream"]:
            self.btn_push.set_label(f"↑ Push {e['adelante']}" if e["adelante"] else "↑ Push")
        else:
            self.btn_push.set_label(tr("↑ Publicar"))
        self.btn_pull.set_sensitive(bool(e["upstream"]))
        tiene_remoto = bool(e["remotos"])
        self.btn_push.set_sensitive(tiene_remoto and bool(e["rama"]))
        self.btn_fetch.set_sensitive(tiene_remoto)

    def _sincronizar(self, accion):
        self._ocupado(True, tr("Hablando con el remoto…"))

        def fin(ok):
            self._ocupado(False, tr("✓ Listo") if ok else "")
            self.actualizar()
            self.app.refrescar_git(self.p)

        accion(fin)

    # --- marcar archivos para el commit (git add / git restore --staged) ---
    def _estado_de(self, ruta):
        """ "marcado", "parcial", "sin marcar" o None si no tiene cambios sin commitear."""
        xy = self.indice.get(ruta)
        if not xy:
            return None
        if xy == "??" or xy[0] == " ":
            return "sin marcar"
        return "marcado" if xy[1] == " " else "parcial"

    def _poner_marca(self, chk, estado):
        chk.handler_block(chk.id_toggled)
        chk.set_inconsistent(estado == "parcial")
        chk.set_active(estado == "marcado")
        chk.handler_unblock(chk.id_toggled)
        chk.set_tooltip_text(
            {
                "marcado": tr("Va en el próximo commit"),
                "parcial": tr("Una parte va en el próximo commit"),
                "sin marcar": tr("No va en el próximo commit"),
            }[estado]
        )

    def _marcar(self, chk, a):
        incluir = chk.get_active() or chk.get_inconsistent()
        raiz = self.raiz()
        if a["ruta"] in self.conflictos:
            # Marcar uno que choca es darlo por resuelto: si todavía tiene <<<<<<<, primero se pregunta
            if incluir:
                self._dar_por_resuelto(a["ruta"])
            self.refrescar_marcas()
            return
        rutas = [r for r in (a.get("viejo"), a["ruta"]) if r]
        try:
            if incluir:
                git(raiz, "add", "-A", "--", *rutas)
            else:
                try:
                    git(raiz, "restore", "--staged", "--", *rutas)
                except ErrorGit:
                    git(raiz, "rm", "--cached", "-q", "--", *rutas)  # repo sin commits todavía
        except ErrorGit as e:
            self.app.aviso(tr("No se pudo cambiar el archivo en el commit"), str(e))
        self.refrescar_marcas()

    def _marcar_todos(self, chk):
        raiz = self.raiz()
        incluir = chk.get_active() or chk.get_inconsistent()
        if self.op or self.conflictos:
            # A mitad de una fusión, un cherry-pick…: git add -A marcaría los que chocan con sus <<<<<<< adentro, y
            # git reset borra MERGE_HEAD (la fusión pasaría a ser un commit común). Uno por uno, sin los que chocan.
            cambiar = tr("sin marcar") if incluir else "marcado"
            rutas = [
                r
                for fila in self.lista.get_children()
                if getattr(fila, "marca", None) and fila.archivo["ruta"] not in self.conflictos
                if self._estado_de(fila.archivo["ruta"]) in (cambiar, "parcial")
                for r in (fila.archivo.get("viejo"), fila.archivo["ruta"])
                if r
            ]
            if rutas:
                accion = ("add", "-A") if incluir else ("restore", "--staged")
                try:
                    git(raiz, "--literal-pathspecs", *accion, "--", *rutas)
                except ErrorGit as e:
                    self.app.aviso(tr("No se pudo cambiar los archivos del commit"), str(e))
        elif incluir:
            git_ok(raiz, "add", "-A")
        elif git_ok(raiz, "reset", "-q") is None:
            git_ok(raiz, "rm", "-r", "--cached", "-q", ".")
        self.refrescar_marcas()

    def refrescar_marcas(self, indice=None):
        """Actualiza las casillas sin rearmar la lista (no se pierde lo que estabas mirando)."""
        self._lectura += 1
        self.indice = estado_index(self.raiz()) if indice is None else indice
        cuantos = marcados = 0
        for fila in self.lista.get_children():
            chk = getattr(fila, "marca", None)
            if not chk:
                continue
            estado = self._estado_de(fila.archivo["ruta"])
            if estado:
                self._poner_marca(chk, estado)
                cuantos += 1
                marcados += estado != "sin marcar"
        self.chk_todos.handler_block(self.id_todos)
        self.chk_todos.set_sensitive(cuantos > 0)
        self.chk_todos.set_active(cuantos > 0 and marcados == cuantos)
        self.chk_todos.set_inconsistent(0 < marcados < cuantos)
        self.chk_todos.handler_unblock(self.id_todos)
        if cuantos:
            self.btn_commit.set_label(f"Commit ({marcados})" if marcados else "Commit")
        else:
            self.btn_commit.set_label("Commit")

    def commit(self, y_push=False):
        raiz = self.raiz()
        mensaje = self._texto_mensaje()
        if not mensaje:
            self.lbl_resultado.set_text(
                tr("Escribe un mensaje (o pídeselo a {nombre_agente}).", nombre_agente=nombre_agente(self.p.agente))
            )
            self.mensaje.grab_focus()
            return
        hay_marcados = subprocess.run(["git", "-C", raiz, "diff", "--cached", "--quiet"]).returncode == 1
        if not hay_marcados:
            if not self.indice:
                self.lbl_resultado.set_text(tr("No hay cambios sin commitear."))
                return
            if not self.app.confirmar(
                tr("No marcaste ningún archivo"),
                tr("¿Incluir los {archivos} con cambios en este commit?", archivos=plural(len(self.indice), "archivo")),
                tr("Incluir todo y commitear"),
                destructivo=False,
            ):
                return
            git_ok(raiz, "add", "-A")
        self._ocupado(True, tr("Haciendo el commit…"))

        def fin(ok, salida):
            self._ocupado(False)
            if not ok:
                self.lbl_resultado.set_text("")
                self.app.aviso_salida(tr("No se pudo hacer el commit"), salida)
                self.refrescar_marcas()
                return
            self.mensaje.get_buffer().set_text("")
            ultimo = git_ok(raiz, "log", "-1", "--format=%h  %s") or ""
            self.lbl_resultado.set_text(tr("✓ Commit hecho: {ultimo}", ultimo=ultimo))
            self.actualizar()
            self.app.refrescar_git(self.p)
            if y_push:
                self._sincronizar(self.p.git_push)

        self.app.correr(raiz, ["git", "commit", "-F", "-"], fin, entrada=mensaje + "\n")

    def generar_mensaje(self):
        """Le pide al agente del proyecto (sin herramientas y sin guardar la conversación) un mensaje para el commit."""
        raiz = self.raiz()
        diff = salida_de(["git", "-C", raiz, "diff", "--cached", "--no-color"])
        cuales = tr("los cambios marcados")
        if not diff.strip():
            diff = salida_de(["git", "-C", raiz, "diff", ref_sin_commitear(raiz), "--no-color"])
            nuevos = [r for r, xy in estado_index(raiz).items() if xy == "??"]
            if nuevos:
                diff += tr("\nArchivos nuevos:\n") + "\n".join(nuevos[:100])
            cuales = tr("todos los cambios")
        if not diff.strip():
            self.lbl_resultado.set_text(tr("No hay cambios para describir."))
            return
        estilo = salida_de(["git", "-C", raiz, "log", "--no-merges", "-n", "15", "--format=%s"])
        prompt = tr(
            "Escribe el mensaje de commit para estos cambios de git. Imita el estilo de los commits "
            "anteriores del repositorio (idioma, prefijos como feat/fix/chore con su alcance entre "
            "paréntesis, largo). Responde SOLO con el mensaje, sin comillas, sin bloques de código y sin "
            "explicaciones. Primera línea de menos de 72 caracteres; si hace falta, una línea en blanco y un "
            "cuerpo breve.\n\nCommits anteriores:\n{valor}\n\nCambios ({cuales}):\n{diff}",
            valor=estilo or tr("(todavía no hay)"),
            cuales=cuales,
            diff=diff[:60000],
        )
        agente = self.p.agente
        nombre = nombre_agente(agente)
        if not ruta_agente(agente, refrescar=True):
            return self.app.ofrecer_instalar(agente, self.p)
        self._ocupado(True, tr("{nombre} está leyendo {cuales}…", nombre=nombre, cuales=cuales))

        def fin(ok, salida):
            self._ocupado(False)
            texto = salida.strip().strip("`").strip()
            if texto.startswith(("text\n", "markdown\n")):
                texto = texto.split("\n", 1)[1].strip()
            if not ok or not texto:
                self.lbl_resultado.set_text("")
                self.app.aviso_salida(tr("{nombre} no pudo escribir el mensaje", nombre=nombre), salida or tr("Sin respuesta."))
                return
            self.mensaje.get_buffer().set_text(texto)
            self.lbl_resultado.set_text(teclas(tr("Revisa el mensaje y confirma con Commit (Ctrl+Enter).")))
            self.mensaje.grab_focus()

        argv, entrada = pedido_agente(agente, prompt)
        entorno = cuentas.entorno(self.p.cuenta, agente=agente)  # la cuenta del agente del proyecto, si eligió una
        self.app.correr(carpeta_pedidos(), argv, fin, entrada=entrada, solo_stdout=True, extra_env=entorno)

    # --- datos de git ---
    def raiz(self):
        return self.p.worktree if self.p.padre else self.p.git_top

    def describir(self):
        if self.p.padre:
            return tr("respecto de {base} (commits + sin commitear)", base=self.p.base)
        return tr("sin commitear")

    def leer(self, raiz, conocida=None):
        """Todo lo que muestra la vista, leído de git. Se puede llamar desde un hilo: no toca la ventana.
        conocida: la huella de lo que ya se muestra; si sigue igual devuelve None, sin pedir los diffs."""
        p = self.p
        try:
            estado = leer_estado(raiz)
            op = operacion_git(raiz)
            marca = huella(raiz, estado, raiz, p.base, op)
            if marca == conocida:
                return None
            if p.padre:
                ref = git_ok(raiz, "merge-base", "--end-of-options", p.base, "HEAD") or p.base
            else:
                ref = "HEAD" if estado["commit"] else arbol_vacio(raiz)
            numstat = git(raiz, "diff", "--numstat", "-z", "-M", "--end-of-options", ref)
            estados = git(raiz, "diff", "--name-status", "-z", "-M", "--end-of-options", ref)
        except ErrorGit as e:
            return {"raiz": raiz, "error": str(e)}
        indice, nuevos = estado["indice"], "\0".join(estado["nuevos"])
        return {
            "raiz": raiz,
            "ref": ref,
            "archivos": parsear_cambios(numstat, estados, nuevos, raiz),
            "indice": indice,
            "op": op,
            "conflictos": estado["conflictos"],
            "firma": (numstat, estados, nuevos, tuple(sorted(indice.items())), op),
            "huella": marca,
            "remoto": {k: estado[k] for k in ("rama", "upstream", "atras", "adelante")}
            | {"remotos": (git_ok(raiz, "remote") or "").split()},
        }

    def actualizar(self, leido=None):
        """Rearma la lista. leido: lo que ya leyó refresco_suave en su hilo (así no se corre git dos veces, y menos acá)."""
        raiz = self.raiz()
        self._lectura += 1
        self.huella = None
        if not raiz or not os.path.isdir(raiz):
            return self._mensaje(tr("La carpeta no existe."))
        if leido is None or leido["raiz"] != raiz:
            leido = self.leer(raiz)
        if "error" in leido:
            return self._mensaje(tr("No se pudo leer git:\n{error}", error=leido["error"]))
        self.ref, archivos, self.indice = leido["ref"], leido["archivos"], leido["indice"]
        self.op, self.conflictos = leido["op"], leido["conflictos"]
        self._mostrar_aviso_conflicto()
        self.firma, self.huella = leido["firma"], leido["huella"]
        for fila in self.lista.get_children():
            fila.destroy()
        elegida = None
        for a in archivos:
            fila = self._fila(a)
            self.lista.add(fila)
            if a["ruta"] == self.archivo:
                elegida = fila
        self.lista.show_all()
        mas = sum(int(a["mas"]) for a in archivos if a["mas"].isdigit())
        menos = sum(int(a["menos"]) for a in archivos if a["menos"].isdigit())
        self.lbl_total.set_markup(
            f"<b>{plural(len(archivos), 'archivo')}</b>  <span foreground='{tono('#a6e3a1')}'>+{mas}</span> "
            f"<span foreground='{tono('#f38ba8')}'>−{menos}</span>"
            if archivos
            else tr("<b>Sin cambios</b>")
        )
        self.lbl_total.set_tooltip_text(tr("Cambios {describir}", describir=self.describir()))
        if not archivos:
            self.archivo = None
            self._mensaje(tr("No hay cambios {describir}.", describir=self.describir()))
        else:
            self.lista.select_row(elegida or self.lista.get_row_at_index(0))  # filas nuevas: siempre relee el diff
        self.refrescar_marcas(leido["indice"])
        self.actualizar_sync(leido["remoto"])
        self.refrescar_comentarios()
        self._aplicar_git()

    def abrir(self):
        """Al entrar en Cambios: lee git en un hilo, así la ventana no espera. Mientras, queda lo que ya se veía."""
        raiz = self.raiz()
        if not raiz or not os.path.isdir(raiz):
            return self.actualizar()
        if self.firma is None:
            self._mensaje(tr("Leyendo los cambios…"))
        self.refresco_suave()

    def refresco_suave(self):
        """Cada pocos segundos: si algo cambió en git (Claude editó, hiciste un commit en la terminal), rearma la lista."""
        raiz = self.raiz()
        if not raiz or not os.path.isdir(raiz) or self._leyendo:
            return
        self._leyendo = True
        lectura, conocida = self._lectura, self.huella

        def leer():  # en un hilo: todo git (en un repo grande tarda), así la ventana no se traba
            try:
                leido = self.leer(raiz, conocida)
            except Exception:  # si no, _leyendo quedaría puesto y no se refrescaría nunca más
                log.warning("no pude leer los cambios de %s", raiz, exc_info=True)
                leido = None
            GLib.idle_add(aplicar, leido)

        def aplicar(leido):
            self._leyendo = False
            if leido is None:  # está todo igual
                return False
            if lectura != self._lectura:  # mientras tanto se leyó de nuevo (hiciste un commit): esto ya es viejo
                return False
            if "error" in leido or leido["firma"] != self.firma:
                self.actualizar(leido)
                return False
            self.huella = leido["huella"]
            self.actualizar_sync(leido["remoto"])
            if self.app.git_cambios["visible"]:  # un commit, una rama o un tag nuevos también cambian el historial
                self.panel_git.actualizar()
            return False

        threading.Thread(target=leer, daemon=True).start()

    def _fila(self, a):
        fila = Gtk.ListBoxRow()
        fila.archivo = a
        fila.set_tooltip_text(f"{a['ruta']} ({NOMBRES_ESTADO.get(a['estado'], a['estado'])})")
        caja = Gtk.Box(spacing=8)
        caja.get_style_context().add_class("archivo-diff")
        estado = Gtk.Label()
        if a["ruta"] in self.conflictos:
            estado.set_markup(f"<b><span foreground='{tono('#e5534b')}'>⚠</span></b>")
            fila.set_tooltip_text(tr("{ruta}: en conflicto. Elige qué queda.", ruta=a["ruta"]))
        else:
            estado.set_markup(
                f"<tt><b><span foreground='{tono(COLORES_ESTADO.get(a['estado'], '#cdd6f4'))}'>"
                f"{'N' if a['estado'] == '?' else a['estado']}</span></b></tt>"
            )
        textos = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        carpeta, nombre = os.path.split(a["ruta"])
        lbl = Gtk.Label(label=nombre, xalign=0)
        lbl.set_ellipsize(Pango.EllipsizeMode.END)
        textos.pack_start(lbl, False, False, 0)
        if carpeta:
            d = Gtk.Label(label=carpeta + "/", xalign=0)
            d.set_ellipsize(Pango.EllipsizeMode.START)
            d.get_style_context().add_class("dir")
            textos.pack_start(d, False, False, 0)
        cifras = Gtk.Label()
        if a["mas"] == "-":
            cifras.set_markup(f"<small>{tr('binario')}</small>")
        else:
            cifras.set_markup(
                f"<small><span foreground='{tono('#a6e3a1')}'>+{a['mas']}</span> "
                f"<span foreground='{tono('#f38ba8')}'>−{a['menos']}</span></small>"
            )
        marca = self._estado_de(a["ruta"])
        if marca:
            chk = Gtk.CheckButton()
            chk.id_toggled = chk.connect("toggled", self._marcar, a)
            self._poner_marca(chk, marca)
            fila.marca = chk
            caja.pack_start(chk, False, False, 0)
        else:
            # En una tarea: archivo que ya está en un commit de la rama (no hay nada que marcar)
            hecho = Gtk.Label()
            hecho.set_markup("<span alpha='45%'>✓</span>")
            hecho.set_tooltip_text(tr("Ya está en un commit de esta rama"))
            caja.pack_start(hecho, False, False, 4)
        caja.pack_start(estado, False, False, 0)
        img = imagen_archivo(nombre)
        if img:
            caja.pack_start(img, False, False, 0)
        caja.pack_start(textos, True, True, 0)
        caja.pack_end(cifras, False, False, 0)
        fila.add(caja)
        return fila

    def _al_elegir(self, lista, fila):
        if fila:
            self.archivo = fila.archivo["ruta"]
            if self.archivo in self.conflictos:
                self._mostrar_conflicto(self.archivo)
            else:
                self._mostrar_diff(fila.archivo)

    def _mensaje(self, texto):
        self._diff_de = None
        for fila in self.lista.get_children():
            fila.destroy()
        self.lbl_total.set_markup(f"<b>{tr('Cambios')}</b>")
        self.lbl_archivo.set_text("")
        self.lineas = []
        buf = self.vista.get_buffer()
        buf.set_text("")
        buf.insert_with_tags_by_name(buf.get_end_iter(), "\n  " + texto, "info")

    # --- conflictos (merge, cherry-pick, revert, rebase o recuperar algo guardado que chocó) ---
    def _mostrar_aviso_conflicto(self):
        if not self.op and not self.conflictos:
            self.aviso_conflicto.hide()
            return
        n = len(self.conflictos)
        if self.op:
            nombre, articulo = OPERACIONES[self.op]
            texto = tr("<b>⚠ {nombre} a medias</b> — ", nombre=nombre) + (
                tr("{archivos} en conflicto (marcados con ⚠): elige qué queda.", archivos=plural(n, "archivo"))
                if n
                else tr("ya no quedan conflictos: puedes terminar.")
            )
        else:
            texto = tr(
                "<b>⚠ {archivos} en conflicto</b> — chocó al recuperar algo guardado aparte. Elige qué queda en cada uno.",
                archivos=plural(n, "archivo"),
            )
        self.lbl_conflicto.set_markup(texto)
        self.aviso_conflicto.show()  # tiene no_show_all: show_all() no lo prende
        for hijo in self.aviso_conflicto.get_children():
            hijo.show_all()
        self.btn_conflicto_agente.set_label(tr("✨ Que lo resuelva {nombre_agente}", nombre_agente=nombre_agente(self.p.agente)))
        self.btn_conflicto_agente.set_visible(bool(n))
        self.btn_terminar.set_visible(bool(self.op))
        self.btn_abortar.set_visible(bool(self.op))
        if self.op:
            self.btn_terminar.set_label(tr("Terminar {operaciones}", operaciones=OPERACIONES[self.op][1]))
            self.btn_terminar.set_sensitive(not n)
            self.btn_terminar.set_tooltip_text(
                tr("Primero resuelve los archivos marcados con ⚠") if n else tr("Crea el commit y deja todo listo")
            )
            self.btn_abortar.set_label(tr("Cancelar {operaciones}", operaciones=OPERACIONES[self.op][1]))

    def _modo_conflicto(self, activo):
        self.caja_resolver.set_visible(activo)
        if activo:
            for hijo in self.caja_resolver.get_children():
                hijo.show_all()
        self.btn_comentar.set_visible(not activo)
        self.lbl_ayuda.set_visible(not activo)

    def _mostrar_conflicto(self, ruta):
        """El archivo con sus partes en conflicto: en cada una eliges lo de acá, lo que llega o ambos."""
        self._modo_conflicto(True)
        self._diff_de = None
        completa = os.path.join(self.raiz(), ruta)
        posicion = self.desplazable_diff.get_vadjustment().get_value() if getattr(self, "_conflicto_de", None) == ruta else 0
        self._conflicto_de = ruta
        buf = self.vista.get_buffer()
        buf.set_text("")
        self.lineas = []
        try:
            texto = leer_texto(completa) if os.path.isfile(completa) else None
        except OSError:
            texto = None
        partes = partes_conflicto(texto) if texto is not None else []
        bloques = [i for i, p in enumerate(partes) if isinstance(p, dict)]
        esc = GLib.markup_escape_text
        self.lbl_archivo.set_markup(
            tr(
                "<b>{ruta}</b>  <small>en conflicto · {valor}</small>",
                ruta=esc(ruta),
                valor=plural(len(bloques), "parte para elegir", "partes para elegir") if bloques else tr("sin marcas"),
            )
        )

        def poner(t, tag=None):
            if tag:
                buf.insert_with_tags_by_name(buf.get_end_iter(), t, tag)
            else:
                buf.insert(buf.get_end_iter(), t)

        if not bloques:
            xy = self.indice.get(ruta, "UU")
            if "D" in xy:
                quien = tr("lo borraron en lo que llega") if xy[1] == "D" else tr("lo borraste acá")
                poner(
                    tr(
                        "\n  Este archivo {quien}, y del otro lado lo cambiaron.\n  Elige arriba: «Todo lo de acá» o «Todo "
                        "lo que llega» (si uno de los lados lo borró, queda borrado).\n",
                        quien=quien,
                    ),
                    "info",
                )
            elif texto is None:
                poner(tr("\n  No se puede leer el archivo (¿es binario?). Elige arriba qué versión queda.\n"), "info")
            else:
                poner(tr("\n  Ya no tiene marcas de conflicto. Si quedó como quieres, pulsa «Marcar resuelto».\n"), "info")
            return
        numero = 0
        for i, p in enumerate(partes):
            if isinstance(p, str):
                poner(p)
                if not p.endswith("\n"):
                    poner("\n")
                continue
            numero += 1
            ancla = buf.create_child_anchor(buf.get_end_iter())
            caja = Gtk.Box(spacing=6, margin_top=4, margin_bottom=4)
            caja.get_style_context().add_class("bloque-conflicto")
            caja.pack_start(Gtk.Label(label=tr("Conflicto {numero} de {n}:", numero=numero, n=len(bloques))), False, False, 0)
            for etiqueta, eleccion, ayuda in (
                (tr("◀ Lo de acá"), "aca", tr("Queda lo de «{valor}»", valor=p["nombre_aca"] or tr("acá"))),
                (tr("Lo que llega ▶"), "llega", tr("Queda lo de «{valor}»", valor=p["nombre_llega"] or tr("lo que llega"))),
                (tr("Ambos"), "ambos", tr("Primero lo de acá y debajo lo que llega")),
            ):
                b = Gtk.Button(label=etiqueta, tooltip_text=ayuda)
                b.connect("clicked", lambda _b, i=i, e=eleccion: self._elegir_bloque(ruta, i, e))
                caja.pack_start(b, False, False, 0)
            self.vista.add_child_at_anchor(caja, ancla)
            caja.show_all()
            poner("\n")
            poner(tr("── lo de acá ({valor}) ──\n", valor=p["nombre_aca"] or tr("tu versión")), "titulo-bloque")
            poner(p["aca"] or tr("(nada)\n"), "mas")
            if p["base"]:
                poner(tr("── cómo era antes ──\n"), "titulo-bloque")
                poner(p["base"], "info")
            poner(tr("── lo que llega ({valor}) ──\n", valor=p["nombre_llega"] or tr("la otra versión")), "titulo-bloque")
            poner(p["llega"] or tr("(nada)\n"), "llega")
        if posicion:
            GLib.idle_add(lambda: self.desplazable_diff.get_vadjustment().set_value(posicion) and False)

    def _elegir_bloque(self, ruta, indice, eleccion):
        raiz = self.raiz()
        completa = os.path.join(raiz, ruta)
        try:
            partes = partes_conflicto(leer_texto(completa, estricto=True))  # se reescribe: no puede cambiar nada más
        except OSError as e:
            return self.app.aviso(tr("No se pudo leer el archivo"), str(e))
        if indice >= len(partes) or not isinstance(partes[indice], dict):
            return self._mostrar_conflicto(ruta)  # cambió afuera: se vuelve a mostrar como está
        b = partes[indice]
        partes[indice] = b["aca"] if eleccion == "aca" else b["llega"] if eleccion == "llega" else b["aca"] + b["llega"]
        escribir_texto(completa, unir_partes(partes))
        if any(isinstance(p, dict) for p in partes):
            return self._mostrar_conflicto(ruta)
        git_ok(raiz, "add", "--", ruta)  # no quedan marcas: resuelto
        self.actualizar()

    def _todo(self, lado):
        """Todo el archivo con una sola versión (git checkout --ours / --theirs), o borrado si ese lado lo borró."""
        ruta, raiz = self.archivo, self.raiz()
        if not ruta:
            return
        xy = self.indice.get(ruta, "UU")
        borrado = (lado == "ours" and xy[0] == "D") or (lado == "theirs" and xy[1] == "D")
        try:
            if borrado:
                git(raiz, "rm", "-q", "--", ruta)
            else:
                git(raiz, "checkout", f"--{lado}", "--", ruta)
                git(raiz, "add", "--", ruta)
        except ErrorGit as e:
            return self.app.aviso(tr("No se pudo"), str(e))
        self.actualizar()

    def _marcar_resuelto(self):
        if self.archivo:
            self._dar_por_resuelto(self.archivo)

    def _dar_por_resuelto(self, ruta):
        raiz = self.raiz()
        completa = os.path.join(raiz, ruta)
        try:
            quedan = os.path.isfile(completa) and any(isinstance(p, dict) for p in partes_conflicto(leer_texto(completa)))
        except OSError:
            quedan = False
        if quedan and not self.app.confirmar(
            tr("Todavía tiene marcas de conflicto"),
            tr("Quedan partes con <<<<<<< y >>>>>>>. ¿Marcarlo como resuelto igual?"),
            tr("Marcar igual"),
        ):
            return
        git_ok(raiz, "add", "--", ruta) if os.path.exists(completa) else git_ok(raiz, "rm", "-q", "--", ruta)
        self.actualizar()

    def _terminar(self):
        op, raiz = self.op, self.raiz()
        if not op:
            return
        argv = {
            "merge": ["git", "commit", "--no-edit"],
            "cherry-pick": ["git", "cherry-pick", "--continue"],
            "revert": ["git", "revert", "--continue"],
            "rebase": ["git", "rebase", "--continue"],
        }[op]

        def fin(ok, salida):
            if not ok:
                self.app.aviso_salida(
                    tr("No se pudo terminar {operaciones}", operaciones=OPERACIONES[op][1]), salida, self.p, " ".join(argv)
                )
            self.app.rama_cambiada(self.p)
            self.actualizar()

        self.app.correr(raiz, argv, fin, extra_env={"GIT_EDITOR": "true"})

    def _abortar(self):
        op, raiz = self.op, self.raiz()
        if not op or not self.app.confirmar(
            tr("¿Cancelar {operaciones}?", operaciones=OPERACIONES[op][1]),
            tr("Todo vuelve a como estaba antes de empezar; se pierde lo que ya resolviste."),
            tr("Cancelar {operaciones}", operaciones=OPERACIONES[op][1]),
        ):
            return
        git_ok(raiz, op, "--abort")
        self.app.rama_cambiada(self.p)
        self.actualizar()

    def _resolver_con_agente(self):
        archivos = sorted(self.conflictos)
        que = {
            "merge": tr("una fusión (merge)"),
            "cherry-pick": tr("un cherry-pick"),
            "revert": tr("un revert"),
            "rebase": tr("un rebase"),
        }.get(self.op, tr("algo recuperado de git stash"))
        self.p.enviar_al_agente(
            tr("En este repositorio quedó {que} a medias con conflictos en estos archivos:\n", que=que)
            + "\n".join(f"- {a}" for a in archivos)
            + tr(
                "\n\nResuélvelos: en cada archivo decide qué queda de cada lado (conserva la intención de los dos "
                "cuando se pueda) y quita las marcas <<<<<<< ======= >>>>>>>. Después márcalos como resueltos "
                "con git add. No hagas commit ni canceles la operación: cuéntame qué decidiste en cada uno y yo "
                "la termino desde Zonda."
            )
        )

    # --- diff ---
    def _mostrar_diff(self, a):
        self._modo_conflicto(False)
        self._conflicto_de = None
        # Cada refresco (el agente escribe) relee el diff: si es el mismo archivo, te quedas donde estabas, no arriba
        posicion = self.desplazable_diff.get_vadjustment().get_value() if getattr(self, "_diff_de", None) == a["ruta"] else 0
        self._diff_de = a["ruta"]
        raiz = self.raiz()
        if a["estado"] == "?":
            salida = salida_de(["git", "-C", raiz, "diff", "--no-index", "--no-color", "--", "/dev/null", a["ruta"]])
        else:
            rutas = [a["viejo"], a["ruta"]] if a["viejo"] else [a["ruta"]]
            salida = salida_de(
                ["git", "-C", raiz, "diff", "--no-color", "--no-ext-diff", "-M", "--end-of-options", self.ref, "--", *rutas]
            )
        titulo = a["ruta"] if not a["viejo"] else f"{a['viejo']} → {a['ruta']}"
        self.lbl_archivo.set_markup(
            f"<b>{GLib.markup_escape_text(titulo)}</b>  <small>{NOMBRES_ESTADO.get(a['estado'], '')}</small>"
        )
        buf = self.vista.get_buffer()
        buf.set_text("")
        self.lineas = []
        archivo = a["ruta"]

        def info(texto, tag="info"):
            buf.insert_with_tags_by_name(buf.get_end_iter(), texto + "\n", tag)
            self.lineas.append(None)

        viejo = nuevo = 0
        en_hunk = False
        renglones = salida.splitlines()
        for n, linea in enumerate(renglones):
            if n >= self.MAX_LINEAS:
                info(tr("… el diff sigue ({n} líneas más). Ábrelo en tu editor para verlo entero.", n=len(renglones) - n))
                break
            if linea.startswith("@@"):
                m = re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@(.*)", linea)
                if m:
                    viejo, nuevo = int(m.group(1)), int(m.group(2))
                    en_hunk = True
                    info(tr("{valor:>11} @@ línea {nuevo}{group}", valor="", nuevo=nuevo, group=m.group(3)), "hunk")
                continue
            if not en_hunk:
                if linea.startswith("Binary files") or linea.startswith("Archivos binarios"):
                    info(tr("Archivo binario: no se muestra el diff."))
                elif linea.startswith("rename from"):
                    info(tr("Renombrado desde {linea}", linea=linea[12:]))
                elif linea.startswith("deleted file"):
                    info(tr("Archivo borrado."))
                continue
            if linea.startswith("\\"):
                info(tr("{valor:>12}(sin salto de línea al final)", valor=""))
                continue
            signo, texto = linea[:1], linea[1:]
            if signo == "+":
                v, nv, tag = None, nuevo, "mas"
                nuevo += 1
            elif signo == "-":
                v, nv, tag = viejo, None, "menos"
                viejo += 1
            else:
                v, nv, tag = viejo, nuevo, None
                viejo += 1
                nuevo += 1
            margen = f"{'' if v is None else v:>5} {'' if nv is None else nv:>5} "
            buf.insert_with_tags_by_name(buf.get_end_iter(), margen, *(["gutter", tag] if tag else ["gutter"]))
            if tag:
                buf.insert_with_tags_by_name(buf.get_end_iter(), f"{signo or ' '}{texto}\n", tag)
            else:
                buf.insert(buf.get_end_iter(), f" {texto}\n")
            self.lineas.append((archivo, v, nv, signo or " ", texto))
        if not self.lineas:
            info(tr("Sin diferencias de texto."))
        buf.place_cursor(buf.get_start_iter())
        self.marcar_comentadas()
        if posicion:
            GLib.idle_add(lambda: self.desplazable_diff.get_vadjustment().set_value(posicion) and False)

    def _comentada(self, e):
        archivo, viejo, nuevo = e[0], e[1], e[2]
        for c in self.p.comentarios:
            if c["archivo"] == archivo and (
                (nuevo is not None and nuevo in c["nuevos"]) or (nuevo is None and viejo in c["viejos"])
            ):
                return True
        return False

    def marcar_comentadas(self):
        buf = self.vista.get_buffer()
        buf.remove_tag_by_name("comentado", buf.get_start_iter(), buf.get_end_iter())
        for i, e in enumerate(self.lineas):
            if e and self._comentada(e):
                ini = buf.get_iter_at_line(i)
                fin = ini.copy()
                fin.forward_to_line_end()
                buf.apply_tag_by_name("comentado", ini, fin)

    def _abrir_archivo(self):
        if self.archivo and self.raiz():
            ruta = Path(self.raiz()) / self.archivo
            if ruta.exists():
                self.app.abrir_enlace(ruta.as_uri())  # pregunta si lo que se abre puede ejecutar algo

    # --- comentarios ---
    def _tecla(self, vista, ev):
        if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.comentar()
            return True
        return False

    def _click(self, vista, ev):
        if ev.type == Gdk.EventType._2BUTTON_PRESS and ev.button == 1:
            GLib.idle_add(self.comentar)
        return False

    def comentar(self):
        buf = self.vista.get_buffer()
        if buf.get_has_selection():
            ini, fin = buf.get_selection_bounds()
        else:
            ini = buf.get_iter_at_mark(buf.get_insert())
            fin = ini.copy()
        l0, l1 = ini.get_line(), fin.get_line()
        if l1 > l0 and fin.starts_line():
            l1 -= 1
        elegidas = [e for e in self.lineas[l0 : l1 + 1] if e]
        if not elegidas:
            self.lbl_ayuda.set_markup(tr("<b>Primero selecciona líneas del diff</b>"))
            return False
        comentario = {
            "archivo": elegidas[0][0],
            "nuevos": sorted({e[2] for e in elegidas if e[2] is not None}),
            "viejos": sorted({e[1] for e in elegidas if e[2] is None}),
            "codigo": [f"{e[3]}{e[4]}" for e in elegidas][:15],
        }
        rect = self.vista.get_iter_location(ini)
        rect.x, rect.y = self.vista.buffer_to_window_coords(Gtk.TextWindowType.WIDGET, rect.x, rect.y)
        rect.y += rect.height
        rect.height = 1
        pop = Gtk.Popover(relative_to=self.vista, position=Gtk.PositionType.BOTTOM)
        pop.set_pointing_to(rect)
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=10)
        titulo = Gtk.Label(xalign=0)
        titulo.set_markup(
            tr("<b>Comentario</b>  <tt>{referencia}</tt>", referencia=GLib.markup_escape_text(referencia(comentario)))
        )
        texto = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, top_margin=6, bottom_margin=6, left_margin=6, right_margin=6)
        marco = Gtk.ScrolledWindow(min_content_height=80, min_content_width=440, hscrollbar_policy=Gtk.PolicyType.NEVER)
        marco.add(texto)
        botones = Gtk.Box(spacing=6)
        ayuda = Gtk.Label(label=teclas(tr("Ctrl+Enter para guardar")), xalign=0)
        ayuda.get_style_context().add_class("info-git")
        cancelar = Gtk.Button(label=tr("Cancelar"))
        guardar = Gtk.Button(label=tr("Guardar"))
        guardar.get_style_context().add_class("suggested-action")
        botones.pack_start(ayuda, True, True, 0)
        botones.pack_end(guardar, False, False, 0)
        botones.pack_end(cancelar, False, False, 0)
        caja.pack_start(titulo, False, False, 0)
        caja.pack_start(marco, True, True, 0)
        caja.pack_start(botones, False, False, 0)
        pop.add(caja)

        def al_guardar(*_):
            b = texto.get_buffer()
            escrito = b.get_text(b.get_start_iter(), b.get_end_iter(), False).strip()
            if escrito:
                comentario["texto"] = escrito
                self.p.comentarios.append(comentario)
                self.refrescar_comentarios()
                self.marcar_comentadas()
                self.app.sesion_cambiada()
            pop.popdown()

        def tecla(_w, ev):
            if ev.keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and ev.state & primario():
                al_guardar()
                return True
            return False

        guardar.connect("clicked", al_guardar)
        cancelar.connect("clicked", lambda *_: pop.popdown())
        texto.connect("key-press-event", tecla)
        pop.connect("closed", lambda *_: GLib.idle_add(pop.destroy))
        caja.show_all()
        pop.popup()
        texto.grab_focus()
        self.popover = pop
        return False

    def refrescar_comentarios(self):
        for fila in self.lista_comentarios.get_children():
            fila.destroy()
        n = len(self.p.comentarios)
        self.p.actualizar_titulo_cambios()
        if not n:
            self.zona.hide()
            return
        self.lbl_comentarios.set_markup(
            tr(
                "<b>{comentarios}</b> para {nombre_agente}",
                comentarios=plural(n, "comentario"),
                nombre_agente=nombre_agente(self.p.agente),
            )
        )
        for c in self.p.comentarios:
            fila = Gtk.ListBoxRow()
            fila.comentario = c
            caja = Gtk.Box(spacing=8, margin_start=10, margin_end=6, margin_top=2, margin_bottom=2)
            ref = Gtk.Label(xalign=0)
            ref.set_markup(f"<tt>{GLib.markup_escape_text(referencia(c))}</tt>")
            texto = Gtk.Label(label="→ " + c["texto"].replace("\n", " "), xalign=0)
            texto.set_ellipsize(Pango.EllipsizeMode.END)
            borrar = Gtk.Button.new_from_icon_name("window-close-symbolic", Gtk.IconSize.MENU)
            borrar.set_relief(Gtk.ReliefStyle.NONE)
            borrar.set_tooltip_text(tr("Borrar este comentario"))
            borrar.connect("clicked", lambda _b, c=c: self._borrar(c))
            caja.pack_start(ref, False, False, 0)
            caja.pack_start(texto, True, True, 0)
            caja.pack_end(borrar, False, False, 0)
            fila.add(caja)
            self.lista_comentarios.add(fila)
        self.zona.set_no_show_all(False)
        self.zona.show_all()

    def _borrar(self, c):
        if c in self.p.comentarios:
            self.p.comentarios.remove(c)
        self.refrescar_comentarios()
        self.marcar_comentadas()
        self.app.sesion_cambiada()

    def _descartar(self):
        if self.p.comentarios and self.app.confirmar(
            tr("¿Descartar {comentarios}?", comentarios=plural(len(self.p.comentarios), "comentario")),
            tr("No se le envían a {nombre_agente}.", nombre_agente=nombre_agente(self.p.agente)),
            tr("Descartar"),
        ):
            self.p.comentarios.clear()
            self.refrescar_comentarios()
            self.marcar_comentadas()
            self.app.sesion_cambiada()

    def ir_a(self, c):
        for fila in self.lista.get_children():
            if fila.archivo["ruta"] == c["archivo"]:
                self.lista.select_row(fila)
                break
        for i, e in enumerate(self.lineas):
            if (
                e
                and e[0] == c["archivo"]
                and ((e[2] is not None and e[2] in c["nuevos"]) or (e[2] is None and e[1] in c["viejos"]))
            ):
                it = self.vista.get_buffer().get_iter_at_line(i)
                self.vista.get_buffer().place_cursor(it)
                self.vista.scroll_to_iter(it, 0.1, True, 0, 0.3)
                self.vista.grab_focus()
                break

    def enviar(self):
        """Pega los comentarios en el agente del proyecto y los envía."""
        if not self.p.comentarios:
            return
        if not self.p.enviar_al_agente(mensaje_revision(self.p.comentarios)):
            return  # pide un permiso o no está instalado: los comentarios quedan para después
        self.p.comentarios.clear()
        self.refrescar_comentarios()
        self.marcar_comentadas()
        self.app.sesion_cambiada()
