"""Un proyecto o tarea: su fila en la lista, sus paneles y su barra."""

import logging
import os
import re
import shlex
import time
from pathlib import Path

from zonda import BETA, cuentas, sesiones
from zonda.agentes import AGENTE, AGENTES, agente_de, nombre_agente, opciones_agente, ruta_agente, tipo_de
from zonda.archivos import escribir_texto
from zonda.colores import COLORES_PROYECTO, TEMA, tono
from zonda.config import EVENTOS, OPCIONES, SCROLL, carpeta_privada
from zonda.divisiones import (
    Division,
    deserializar,
    en_fila,
    hojas,
    lugar_de,
    poner_en,
    quitar_hoja,
    reemplazar,
    serializar,
)
from zonda.git import ErrorGit, en_conflicto, git, git_ok, leer_estado
from zonda.idioma import segun, tr
from zonda.plataforma import teclas
from zonda.sistema import avisar
from zonda.textos import bonita, plural
from zonda.ui.acciones_git import AccionesGit
from zonda.ui.adhesivas import icono as icono_adhesiva
from zonda.ui.gtk import Gdk, Gio, GLib, GObject, Gtk, Pango
from zonda.ui.panel import Panel
from zonda.ui.revisor import Revisor
from zonda.ui.selector_ramas import SelectorRamas
from zonda.ui.tema import iniciales, pintar, tematizar, vestir_boton
from zonda.ui.vista_commit import VistaCommit

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Un proyecto = una carpeta + sus paneles. Una tarea es un proyecto con `padre`:
# vive en su propio git worktree, en su propia rama.
# ---------------------------------------------------------------------------


# El aviso en corto, al lado del nombre en la ficha de la tira de arriba (entero, en el tooltip). Trabajando no lleva
# texto: ya gira el ícono
CORTOS = {"atencion": tr("permiso"), "listo": tr("te espera"), "actividad": tr("salida nueva")}


class Proyecto:
    def __init__(self, app, datos, padre=None):
        self.app = app
        self.padre = padre
        self.nombre = datos["nombre"]
        self.ruta = datos["ruta"]
        self.plantilla = datos.get("paneles") or (["claude", ""] if padre else ["claude"])  # "claude" = su agente
        self.agente_propio = datos.get("agente") if datos.get("agente") in AGENTES else None
        cuenta = datos.get("cuenta")  # la cuenta de su agente (cuentas.py), si elegiste una
        self.cuenta_propia = cuenta if self.agente_propio and isinstance(cuenta, str) and cuenta else None
        self.rama = datos.get("rama")
        self.base = datos.get("base")
        self.worktree = datos.get("worktree") or self.ruta
        self.clave = f"{padre.nombre}/{self.nombre}" if padre else self.nombre
        self.git_top = None if padre or not os.path.isdir(self.ruta) else git_ok(self.ruta, "rev-parse", "--show-toplevel")
        self.tareas = []
        self.paneles = []
        self.guardados = []  # paneles de la última sesión, para cuando se reabra
        self.abierto = False
        self.actividad = False  # hubo salida mientras no lo mirabas
        self.no_visto = False  # el agente terminó y no lo viste
        self.ultimo_foco = None
        self.resumen_git = ""
        self.commits = 0
        self._git_en_curso = False
        self.comentarios = []  # comentarios de revisión pendientes de enviar al agente
        self.revisor = None
        self.selector_rama = None
        self.raiz = None  # árbol de divisiones con los paneles abiertos
        self.disposicion_guardada = None
        self.zoom = None  # panel maximizado (Ctrl+Shift+X)
        self.zoom_guardado = None  # el id del que estaba maximizado al cerrarlo, para que vuelva así
        self.color = datos.get("color")
        # La sesión (sesiones.py) es del proyecto: sus tareas van con él. None: la app le da la sesión abierta.
        self.sesion = datos.get("sesion") if not padre and sesiones.valida(datos.get("sesion")) else None
        self._crear_widgets()

    def a_json(self):
        datos = {"nombre": self.nombre, "ruta": self.ruta, "paneles": self.plantilla}
        if self.sesion and not self.padre:
            datos["sesion"] = self.sesion
        if self.color:
            datos["color"] = self.color
        if self.agente_propio:
            datos["agente"] = self.agente_propio
        if self.cuenta_propia:
            datos["cuenta"] = self.cuenta_propia
        if self.padre:
            datos.update(rama=self.rama, base=self.base, worktree=self.worktree)
        elif self.tareas:
            datos["tareas"] = [t.a_json() for t in self.tareas]
        return datos

    # --- agente (Claude Code, Codex, Gemini CLI u OpenCode) ---
    @property
    def agente(self):
        """El que elegiste para este proyecto; si no elegiste, el del proyecto padre (en tareas) o el de por defecto."""
        if self.agente_propio:
            return self.agente_propio
        return self.padre.agente if self.padre else AGENTE["defecto"]

    @property
    def cuenta(self):
        """La cuenta del agente de este proyecto (va con el agente: una tarea sin agente propio usa la del padre), o
        None para la de siempre."""
        if self.agente_propio:
            return self.cuenta_propia
        return self.padre.cuenta if self.padre else None

    def glifo_agente(self):
        """Lo que muestra el botón del agente cuando va solo con su ícono (tema Brisa o barra angosta): el símbolo
        del agente y, si el proyecto usa otra cuenta, su nombre corto («✳ Personal»)."""
        glifo = AGENTES[self.agente]["glifo"]
        corto = cuentas.corto(self.cuenta, agente=self.agente)
        return f"{glifo} {corto}" if corto else glifo

    def nombre_agente(self):
        """Cómo se llama el agente en los botones: el nombre de su cuenta si eligió una («Claude - Personal»)."""
        return cuentas.nombre(self.cuenta, agente=self.agente) or AGENTES[self.agente]["nombre"]

    def nombre_largo(self):
        """El de los avisos («Nuevo panel con…»): el de su cuenta, o el nombre completo del agente."""
        return cuentas.nombre(self.cuenta, agente=self.agente) or AGENTES[self.agente]["largo"]

    def cmd_agente(self):
        return AGENTES[self.agente]["bin"]

    def paneles_agente(self):
        """Los paneles con un agente, empezando por el que usaste último."""
        lista = [x for x in self.paneles if x.tipo == "agente"]
        return ([self.ultimo_foco] if self.ultimo_foco in lista else []) + [x for x in lista if x is not self.ultimo_foco]

    def panel_agente(self):
        """El agente que está corriendo en este proyecto (el último que usaste), o None."""
        return next((x for x in self.paneles_agente() if x.agente_vivo()), None)

    def elegir_agente(self, clave, cuenta=None):
        if clave == self.agente and cuenta == self.cuenta and self.agente_propio:
            return
        if not ruta_agente(clave, refrescar=True):
            return self.app.ofrecer_instalar(clave, self)
        self.agente_propio = clave
        self.cuenta_propia = cuenta
        self.nombrar_agente()
        self.app._guardar_proyectos()
        if self.app.seleccionado() is self:  # el uso del plan de arriba es el de su agente y su cuenta
            self.app.uso_plan.mostrar_cuenta(self.cuenta, self.agente)

    def nombrar_agente(self):
        """Pone el nombre del agente en los botones y menús (al cambiarlo)."""
        b = self.boton_agente
        b._tema = (self.nombre_agente(), b._tema[1], b._tema[2], self.glifo_agente())
        b.set_tooltip_text(tr("Nuevo panel con {nombre_largo} — sale al lado", nombre_largo=self.nombre_largo()))
        vestir_boton(b)
        for panel in self.paneles:
            panel.nombrar_agente()
        if self.revisor:
            self.revisor.nombrar_agente()
            self.revisor.refrescar_comentarios()
        for t in self.tareas:
            if not t.agente_propio:
                t.nombrar_agente()

    def quien_trabaja(self):
        nombres = sorted({nombre_agente(p.agente) for p in self.paneles if p.agente and p.estado == "trabajando"})
        return tr(" y ").join(nombres) or tr("Un agente")

    def _boton_agente(self):
        """El botón del agente del proyecto, con una flecha para elegir dónde sale y qué agente usar."""
        caja = Gtk.Box()
        caja.get_style_context().add_class("linked")
        principal = self.boton_agente = self._boton(
            self.nombre_agente(),
            "list-add-symbolic",
            tr("Nuevo panel con {nombre_largo} — sale al lado", nombre_largo=self.nombre_largo()),
            lambda *_: self.agregar_panel(self.cmd_agente(), "h"),
        )
        tematizar(principal, "utilities-terminal-symbolic", self.glifo_agente())
        self.botones_barra.append(principal)
        flecha = Gtk.Button(
            image=Gtk.Image.new_from_icon_name("pan-down-symbolic", Gtk.IconSize.BUTTON),
            tooltip_text=tr("Dónde sale, y qué agente usa este proyecto (Claude, Codex, Gemini u OpenCode)"),
        )
        flecha.connect("clicked", self._menu_agente)
        caja.pack_start(principal, False, False, 0)
        caja.pack_start(flecha, False, False, 0)
        return caja

    def _menu_agente(self, boton, al_costado=False):
        """El menú del agente: dónde sale el panel y qué agente usa. Debajo del botón, o al_costado (barra de íconos)."""
        menu = Gtk.Menu()
        actual = self.nombre_agente()
        for etiqueta, o in (
            (tr("{actual} al lado   →   (división vertical)", actual=actual), "h"),
            (tr("{actual} abajo   ↓   (división horizontal)", actual=actual), "v"),
        ):
            item = Gtk.MenuItem(label=etiqueta)
            item.connect("activate", lambda _i, o=o: self.agregar_panel(self.cmd_agente(), o))
            menu.append(item)
        menu.append(Gtk.SeparatorMenuItem())
        titulo = Gtk.MenuItem(label=tr("Agente de ") + (tr("esta tarea") if self.padre else tr("este proyecto")))
        titulo.set_sensitive(False)
        menu.append(titulo)
        grupo = None
        opciones = opciones_agente()
        elegida = cuentas.opcion(self.agente, self.cuenta)
        for ident, texto in opciones:
            clave, cuenta = cuentas.separar(ident)
            texto += "" if ruta_agente(clave, refrescar=True) else tr("   (no instalado)")
            item = Gtk.RadioMenuItem.new_with_label_from_widget(grupo, texto)
            grupo = grupo or item
            item.set_active(ident == elegida)
            item.connect("toggled", lambda i, c=clave, k=cuenta: i.get_active() and self.elegir_agente(c, k))
            menu.append(item)
        menu.append(Gtk.SeparatorMenuItem())
        for ident, _texto in opciones:
            if ident != elegida:
                clave, cuenta = cuentas.separar(ident)
                nombre = cuentas.nombre(cuenta, agente=clave) or AGENTES[clave]["nombre"]
                item = Gtk.MenuItem(label=tr("Abrir {nombre} al lado, solo esta vez", nombre=nombre))
                # La cuenta va explícita, también la de siempre (None): si no, el panel usaría la del proyecto
                item.connect("activate", lambda _i, c=clave, k=cuenta: self.agregar_panel(AGENTES[c]["bin"], "h", cuenta=k))
                menu.append(item)
        menu.show_all()
        menu.attach_to_widget(boton, None)
        ancla = Gdk.Gravity.NORTH_EAST if al_costado else Gdk.Gravity.SOUTH_WEST
        menu.popup_at_widget(boton, ancla, Gdk.Gravity.NORTH_WEST, None)
        self.menu_agente = menu

    def _crear_widgets(self):
        # Fila de la barra lateral
        self.fila = Gtk.ListBoxRow()
        self.fila.proyecto = self
        self.fila.get_style_context().add_class("fila-tarea" if self.padre else "fila-proyecto")
        self.fila.get_style_context().add_class("fila-proyecto")
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        arriba = self.arriba = Gtk.Box(spacing=6)
        self.caja_fila = Gtk.Box(spacing=10)  # en Brisa, el avatar va acá a la izquierda de todo
        self.ficha = None  # con la lista de proyectos arriba, lo de la fila va en una ficha de la tira (ui/arriba.py)
        self.lbl_nombre = Gtk.Label(xalign=0)
        self.poner_nombre_fila()
        self.lbl_nombre.get_style_context().add_class("nombre")
        self.lbl_nombre.set_ellipsize(Pango.EllipsizeMode.END)
        self.spinner = Gtk.Spinner()
        self.punto = Gtk.Button(
            relief=Gtk.ReliefStyle.NONE,
            tooltip_text=tr("Elegir un color para identificarlo"),
            valign=Gtk.Align.CENTER,
            can_focus=False,
        )
        self.punto.get_style_context().add_class("punto-color")
        self.punto.add(Gtk.Label())
        self.punto.connect("clicked", lambda b: self.elegir_color(b))
        arriba.pack_start(self.punto, False, False, 0)
        arriba.pack_start(self.lbl_nombre, True, True, 0)
        # En la ficha de la tira, al lado del nombre y en una sola línea: lo que cambió una tarea y el aviso, corto
        self.detalle_ficha = Gtk.Label(no_show_all=True)
        self.detalle_ficha.get_style_context().add_class("ruta")
        self.aviso_ficha = Gtk.Label(no_show_all=True)
        self.aviso_ficha.get_style_context().add_class("estado")
        arriba.pack_start(self.detalle_ficha, False, False, 0)
        arriba.pack_start(self.aviso_ficha, False, False, 0)
        arriba.pack_end(self.spinner, False, False, 0)
        # El papelito de las notas adhesivas, si tiene (ui/adhesivas.py)
        self.marca_notas = Gtk.Box(spacing=3, no_show_all=True)
        self.marca_notas.get_style_context().add_class("marca-notas")
        self.icono_notas, self.lbl_notas = Gtk.Image(pixel_size=12), Gtk.Label()
        self.lbl_notas.get_style_context().add_class("ruta")
        for w in (self.icono_notas, self.lbl_notas):
            self.marca_notas.pack_start(w, False, False, 0)
            w.show()
        arriba.pack_end(self.marca_notas, False, False, 0)
        self.lbl_ruta = Gtk.Label(label=tr("rama {rama}", rama=self.rama) if self.padre else bonita(self.ruta), xalign=0)
        self.lbl_ruta.get_style_context().add_class("ruta")
        self.lbl_ruta.set_ellipsize(Pango.EllipsizeMode.END if self.padre else Pango.EllipsizeMode.START)
        self.lbl_estado = Gtk.Label(xalign=0)
        self.lbl_estado.get_style_context().add_class("estado")
        self.lbl_estado.set_no_show_all(True)
        caja.pack_start(arriba, False, False, 0)
        caja.pack_start(self.lbl_ruta, False, False, 0)
        caja.pack_start(self.lbl_estado, False, False, 0)
        self.caja_fila.pack_start(caja, True, True, 0)
        self.fila.add(self.caja_fila)
        self.menu_fila = None

        # Página
        self.botones_barra = []  # los que pasan a ícono si la barra no entra
        self.pagina = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        barra = self.barra = Gtk.Box(spacing=6)
        barra.pack_start(self._boton_agente(), False, False, 0)
        terminal = self._boton_dividible(
            "Terminal", "utilities-terminal-symbolic", teclas(tr("Nueva terminal (Ctrl+Shift+T)")), ""
        )
        barra.pack_start(terminal, False, False, 0)
        comando = self._boton_comando()
        barra.pack_start(comando, False, False, 0)

        if self.padre:
            self.lbl_info = Gtk.Label(xalign=0, margin_start=10)
            self.lbl_info.get_style_context().add_class("info-git")
            self.lbl_info.set_ellipsize(Pango.EllipsizeMode.END)
            self.lbl_info.set_text(tr("rama {rama} ← {base}", rama=self.rama, base=self.base))
            barra.pack_start(self.lbl_info, True, True, 0)
            borrar = tematizar(
                self._boton(
                    tr("Borrar tarea"),
                    "user-trash-symbolic",
                    tr("Borra la carpeta de la tarea (y si quieres, su rama)"),
                    lambda *_: self.app.borrar_tarea(self),
                ),
                "user-trash-symbolic",
            )
            fusionar = self._boton(
                tr("Fusionar en {base}", base=self.base),
                "object-select-symbolic",
                tr("Hace merge de la rama {rama} en {base}, en la carpeta principal", rama=self.rama, base=self.base),
                lambda *_: self.fusionar(),
            )
            fusionar.get_style_context().add_class("suggested-action")
            tematizar(fusionar, "object-select-symbolic", solo_compacto=True)
            self.botones_barra += [borrar, fusionar]
            barra.pack_end(borrar, False, False, 0)
            barra.pack_end(fusionar, False, False, 0)
            secundarios = [
                ((borrar,), tr("Borrar tarea…"), borrar.clicked),
                ((fusionar,), tr("Fusionar en {base}", base=self.base), fusionar.clicked),
            ]
            if git_ok(self.worktree, "remote"):  # sin remoto no hay dónde pedirlo
                pedir = tematizar(
                    self._boton(
                        "Pull request",
                        "zonda-git-symbolic",
                        tr(
                            "Sube la rama {rama} y abre el pull (o merge) request hacia {base}, para revisarlo",
                            rama=self.rama,
                            base=self.base,
                        ),
                        lambda *_: self.pull_request(),
                    ),
                    "zonda-git-symbolic",
                )
                self.botones_barra.insert(-1, pedir)
                barra.pack_end(pedir, False, False, 0)
                secundarios.insert(1, ((pedir,), "Pull request…", pedir.clicked))
        else:
            secundarios = []
            if self.git_top:
                tarea = self._boton(
                    tr("Nueva tarea"),
                    "list-add-symbolic",
                    tr("Crea un git worktree con su propia rama, su agente y su terminal"),
                    lambda *_: self.app.dialogo_nueva_tarea(self),
                )
                tarea.get_style_context().add_class("suggested-action")
                tematizar(tarea, "list-add-symbolic", solo_compacto=True)
                self.botones_barra.append(tarea)
                barra.pack_start(tarea, False, False, 12)
                secundarios.append(((tarea,), tr("Nueva tarea…"), tarea.clicked))
            quitar = Gtk.Button.new_from_icon_name("user-trash-symbolic", Gtk.IconSize.BUTTON)
            quitar.set_tooltip_text(tr("Quitar el proyecto de la lista (la carpeta no se toca)"))
            quitar.connect("clicked", lambda *_: self.app.quitar_proyecto(self))
            barra.pack_end(quitar, False, False, 0)
            secundarios.insert(0, ((quitar,), tr("Quitar de la lista…"), quitar.clicked))

        self.btn_cerrar = tematizar(
            Gtk.Button(label=tr("Cerrar"), tooltip_text=tr("Cerrar: detiene sus procesos. Al reabrir vuelve todo como estaba.")),
            "system-shutdown-symbolic",
        )
        self.botones_barra.append(self.btn_cerrar)
        self.btn_cerrar.connect("clicked", lambda *_: self.cerrar(confirmar=True))
        carpeta = Gtk.Button.new_from_icon_name("folder-open-symbolic", Gtk.IconSize.BUTTON)
        carpeta.set_tooltip_text(tr("Abrir la carpeta"))
        carpeta.connect(
            "clicked", lambda *_: Gtk.show_uri_on_window(self.app.win, Path(self.ruta).as_uri(), Gtk.get_current_event_time())
        )
        barra.pack_end(self.btn_cerrar, False, False, 0)
        barra.pack_end(carpeta, False, False, 0)
        # Si la barra no entra ni con íconos, esto se esconde (en este orden) y queda en «⋯»: todo menos el agente
        self.ocultables = [
            ((carpeta,), tr("Abrir la carpeta"), carpeta.clicked),
            secundarios[0],
            ((self.btn_cerrar,), tr("Cerrar"), self.btn_cerrar.clicked),
            ((comando,), tr("Comando…"), lambda: self._globo_desde_mas(self.pop_comando)),
            ((terminal,), tr("Nueva terminal"), terminal.principal.clicked),
            *secundarios[1:],
        ]
        self.ocultos = []  # cuánto ancho liberó cada uno de los escondidos, en el orden en que se escondieron
        self.pendiente_mas = 0

        self.contenido = Gtk.Stack(hhomogeneous=False)
        self.area = Gtk.Box()
        cerrado = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, valign=Gtk.Align.CENTER, halign=Gtk.Align.CENTER)
        msg = self.msg_cerrado = Gtk.Label(justify=Gtk.Justification.CENTER)
        msg.get_style_context().add_class("vacio")
        abrir = Gtk.Button(label=tr("Abrir"))
        abrir.get_style_context().add_class("suggested-action")
        abrir.connect("clicked", lambda *_: self.abrir())
        cerrado.pack_start(msg, False, False, 0)
        cerrado.pack_start(abrir, False, False, 0)
        # Dentro de "abierto": las terminales o la vista de cambios (git diff con comentarios)
        self.vistas = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=100, hhomogeneous=False)
        # Las terminales y, a su derecha, el visor de archivos (se abre desde el árbol del explorador)
        self.division_visor = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL, wide_handle=True)
        self.division_visor.pack1(self.area, True, False)
        self.visor = None
        self.vistas.add_titled(self.division_visor, "terminales", tr("Terminales"))
        self.caja_cambios = Gtk.Box()
        if self.padre or self.git_top:
            self.vistas.add_titled(self.caja_cambios, "cambios", tr("Cambios"))
            selector = Gtk.StackSwitcher(stack=self.vistas, tooltip_text=teclas(tr("Ctrl+Shift+D para alternar")))
            barra.pack_start(selector, False, False, 0)
            barra.reorder_child(selector, 0)
            separador = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)
            barra.pack_start(separador, False, False, 2)
            barra.reorder_child(separador, 1)
            # La rama, siempre a la vista, con su menú para cambiar
            self.selector_rama = SelectorRamas(self)
            # En su propia caja: el selector se vuelve a mostrar solo cada vez que se actualiza, y si no entra en la
            # barra lo que se esconde es la caja
            caja_rama = Gtk.Box()
            caja_rama.add(self.selector_rama.boton)
            barra.pack_start(caja_rama, False, False, 0)
            barra.reorder_child(caja_rama, 2)
            separador2 = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)
            barra.pack_start(separador2, False, False, 2)
            barra.reorder_child(separador2, 3)
            self.ocultables += [
                (
                    (selector, separador),
                    teclas(tr("Terminales / Cambios (Ctrl+Shift+D)")),
                    lambda: self.mostrar_vista("terminales" if self.vistas.get_visible_child_name() == "cambios" else "cambios"),
                ),
                ((caja_rama, separador2), tr("Cambiar de rama…"), self._ramas_desde_mas),
            ]
        self.vistas.connect("notify::visible-child-name", self._al_cambiar_vista)
        self.contenido.add_named(self.vistas, "abierto")
        self.contenido.add_named(cerrado, "cerrado")
        # La barra puede recortarse si la ventana es angosta, en vez de obligar a achicar la lista de proyectos.
        recorte = Gtk.ScrolledWindow(
            hscrollbar_policy=Gtk.PolicyType.EXTERNAL, vscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True
        )
        recorte.add(barra)
        recorte.connect("size-allocate", lambda w, a: self._ajustar_barra(a.width))
        # «⋯» va afuera de lo que se recorta: siempre a la vista, en el borde derecho
        self.btn_mas = Gtk.MenuButton(tooltip_text=tr("Lo que no entra en la barra"), no_show_all=True)
        self.btn_mas.add(Gtk.Image.new_from_icon_name("view-more-symbolic", Gtk.IconSize.BUTTON))
        self.btn_mas.get_child().show()
        fila = self.fila_barra = Gtk.Box(spacing=6)
        fila.get_style_context().add_class("barra-proyecto")
        fila.pack_start(recorte, True, True, 0)
        fila.pack_end(self.btn_mas, False, False, 0)
        self.recorte_barra = fila  # con la lista de proyectos arriba se oculta: sus botones van a la barra de íconos
        self.pagina.pack_start(fila, False, False, 0)
        self.pagina.pack_start(self.contenido, True, True, 0)

    def abrir_archivo(self, ruta, posicion=None, linea=None):
        """Muestra un archivo en el visor, al costado de las terminales (visor.py). linea: abre ahí, marcada."""
        if self.visor is None:
            from zonda.ui.visor import Visor  # recién cuando hace falta

            self.visor = Visor(self)
            self.division_visor.pack2(self.visor.caja, True, False)
        self._posicion_visor = posicion
        self.mostrar_vista("terminales")
        self.visor.abrir(ruta, linea)

    def mostrar_visor(self, visible):
        if not self.visor:
            return
        if visible:
            if not self.visor.caja.get_visible():
                ancho = self.division_visor.get_allocated_width()
                posicion = getattr(self, "_posicion_visor", None)
                self.visor.caja.show()
                # las terminales a la izquierda, un poco más angostas que el archivo
                self.division_visor.set_position(posicion if posicion else (int(ancho * 0.45) if ancho > 1 else 500))
        else:
            self.visor.caja.hide()

    def mostrar_vista(self, nombre):
        if self.vistas.get_child_by_name(nombre) and self.vistas.get_visible_child_name() != nombre:
            self.vistas.set_visible_child_name(nombre)

    @property
    def acciones(self):
        if not getattr(self, "_acciones", None):
            self._acciones = AccionesGit(self)
        return self._acciones

    def mostrar_commit(self, ref):
        """Abre el detalle de un commit en el lugar de las terminales (con «Volver» para regresar)."""
        if not self.raiz_repo():
            return
        if not self.abierto:
            self.abrir()
        if not getattr(self, "vista_commit", None):
            self.vista_commit = VistaCommit(self)
            self.vistas.add_named(self.vista_commit.caja, "commit")  # sin título: no aparece como pestaña
            self.vista_commit.caja.show_all()
        if self.vista_commit.cargar(ref):
            self.vistas.set_visible_child_name("commit")

    def _al_cambiar_vista(self, *_):
        if self.vistas.get_visible_child_name() == "cambios":
            if not self.revisor:
                self.revisor = Revisor(self)
                self.caja_cambios.pack_start(self.revisor.caja, True, True, 0)
            self.revisor.abrir()
            GLib.idle_add(self.revisor.vista.grab_focus)
        elif self.vistas.get_visible_child_name() == "commit":
            pass
        else:
            GLib.idle_add(self.enfocar)
        self.app.arriba.actualizar()  # la marca de Terminales / Cambios en la barra de íconos
        self.app.sesion_cambiada()

    def actualizar_titulo_cambios(self):
        if self.vistas.get_child_by_name("cambios"):
            n = len(self.comentarios)
            self.vistas.child_set_property(self.caja_cambios, "title", tr("Cambios ({n})", n=n) if n else tr("Cambios"))

    @staticmethod
    def _boton(texto, icono, tip, fn):
        b = Gtk.Button(
            label=texto, image=Gtk.Image.new_from_icon_name(icono, Gtk.IconSize.BUTTON), always_show_image=True, tooltip_text=tip
        )
        b.connect("clicked", fn)
        return b

    def _boton_dividible(self, texto, icono, tip, cmd):
        """Botón que agrega un panel al lado del que tienes activo, con una flecha para elegir al lado o abajo."""
        caja = Gtk.Box()
        caja.get_style_context().add_class("linked")
        principal = self._boton(texto, icono, tip + tr(" — sale al lado"), lambda *_: self.agregar_panel(cmd, "h"))
        tematizar(principal, "utilities-terminal-symbolic")
        self.botones_barra.append(principal)
        menu = Gtk.Menu()
        for etiqueta, orientacion in (
            (tr("{valor} al lado   →   (división vertical)", valor=texto), "h"),
            (tr("{valor} abajo   ↓   (división horizontal)", valor=texto), "v"),
        ):
            item = Gtk.MenuItem(label=etiqueta)
            item.connect("activate", lambda _i, o=orientacion: self.agregar_panel(cmd, o))
            menu.append(item)
        menu.show_all()
        flecha = Gtk.MenuButton(popup=menu, tooltip_text=tr("Elegir si sale al lado o abajo"))
        caja.pack_start(principal, False, False, 0)
        caja.pack_start(flecha, False, False, 0)
        caja.principal = principal  # lo que hace «Nueva terminal» en «⋯» si la barra no entra
        return caja

    def _boton_comando(self):
        boton = Gtk.MenuButton(label=tr("Comando…"), tooltip_text=tr("Comando: un panel que ejecuta algo (ej: npm run dev)"))
        # El triángulo de «correr»: system-run (ejecutar) en el tema de Ubuntu es un engranaje, y parecía «Ajustes»
        tematizar(boton, "media-playback-start-symbolic")
        self.botones_barra.append(boton)
        pop = Gtk.Popover()
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=8)
        fila = Gtk.Box(spacing=6)
        entrada = Gtk.Entry(placeholder_text="npm run dev", width_chars=28)
        ok = Gtk.Button(label=tr("Agregar"))
        lado = Gtk.RadioButton(label=tr("Al lado →"))
        abajo = Gtk.RadioButton(label=tr("Abajo ↓"), group=lado)
        opciones = Gtk.Box(spacing=12)
        opciones.pack_start(lado, False, False, 0)
        opciones.pack_start(abajo, False, False, 0)

        def agregar(*_):
            cmd = entrada.get_text().strip()
            if cmd:
                pop.popdown()
                entrada.set_text("")
                self.agregar_panel(cmd, "v" if abajo.get_active() else "h")

        entrada.connect("activate", agregar)
        ok.connect("clicked", agregar)
        fila.pack_start(entrada, True, True, 0)
        fila.pack_start(ok, False, False, 0)
        caja.pack_start(fila, False, False, 0)
        caja.pack_start(opciones, False, False, 0)
        caja.show_all()
        pop.add(caja)
        boton.set_popover(pop)
        self.pop_comando = pop  # también lo abre la barra de íconos (ui/arriba.py)
        return boton

    # --- color para identificarlo ---
    def color_efectivo(self):
        return self.color or (self.padre.color if self.padre else None)

    def _ajustar_barra(self, ancho):
        """Si la barra no entra (ventana angosta, explorador abierto), sus botones pasan a íconos; vuelven si hay lugar."""
        if not getattr(self, "barra_compacta", False):
            necesita = self.barra.get_preferred_width()[1]
            if necesita > ancho + 2:
                self.ancho_completo = necesita
                GLib.idle_add(self._compactar_barra, True)
        elif ancho >= getattr(self, "ancho_completo", 0) + 16 and not self.ocultos:
            GLib.idle_add(self._compactar_barra, False)
        elif not self.pendiente_mas:
            self.pendiente_mas = GLib.idle_add(self._acomodar_ocultos, ancho)

    def _globo_desde_mas(self, pop):
        """Abre un globo de un botón escondido (el del comando, el de la rama) debajo de «⋯»; al cerrarse vuelve a su
        botón."""
        dueno = pop.get_relative_to()
        pop.set_relative_to(self.btn_mas)

        def volver(*_):
            pop.disconnect(ident)
            GLib.idle_add(lambda: pop.get_visible() or pop.set_relative_to(dueno) and False)

        ident = pop.connect("closed", volver)
        pop.popup()

    def _ramas_desde_mas(self):
        self.selector_rama.abrir_junto_a(self.btn_mas)
        self.selector_rama.pop.set_position(Gtk.PositionType.BOTTOM)  # «⋯» está en el borde derecho: abajo, no al lado

    def _acomodar_ocultos(self, ancho):
        """Con la barra ya en íconos: esconde lo que todavía no entra (queda en «⋯») o devuelve lo que vuelve a entrar.
        Antes la barra se cortaba sin avisar y Carpeta, Cerrar y Quitar no se podían usar."""
        self.pendiente_mas = 0
        necesita = lambda: self.barra.get_preferred_width()[1]  # noqa: E731
        antes = len(self.ocultos)
        # Sin tolerancia: con 2 px de menos la rama ya se recorta a «⎇… in»
        while necesita() > ancho and len(self.ocultos) < len(self.ocultables):
            antes_de_esconder = necesita()
            for w in self.ocultables[len(self.ocultos)][0]:
                w.set_no_show_all(True)  # que un show_all() de la página no lo vuelva a mostrar
                w.hide()
            self.ocultos.append(antes_de_esconder - necesita())
            self.btn_mas.show()
        while self.ocultos:
            # Al volver el último, «⋯» se va y deja su lugar
            libera = self.btn_mas.get_preferred_width()[1] + self.fila_barra.get_spacing() if len(self.ocultos) == 1 else 0
            if ancho - necesita() < self.ocultos[-1] - libera + 16:
                break
            self.ocultos.pop()
            for w in self.ocultables[len(self.ocultos)][0]:
                w.set_no_show_all(False)
                w.show()
        self.btn_mas.set_visible(bool(self.ocultos))
        if len(self.ocultos) != antes:
            menu = Gtk.Menu()
            for _widgets, texto, accion in self.ocultables[: len(self.ocultos)]:
                item = Gtk.MenuItem(label=texto)
                item.connect("activate", lambda _i, a=accion: a())
                menu.append(item)
            menu.show_all()
            self.btn_mas.set_popup(menu)
        return False

    def _compactar_barra(self, compacta):
        if compacta != getattr(self, "barra_compacta", False):
            self.barra_compacta = compacta
            for b in self.botones_barra:
                b._compacto = compacta
                vestir_boton(b)
            self._iconos_pestanas()
        return False

    def _iconos_pestanas(self):
        """Terminales / Cambios con íconos (en Brisa, o si la barra no entra) o con su nombre."""
        iconos = TEMA["actual"] == "brisa" or getattr(self, "barra_compacta", False)
        for nombre, icono in (("terminales", "utilities-terminal-symbolic"), ("cambios", "zonda-git-symbolic")):
            hijo = self.vistas.get_child_by_name(nombre)
            if hijo:
                # Sin ícono se muestra el título; GTK pide un GValue vacío, no None
                self.vistas.child_set_property(hijo, "icon-name", icono if iconos else GObject.Value(GObject.TYPE_STRING))

    def aplicar_tema(self):
        """Rústico: el punto de color al lado del nombre. Brisa: un avatar con iniciales y pestañas con íconos."""
        brisa = TEMA["actual"] == "brisa"
        self._compactar_barra(False)  # con el tema nuevo se vuelve a medir si la barra entra
        destino = self.caja_fila if brisa else self.arriba
        if self.punto.get_parent() is not destino:
            self.punto.get_parent().remove(self.punto)
            destino.pack_start(self.punto, False, False, 0)
            destino.reorder_child(self.punto, 0)
        self.punto.set_valign(Gtk.Align.CENTER)
        self.icono_notas.set_from_icon_name(icono_adhesiva(), Gtk.IconSize.MENU)
        self._iconos_pestanas()
        self.aplicar_color()
        for p in self.paneles:
            p.aplicar_colores()
        if self.visor:
            self.visor.aplicar_tema()

    def aplicar_color(self):
        c = self.color_efectivo()
        etiqueta = self.punto.get_child()
        if TEMA["actual"] == "brisa" and self.ficha:
            # En la tira de arriba, un avatar chico y suave (su color, tenue, con las letras en su color): pesa menos
            # que el nombre
            tam = 16 if self.padre else 22
            fondo = f"alpha({c}, 0.2)" if c else "alpha(#ffffff, 0.08)"
            pintar(
                self.punto,
                f"* {{ background: {fondo}; background-image: none; border: none; box-shadow: none; "
                f"border-radius: 6px; min-width: {tam}px; min-height: {tam}px; padding: 0; }}",
            )
            texto = (self.nombre[:1] if self.padre else iniciales(self.nombre)).upper()
            etiqueta.set_markup(
                f"<span foreground='{tono(c or '#d9d6e6')}' weight='bold' size='x-small'>{GLib.markup_escape_text(texto)}</span>"
            )
        elif TEMA["actual"] == "brisa":
            pintar(self.fila, None)
            pintar(self.fila_barra, None)
            tam = 22 if self.padre else 32
            pintar(
                self.punto,
                f"* {{ background: {c or '#3a3a48'}; background-image: none; border: none; box-shadow: none; "
                f"border-radius: 0; min-width: {tam}px; min-height: {tam}px; padding: 0; }}",
            )
            texto = (self.nombre[:1] if self.padre else iniciales(self.nombre)).upper()
            etiqueta.set_markup(
                f"<span foreground='{tono('#15131c' if c else '#d9d6e6')}' weight='heavy' "
                f"size='{'x-small' if self.padre else 'small'}'>{GLib.markup_escape_text(texto)}</span>"
            )
        else:
            pintar(self.punto, None)
            pintar(self.fila, f"* {{ border-left: 5px solid {c}; }}" if c else None)
            pintar(self.fila_barra, f"* {{ border-top: 3px solid {c}; }}" if c else None)
            if c:
                etiqueta.set_markup(f"<span foreground='{tono(c)}'>●</span>")
            else:
                etiqueta.set_markup("<span alpha='35%'>○</span>")
        if self.ficha:
            # La pestaña elegida lleva arriba una raya de su color (sin color, la del tema). Por encima del CSS del tema,
            # que ya le pone una
            pintar(self.ficha, f".elegido {{ box-shadow: inset 0 2px {c}; }}" if c else None, prioridad=2)
        for p in self.paneles:
            p.pintar_cabecera(c)

    def poner_color(self, color):
        self.color = color
        for x in [self, *self.tareas]:
            x.aplicar_color()
        self.app._guardar_proyectos()

    def elegir_color(self, junto_a):
        # En la tira de arriba, debajo; en la lista, al costado
        pop = Gtk.Popover(relative_to=junto_a, position=Gtk.PositionType.BOTTOM if self.ficha else Gtk.PositionType.RIGHT)
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=10)
        titulo = Gtk.Label(xalign=0)
        titulo.set_markup(tr("<b>Color de {nombre}</b>", nombre=GLib.markup_escape_text(self.nombre)))
        grilla = Gtk.Grid(row_spacing=6, column_spacing=6)
        actual = self.color_efectivo()
        for i, (nombre, hexa) in enumerate(COLORES_PROYECTO):
            b = Gtk.Button(tooltip_text=nombre)
            borde = "#ffffff" if hexa == actual else "transparent"
            pintar(
                b,
                f"* {{ background: {hexa}; background-image: none; min-width: 26px; min-height: 26px; "
                f"border-radius: 14px; padding: 0; border: 2px solid {borde}; box-shadow: none; }}",
            )
            b.connect("clicked", lambda _b, h=hexa: (pop.popdown(), self.poner_color(h)))
            grilla.attach(b, i % 5, i // 5, 1, 1)
        botones = Gtk.Box(spacing=6)
        ninguno = Gtk.Button(label=tr("Igual que el proyecto") if self.padre else tr("Sin color"))
        ninguno.connect("clicked", lambda *_: (pop.popdown(), self.poner_color(None)))
        otro = Gtk.Button(label=tr("Otro…"))
        otro.connect("clicked", lambda *_: (pop.popdown(), self._color_personalizado()))
        botones.pack_start(ninguno, True, True, 0)
        botones.pack_start(otro, True, True, 0)
        caja.pack_start(titulo, False, False, 0)
        caja.pack_start(grilla, False, False, 0)
        caja.pack_start(botones, False, False, 0)
        pop.add(caja)
        pop.connect("closed", lambda *_: GLib.idle_add(pop.destroy))
        caja.show_all()
        pop.popup()
        self.popover_color = pop

    def _color_personalizado(self):
        d = Gtk.ColorChooserDialog(title=tr("Color de {nombre}", nombre=self.nombre), transient_for=self.app.win, use_alpha=False)
        if self.color_efectivo():
            d.set_rgba(self.app.color(self.color_efectivo()))
        if d.run() == Gtk.ResponseType.OK:
            c = d.get_rgba()
            self.poner_color(f"#{int(c.red * 255):02x}{int(c.green * 255):02x}{int(c.blue * 255):02x}")
        d.destroy()

    def mostrar_menu(self, ev):
        """El menú del clic derecho sobre su fila (lo llama la lista: ver ui/orden.py)."""
        menu = Gtk.Menu()
        hermanos = self.app.hermanos(self)
        posicion = hermanos.index(self) if self in hermanos else 0
        antes, despues = (tr("Mover a la izquierda"), tr("Mover a la derecha")) if self.ficha else (tr("Subir"), tr("Bajar"))
        opciones = [
            ("Color…", lambda *_: GLib.idle_add(lambda: self.elegir_color(self.punto) and False), True),
            (teclas(f"{antes}   ({tr('Ctrl+Shift+RePág')})"), lambda *_: self.app.mover(self, -1), posicion > 0),
            (teclas(f"{despues}   ({tr('Ctrl+Shift+AvPág')})"), lambda *_: self.app.mover(self, 1), posicion < len(hermanos) - 1),
            (tr("Abrir"), lambda *_: self.abrir(), not self.abierto),
            (tr("Cerrar"), lambda *_: self.cerrar(confirmar=True), self.abierto),
        ]
        if self.padre:
            opciones += [
                (tr("Fusionar en {base}…", base=self.base), lambda *_: self.fusionar(), True),
                (tr("Crear pull request…"), lambda *_: self.pull_request(), True),
                (tr("Borrar tarea…"), lambda *_: self.app.borrar_tarea(self), True),
            ]
        else:
            if self.git_top:
                opciones.append((tr("Nueva tarea…"), lambda *_: self.app.dialogo_nueva_tarea(self), True))
            opciones.append((tr("Quitar de la lista…"), lambda *_: self.app.quitar_proyecto(self), True))
        for texto, fn, activo in opciones:
            item = Gtk.MenuItem(label=texto)
            item.set_sensitive(activo)
            item.connect("activate", fn)
            menu.append(item)
        if not self.padre:
            menu.insert(self._menu_sesiones(), 3)
        menu.show_all()
        menu.attach_to_widget(self.ficha or self.fila, None)
        menu.popup_at_pointer(ev)
        self.menu_fila = menu

    def _menu_sesiones(self):
        """«Mover a la sesión ▸»: las otras sesiones y una nueva. Sus tareas van con él."""
        item = Gtk.MenuItem(label=tr("Mover a la sesión"))
        sub = Gtk.Menu()
        for nombre in self.app.sesiones:
            if nombre != self.sesion:
                destino = Gtk.MenuItem(label=nombre)
                destino.connect("activate", lambda _i, n=nombre: self.app.mover_a_sesion(self, n))
                sub.append(destino)
        if len(self.app.sesiones) > 1:
            sub.append(Gtk.SeparatorMenuItem())
        nueva = Gtk.MenuItem(label=tr("Nueva sesión…"))
        nueva.connect("activate", lambda *_: GLib.idle_add(lambda: self.app.dialogo_sesion(mover=self) and False))
        sub.append(nueva)
        item.set_submenu(sub)
        return item

    # --- abrir / cerrar ---
    def abrir(self, paneles=None):
        if self.abierto:
            return
        disposicion, maximizado = None, None
        if paneles is None:
            if self.guardados:
                paneles, disposicion, maximizado = self.guardados, self.disposicion_guardada, self.zoom_guardado
            else:
                paneles = self._desde_plantilla()
        creados = [Panel(self, d) for d in paneles] or [Panel(self, {"cmd": ""})]
        por_id = {p.id: p for p in creados}
        raiz = deserializar(disposicion, por_id) if disposicion else None
        if raiz is None:
            raiz = en_fila(creados)
        elif por_id:  # paneles que no estaban en el árbol guardado: van a la derecha
            raiz = Division("h", raiz, en_fila(list(por_id.values())), 0.66)
        self.raiz = raiz
        self.paneles = hojas(raiz)
        self.zoom = next((p for p in self.paneles if p.id == maximizado), None) if len(self.paneles) > 1 else None
        self.abierto = True
        self.reconstruir()
        if self.zoom:
            self.zoom.actualizar_cabecera()
        self.contenido.set_visible_child_name("abierto")
        for p in self.paneles:
            self.app.encolar_arranque(p)
        self.refrescar_fila()
        self.app.sesion_cambiada()
        if self.app.seleccionado() is self:
            GLib.idle_add(self.enfocar)

    def _desde_plantilla(self):
        datos, primero = [], not self.padre
        comandos = {a["bin"] for a in AGENTES.values()}
        for cmd in self.plantilla:
            if cmd.strip() in comandos:
                cmd = self.cmd_agente()  # la plantilla dice "su agente", aunque lo hayas cambiado después
            d = {"cmd": cmd}
            # La primera vez, el agente retoma tu última conversación en esa carpeta. La Beta no: esa conversación puede
            # estar abierta en la estable, y dos agentes escribiendo la misma la mezclan.
            if tipo_de(cmd) == "agente" and primero and not BETA:
                d["continuar"] = True
                primero = False
            datos.append(d)
        return datos

    def cerrar(self, confirmar=False):
        if not self.abierto:
            return True
        if confirmar and any(p.estado == "trabajando" for p in self.paneles):
            if not self.app.confirmar(
                tr("{quien_trabaja} está trabajando en «{clave}».", quien_trabaja=self.quien_trabaja(), clave=self.clave),
                tr("Si lo cierras se corta lo que está haciendo."),
                tr("Cerrar igual"),
            ):
                return False
        for p in self.paneles:
            p.guardar_pantalla(forzar=True)
        self.guardados = [p.a_dict() for p in self.paneles]
        self.disposicion_guardada = serializar(self.raiz)
        self.zoom_guardado = self.zoom.id if self.zoom else None
        for p in self.paneles:
            p.destruir()
        self.paneles = []
        self.raiz = self.zoom = None
        self.abierto = False
        self.actividad = self.no_visto = False
        self.mostrar_cerrado()
        self.refrescar_fila()
        self.app.sesion_cambiada()
        return True

    def olvidar_archivos(self):
        """Borra la pantalla guardada y los eventos de sus paneles."""
        for datos in self.guardados + [p.a_dict() for p in self.paneles]:
            ident = datos.get("id")
            for archivo in (SCROLL / f"{ident}.txt", EVENTOS / f"{ident}.json", EVENTOS / f"{ident}.contexto.json"):
                archivo.unlink(missing_ok=True)

    def agregar_panel(self, cmd, orientacion="h", junto_a=None, **extra):
        """Agrega un panel dividiendo el que tienes activo: "h" = al lado, "v" = abajo."""
        agente = agente_de(cmd)
        if agente:
            exe = cmd.split()[0]
            instalado = os.access(exe, os.X_OK) if "/" in exe else (ruta_agente(agente) or ruta_agente(agente, refrescar=True))
            if not instalado:
                return self.app.ofrecer_instalar(agente, self)
        if not self.abierto:
            self.abrir()
            if agente and not extra and any(p.agente == agente for p in self.paneles):
                return
        self.mostrar_vista("terminales")
        if junto_a not in self.paneles:
            junto_a = self.ultimo_foco if self.ultimo_foco in self.paneles else (self.paneles[-1] if self.paneles else None)
        # Una terminal nueva arranca en la carpeta donde estabas; los agentes y los comandos, en la del proyecto.
        cwd = junto_a.cwd_actual() if junto_a and tipo_de(cmd) == "terminal" else self.ruta
        p = Panel(self, {"cmd": cmd, "cwd": cwd, **extra})
        if junto_a is None or self.raiz is None:
            self.raiz = p
        else:
            self.raiz = reemplazar(self.raiz, junto_a, Division(orientacion, junto_a, p))
        self.paneles = hojas(self.raiz)
        self.zoom = None
        self.reconstruir()
        p.arrancar()
        GLib.idle_add(p.enfocar)
        self.app.sesion_cambiada()
        return p

    def dividir(self, panel, orientacion, cmd=""):
        return self.agregar_panel(cmd, orientacion, junto_a=panel)

    def mostrar_cerrado(self):
        """La página de cerrado, diciendo qué pasa al abrirlo: si cerraste sus terminales una por una no queda nada
        guardado, y antes prometía «vuelve todo como lo dejaste» y volvía lo de un proyecto nuevo."""
        if self.guardados:
            self.msg_cerrado.set_text(tr("Cerrado.\nAl abrirlo vuelve todo como lo dejaste."))
        else:
            texto = tr("Cerrado, sin terminales.\nAl abrirlo arranca como la primera vez.")
            if any(c["proyecto"] is self for c in self.app.cerrados):
                texto += teclas(tr("\nCtrl+Shift+R reabre el último panel que cerraste."))
            self.msg_cerrado.set_text(texto)
        self.contenido.set_visible_child_name("cerrado")

    def cerrar_panel(self, panel):
        if panel not in self.paneles:
            return
        if panel.estado == "trabajando" and not self.app.confirmar(
            tr("{nombre_agente} está trabajando en este panel.", nombre_agente=nombre_agente(panel.agente)),
            tr("Si lo cierras se corta lo que está haciendo."),
            tr("Cerrar igual"),
        ):
            return
        self.app.recordar_cerrado(self._para_reabrir(panel))
        self.raiz = quitar_hoja(self.raiz, panel)
        self.paneles = hojas(self.raiz)
        if self.zoom is panel:
            self.zoom = None
        panel.destruir()
        for archivo in (SCROLL / f"{panel.id}.txt", EVENTOS / f"{panel.id}.json", EVENTOS / f"{panel.id}.contexto.json"):
            archivo.unlink(missing_ok=True)
        if not self.paneles:
            self.guardados = []
            self.disposicion_guardada = self.zoom_guardado = None
            self.abierto = False
            self.mostrar_cerrado()
        else:
            self.reconstruir()
            if self.ultimo_foco is panel:
                self.ultimo_foco = self.paneles[-1]
            GLib.idle_add(self.enfocar)
        self.refrescar_fila()
        self.app.sesion_cambiada()

    def _para_reabrir(self, panel):
        """Lo que hace falta para que un panel que vas a cerrar pueda volver: qué era, qué mostraba y en qué lugar. Queda
        en la memoria: al cerrar Zonda se olvida."""
        panel.guardar_pantalla(forzar=True)
        datos = panel.a_dict()
        try:
            pantalla = (SCROLL / f"{panel.id}.txt").read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            pantalla = None
        return {
            "proyecto": self,
            "datos": datos,
            "pantalla": pantalla,
            "cuando": time.time(),
            "lugar": lugar_de(self.raiz, panel),
        }

    def reabrir_panel(self, cerrado):
        """Vuelve a abrir un panel cerrado, en su lugar: una terminal con lo que mostraba, un agente con su conversación."""
        datos = cerrado["datos"]
        if not self.abierto and self.guardados:
            self.abrir()
        self.mostrar_vista("terminales")
        abierta = next(
            (p for p in self.paneles if datos["sesion"] and p.tipo == "agente" and p.sesion_agente == datos["sesion"]), None
        )
        if abierta:  # la retomaste en otro panel: dos agentes en la misma conversación la mezclarían
            abierta.enfocar()
            return
        if cerrado["pantalla"] and OPCIONES["guardar_pantallas"]:
            archivo = carpeta_privada(SCROLL) / f"{datos['id']}.txt"
            escribir_texto(archivo, cerrado["pantalla"], privado=True)
            os.utime(archivo, (cerrado["cuando"], cerrado["cuando"]))  # «restaurado de la sesión del…»: de cuando lo cerraste
        if not self.abierto:
            self.abrir([datos])
            return
        panel = Panel(self, datos)
        self.raiz = poner_en(self.raiz, panel, cerrado["lugar"])
        self.paneles = hojas(self.raiz)
        self.zoom = None
        self.reconstruir()
        panel.arrancar()
        GLib.idle_add(panel.enfocar)
        self.refrescar_fila()
        self.app.sesion_cambiada()

    def alternar_zoom(self, panel=None):
        """Muestra solo un panel (o vuelve a mostrar todos). Los demás siguen corriendo."""
        panel = panel or (self.ultimo_foco if self.ultimo_foco in self.paneles else None)
        if not panel or len(self.paneles) < 2:
            return
        anterior = self.zoom
        self.zoom = None if self.zoom is panel else panel
        self.reconstruir()
        for p in {anterior, self.zoom} - {None}:
            p.actualizar_cabecera()
        GLib.idle_add(panel.enfocar)

    def mostrar_panel(self, panel):
        """Lo deja a la vista y con el teclado, aunque estés en Cambios o con otro panel maximizado."""
        self.mostrar_vista("terminales")
        if self.zoom and self.zoom is not panel:
            self.alternar_zoom(panel)
        else:
            GLib.idle_add(panel.enfocar)

    def mover_foco(self, direccion):
        """Alt+flechas: pasa al panel que está a la izquierda, derecha, arriba o abajo."""
        actual = self.ultimo_foco if self.ultimo_foco in self.paneles else None
        if not actual or self.zoom:
            return

        def rect(p):
            a = p.caja.get_allocation()
            x, y = p.caja.translate_coordinates(self.area, 0, 0) or (a.x, a.y)
            return x, y, a.width, a.height

        ax, ay, aw, ah = rect(actual)
        mejor, puntaje = None, None
        for p in self.paneles:
            if p is actual:
                continue
            x, y, w, h = rect(p)
            if direccion == "derecha" and x >= ax + aw - 8:
                clave = (x - (ax + aw), abs((y + h / 2) - (ay + ah / 2)))
            elif direccion == "izquierda" and x + w <= ax + 8:
                clave = (ax - (x + w), abs((y + h / 2) - (ay + ah / 2)))
            elif direccion == "abajo" and y >= ay + ah - 8:
                clave = (y - (ay + ah), abs((x + w / 2) - (ax + aw / 2)))
            elif direccion == "arriba" and y + h <= ay + 8:
                clave = (ay - (y + h), abs((x + w / 2) - (ax + aw / 2)))
            else:
                continue
            if puntaje is None or clave < puntaje:
                mejor, puntaje = p, clave
        if mejor:
            mejor.enfocar()

    def reconstruir(self):
        """Arma los paneles según el árbol de divisiones (que puedes arrastrar)."""
        for p in self.paneles:
            padre = p.caja.get_parent()
            if padre:
                padre.remove(p.caja)
        for hijo in self.area.get_children():
            self.area.remove(hijo)
            hijo.destroy()
        if self.paneles:
            raiz = self.zoom.caja if self.zoom in self.paneles else self._widget(self.raiz)
            self.area.pack_start(raiz, True, True, 0)
            raiz.show_all()

    def _widget(self, nodo):
        if not isinstance(nodo, Division):
            return nodo.caja
        horizontal = nodo.orientacion == "h"
        division = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL if horizontal else Gtk.Orientation.VERTICAL, wide_handle=True)
        division.pack1(self._widget(nodo.a), True, False)
        division.pack2(self._widget(nodo.b), True, False)
        nodo.lista = False

        def tamano(widget):
            a = widget.get_allocation()
            return a.width if horizontal else a.height

        def aplicar(widget):
            widget.set_position(int(tamano(widget) * nodo.ratio))
            nodo.lista = True
            return False

        def al_asignar(widget, _alloc):
            if tamano(widget) > 1:
                widget.disconnect(manejador)
                GLib.idle_add(aplicar, widget)

        def al_mover(widget, _prop):
            # Guarda dónde dejaste la división (como proporción, así sirve aunque cambie el tamaño de la ventana).
            if nodo.lista and tamano(widget) > 1:
                nodo.ratio = min(0.95, max(0.05, widget.get_position() / tamano(widget)))
                self.app.sesion_cambiada()

        manejador = division.connect("size-allocate", al_asignar)
        division.connect("notify::position", al_mover)
        return division

    def enfocar(self):
        destino = self.ultimo_foco if self.ultimo_foco in self.paneles else (self.paneles[0] if self.paneles else None)
        if destino:
            destino.enfocar()
        return False

    # --- git (solo tareas) ---
    def actualizar_git(self):
        """Pide a git, sin bloquear la ventana, cuánto cambió la tarea respecto de su rama base."""
        if not self.padre or self._git_en_curso:
            return
        if not os.path.isdir(self.worktree):
            return self._poner_resumen(tr("⚠ la carpeta de la tarea no existe"))
        script = (
            'echo "C=$(git rev-list --count "$1"..HEAD 2>/dev/null)"; '
            'echo "D=$(git diff --shortstat "$(git merge-base "$1" HEAD 2>/dev/null)" 2>/dev/null)"; '
            'echo "S=$(git status --porcelain 2>/dev/null | wc -l)"'
        )
        try:
            lanzador = Gio.SubprocessLauncher.new(Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE)
            lanzador.set_cwd(self.worktree)
            proc = lanzador.spawnv(["sh", "-c", script, "_", self.base])
        except GLib.Error:
            return
        self._git_en_curso = True
        proc.communicate_utf8_async(None, None, self._git_listo)

    def _git_listo(self, proc, resultado, *_):
        self._git_en_curso = False
        try:
            _, salida, _ = proc.communicate_utf8_finish(resultado)
        except GLib.Error:
            return
        datos = dict(linea.split("=", 1) for linea in (salida or "").splitlines() if "=" in linea)

        def numero(texto):
            try:
                return int(texto.strip())
            except ValueError:
                return 0

        self.commits = numero(datos.get("C", ""))
        sucios = numero(datos.get("S", ""))
        mas = re.search(r"(\d+) insertion", datos.get("D", ""))
        menos = re.search(r"(\d+) deletion", datos.get("D", ""))
        partes = []
        if mas or menos:
            partes.append(f"+{mas.group(1) if mas else 0} −{menos.group(1) if menos else 0}")
        if self.commits:
            partes.append(plural(self.commits, "commit"))
        if sucios:
            partes.append(tr("{sucios} sin commitear", sucios=sucios))
        self._poner_resumen(" · ".join(partes) or tr("sin cambios"))

    def _poner_resumen(self, texto):
        self.resumen_git = texto
        self.lbl_ruta.set_text(texto)
        self.detalle_ficha.set_text(texto)
        self.detalle_ficha.set_visible(bool(self.ficha and self.padre and texto))
        self.lbl_info.set_text(tr("rama {rama} ← {base}   ·   {valor}", rama=self.rama, base=self.base, valor=texto))

    def fusionar(self):
        """Merge de la rama de la tarea en su base, dentro de la carpeta principal del proyecto."""
        app, top = self.app, self.padre.git_top
        if getattr(self, "fusionando", False):
            return
        try:
            if os.path.isdir(self.worktree) and git(self.worktree, "status", "--porcelain"):
                return app.aviso(
                    tr("La tarea tiene cambios sin commitear"),
                    tr("Commitéalos primero (o pídeselo a tu agente) y vuelve a intentar."),
                )
            if git_ok(top, "rev-parse", "--verify", "--quiet", f"refs/heads/{self.base}") is None:
                # Una tarea vieja creada con HEAD separado (base «HEAD»), o su rama base ya no está: fusionar ahí
                # dejaría el trabajo fuera de toda rama, y después «Borrar tarea» borraría la única que lo tiene
                return app.aviso(
                    tr("«{base}» no es una rama", base=self.base),
                    tr(
                        "No sé en qué rama fusionar «{rama}». En la carpeta principal, cámbiate a la rama que quieres y "
                        "fusiona desde una terminal con git merge {rama}.",
                        rama=self.rama,
                    ),
                )
            n = int(git(top, "rev-list", "--count", "--end-of-options", f"{self.base}..{self.rama}") or 0)
            if not n:
                return app.aviso(
                    tr("No hay nada para fusionar"),
                    tr("La rama {rama} no tiene commits que no estén en {base}.", rama=self.rama, base=self.base),
                )
            actual = git(top, "rev-parse", "--abbrev-ref", "HEAD")
            if actual != self.base:
                return app.aviso(
                    tr("En «{nombre}» está activa la rama «{actual}»", nombre=self.padre.nombre, actual=actual),
                    tr("Para fusionar, la carpeta principal tiene que estar en «{base}».", base=self.base),
                )
            if git(top, "status", "--porcelain", "--untracked-files=no"):
                return app.aviso(
                    tr("«{nombre}» tiene cambios sin commitear", nombre=self.padre.nombre),
                    tr("Commitéalos o guárdalos (git stash) en la carpeta principal y vuelve a intentar."),
                )
        except (ErrorGit, ValueError) as e:
            return app.aviso(tr("No se pudo revisar la tarea"), str(e))
        if not app.confirmar(
            tr("¿Fusionar {commits} de «{rama}» en «{base}»?", commits=plural(n, "commit"), rama=self.rama, base=self.base),
            tr("Se hace un merge en {top}.", top=bonita(top)),
            tr("Fusionar"),
            destructivo=False,
        ):
            return
        argv = ["git", "merge", "--no-ff", "-m", tr("Fusionar tarea {rama}", rama=self.rama), "--end-of-options", self.rama]

        def fin(ok, salida):
            self.fusionando = False
            if not ok:
                conflictos = "\n".join(en_conflicto(top))
                if conflictos:
                    self.padre.ofrecer_resolver(
                        top, conflictos, ["merge", "--abort"], tr("La fusión de «{rama}»", rama=self.rama)
                    )
                    return
                git_ok(top, "merge", "--abort")
                return app.aviso_salida(tr("No se pudo fusionar"), salida, self.padre, " ".join(shlex.quote(a) for a in argv))
            self.actualizar_git()
            if app.confirmar(
                tr("Listo: «{rama}» ya está en «{base}»", rama=self.rama, base=self.base),
                tr("¿Borrar la tarea ahora? Se borran su carpeta y su rama."),
                tr("Borrar tarea"),
            ):
                app.borrar_tarea(self, preguntar=False, borrar_rama=True)

        # Aparte: en un repo grande, o con un hook que corre las pruebas antes del commit, el merge tarda y la ventana
        # quedaba congelada. Mientras, un segundo «Fusionar» no hace nada.
        self.fusionando = True
        app.correr(top, argv, fin)

    def pull_request(self):
        from zonda.ui.pull_request import crear

        crear(self)

    # --- cambiar de rama ---
    def cambiar_rama(self, rama, remota=False, nueva=False):
        """Cambia la carpeta del proyecto a otra rama. Si hay cambios sin commitear, pregunta qué hacer con ellos."""
        if self.padre:
            return self.app.aviso(
                tr("Las tareas no cambian de rama"), tr("Cada tarea trabaja siempre en su rama. Crea otra tarea.")
            )
        raiz = self.raiz_repo()
        # Los nombres de las ramas remotas los pone quien maneja el remoto: con una llamada «--orphan=x», git switch
        # la leía como una opción. Por eso --end-of-options, y no se usa un nombre que git no acepte para una rama.
        destino = rama.split("/", 1)[1] if remota and "/" in rama else rama
        if git_ok(raiz, "check-ref-format", "--branch", destino) is None:
            return self.app.aviso(
                tr("«{destino}» no sirve como nombre de rama", destino=destino),
                tr("Cámbiate a esa rama desde una terminal, si es la que quieres."),
            )
        if nueva:
            argv = ["git", "switch", "-c", rama]
        elif remota:
            existe = git_ok(raiz, "rev-parse", "--verify", "--quiet", f"refs/heads/{destino}") is not None
            argv = (
                ["git", "switch", "--end-of-options", destino]
                if existe
                else ["git", "switch", "-c", destino, "--track", "--end-of-options", rama]
            )
        else:
            argv = ["git", "switch", "--end-of-options", rama]
        cambios = (git_ok(raiz, "status", "--porcelain") or "").splitlines()
        trabajando = any(x.estado == "trabajando" for x in self.paneles)
        ojo = tr("\n\n⚠ Hay un agente trabajando en este proyecto: va a ver los archivos de la otra rama.") if trabajando else ""
        guardar_aparte = False
        if cambios and not nueva:
            d = Gtk.MessageDialog(
                transient_for=self.app.win,
                modal=True,
                message_type=Gtk.MessageType.QUESTION,
                buttons=Gtk.ButtonsType.NONE,
                text=tr("Tienes {archivos} con cambios sin commitear", archivos=plural(len(cambios), "archivo")),
            )
            d.format_secondary_text(
                tr(
                    "¿Qué hago con ellos al cambiar a «{destino}»?\n\n• Llevarlos: siguen en tu carpeta, ahora sobre "
                    "«{destino}» (si chocan con esa rama, git no cambia).\n• Guardarlos aparte: quedan en el stash y "
                    "la carpeta queda limpia; los recuperas con git stash pop.",
                    destino=destino,
                )
                + ojo
            )
            d.add_button(tr("Cancelar"), Gtk.ResponseType.CANCEL)
            d.add_button(tr("Guardarlos aparte (stash)"), 2)
            d.add_button(tr("Llevarlos a «{destino}»", destino=destino), 1).get_style_context().add_class("suggested-action")
            respuesta = d.run()
            d.destroy()
            if respuesta not in (1, 2):
                return
            guardar_aparte = respuesta == 2
        elif trabajando and not self.app.confirmar(
            tr("¿Cambiar «{nombre}» a «{destino}»?", nombre=self.nombre, destino=destino),
            ojo.strip(),
            tr("Cambiar de rama"),
            destructivo=False,
        ):
            return

        def fin(ok, salida):
            if not ok:
                extra = ""
                if "overwritten" in salida or "sobrescrit" in salida:
                    extra = tr("Tus cambios chocan con los de esa rama. Prueba de nuevo eligiendo «Guardarlos aparte (stash)».")
                elif "already used by worktree" in salida or "already checked out" in salida or "ya está" in salida:
                    extra = tr("Esa rama ya está abierta en otra carpeta (por ejemplo, una tarea).")
                self.app.aviso_salida(tr("No se pudo cambiar a «{destino}»", destino=destino), salida, extra=extra)
            elif guardar_aparte:
                self.app.aviso(
                    tr("Listo"),
                    tr(
                        "Estás en «{destino}». Tus cambios quedaron guardados aparte (stash): para recuperarlos, en una "
                        "terminal: git stash pop",
                        destino=destino,
                    ),
                )
            self.app.rama_cambiada(self)

        if guardar_aparte:
            self.app.correr(
                raiz,
                ["git", "stash", "push", "-u", "-m", tr("zonda: antes de cambiar a {destino}", destino=destino)],
                lambda ok, s: (
                    self.app.correr(raiz, argv, fin)
                    if ok
                    else self.app.aviso_salida(tr("No se pudieron guardar los cambios aparte"), s)
                ),
            )
        else:
            self.app.correr(raiz, argv, fin)

    # --- sincronizar con el remoto (push / pull / fetch) ---
    def raiz_repo(self):
        return self.worktree if self.padre else self.git_top

    def estado_remoto(self):
        raiz = self.raiz_repo()
        if not raiz or not os.path.isdir(raiz):
            return None
        try:
            e = leer_estado(raiz, archivos=False)
        except ErrorGit:
            e = dict.fromkeys(("rama", "upstream"), None) | {"atras": 0, "adelante": 0}
        return {k: e[k] for k in ("rama", "upstream", "atras", "adelante")} | {"remotos": (git_ok(raiz, "remote") or "").split()}

    def git_fetch(self, al_terminar=None, silencioso=False):
        extra = {}
        if silencioso and "GIT_SSH_COMMAND" not in os.environ:
            extra["GIT_SSH_COMMAND"] = "ssh -o BatchMode=yes"  # en segundo plano: nunca pedir claves

        def fin(ok, salida):
            if not ok and not silencioso:
                self.app.aviso_salida(tr("No se pudo consultar el remoto (fetch)"), salida, self, "git fetch --all --prune")
            if al_terminar:
                al_terminar(ok)

        self.app.correr(self.raiz_repo(), ["git", "fetch", "--all", "--prune"], fin, extra_env=extra)

    def git_pull(self, al_terminar=None):
        raiz = self.raiz_repo()
        terminar = al_terminar or (lambda ok: None)
        e = self.estado_remoto()
        if not e or not e["upstream"]:
            self.app.aviso(tr("Esta rama no está publicada"), tr("No hay una rama remota de donde traer cambios. Usa Publicar."))
            return terminar(False)

        def fin_merge(ok, salida):
            if not ok:
                conflictos = "\n".join(en_conflicto(raiz))
                if conflictos:
                    self.ofrecer_resolver(raiz, conflictos, ["merge", "--abort"], tr("El pull"))
                else:
                    self.app.aviso_salida(tr("No se pudieron traer los cambios"), salida, self, "git pull")
            terminar(ok)

        def tras_fetch(ok):
            if not ok:
                return terminar(False)
            e2 = self.estado_remoto()
            if not e2["atras"]:
                self.app.aviso(tr("Ya estás al día"), tr("No hay commits nuevos en {upstream}.", upstream=e2["upstream"]))
                return terminar(True)
            if not e2["adelante"]:
                return self.app.correr(raiz, ["git", "merge", "--ff-only", "@{upstream}"], fin_merge)
            mios, suyos = e2["adelante"], e2["atras"]
            if not self.app.confirmar(
                tr("Tu rama y {upstream} se separaron", upstream=e2["upstream"]),
                segun(
                    mios,
                    "Tienes {n} commit que no está allá, y allá hay {suyos}. ¿Juntarlos con un merge?",
                    "Tienes {n} commits que no están allá, y allá hay {suyos}. ¿Juntarlos con un merge?",
                    suyos=plural(suyos, "commit nuevo", "commits nuevos"),
                ),
                tr("Hacer merge"),
                destructivo=False,
            ):
                return terminar(False)
            self.app.correr(raiz, ["git", "merge", "--no-edit", "@{upstream}"], fin_merge)

        self.git_fetch(tras_fetch)

    def git_push(self, al_terminar=None):
        raiz = self.raiz_repo()
        terminar = al_terminar or (lambda ok: None)
        e = self.estado_remoto()
        if not e or not e["rama"]:
            self.app.aviso(tr("No estás en una rama"), tr("Cámbiate a una rama para poder subir commits."))
            return terminar(False)
        if not e["remotos"]:
            self.app.aviso(tr("Este repositorio no tiene remoto"), tr("Agrégalo con: git remote add origin <url>"))
            return terminar(False)
        if e["upstream"]:
            if not e["adelante"]:
                self.app.aviso(tr("No hay nada para subir"), tr("{upstream} ya tiene todos tus commits.", upstream=e["upstream"]))
                return terminar(True)
            argv = ["git", "push"]
        else:
            remoto = "origin" if "origin" in e["remotos"] else e["remotos"][0]
            argv = [
                "git",
                "push",
                "-u",
                "--end-of-options",
                remoto,
                e["rama"],
            ]  # primera vez: publica la rama y la deja vinculada

        def fin(ok, salida):
            if not ok:
                rechazado = "rejected" in salida or "rechazad" in salida or "fetch first" in salida
                self.app.aviso_salida(
                    tr("No se pudo subir (push)"),
                    salida,
                    self,
                    " ".join(shlex.quote(a) for a in argv),
                    extra=tr("Hay commits nuevos en el remoto: primero haz Pull.") if rechazado else "",
                )
            terminar(ok)

        self.app.correr(raiz, argv, fin)

    # --- estado en la barra lateral ---
    def visible(self):
        return self.app.seleccionado() is self and self.app.win.is_active()

    def marcar_actividad(self, campana=False):
        if self.visible() or (self.actividad and not campana):
            return
        self.actividad = True
        self.refrescar_fila()

    def enviar_al_agente(self, mensaje, panel=None, enviar=True):
        """Le pega el mensaje al agente del proyecto (o al de ese panel, si tiene uno corriendo) y lo envía; si no hay
        ninguno, abre uno (que retoma la conversación del proyecto si había) con ese mensaje. enviar=False: solo lo deja
        escrito. False si no se pudo."""
        if not self.abierto:
            self.abrir()
        panel = panel if panel and panel.tiene_agente() else self.panel_agente()
        if panel and panel.estado == "atencion":
            self.app.aviso(
                tr("{nombre_agente} está esperando que le des un permiso", nombre_agente=nombre_agente(panel.agente)),
                tr("Respóndele primero en su terminal y vuelve a intentar."),
            )
            return False
        self.mostrar_vista("terminales")
        if panel:
            panel.enviar(mensaje, enviar)
            GLib.idle_add(panel.enfocar)
            return True
        if not enviar:  # uno recién abierto todavía no está para escribirle
            self.app.aviso(
                tr("No hay ningún agente abierto en {nombre}", nombre=self.nombre),
                tr("Ese pedido queda escrito para que lo completes: abre el agente y vuelve a elegirlo."),
            )
            return False
        anterior = next((x for x in self.paneles_agente() if x.sesion_agente and x.agente == self.agente), None)
        extra = {"sesion": anterior.sesion_agente, "transcript": anterior.transcript} if anterior else {}
        return bool(self.agregar_panel(self.cmd_agente(), inicial=mensaje, **extra))

    def ofrecer_resolver(self, raiz, conflictos, abortar, que):
        """Algo chocó (fusión, pull, cherry-pick…): cancelarlo (todo queda como estaba) o dejarlo a medias y
        resolverlo en Cambios. Devuelve True si se va a resolver."""
        lista = [linea for linea in conflictos.splitlines() if linea.strip()]
        d = Gtk.MessageDialog(
            transient_for=self.app.win,
            modal=True,
            message_type=Gtk.MessageType.WARNING,
            buttons=Gtk.ButtonsType.NONE,
            text=tr("{que}: {archivos} en conflicto", que=que, archivos=plural(len(lista), "archivo")),
        )
        detalle = tr("Chocan:\n") + "\n".join(lista[:12]) + ("\n…" if len(lista) > 12 else "")
        if abortar:
            d.format_secondary_text(
                detalle
                + tr(
                    "\n\nPuedes cancelar y la carpeta queda como estaba, o resolverlos ahora: en Cambios eliges en "
                    "cada parte lo de acá, lo que llega o ambos (o se lo pides a tu agente)."
                )
            )
            d.add_button(tr("Cancelar (dejar todo como estaba)"), Gtk.ResponseType.CANCEL)
        else:
            d.format_secondary_text(
                detalle
                + tr(
                    "\n\nLo guardado sigue en la lista. Resuélvelos en Cambios: eliges en cada parte lo de acá, lo que "
                    "llega o ambos."
                )
            )
            d.add_button(tr("Después"), Gtk.ResponseType.CANCEL)
        boton = d.add_button(tr("Resolverlos"), 1)
        boton.get_style_context().add_class("suggested-action")
        respuesta = d.run()
        d.destroy()
        if respuesta == 1 or not abortar:
            if respuesta == 1:
                self.app.lista.select_row(self.fila)
                if self.vistas.get_visible_child_name() == "cambios" and self.revisor:
                    self.revisor.actualizar()
                else:
                    self.mostrar_vista("cambios")
            return respuesta == 1
        git_ok(raiz, *abortar)
        return False

    def cambio_estado_agente(self, panel, anterior, mensaje):
        if self.visible():
            return self.refrescar_fila()
        nombre = nombre_agente(panel.agente)
        # Con varias sesiones, el aviso dice en cuál está (puede ser una que no tienes abierta)
        titulo = f"{self.clave} · {self.app.sesion_de(self)}" if len(self.app.sesiones) > 1 else self.clave
        if panel.estado == "listo" and anterior == "trabajando":
            self.no_visto = True
            avisar(titulo, tr("{nombre} terminó y te espera", nombre=nombre), grupo=self.clave, proyecto=self.clave)
        elif panel.estado == "atencion":
            avisar(titulo, mensaje or tr("{nombre} necesita tu permiso", nombre=nombre), grupo=self.clave, proyecto=self.clave)
        self.refrescar_fila()
        self.app.barra_sesiones.actualizar()

    def visto(self):
        for panel in self.paneles:
            panel.por_ver = False
        if self.actividad or self.no_visto:
            self.actividad = self.no_visto = False
            self.refrescar_fila()

    def estado(self):
        agentes = [p for p in self.paneles if p.tipo == "agente"]
        estados = [p.estado for p in agentes]
        if "atencion" in estados:
            return "atencion", tr("● necesita tu permiso")
        if "trabajando" in estados:
            return "trabajando", tr("{quien_trabaja} trabajando…", quien_trabaja=self.quien_trabaja())
        if self.no_visto:
            nombre = nombre_agente(next((p.agente for p in agentes if p.estado == "listo"), self.agente))
            return "listo", tr("● {nombre} te espera", nombre=nombre)
        if self.actividad:
            return "actividad", tr("● hay salida nueva")
        return "", ""

    def refrescar_fila(self):
        for fila in (self.fila, self.ficha) if self.ficha else (self.fila,):
            ctx = fila.get_style_context()
            (ctx.remove_class if self.abierto else ctx.add_class)("cerrado")
        clave, texto = self.estado()
        ectx = self.lbl_estado.get_style_context()
        for c in ("atencion", "listo", "trabajando", "actividad"):
            ectx.remove_class(f"estado-{c}")
        if clave:
            ectx.add_class(f"estado-{clave}")
            self.lbl_estado.set_text(texto)
        self.lbl_estado.set_visible(bool(clave) and not self.ficha)  # en la ficha va al lado del nombre
        if self.ficha:
            self._aviso_en_ficha(clave, texto)
        if clave == "trabajando":
            self.spinner.show()
            self.spinner.start()
        else:
            self.spinner.stop()
            self.spinner.hide()

    def _aviso_en_ficha(self, clave, texto):
        """En la ficha de la tira, el aviso en corto al lado del nombre («● te espera»), y entero en el tooltip."""
        ctx = self.aviso_ficha.get_style_context()
        for c in ("atencion", "listo", "actividad"):
            ctx.remove_class(f"estado-{c}")
        corto = CORTOS.get(clave)
        if corto:
            ctx.add_class(f"estado-{clave}")
            self.aviso_ficha.set_text(f"● {corto}")
        self.aviso_ficha.set_visible(bool(corto))
        completo = texto.removeprefix("● ") if clave else ""
        self.ficha.set_tooltip_text("\n".join(x for x in (self.ficha.ayuda, completo) if x))

    def poner_nombre_fila(self):
        """El nombre: en negrita en la lista; en la tira de arriba la negrita la pone el tema, solo a la elegida."""
        nombre = GLib.markup_escape_text(self.nombre)
        self.lbl_nombre.set_markup(f"↳ {nombre}" if self.padre else (nombre if self.ficha else f"<b>{nombre}</b>"))

    def poner_cuenta_notas(self, cuantas):
        self.lbl_notas.set_text(str(cuantas))
        self.marca_notas.set_tooltip_text(plural(cuantas, "nota adhesiva", "notas adhesivas"))
        self.marca_notas.set_visible(cuantas > 0)

    def a_sesion(self, recordar=False):
        paneles = [p.a_dict(recordar) for p in self.paneles] if self.abierto else self.guardados
        disposicion = serializar(self.raiz) if self.abierto else self.disposicion_guardada
        return {
            "abierto": self.abierto,
            "paneles": paneles,
            "disposicion": disposicion,
            "maximizado": (self.zoom.id if self.zoom else None) if self.abierto else self.zoom_guardado,
            "vista": "terminales" if self.vistas.get_visible_child_name() == "commit" else self.vistas.get_visible_child_name(),
            "comentarios": self.comentarios,
            "archivo": self.visor.ruta if self.visor and self.visor.ruta else None,
            "visor": self.division_visor.get_position() if self.visor and self.visor.ruta else None,
        }
