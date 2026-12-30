"""La aplicación: la ventana principal, la sesión y los atajos."""

import json
import logging
import os
import re
import shutil
import signal
import threading
import time
from pathlib import Path
from urllib.parse import unquote, urlsplit

import gi

from zonda import BETA, ID_APP, NOMBRE, cuentas, enlaces, fiestas, opencode, sesiones, unica
from zonda.agentes import (
    AGENTE,
    AGENTES,
    escribir_hooks,
    escribir_hooks_gemini,
    nombre_agente,
    opciones_agente,
    ruta_agente,
)
from zonda.colores import MODO, TEMA, TEMAS, tono_css
from zonda.config import (
    AUTOSTART,
    DIR,
    HOME,
    OPCIONES,
    PROYECTOS,
    SCROLL,
    SESION,
    TAREAS,
    carpeta_privada,
    escribir_json,
    leer_json,
    leer_proyectos,
    problema_con_nombre,
    proyectos_de_la_estable,
    respaldar,
    sugerir_preparacion,
)
from zonda.git import ErrorGit, git, git_ok, rama_principal
from zonda.idioma import segun, tr
from zonda.plataforma import ES_MAC, poner_icono_dock, teclas, traer_al_frente
from zonda.sistema import (
    entorno_interactivo,
    entorno_sin_preguntas,
    escribir_autoarranque,
    escuchar_avisos,
    limpiar_entorno,
)
from zonda.textos import bonita, plural
from zonda.ui import atajos
from zonda.ui.actualizacion import Actualizaciones
from zonda.ui.adhesivas import ColumnaAdhesivas
from zonda.ui.arriba import ProyectosArriba
from zonda.ui.bandeja import BandejaAgentes
from zonda.ui.costo import CostoDeHoy
from zonda.ui.explorador import Explorador
from zonda.ui.gtk import Gdk, GdkPixbuf, Gio, GLib, Gtk, Vte, primario
from zonda.ui.iconos import precargar_iconos, registrar_iconos
from zonda.ui.notas import Notas
from zonda.ui.orden import OrdenConMouse
from zonda.ui.panel import rematar_al_salir
from zonda.ui.permiso_avisos import PermisoAvisos
from zonda.ui.proyecto import Proyecto
from zonda.ui.retro import css_retro
from zonda.ui.sesiones import BarraSesiones, ElegirApariencia, borrar_imagen, cargar_imagen, guardar_imagen
from zonda.ui.tema import (
    BOTONES_TEMA,
    CSS,
    CSS_BRISA,
    acomodar_botones,
    fuente_monoespaciada,
    poner_variante_gtk,
    recolorear_etiquetas,
    seguir_la_pantalla,
    vestir_boton,
)
from zonda.ui.uso import UsoDelPlan

log = logging.getLogger(__name__)


def _por_json(datos):
    """Los datos como quedan al escribirlos y volver a leerlos (tuplas → listas), para compararlos con los del disco."""
    return json.loads(json.dumps(datos))


class Zonda(Gtk.Application):
    def __init__(self):
        prueba = "ZONDA_DIR" in os.environ
        super().__init__(
            application_id=ID_APP, flags=Gio.ApplicationFlags.NON_UNIQUE if prueba else Gio.ApplicationFlags.FLAGS_NONE
        )
        self.win = None
        self.ventana_novedades = None  # el cartel de novedades, si está abierto
        self.ajustes = None  # ☰ → Ajustes, si está abierta (ui/ajustes.py)
        self.busqueda = None  # la de buscar un texto en el proyecto: se oculta y queda como estaba (ui/busqueda.py)
        self.buscador = None  # el buscador rápido, si está abierto (ui/buscador.py)
        self.proyectos = []  # solo los de primer nivel; cada uno tiene sus .tareas
        self.sesiones = [sesiones.PRIMERA]  # en orden (sesiones.py)
        self.sesion_actual = sesiones.PRIMERA
        self.elegidos = {}  # sesión → el proyecto que tenías elegido ahí
        self.estilos = {}  # sesión → su color y su imagen (sesiones.py)
        self.saliendo = False
        self.panel_activo = None
        self.ultimo_guardado = None
        self.ultimo_scroll = time.time()
        self.mtime_proyectos = 0
        self.mtime_respaldado = None  # el proyectos.json roto del que ya se guardó una copia
        # Cada proyecto como lo leyó o lo escribió Zonda por última vez: así se distingue lo que cambiaste afuera (zt,
        # un editor) de lo que cambiaste en la app, y ninguno pisa al otro (ver _sincronizar_proyectos)
        self.conocidos = {}
        self.sesion_sin_cargar = {}  # lo guardado de proyectos que estaban en un proyectos.json roto
        self.fuente = fuente_monoespaciada()
        self.escala = 1.0
        self.cola = []
        self.cola_activa = False
        self.cerrados = []  # los últimos paneles que cerraste, para reabrirlos (Proyecto._para_reabrir)
        self.segundos = 0
        limpiar_entorno()

    def todos(self):
        """Proyectos y tareas, en el orden de la barra lateral."""
        for p in self.proyectos:
            yield p
            yield from p.tareas

    def encolar_arranque(self, panel):
        """Arranca los paneles de a uno: si todos cargan el bashrc a la vez, algunos (oh-my-bash) chocan."""
        self.cola.append(panel)
        if not self.cola_activa:
            self.cola_activa = True
            GLib.idle_add(self._arrancar_siguiente)

    def _arrancar_siguiente(self):
        # Primero los del proyecto que estás mirando, aunque lo hayas elegido recién: en el orden de la lista, con diez
        # proyectos abiertos el tuyo podía esperar más de 8 segundos
        elegido = self.seleccionado()
        self.cola.sort(key=lambda panel: panel.proyecto is not elegido)  # los demás quedan en su orden
        while self.cola:
            panel = self.cola.pop(0)
            if panel in panel.proyecto.paneles and not self.saliendo:
                panel.arrancar(restaurado=True)
                break
        if self.cola:
            GLib.timeout_add(400, self._arrancar_siguiente)
        else:
            self.cola_activa = False
        return False

    def recordar_cerrado(self, cerrado):
        self.cerrados = [*self.cerrados, cerrado][-10:]

    def se_puede_reabrir(self):
        """¿Hay algún panel cerrado de un proyecto que siga en la lista?"""
        return any(c["proyecto"] in self.todos() for c in self.cerrados)

    def reabrir_panel(self):
        """Ctrl+Shift+R: vuelve el último panel que cerraste, en su proyecto. De nuevo, el anterior."""
        while self.cerrados:
            cerrado = self.cerrados.pop()
            if cerrado["proyecto"] in self.todos():
                self.ir_a(cerrado["proyecto"])
                cerrado["proyecto"].reabrir_panel(cerrado)
                return

    def color(self, hexa):
        c = Gdk.RGBA()
        c.parse(hexa)
        return c

    # --- arranque ---
    def do_activate(self):
        if self.win:
            self.win.present()
            return
        from zonda.ui import novedades

        habia_datos = novedades.habia_datos()  # antes de guardar nada: ¿vienes de una versión de antes del cartel?
        carpeta_privada(DIR)
        escribir_hooks()
        escribir_hooks_gemini()
        opencode.escribir_tui()
        registrar_iconos()
        precargar_iconos()
        threading.Thread(target=entorno_interactivo, daemon=True).start()
        MODO["actual"] = "claro" if leer_json(SESION, {}).get("ventana", {}).get("modo") == "claro" else "oscuro"
        poner_variante_gtk(MODO["actual"] == "claro")
        self.estilo = Gtk.CssProvider()
        self.estilo.load_from_data(tono_css(CSS))
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self.estilo, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        sesion = leer_json(SESION, {})
        ventana = sesion.get("ventana", {})
        self.escala = float(ventana.get("escala", 1.0))
        TEMA["actual"] = ventana.get("tema") if ventana.get("tema") in TEMAS else "rustico"
        OPCIONES.update({k: bool(v) for k, v in (ventana.get("opciones") or {}).items() if k in OPCIONES})
        AGENTE["defecto"] = ventana.get("agente") if ventana.get("agente") in AGENTES else "claude"
        acomodar_botones()
        seguir_la_pantalla()
        self._crear_ventana(ventana)
        self.aplicar_tema(TEMA["actual"])

        if BETA and not PROYECTOS.exists():
            self._traer_de_la_estable()
        en_disco, completo = leer_proyectos()
        copia = None if completo else self._respaldar_proyectos()
        self.sesiones, self.sesion_actual, self.elegidos, self.estilos = sesiones.desde_guardado(
            sesion.get("sesiones"), [d.get("sesion") for d in en_disco]
        )
        self.conocidos = {d["nombre"]: d for d in en_disco}
        self.mtime_proyectos = self._mtime(PROYECTOS)  # lo que se acaba de leer: no hay nada que sincronizar
        for datos in en_disco:
            self._cargar_proyecto(datos)
        if any(not d.get("sesion") for d in en_disco):
            self._guardar_proyectos()  # los de antes (o de zt) quedan en la sesión abierta
        self.mtime_proyectos = self._mtime(PROYECTOS)
        self.lista.invalidate_filter()
        self.arriba.pedir()

        guardada = sesion.get("proyectos", {})
        guardada = guardada if isinstance(guardada, dict) else {}
        for p in list(self.todos()):
            if isinstance(info := guardada.get(p.clave), dict):
                self._restaurar(p, info, abrir=True)
        if not completo:
            # Lo guardado de los que no se pudieron leer se conserva: si arreglas el archivo, vuelven como estaban
            cargados = {p.clave for p in self.todos()}
            self.sesion_sin_cargar = {k: v for k, v in guardada.items() if k not in cargados}
            GLib.timeout_add(600, self._avisar_proyectos_rotos, copia)

        self.win.show_all()
        for p in self.todos():
            p.refrescar_fila()
            p.actualizar_git()
        self._actualizar_vacio()
        elegido = next((p for p in self.todos() if p.clave == sesion.get("seleccionado")), None)
        self._elegir_en_sesion(elegido)
        self.barra_sesiones.actualizar()
        self.arriba.poner(OPCIONES["proyectos_arriba"])
        if self.explorador_al_inicio:
            self.boton_explorador.set_active(True)
        self.notas.restaurar(ventana.get("notas") or {})
        self.adhesivas.empezar()

        GLib.timeout_add(1000, self._cada_segundo)
        GLib.timeout_add_seconds(3, self._autoguardar)
        self.actualizaciones.empezar()
        self.permiso_avisos.empezar()
        self.uso_plan.empezar()  # antes que la cifra de hoy: si hay un plan, la tapa
        self.costo.empezar()
        # Si se actualizó, qué cambió: un momento después, con la ventana ya armada
        GLib.timeout_add(700, self._contar_novedades, habia_datos)
        # Al apagar o cerrar sesión llega SIGTERM/SIGHUP: se guarda todo antes de salir.
        try:
            gi.require_version("GLibUnix", "2.0")
            from gi.repository import GLibUnix

            agregar_senal = GLibUnix.signal_add
        except (ImportError, ValueError, AttributeError):
            agregar_senal = GLib.unix_signal_add
        for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            agregar_senal(GLib.PRIORITY_HIGH, sig, self._senal)
        ir = Gio.SimpleAction.new("ir-a-proyecto", GLib.VariantType("s"))
        ir.connect("activate", lambda _a, clave: self._abrir_en(clave.unpack()))
        self.add_action(ir)
        escuchar_avisos(self._tocaron_aviso)
        if ES_MAC:
            agregar_senal(GLib.PRIORITY_HIGH, unica.LLAMADA, self._abierta_de_nuevo)
            self._ir_al_pedido()  # la abriste tocando el aviso de un proyecto
        if os.environ.get("ZONDA_CAPTURA"):
            GLib.timeout_add_seconds(int(os.environ.get("ZONDA_CAPTURA_SEG", "8")), self._capturar)

    def _traer_de_la_estable(self):
        """La primera vez que abres la Beta: ofrece empezar con los proyectos de la estable (la estable no se toca)."""
        proyectos = proyectos_de_la_estable()
        if proyectos:
            d = Gtk.MessageDialog(modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE)
            d.set_property("text", tr("¿Traer tus proyectos a {nombre}?", nombre=NOMBRE))
            d.format_secondary_text(
                tr(
                    "Tienes {proyectos} en Zonda. Se copian a la Beta, y la estable sigue como está. Vienen sin sus "
                    "tareas, y su agente empieza una conversación nueva: la de siempre puede estar abierta en la "
                    "estable, y dos agentes en la misma conversación la mezclan.",
                    proyectos=plural(len(proyectos), "proyecto"),
                )
            )
            d.add_button(tr("Empezar vacía"), Gtk.ResponseType.CANCEL)
            d.add_button(tr("Traer mis proyectos"), Gtk.ResponseType.OK).get_style_context().add_class("suggested-action")
            d.set_default_response(Gtk.ResponseType.OK)
            traer = d.run() == Gtk.ResponseType.OK
            d.destroy()
            if not traer:
                proyectos = []
        escribir_json(PROYECTOS, {"proyectos": proyectos})  # aunque esté vacía: así no vuelve a preguntar
        log.info("la Beta empieza con %d proyectos de la estable", len(proyectos))

    def _icono_de_hoy(self):
        """El ícono de la ventana y sus diálogos, y el del menú o el Dock: en las fiestas, con gorrito (fiestas.py)."""
        icono = fiestas.icono()
        Gtk.Window.set_default_icon_from_file(str(icono))
        if ES_MAC:  # el Dock no usa el de la ventana. Fuera de las fiestas, el de la app
            png = None
            if icono == fiestas.CON_GORRO:
                png = GdkPixbuf.Pixbuf.new_from_file_at_size(str(icono), 512, 512).save_to_bufferv("png", [], [])[1]
            poner_icono_dock(png)
        threading.Thread(target=fiestas.poner_en_el_menu, daemon=True).start()
        return True

    def _crear_ventana(self, ventana):
        win = self.win = Gtk.ApplicationWindow(application=self, title=NOMBRE)
        self._icono_de_hoy()
        GLib.timeout_add_seconds(3600, self._icono_de_hoy)  # si queda abierta varios días, cambia igual
        win.set_default_size(ventana.get("ancho", 1300), ventana.get("alto", 800))
        if ventana.get("maximizada"):
            win.maximize()
        win.connect("delete-event", self._al_cerrar_ventana)
        win.connect("key-press-event", self._atajos)
        win.connect("focus-in-event", lambda *_: self.seleccionado() and self.seleccionado().visto())

        self.cabecera = Gtk.HeaderBar(show_close_button=True, title=NOMBRE)
        self.boton_explorador = Gtk.ToggleButton(
            tooltip_text=teclas(tr("Explorador: archivos y git del proyecto (Ctrl+Shift+L)")),
            image=Gtk.Image.new_from_icon_name("sidebar-show-symbolic", Gtk.IconSize.BUTTON),
        )
        self.boton_explorador.connect("toggled", lambda b: self.explorador.poner_visible(b.get_active()))
        self.cabecera.pack_start(self.boton_explorador)
        self.boton_notas = Gtk.ToggleButton(
            tooltip_text=teclas(tr("Vault: tus notas de Obsidian para leer y editar (Ctrl+Shift+M)"))
        )
        caja_notas = Gtk.Box(spacing=5)
        caja_notas.pack_start(
            Gtk.Image.new_from_icon_name("accessories-dictionary-symbolic", Gtk.IconSize.BUTTON), False, False, 0
        )
        self.lbl_boton_notas = Gtk.Label(label="Vault")
        self.lbl_boton_notas.set_no_show_all(True)  # lo muestra (o no) el tema
        caja_notas.pack_start(self.lbl_boton_notas, False, False, 0)
        self.boton_notas.add(caja_notas)
        self.boton_notas.connect(
            "toggled",
            lambda b: self.notas.sincronizando or self.notas.poner_modo(self.notas.modo_previo if b.get_active() else "oculto"),
        )
        self.cabecera.pack_start(self.boton_notas)
        datos = ventana.get("adhesivas") if isinstance(ventana.get("adhesivas"), dict) else {}
        self.adhesivas = ColumnaAdhesivas(self, visible=datos.get("visible") is True)
        self.cabecera.pack_start(self.adhesivas.boton)
        self.bandeja = BandejaAgentes(self)  # qué hace cada agente, y cuántos te esperan
        self.cabecera.pack_start(self.bandeja.boton)
        self.boton_menu = self._menu_principal()
        self.cabecera.pack_end(self.boton_menu)
        self.boton_modo = Gtk.Button()
        self.boton_modo.connect("clicked", lambda *_: self.alternar_modo())
        self.cabecera.pack_end(self.boton_modo)
        self.costo = CostoDeHoy(self)  # «Hoy US$ …»: lo que llevas hoy en Claude Code (con una clave de API)
        self.cabecera.pack_end(self.costo.boton)
        self.uso_plan = UsoDelPlan(self)  # o, con un plan de Claude, cuánto llevas de él
        self.cabecera.pack_end(self.uso_plan.boton)
        win.set_titlebar(self.cabecera)

        self.division = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        lateral = self.lateral = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.lista = Gtk.ListBox(selection_mode=Gtk.SelectionMode.BROWSE)
        self.lista.set_sort_func(self._ordenar)
        self.lista.set_filter_func(self._filtrar)  # solo los proyectos de la sesión abierta
        self.lista.connect("row-selected", self._al_seleccionar)
        # Clic en un proyecto mientras las notas ocupan toda la ventana: vuelve a sus terminales
        self.lista.connect("row-activated", lambda *_: self.notas.modo == "completo" and self.notas.poner_modo("oculto"))
        # «Agregar proyecto» va justo debajo del último proyecto (dentro de lo que se desplaza)
        self.boton_agregar = Gtk.Button(
            relief=Gtk.ReliefStyle.NONE, tooltip_text=teclas(tr("Agregar un proyecto (Ctrl+Shift+N)"))
        )
        caja = Gtk.Box(spacing=8)
        caja.pack_start(Gtk.Image.new_from_icon_name("list-add-symbolic", Gtk.IconSize.BUTTON), False, False, 0)
        caja.pack_start(Gtk.Label(label=tr("Agregar proyecto"), xalign=0), True, True, 0)
        self.boton_agregar.add(caja)
        self.boton_agregar.get_style_context().add_class("agregar-proyecto")
        self.boton_agregar.connect("clicked", lambda *_: self.dialogo_agregar())
        contenido_lateral = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        contenido_lateral.pack_start(self.lista, False, False, 0)
        contenido_lateral.pack_start(self.boton_agregar, False, False, 0)
        lateral.add(contenido_lateral)
        self.orden = OrdenConMouse(self, contenido_lateral, lateral)  # clic derecho y arrastrar para cambiar el orden
        # Al pie de la lista, quieta aunque la lista se desplace: la sesión abierta y lo que te espera en las otras
        self.barra_sesiones = BarraSesiones(self)
        costado = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        costado.get_style_context().add_class("barra-lateral")
        costado.set_size_request(190, -1)  # que no se aplaste a puros "…" cuando falta lugar
        costado.pack_start(lateral, True, True, 0)
        costado.pack_start(self.barra_sesiones.caja, False, False, 0)
        self.paginas = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=120, hhomogeneous=False)
        bienvenida = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, valign=Gtk.Align.CENTER, halign=Gtk.Align.CENTER)
        texto = self.texto_bienvenida = Gtk.Label(justify=Gtk.Justification.CENTER)
        texto.set_markup(self._texto_bienvenida())
        texto.get_style_context().add_class("vacio")
        boton = Gtk.Button(label=tr("Agregar proyecto"))
        boton.get_style_context().add_class("suggested-action")
        boton.connect("clicked", lambda *_: self.dialogo_agregar())
        bienvenida.pack_start(texto, False, False, 0)
        bienvenida.pack_start(boton, False, False, 0)
        self.paginas.add_named(bienvenida, "__bienvenida__")
        self.division.pack1(costado, False, False)
        # Entre la lista de proyectos y las terminales: el explorador, que se muestra u oculta
        self.explorador = Explorador(self)
        self.cuerpo = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        self.cuerpo.pack1(self.explorador.caja, False, False)
        self.cuerpo.pack2(self.paginas, True, False)
        datos = ventana.get("explorador", {})
        self.explorador.ancho_guardado = datos.get("ancho", 280)
        self.explorador_al_inicio = bool(datos.get("visible"))
        # La columna de git en Cambios (ramas e historial): si se ve y su ancho, igual en todos los proyectos
        datos = ventana.get("git") if isinstance(ventana.get("git"), dict) else {}
        ancho = datos.get("ancho")
        self.git_cambios = {
            "visible": datos.get("visible", True) is not False,
            "ancho": ancho if isinstance(ancho, int) and 220 <= ancho <= 1200 else 340,
        }
        # Las notas van en lugar de las terminales (o al costado)
        self.notas = Notas(self)
        self.principal = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        self.principal.pack1(self.cuerpo, True, False)
        self.principal.pack2(self.notas.caja, True, False)
        self.division.pack2(self.principal, True, False)
        self.division.set_position(max(190, ventana.get("barra", 240)))
        # Arriba de todo, el aviso de versión nueva (oculto hasta que haya una)
        self.actualizaciones = Actualizaciones(self)
        self.permiso_avisos = PermisoAvisos(self)  # en Mac, para que los avisos salgan como de Zonda
        todo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        todo.pack_start(self.actualizaciones.barra, False, False, 0)
        todo.pack_start(self.permiso_avisos.barra, False, False, 0)
        # ☰ → Ajustes: los proyectos en una tira arriba y una barra de íconos a la izquierda (ocultas si no)
        self.arriba = ProyectosArriba(self)
        todo.pack_start(self.arriba.tira, False, False, 0)
        # Y a la derecha de todo, las notas adhesivas: quedan a la vista también con Cambios o el Vault
        ancho = Gtk.Box()
        ancho.pack_start(self.arriba.barra.caja, False, False, 0)
        ancho.pack_start(self.division, True, True, 0)
        ancho.pack_start(self.adhesivas.caja, False, False, 0)
        todo.pack_start(ancho, True, True, 0)
        win.add(todo)

    def _menu_principal(self):
        """☰: Ajustes, los atajos, la ayuda y la versión. Todo lo que se configura está en Ajustes (ui/ajustes.py)."""
        menu = Gtk.Menu()
        con_shift_siempre = primario() | Gdk.ModifierType.SHIFT_MASK
        con_shift = primario() if ES_MAC else con_shift_siempre
        for texto, accion, tecla in (
            (tr("Buscar…"), self.abrir_buscador, (Gdk.KEY_p, con_shift)),
            (tr("Buscar en el proyecto…"), self.buscar_texto, (Gdk.KEY_f if ES_MAC else Gdk.KEY_g, con_shift_siempre)),
            (None, None, None),
            (tr("Ajustes"), lambda: self.abrir_ajustes(), (Gdk.KEY_comma, primario())),
            (tr("Atajos de teclado"), lambda: self.abrir_ajustes("atajos"), (Gdk.KEY_question, primario())),
            (None, None, None),
            (tr("Manual de uso"), self.abrir_manual, (Gdk.KEY_F1, 0)),
            (tr("Novedades"), self.ver_novedades, None),
            (tr("Buscar actualizaciones"), lambda: self.actualizaciones.buscar(a_mano=True), None),
            (None, None, None),
            (tr("Acerca de {nombre}", nombre=NOMBRE), self.acerca_de, None),
        ):
            if texto is None:
                menu.append(Gtk.SeparatorMenuItem())
                continue
            item = Gtk.MenuItem(label=texto)
            if tecla:
                item.get_child().set_accel(*tecla)
            item.connect("activate", lambda _i, a=accion: a())
            menu.append(item)
        menu.show_all()
        return Gtk.MenuButton(popup=menu, image=Gtk.Image.new_from_icon_name("open-menu-symbolic", Gtk.IconSize.BUTTON))

    def abrir_buscador(self):
        """Ctrl+Shift+P: ir a un proyecto, un archivo, una nota o una acción."""
        from zonda.ui.buscador import VentanaBuscador

        if self.buscador is None:
            self.buscador = VentanaBuscador(self)
        return self.buscador

    def buscar_texto(self, texto=None):
        """Ctrl+Shift+G: un texto en todos los archivos del proyecto elegido."""
        from zonda.ui.busqueda import VentanaBusqueda

        if p := self.seleccionado():
            self.busqueda = self.busqueda or VentanaBusqueda(self)
            self.busqueda.mostrar(p, texto)

    def abrir_ajustes(self, seccion=None):
        """☰ → Ajustes (Ctrl+,), en esa sección (apariencia, agentes, terminales, notas, general o atajos)."""
        from zonda.ui.ajustes import VentanaAjustes

        if self.ajustes:
            if seccion:
                self.ajustes.ir(seccion)
            self.ajustes.win.present()
        else:
            self.ajustes = VentanaAjustes(self, seccion or "apariencia")
        return self.ajustes

    def padre_dialogos(self):
        """Sobre qué ventana van los diálogos: Ajustes si está abierta (es modal), si no la principal."""
        return self.ajustes.win if self.ajustes else self.win

    def alternar_modo(self):
        """Claro ↔ oscuro, al momento: estilos, terminales, diffs, grafo y notas."""
        MODO["actual"] = "claro" if MODO["actual"] == "oscuro" else "oscuro"
        self.aplicar_tema(TEMA["actual"])

    # --- agentes ---
    def poner_agente_defecto(self, clave):
        """El agente de los proyectos que no eligieron uno (cada proyecto puede tener el suyo en su botón ▾)."""
        if clave == AGENTE["defecto"]:
            return
        if not ruta_agente(clave, refrescar=True):
            return self.ofrecer_instalar(clave)
        AGENTE["defecto"] = clave
        for p in self.proyectos:
            if not p.agente_propio:
                p.nombrar_agente()
        if p := self.seleccionado():  # el uso del plan de arriba es el de su agente
            self.uso_plan.mostrar_cuenta(p.cuenta, p.agente)
        self.sesion_cambiada()

    def ofrecer_instalar(self, agente, proyecto=None):
        """El agente no está instalado: cómo se instala, con la opción de dejar el comando escrito en una terminal."""
        a = AGENTES[agente]
        d = Gtk.MessageDialog(
            transient_for=self.padre_dialogos(),
            modal=True,
            message_type=Gtk.MessageType.INFO,
            buttons=Gtk.ButtonsType.NONE,
            text=tr("{largo} no está instalado", largo=a["largo"]),
        )
        d.format_secondary_text(
            tr(
                "Se instala con:\n\n    {instalar}\n\nLa primera vez que lo abras te pide iniciar sesión con tu "
                "cuenta. Después elígelo de nuevo.",
                instalar=a["instalar"],
            )
        )
        destino = proyecto or self.seleccionado()
        if destino:
            d.add_button(tr("Escribirlo en una terminal"), 1)
        d.add_button(tr("Ver su página"), 2)
        d.add_button(tr("Cerrar"), Gtk.ResponseType.CLOSE)
        respuesta = d.run()
        d.destroy()
        if respuesta == 1:
            panel = destino.agregar_panel("", "v")
            if panel:  # queda escrito, sin ejecutar: lo lanzas tú con Enter
                GLib.timeout_add(900, lambda: panel.term.feed_child(a["instalar"].encode()) and False)
        elif respuesta == 2:
            Gtk.show_uri_on_window(self.win, a["web"], Gtk.get_current_event_time())
        return None

    # --- temas ---
    def aplicar_tema(self, nombre):
        """Cambia el aspecto de toda la app al momento (sin reiniciar): CSS, íconos, avatares y colores de las terminales."""
        TEMA["actual"] = nombre if nombre in TEMAS else "rustico"
        brisa = TEMA["actual"] == "brisa"
        retro = bool(TEMAS[TEMA["actual"]].get("retro"))
        pantalla = Gdk.Screen.get_default()
        poner_variante_gtk(MODO["actual"] == "claro")
        self.estilo.load_from_data(tono_css(CSS))
        # Brisa y los retro tienen su propio CSS, por encima del de la app; Rústico usa el de tu escritorio
        propio = tono_css(CSS_BRISA) if brisa else css_retro(TEMA["actual"], MODO["actual"]) if retro else None
        if propio and not getattr(self, "proveedor_tema", None):
            self.proveedor_tema = Gtk.CssProvider()
            Gtk.StyleContext.add_provider_for_screen(pantalla, self.proveedor_tema, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)
        elif not propio and getattr(self, "proveedor_tema", None):
            Gtk.StyleContext.remove_provider_for_screen(pantalla, self.proveedor_tema)
            self.proveedor_tema = None
        if propio:
            self.proveedor_tema.load_from_data(propio)
        recolorear_etiquetas()
        claro = MODO["actual"] == "claro"
        self.boton_modo.set_image(
            Gtk.Image.new_from_icon_name(
                "weather-clear-night-symbolic" if claro else "weather-clear-symbolic", Gtk.IconSize.BUTTON
            )
        )
        self.boton_modo.set_tooltip_text(tr("Pasar a modo oscuro") if claro else tr("Pasar a modo claro"))
        ctx = self.win.get_style_context()
        (ctx.add_class if brisa else ctx.remove_class)("brisa")
        (ctx.add_class if retro else ctx.remove_class)("retro")
        self.lbl_boton_notas.set_visible(not brisa)
        for b in list(BOTONES_TEMA):
            vestir_boton(b)
        for p in self.todos():
            p.aplicar_tema()
            # lo que arma sus colores al dibujarse se vuelve a dibujar (en Fósforo y Ámbar también cambian con el tema)
            p.refrescar_fila()
            if p.revisor and p.abierto:
                p.revisor.actualizar()
        if self.explorador.visible:
            self.explorador.actualizar()
        self.notas.aplicar_tema()
        self.adhesivas.aplicar_tema()
        if self.ajustes:
            self.ajustes.aplicar_tema()
        self.sesion_cambiada()

    # --- orden de la lista ---
    @staticmethod
    def mover_en(lista, elemento, indice):
        actual = lista.index(elemento)
        lista.pop(actual)
        if indice > actual:
            indice -= 1
        lista.insert(max(0, min(indice, len(lista))), elemento)

    def hermanos(self, p):
        """Entre quiénes sube o baja: las tareas de su proyecto, o los proyectos de su sesión."""
        return p.padre.tareas if p.padre else [x for x in self.proyectos if x.sesion == p.sesion]

    def mover(self, p, delta):
        """Subir (-1) o bajar (+1) un proyecto entre los de su sesión, o una tarea dentro de su proyecto."""
        if not p:
            return
        hermanos = self.hermanos(p)
        i = hermanos.index(p)
        if not 0 <= i + delta < len(hermanos):
            return
        lista = p.padre.tareas if p.padre else self.proyectos
        a, b = lista.index(p), lista.index(hermanos[i + delta])  # entre ellos puede haber de otras sesiones
        lista[a], lista[b] = lista[b], lista[a]
        self.orden_cambiado()
        GLib.idle_add(self._fila_a_la_vista, p.fila)

    def ordenar_alfabeticamente(self):
        self.proyectos.sort(key=lambda p: p.nombre.lower())
        self.orden_cambiado()

    def orden_cambiado(self):
        self.lista.invalidate_sort()
        self.arriba.pedir()
        self._guardar_proyectos()
        self.sesion_cambiada()

    # --- proyectos y tareas en la barra lateral ---
    def _posicion(self, p):
        if p.padre:
            return (self.proyectos.index(p.padre), 1 + p.padre.tareas.index(p))
        return (self.proyectos.index(p), 0)

    def _ordenar(self, a, b):
        try:
            pa, pb = self._posicion(a.proyecto), self._posicion(b.proyecto)
        except ValueError:
            return 0
        return (pa > pb) - (pa < pb)

    def _mostrar(self, p):
        """Agrega la fila y la página de un proyecto o tarea que ya está en las listas."""
        self.lista.add(p.fila)
        self.paginas.add_named(p.pagina, f"p:{p.clave}")
        p.fila.show_all()
        p.pagina.show_all()
        if p.abierto:
            p.contenido.set_visible_child_name("abierto")
        else:
            p.mostrar_cerrado()
        p.refrescar_fila()
        p.aplicar_tema()
        self.arriba.pedir()

    def _ocultar(self, p):
        if self.seleccionado() is p:
            self.lista.unselect_row(p.fila)
        self.lista.remove(p.fila)
        self.paginas.remove(p.pagina)
        self.arriba.pedir()

    def _cargar_proyecto(self, datos):
        p = Proyecto(self, datos)
        if not p.sesion or p.sesion not in self.sesiones:
            p.sesion = p.sesion if p.sesion and sesiones.valida(p.sesion) else self.sesion_actual
            if p.sesion not in self.sesiones:
                self.sesiones.append(p.sesion)
        self.proyectos.append(p)
        self._mostrar(p)
        for datos_tarea in datos.get("tareas", []):
            t = Proyecto(self, datos_tarea, padre=p)
            p.tareas.append(t)
            self._mostrar(t)
        return p

    def _guardar_proyectos(self):
        if not leer_proyectos()[1]:
            self._respaldar_proyectos()  # lo que había y no se pudo leer no se pierde al reescribirlo
        # Lo que cambió afuera desde la última vez (un zt agregar de recién) entra antes de reescribir el archivo
        self._sincronizar_proyectos()
        lista = [_por_json(p.a_json()) for p in self.proyectos]
        escribir_json(PROYECTOS, {"proyectos": lista})
        self.mtime_proyectos = self._mtime(PROYECTOS)
        self.conocidos = {d["nombre"]: d for d in lista}

    def _respaldar_proyectos(self):
        """Una copia del proyectos.json que no se pudo leer entero (una sola por cada versión del archivo)."""
        mtime = self._mtime(PROYECTOS)
        if not mtime or mtime == self.mtime_respaldado:
            return None
        self.mtime_respaldado = mtime
        copia = respaldar(PROYECTOS)
        log.warning("proyectos.json no se pudo leer entero; copia en %s", copia)
        return copia

    def _avisar_proyectos_rotos(self, copia):
        donde = tr("Guardé una copia como está ahora en {copia}.", copia=copia) if copia else tr("No pude guardar una copia.")
        self.aviso(
            tr("No pude leer todos tus proyectos"),
            tr(
                "El archivo de proyectos (proyectos.json) tiene un error: quizás se editó a mano o se cortó al "
                "guardarse. Abrí los que se pudieron leer. {donde}",
                donde=donde,
            ),
        )
        return False

    def _restaurar(self, p, info, abrir):
        """Lo que guardó la sesión de un proyecto: sus paneles, cómo estaban y, si abrir, si estaba abierto."""
        p.guardados = info.get("paneles", [])
        p.disposicion_guardada = info.get("disposicion")  # sesiones viejas no la tienen: van lado a lado
        p.zoom_guardado = info.get("maximizado")
        p.comentarios = info.get("comentarios", [])
        p.actualizar_titulo_cambios()
        if abrir and info.get("abierto"):
            p.abrir()
            p.mostrar_vista(info.get("vista") or "terminales")
            if isinstance(info.get("archivo"), str) and os.path.isfile(info["archivo"]):
                p.abrir_archivo(info["archivo"], posicion=info.get("visor"))

    def seleccionado(self):
        fila = self.lista.get_selected_row() if self.win else None
        return fila.proyecto if fila else None

    def _al_seleccionar(self, lista, fila):
        if not fila:
            self.cabecera.set_subtitle(None)
            return
        p = fila.proyecto
        GLib.idle_add(self._fila_a_la_vista, fila)  # con Ctrl+AvPág o Alt+N quedaba elegido uno que no se veía
        self.uso_plan.mostrar_cuenta(p.cuenta, p.agente)
        if self.notas.modo == "completo":
            self.notas.poner_modo("oculto")
        self.paginas.set_visible_child(p.pagina)
        self.explorador.mostrar(p)
        self.adhesivas.revisar()
        if p.padre:
            self.cabecera.set_subtitle(
                tr("{nombre} · tarea {nombre2} · {ruta}", nombre=p.padre.nombre, nombre2=p.nombre, ruta=bonita(p.ruta))
            )
            p.actualizar_git()
        else:
            self.cabecera.set_subtitle(bonita(p.ruta))
        if not p.abierto:
            p.abrir()
        p.visto()
        GLib.idle_add(p.enfocar)
        self.sesion_cambiada()

    def _fila_a_la_vista(self, fila):
        """Desplaza la lista lo justo para que se vea la fila (después de que se acomodó, por eso en idle)."""
        if fila.get_parent() is not self.lista or not fila.get_mapped():
            return False
        y = fila.translate_coordinates(self.lista.get_parent(), 0, 0)
        if y is None:
            return False
        arriba, alto = y[1], fila.get_allocated_height()
        ajuste = self.lateral.get_vadjustment()
        if arriba < ajuste.get_value():
            ajuste.set_value(arriba)
        elif arriba + alto > ajuste.get_value() + ajuste.get_page_size():
            ajuste.set_value(arriba + alto - ajuste.get_page_size())
        return False

    def mover_seleccion(self, delta):
        filas = self.visibles()
        if not filas:
            return
        actual = self.seleccionado()
        i = filas.index(actual) if actual in filas else 0
        self.lista.select_row(filas[(i + delta) % len(filas)].fila)

    def dialogo(self, titulo, accion):
        d = Gtk.Dialog(title=titulo, transient_for=self.win, modal=True, use_header_bar=True)
        d.add_button(tr("Cancelar"), Gtk.ResponseType.CANCEL)
        ok = d.add_button(accion, Gtk.ResponseType.OK)
        ok.get_style_context().add_class("suggested-action")
        d.set_default_response(Gtk.ResponseType.OK)
        grid = Gtk.Grid(column_spacing=12, row_spacing=10, margin=16)
        d.get_content_area().add(grid)
        error = Gtk.Label(xalign=0, wrap=True, max_width_chars=60)
        error.get_style_context().add_class("estado-atencion")
        return d, grid, error

    @staticmethod
    def filas(grid, filas, error):
        for i, (etiqueta, widget) in enumerate(filas):
            lbl = Gtk.Label(label=etiqueta, xalign=1, yalign=0 if isinstance(widget, Gtk.Frame) else 0.5)
            grid.attach(lbl, 0, i, 1, 1)
            grid.attach(widget, 1, i, 1, 1)
            widget.set_hexpand(True)
        grid.attach(error, 0, len(filas), 2, 1)

    def dialogo_agregar(self):
        d, grid, error = self.dialogo(tr("Agregar proyecto"), tr("Agregar"))
        carpeta = Gtk.FileChooserButton(title=tr("Elige la carpeta del proyecto"), action=Gtk.FileChooserAction.SELECT_FOLDER)
        carpeta.set_current_folder(str(HOME))
        nombre = Gtk.Entry(activates_default=True, placeholder_text=tr("mi-proyecto"))
        claude = Gtk.CheckButton(label=tr("Un agente:"), active=True)
        cual = Gtk.ComboBoxText()
        for ident, texto in opciones_agente():  # cada agente suma una opción por cada cuenta suya (cuentas.py)
            cual.append(ident, texto + ("" if ruta_agente(cuentas.separar(ident)[0]) else tr("  (no instalado)")))
        cual.set_active_id(AGENTE["defecto"])
        claude.connect("toggled", lambda b: cual.set_sensitive(b.get_active()))
        fila_agente = Gtk.Box(spacing=6)
        fila_agente.pack_start(claude, False, False, 0)
        fila_agente.pack_start(cual, False, False, 0)
        terminal = Gtk.CheckButton(label=tr("Una terminal al lado"))
        extra = Gtk.Entry(activates_default=True, placeholder_text=tr("opcional, ej: npm run dev"))
        editado = [False]
        nombre.connect("changed", lambda *_: editado.__setitem__(0, nombre.has_focus()))

        def al_elegir(*_):
            ruta = carpeta.get_filename()
            if ruta and not editado[0]:
                nombre.set_text(re.sub(r"[^\w.-]+", "-", Path(ruta).name).strip("-"))

        carpeta.connect("file-set", al_elegir)
        self.filas(
            grid,
            [
                (tr("Carpeta"), carpeta),
                (tr("Nombre"), nombre),
                (tr("Paneles"), fila_agente),
                ("", terminal),
                (tr("Comando extra"), extra),
            ],
            error,
        )
        d.show_all()
        while d.run() == Gtk.ResponseType.OK:
            ruta, n = carpeta.get_filename(), nombre.get_text().strip()
            if not ruta or not os.path.isdir(ruta):
                error.set_text(tr("Elige una carpeta."))
            elif problema_con_nombre(n):
                error.set_text(problema_con_nombre(n))
            elif any(p.nombre == n for p in self.proyectos):
                error.set_text(tr("Ya hay un proyecto llamado «{n}».", n=n))
            elif claude.get_active() and not ruta_agente(cuentas.separar(cual.get_active_id())[0], refrescar=True):
                a = AGENTES[cuentas.separar(cual.get_active_id())[0]]
                error.set_text(
                    tr("{largo} no está instalado. Se instala con: {instalar}", largo=a["largo"], instalar=a["instalar"])
                )
            else:
                agente, cuenta = cuentas.separar(cual.get_active_id())
                paneles = ([AGENTES[agente]["bin"]] if claude.get_active() else []) + ([""] if terminal.get_active() else [])
                if extra.get_text().strip():
                    paneles.append(extra.get_text().strip())
                datos = {"nombre": n, "ruta": ruta, "paneles": paneles or [""], "sesion": self.sesion_actual}
                if agente != AGENTE["defecto"] or cuenta:
                    datos["agente"] = agente
                if cuenta:
                    datos["cuenta"] = cuenta
                p = self._cargar_proyecto(datos)
                self._guardar_proyectos()
                self._actualizar_vacio()
                self.lista.select_row(p.fila)
                break
        d.destroy()

    def dialogo_nueva_tarea(self, padre, base_inicial=None):
        if not padre.git_top:
            return self.aviso(
                tr("Este proyecto no es un repositorio git"),
                tr("Las tareas usan git worktree: cada una trabaja en su propia rama."),
            )
        ramas = (git_ok(padre.git_top, "for-each-ref", "--format=%(refname:short)", "refs/heads") or "").splitlines()
        if not ramas:  # un repo recién creado: su rama todavía no existe
            return self.aviso(
                tr("Todavía no hay una rama de la cual partir"),
                tr("Una tarea sale de una rama que ya tiene commits. Haz el primer commit (en Cambios) y vuelve a probar."),
            )
        # La base tiene que ser una rama: es adonde vuelve la tarea al fusionarla. Con HEAD separado (un commit suelto)
        # se guardaba «HEAD», y fusionar dejaba el trabajo fuera de toda rama.
        actual = git_ok(padre.git_top, "symbolic-ref", "--quiet", "--short", "HEAD")
        if actual not in ramas:
            principal = rama_principal(padre.git_top)
            actual = principal if principal in ramas else ramas[0]
        d, grid, error = self.dialogo(tr("Nueva tarea en {nombre}", nombre=padre.nombre), tr("Crear tarea"))
        nombre = Gtk.Entry(activates_default=True, placeholder_text=tr("login-con-google"))
        base = Gtk.ComboBoxText()
        for r in ramas:
            base.append(r, r)
        base.set_active_id(base_inicial if base_inicial in ramas else actual)
        instruccion = Gtk.TextView(
            wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=False, top_margin=6, bottom_margin=6, left_margin=6, right_margin=6
        )
        desplazable = Gtk.ScrolledWindow(min_content_height=90, hscrollbar_policy=Gtk.PolicyType.NEVER)
        desplazable.add(instruccion)
        marco = Gtk.Frame()
        marco.add(desplazable)
        preparar = Gtk.Entry(
            text=sugerir_preparacion(padre.ruta), activates_default=True, placeholder_text=tr("opcional, ej: pnpm install")
        )
        aviso_preparar = Gtk.Label(
            label=tr("Corre los scripts de instalación del proyecto: en un repo que no conoces, revísalo antes."),
            xalign=0,
            wrap=True,
            max_width_chars=60,
        )
        aviso_preparar.get_style_context().add_class("info-git")
        envs = sorted(f.name for f in Path(padre.ruta).glob(".env*") if f.is_file())
        copiar = Gtk.CheckButton(
            label=tr("Copiar {join}{valor}", join=", ".join(envs[:3]), valor="…" if len(envs) > 3 else "")
            if envs
            else tr("Copiar archivos .env (no hay)"),
            active=bool(envs),
            sensitive=bool(envs),
        )
        destino = Gtk.Label(xalign=0, wrap=True, max_width_chars=60)
        destino.get_style_context().add_class("info-git")

        def actualizar(*_):
            n = nombre.get_text().strip() or "…"
            destino.set_text(
                tr(
                    "Se crea la rama «{n}» en {tareas}.\nSi la rama ya existe, la tarea la retoma.",
                    n=n,
                    tareas=bonita(TAREAS / padre.nombre / n),
                )
            )

        nombre.connect("changed", actualizar)
        actualizar()
        self.filas(
            grid,
            [
                (tr("Nombre"), nombre),
                (tr("Desde la rama"), base),
                (tr("Qué hará {nombre_agente}", nombre_agente=nombre_agente(padre.agente)), marco),
                (tr("Preparar con"), preparar),
                ("", aviso_preparar),
                ("", copiar),
                ("", destino),
            ],
            error,
        )
        d.set_default_size(560, -1)
        d.show_all()
        while d.run() == Gtk.ResponseType.OK:
            n = nombre.get_text().strip()
            if problema_con_nombre(n):
                error.set_text(problema_con_nombre(n))
            elif any(t.nombre == n for t in padre.tareas):
                error.set_text(tr("Ya hay una tarea llamada «{n}» en este proyecto.", n=n))
            elif git_ok(padre.git_top, "check-ref-format", "--branch", n) is None:
                error.set_text(tr("«{n}» no sirve como nombre de rama de git.", n=n))
            else:
                buf = instruccion.get_buffer()
                texto = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False).strip()
                d.get_window().set_cursor(Gdk.Cursor.new_from_name(d.get_display(), "wait"))
                while Gtk.events_pending():
                    Gtk.main_iteration()
                try:
                    self.crear_tarea(
                        padre, n, base.get_active_id() or actual, texto, preparar.get_text().strip(), copiar.get_active()
                    )
                    break
                except (ErrorGit, OSError) as e:
                    error.set_text(str(e))
                    d.get_window().set_cursor(None)
        d.destroy()

    def crear_tarea(self, padre, nombre, base, instruccion="", preparar="", copiar_env=True):
        top = Path(padre.git_top)
        worktree = TAREAS / padre.nombre / nombre
        if worktree.exists():
            raise ErrorGit(tr("Ya existe la carpeta {worktree}.", worktree=bonita(worktree)))
        worktree.parent.mkdir(parents=True, exist_ok=True)
        if git_ok(top, "rev-parse", "--verify", "--quiet", f"refs/heads/{nombre}") is not None:
            git(top, "worktree", "add", "--end-of-options", str(worktree), nombre)  # la rama ya existía: la tarea la retoma
        else:
            git(top, "worktree", "add", "-b", nombre, "--end-of-options", str(worktree), base)
        # Si el proyecto es una subcarpeta del repo, la tarea trabaja en la misma subcarpeta.
        relativa = os.path.relpath(os.path.realpath(padre.ruta), os.path.realpath(top))
        ruta = worktree if relativa == "." else worktree / relativa
        ruta.mkdir(parents=True, exist_ok=True)
        if copiar_env:
            for archivo in Path(padre.ruta).glob(".env*"):
                if archivo.is_file() and not archivo.is_symlink() and not (ruta / archivo.name).exists():
                    shutil.copy2(archivo, ruta / archivo.name)
        t = Proyecto(
            self,
            {
                "nombre": nombre,
                "ruta": str(ruta),
                "paneles": [padre.cmd_agente(), ""],
                "rama": nombre,
                "base": base,
                "worktree": str(worktree),
            },
            padre=padre,
        )
        padre.tareas.append(t)
        self._mostrar(t)
        self._guardar_proyectos()
        t.abrir([{"cmd": t.cmd_agente(), "inicial": instruccion or None}, {"cmd": "", "inicial": preparar or None}])
        self.lista.select_row(t.fila)
        t.actualizar_git()
        return t

    @staticmethod
    def _sin_fusionar(top, t, hay_base):
        """Cuántos commits de la rama de la tarea no están en su base o, si la base ya no existe, en ninguna otra rama ni
        en el remoto: los que se pierden al borrarla. None si git no lo puede contar."""
        if hay_base:
            cuenta = git_ok(top, "rev-list", "--count", "--end-of-options", f"{t.base}..refs/heads/{t.rama}")
        else:
            otras = (f"--exclude={t.rama}", "--branches", "--tags", "--remotes")  # con --branches, sin refs/heads/
            cuenta = git_ok(top, "rev-list", "--count", f"refs/heads/{t.rama}", "--not", *otras)
        try:
            return int(cuenta)
        except (TypeError, ValueError):
            return None

    def borrar_tarea(self, t, preguntar=True, borrar_rama=None):
        top = t.padre.git_top
        existe = os.path.isdir(t.worktree)
        sucios = len((git_ok(t.worktree, "status", "--porcelain") or "").splitlines()) if existe else 0
        hay_rama = git_ok(top, "rev-parse", "-q", "--verify", f"refs/heads/{t.rama}^{{commit}}") is not None
        hay_base = git_ok(top, "rev-parse", "-q", "--verify", "--end-of-options", f"{t.base}^{{commit}}") is not None
        sin_fusionar = self._sin_fusionar(top, t, hay_base) if hay_rama else 0
        if preguntar:
            lineas = [tr("Se cierran sus terminales y se borra la carpeta {worktree}.", worktree=bonita(t.worktree))]
            if sucios:
                lineas.append(tr("⚠ Tiene {archivos} sin commitear: se pierden.", archivos=plural(sucios, "archivo")))
            if sin_fusionar is None:
                lineas.append(tr("⚠ No pude ver si la rama tiene commits que no están en otra: no la borres sin mirarla."))
            elif sin_fusionar:
                if hay_base:
                    linea = segun(
                        sin_fusionar,
                        "⚠ La rama tiene {n} commit que no está en «{base}».",
                        "⚠ La rama tiene {n} commits que no están en «{base}».",
                        base=t.base,
                    )
                else:
                    linea = segun(
                        sin_fusionar,
                        "⚠ «{base}» ya no existe, y la rama tiene {n} commit que no está en ninguna otra.",
                        "⚠ «{base}» ya no existe, y la rama tiene {n} commits que no están en ninguna otra.",
                        base=t.base,
                    )
                lineas.append(linea)
            d = Gtk.MessageDialog(
                transient_for=self.win,
                modal=True,
                message_type=Gtk.MessageType.QUESTION,
                buttons=Gtk.ButtonsType.NONE,
                text=tr("¿Borrar la tarea «{nombre}»?", nombre=t.nombre),
            )
            d.format_secondary_text("\n".join(lineas))
            # Marcada solo si se sabe que no se pierde nada (antes, una base borrada contaba como «0 sin fusionar»)
            rama = Gtk.CheckButton(label=tr("Borrar también la rama «{rama}»", rama=t.rama), active=sin_fusionar == 0)
            if sin_fusionar != 0:
                rama.set_tooltip_text(tr("Si la borras, esos commits se pierden"))
            d.get_message_area().pack_start(rama, False, False, 0)
            rama.set_visible(hay_rama)
            d.add_button(tr("Cancelar"), Gtk.ResponseType.CANCEL)
            d.add_button(tr("Borrar tarea"), Gtk.ResponseType.OK).get_style_context().add_class("destructive-action")
            respuesta = d.run()
            borrar_rama = rama.get_active()
            d.destroy()
            if respuesta != Gtk.ResponseType.OK:
                return False
        t.cerrar()
        t.olvidar_archivos()
        errores = []
        try:
            git(top, "worktree", "remove", "--force", t.worktree) if existe else git(top, "worktree", "prune")
        except ErrorGit as e:
            errores.append(str(e))
        if borrar_rama and hay_rama and not errores:
            try:
                git(top, "branch", "-D", "--end-of-options", t.rama)
            except ErrorGit as e:
                errores.append(str(e))
        try:
            Path(t.worktree).parent.rmdir()  # ~/zonda-tareas/<proyecto>, si quedó vacía
        except OSError:
            pass
        seleccionada = self.seleccionado() is t
        self._ocultar(t)
        t.padre.tareas.remove(t)
        self._guardar_proyectos()
        self.sesion_cambiada()
        if seleccionada:
            self.lista.select_row(t.padre.fila)
        if errores:
            self.aviso(tr("La tarea se quitó, pero git dio un error"), "\n".join(errores))
        return True

    def quitar_proyecto(self, p):
        if p.padre:
            return self.borrar_tarea(p)
        extra = (
            tr(
                " Sus {tareas} también salen de la lista; sus carpetas y ramas quedan en disco.",
                tareas=plural(len(p.tareas), "tarea"),
            )
            if p.tareas
            else ""
        )
        if not self.confirmar(
            tr("¿Quitar «{nombre}» de {nombre2}?", nombre=p.nombre, nombre2=NOMBRE),
            tr("Se cierran sus terminales. La carpeta y sus archivos no se tocan.") + extra,
            tr("Quitar"),
        ):
            return
        self._sacar(p)
        self._guardar_proyectos()
        self._actualizar_vacio()
        if not self.seleccionado():
            self._elegir_en_sesion()
        self.barra_sesiones.actualizar()
        self.sesion_cambiada()

    def _sacar(self, p):
        """Saca el proyecto (con sus tareas) de la lista: cierra sus terminales; sus carpetas no se tocan."""
        for x in [*p.tareas, p]:
            x.cerrar()
            x.olvidar_archivos()
            self._ocultar(x)
        self.proyectos.remove(p)

    def _texto_bienvenida(self):
        if self.proyectos:  # hay, pero en otras sesiones
            return tr(
                "<big><b>{sesion_actual}</b></big>\n\nEsta sesión no tiene proyectos todavía.\nAgrega uno, o trae "
                "uno de otra sesión:\nclic derecho sobre él → Mover a la sesión.",
                sesion_actual=GLib.markup_escape_text(self.sesion_actual),
            )
        return tr(
            "<big><b>{nombre}</b></big>\n\nAgrega tu primer proyecto para empezar.\nCada proyecto tiene sus "
            "terminales y su agente (Claude, Codex, Gemini u OpenCode),\ny al volver a abrir todo sigue donde "
            "lo dejaste.",
            nombre=NOMBRE,
        )

    def _actualizar_vacio(self):
        if not any(p.sesion == self.sesion_actual for p in self.proyectos):
            self.texto_bienvenida.set_markup(self._texto_bienvenida())
            self.paginas.set_visible_child_name("__bienvenida__")
            self.cabecera.set_subtitle(None)
            self.explorador.mostrar(None)

    # --- sesiones ---
    def sesion_de(self, p):
        return (p.padre or p).sesion or self.sesion_actual

    def _filtrar(self, fila):
        return self.sesion_de(fila.proyecto) == self.sesion_actual

    def visibles(self):
        """Proyectos y tareas de la sesión abierta, en el orden de la lista."""
        return [p for p in self.todos() if self.sesion_de(p) == self.sesion_actual]

    def _deseleccionar(self):
        # unselect_all no hace nada en una lista BROWSE (siempre una elegida); unselect_row sí
        sel = self.seleccionado()
        if sel:
            self.lista.unselect_row(sel.fila)

    def _elegir_en_sesion(self, preferido=None):
        """Elige un proyecto de la sesión abierta: el preferido, el que tenías ahí, o el primero."""
        candidatos = self.visibles()
        recordado = self.elegidos.get(self.sesion_actual)
        elegido = (
            (preferido if preferido in candidatos else None)
            or next((p for p in candidatos if p.clave == recordado), None)
            or next(iter(candidatos), None)
        )
        if elegido:
            self.lista.select_row(elegido.fila)
        else:
            self._deseleccionar()
            self._actualizar_vacio()

    def cambiar_sesion(self, nombre):
        if nombre not in self.sesiones or nombre == self.sesion_actual:
            return
        sel = self.seleccionado()
        if sel:
            self.elegidos[self.sesion_actual] = sel.clave
        self._deseleccionar()  # la fila elegida va a quedar oculta: que no siga elegida
        self.sesion_actual = nombre
        self.lista.invalidate_filter()
        self.arriba.pedir()
        self._elegir_en_sesion()
        self.barra_sesiones.actualizar()
        self.sesion_cambiada()

    def ir_a(self, p):
        """Elige ese proyecto o tarea, aunque esté en otra sesión."""
        self.cambiar_sesion(self.sesion_de(p))
        self.lista.select_row(p.fila)

    def ir_al_panel(self, panel):
        """Muestra ese panel, esté en la sesión y en la vista que esté."""
        if self.notas.modo == "completo":
            self.notas.poner_modo("oculto")
        self.ir_a(panel.proyecto)
        panel.proyecto.mostrar_panel(panel)

    def siguiente_sesion(self):
        """Ctrl+Shift+S: pasa a la sesión que sigue (después de la última, la primera)."""
        if len(self.sesiones) > 1:
            self.cambiar_sesion(self.sesiones[(self.sesiones.index(self.sesion_actual) + 1) % len(self.sesiones)])

    def mover_a_sesion(self, p, nombre):
        """Pasa el proyecto (con sus tareas) a otra sesión. Te quedas en la que estás."""
        if p.padre or nombre not in self.sesiones or p.sesion == nombre:
            return
        estaba_elegido = self.seleccionado() in (p, *p.tareas)
        if estaba_elegido:
            self._deseleccionar()
        p.sesion = nombre
        self.elegidos[nombre] = p.clave  # al ir a esa sesión, te recibe él
        self._guardar_proyectos()
        self.lista.invalidate_filter()
        self.arriba.pedir()
        if estaba_elegido:
            self._elegir_en_sesion()
        self._actualizar_vacio()
        self.barra_sesiones.actualizar()
        self.sesion_cambiada()

    def dialogo_sesion(self, editar=None, mover=None):
        """Crear una sesión (y pasar a ella, o mover ahí el proyecto `mover`) o cambiarle a una el nombre, el color o
        la imagen."""
        titulo, accion = (tr("Editar «{editar}»", editar=editar), tr("Guardar")) if editar else (tr("Nueva sesión"), tr("Crear"))
        d, grid, error = self.dialogo(titulo, accion)
        antes = dict(self.estilos.get(editar) or {}) if editar else {}
        if editar:
            color = sesiones.color_de(editar, self.sesiones, self.estilos)
        else:
            color = sesiones.color_libre(sesiones.color_de(s, self.sesiones, self.estilos) for s in self.sesiones)
        nombre = Gtk.Entry(activates_default=True, placeholder_text=tr("Trabajo, Personal…"), text=editar or "")
        d.apariencia = apariencia = ElegirApariencia(d, editar or "", color, cargar_imagen(antes.get("imagen")), error)
        nombre.connect("changed", lambda e: apariencia.poner_nombre(sesiones.normalizar(e.get_text())))
        self.filas(grid, [(tr("Nombre"), nombre), ("Color", apariencia.colores), (tr("Imagen"), apariencia.caja_imagen)], error)
        d.show_all()
        nuevo = None
        while d.run() == Gtk.ResponseType.OK:
            problema = sesiones.error_nombre(nombre.get_text(), self.sesiones, actual=editar)
            if problema:
                error.set_text(problema)
                continue
            nuevo = sesiones.normalizar(nombre.get_text())
            break
        d.destroy()
        if not nuevo:
            return False
        estilo = {"color": apariencia.color}
        if not apariencia.cambio_imagen:
            estilo.update({"imagen": antes["imagen"]} if antes.get("imagen") else {})
        elif apariencia.imagen is not None:
            try:
                estilo["imagen"] = guardar_imagen(apariencia.imagen)
            except (OSError, GLib.Error):
                log.exception("no se pudo guardar la imagen de la sesión «%s»", nuevo)
        if antes.get("imagen") and estilo.get("imagen") != antes["imagen"]:
            borrar_imagen(antes["imagen"])
        if editar:
            self.estilos.pop(editar, None)
            self.estilos[nuevo] = estilo
            if nuevo != editar:
                self._renombrar_sesion(editar, nuevo)
        else:
            self.sesiones.append(nuevo)
            self.estilos[nuevo] = estilo
            if mover:
                self.mover_a_sesion(mover, nuevo)
            else:
                self.cambiar_sesion(nuevo)
        self.barra_sesiones.actualizar()
        self.sesion_cambiada()
        return True

    def _renombrar_sesion(self, viejo, nuevo):
        self.sesiones[self.sesiones.index(viejo)] = nuevo
        for p in self.proyectos:
            if p.sesion == viejo:
                p.sesion = nuevo
        if viejo in self.elegidos:
            self.elegidos[nuevo] = self.elegidos.pop(viejo)
        if self.sesion_actual == viejo:
            self.sesion_actual = nuevo
        self._guardar_proyectos()
        self.lista.invalidate_filter()
        self.arriba.pedir()
        self._actualizar_vacio()

    PASARLOS, QUITARLOS = 1, 2  # lo que contestas al borrar una sesión que tiene proyectos

    def borrar_sesion(self, nombre):
        """Borra la sesión. Si tiene proyectos, pregunta qué hacer con ellos: quitarlos también de Zonda o pasarlos a
        otra sesión. Nunca se queda sin ninguna."""
        if nombre not in self.sesiones or len(self.sesiones) < 2:
            return
        destino = self.sesion_actual if self.sesion_actual != nombre else next(s for s in self.sesiones if s != nombre)
        suyos = [p for p in self.proyectos if p.sesion == nombre]
        que = self._que_hacer_con(nombre, suyos, destino) if suyos else None
        if suyos and que not in (self.PASARLOS, self.QUITARLOS):
            return
        if self.sesion_actual == nombre:
            self.cambiar_sesion(destino)
        for p in suyos:
            if que == self.QUITARLOS:
                self._sacar(p)
            else:
                p.sesion = destino
        self.sesiones.remove(nombre)
        self.elegidos.pop(nombre, None)
        borrar_imagen((self.estilos.pop(nombre, None) or {}).get("imagen"))
        if suyos:
            self._guardar_proyectos()
        self.lista.invalidate_filter()
        self.arriba.pedir()
        self._actualizar_vacio()
        if not self.seleccionado():
            self._elegir_en_sesion()
        self.barra_sesiones.actualizar()
        self.sesion_cambiada()

    def _que_hacer_con(self, nombre, suyos, destino):
        """Al borrar una sesión con proyectos: quitarlos también, pasarlos a otra o no borrar nada."""
        d = Gtk.MessageDialog(
            transient_for=self.win,
            modal=True,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.NONE,
            text=tr("¿Borrar la sesión «{nombre}»?", nombre=nombre),
        )
        cuales = ", ".join(p.nombre for p in suyos[:4]) + ("…" if len(suyos) > 4 else "")
        d.format_secondary_text(
            tr(
                "Tiene {proyectos}: {cuales}.\n\nPuedes quitarlos de {nombre} junto con la sesión (se cierran sus "
                "terminales y sus agentes; las carpetas no se tocan) o pasarlos a «{destino}» como están, sin "
                "cerrar nada.",
                proyectos=plural(len(suyos), "proyecto"),
                cuales=cuales,
                nombre=NOMBRE,
                destino=destino,
            )
        )
        d.add_button(tr("Cancelar"), Gtk.ResponseType.CANCEL)
        d.add_button(tr("Pasarlos a «{destino}»", destino=destino), self.PASARLOS)
        quitar = d.add_button(tr("Quitarlos también"), self.QUITARLOS)
        quitar.get_style_context().add_class("destructive-action")
        d.set_default_response(Gtk.ResponseType.CANCEL)
        respuesta = d.run()
        d.destroy()
        return respuesta

    def _sincronizar_proyectos(self):
        """Si agregaste o quitaste proyectos con `zt` mientras la app estaba abierta."""
        mtime = self._mtime(PROYECTOS)
        if mtime == self.mtime_proyectos:
            return
        self.mtime_proyectos = mtime
        lista, completo = leer_proyectos()
        if not mtime or not completo:
            # Borrado, roto o a medio escribir: no se saca nada de la lista. Cuando vuelva a estar bien cambia su
            # fecha y se sincroniza entonces.
            log.warning("proyectos.json no se pudo leer entero: no lo sincronizo hasta que se arregle")
            return
        en_disco = {d["nombre"]: d for d in lista}
        antes, self.conocidos = self.conocidos, dict(en_disco)
        sin_aplicar = []
        for p in list(self.proyectos):
            datos, visto = en_disco.get(p.nombre), antes.get(p.nombre)
            if datos == visto:
                continue  # afuera no lo tocaron (o es uno que agregaste en Zonda y todavía no se guardó)
            abierto = any(x.abierto for x in [p, *p.tareas])
            if datos is None:  # lo quitaste con zt
                if not abierto:
                    for x in [*p.tareas, p]:
                        self._ocultar(x)
                    self.proyectos.remove(p)
            elif not abierto and _por_json(p.a_json()) == visto:
                self._recargar(p, datos)  # lo editaste a mano (zt editar) y en Zonda sigue como estaba
            else:
                sin_aplicar.append(p.nombre)
        actuales = {p.nombre for p in self.proyectos}
        for nombre, datos in en_disco.items():
            if nombre not in actuales and nombre not in antes:  # si estaba antes, lo quitaste en Zonda recién
                p = self._cargar_proyecto(datos)  # sin sesión (zt agregar): va a la abierta
                for x in [p, *p.tareas]:  # si estaba en un proyectos.json roto al abrir, vuelve como lo dejaste
                    if isinstance(info := self.sesion_sin_cargar.pop(x.clave, None), dict):
                        self._restaurar(x, info, abrir=False)
        self.lista.invalidate_sort()
        self.lista.invalidate_filter()
        self.arriba.pedir()
        self._actualizar_vacio()
        self.barra_sesiones.actualizar()
        if sin_aplicar:
            copia = respaldar(PROYECTOS, "sin-aplicar")
            log.warning("cambios de proyectos.json sin aplicar (%s); copia en %s", ", ".join(sin_aplicar), copia)
            GLib.idle_add(self._avisar_sin_aplicar, sin_aplicar, copia)

    def _recargar(self, p, datos):
        """Vuelve a armar un proyecto cerrado (y sus tareas) con lo que tiene ahora proyectos.json."""
        sesion = {x.clave: x.a_sesion() for x in [p, *p.tareas]}
        elegido = self.seleccionado() in [p, *p.tareas]
        lugar = self.proyectos.index(p)
        for x in [*p.tareas, p]:
            self._ocultar(x)
        self.proyectos.remove(p)
        nuevo = self._cargar_proyecto(datos)
        self.proyectos.remove(nuevo)
        self.proyectos.insert(lugar, nuevo)
        for x in [nuevo, *nuevo.tareas]:
            if isinstance(info := sesion.get(x.clave), dict):
                self._restaurar(x, info, abrir=False)
            x.actualizar_git()
        if elegido:
            self.lista.select_row(nuevo.fila)

    def _avisar_sin_aplicar(self, nombres, copia):
        cuales = ", ".join(f"«{n}»" for n in nombres)
        donde = tr(" Guardé el archivo como lo dejaste en {copia}.", copia=copia) if copia else ""
        self.aviso(
            tr("No apliqué lo que cambiaste en proyectos.json"),
            segun(
                len(nombres),
                "{cuales} estaba abierto (o también lo cambiaste en Zonda), así que sigue como lo tiene Zonda.{donde} "
                "Ciérralo y vuelve a hacer el cambio.",
                "{cuales} estaban abiertos (o también lo cambiaste en Zonda), así que sigue como lo tiene Zonda.{donde} "
                "Ciérralo y vuelve a hacer el cambio.",
                cuales=cuales,
                donde=donde,
            ),
        )
        return False

    @staticmethod
    def _mtime(ruta):
        try:
            return ruta.stat().st_mtime
        except OSError:
            return 0

    # --- paneles y teclado ---
    def marcar_panel_activo(self, panel):
        if self.panel_activo and self.panel_activo is not panel:
            try:
                self.panel_activo.caja.get_style_context().remove_class("activo")
            except (AttributeError, TypeError):
                log.debug("el panel activo anterior ya no existe", exc_info=True)
        self.panel_activo = panel
        panel.caja.get_style_context().add_class("activo")

    def _panel_enfocado(self):
        p = self.seleccionado()
        if p and self.panel_activo in p.paneles:
            return self.panel_activo
        return None

    def _atajos(self, win, ev):
        ctrl, shift, alt = primario(), Gdk.ModifierType.SHIFT_MASK, Gdk.ModifierType.MOD1_MASK  # ctrl: Cmd en Mac
        mods = ev.state & (ctrl | shift | alt)
        k = Gdk.keyval_to_lower(ev.keyval)
        panel, proyecto = self._panel_enfocado(), self.seleccionado()
        if ES_MAC:
            if self.notas.tiene_foco() and self.notas.atajo_mac(mods, k):
                return True
            if mods == ctrl and k == Gdk.KEY_q:
                self.win.close()
                return True
            if mods == ctrl and k == Gdk.KEY_m:
                self.win.iconify()
                return True
            if self.notas.tiene_foco() and self.notas.usa_el_editor(mods, k):
                return False
            if (atajo := atajos.en_linux(ev.state, k)) is None:
                return False
            mods, k = atajo
            if mods == ctrl | shift and k == Gdk.KEY_w and not (panel and panel.con_teclado()):
                return False  # ⌘W cierra lo que tienes adelante: escribiendo en otro lado, no una terminal
        if mods == ctrl | shift and k == Gdk.KEY_m:
            self.notas.alternar()
            return True
        if not mods and k == Gdk.KEY_F1:
            self.abrir_manual()
            return True
        if mods == ctrl and k == Gdk.KEY_comma:
            self.abrir_ajustes()
            return True
        if mods & ctrl and k == Gdk.KEY_question:  # el ? lleva Shift en casi todos los teclados
            self.abrir_ajustes("atajos")
            return True
        if mods == ctrl | shift and k == Gdk.KEY_p:
            self.abrir_buscador()
            return True
        if mods == ctrl | shift and k == Gdk.KEY_g and proyecto:
            self.buscar_texto()
            return True
        if self.notas.tiene_foco() and self.notas.atajo(mods, k):
            return True
        if mods == ctrl | shift:
            if k == Gdk.KEY_c and panel and panel.term.has_focus():
                panel.term.copy_clipboard_format(Vte.Format.TEXT)
                return True
            if k == Gdk.KEY_v and panel and panel.term.has_focus():
                panel.term.paste_clipboard()
                return True
            if k == Gdk.KEY_d and proyecto:
                proyecto.mostrar_vista("terminales" if proyecto.vistas.get_visible_child_name() == "cambios" else "cambios")
                return True
            if k == Gdk.KEY_t and proyecto:
                proyecto.agregar_panel("")
                return True
            if k == Gdk.KEY_w and panel:
                proyecto.cerrar_panel(panel)
                return True
            if k == Gdk.KEY_r:
                self.reabrir_panel()
                return True
            if k == Gdk.KEY_n:
                self.dialogo_agregar()
                return True
            if k == Gdk.KEY_b and proyecto:
                self.dialogo_nueva_tarea(proyecto.padre or proyecto)
                return True
            if k in (Gdk.KEY_e, Gdk.KEY_o) and proyecto and proyecto.abierto:
                proyecto.agregar_panel("", "h" if k == Gdk.KEY_e else "v", junto_a=panel)
                return True
            if k == Gdk.KEY_x and proyecto:
                proyecto.alternar_zoom(panel)
                return True
            if k == Gdk.KEY_l:
                self.boton_explorador.set_active(not self.boton_explorador.get_active())
                return True
            if k == Gdk.KEY_s:
                self.siguiente_sesion()
                return True
            if k == Gdk.KEY_a:
                self.adhesivas.alternar()
                return True
            if k == Gdk.KEY_j:
                self.bandeja.alternar()
                return True
            if k == Gdk.KEY_f and proyecto and proyecto.abierto and proyecto.paneles:
                destino = (
                    panel
                    or proyecto.zoom
                    or (proyecto.ultimo_foco if proyecto.ultimo_foco in proyecto.paneles else proyecto.paneles[0])
                )
                destino.abrir_busqueda()
                return True
        if mods == alt and proyecto and k in (Gdk.KEY_Left, Gdk.KEY_Right, Gdk.KEY_Up, Gdk.KEY_Down):
            proyecto.mover_foco(
                {Gdk.KEY_Left: "izquierda", Gdk.KEY_Right: "derecha", Gdk.KEY_Up: "arriba", Gdk.KEY_Down: "abajo"}[k]
            )
            return True
        if mods in (ctrl, ctrl | shift):
            if k in (Gdk.KEY_plus, Gdk.KEY_equal, Gdk.KEY_KP_Add):
                return self._zoom(self.escala * 1.1)
            if k in (Gdk.KEY_minus, Gdk.KEY_underscore, Gdk.KEY_KP_Subtract):
                return self._zoom(self.escala / 1.1)
            if k in (Gdk.KEY_0, Gdk.KEY_KP_0):
                return self._zoom(1.0)
        if mods == ctrl and k in (Gdk.KEY_Page_Up, Gdk.KEY_Page_Down):
            self.mover_seleccion(-1 if k == Gdk.KEY_Page_Up else 1)
            return True
        if mods == ctrl | shift and k in (Gdk.KEY_Page_Up, Gdk.KEY_Page_Down):
            self.mover(proyecto, -1 if k == Gdk.KEY_Page_Up else 1)
            return True
        if mods == alt and Gdk.KEY_1 <= k <= Gdk.KEY_9:
            filas = self.visibles()
            i = k - Gdk.KEY_1
            if i < len(filas):
                self.lista.select_row(filas[i].fila)
            return True
        return False

    def _zoom(self, escala):
        self.escala = max(0.5, min(3.0, escala))
        for p in self.todos():
            for panel in p.paneles:
                panel.term.set_font_scale(self.escala)
        self.sesion_cambiada()
        return True

    def abrir_manual(self):
        """El manual de uso, en PDF, con tu visor de PDF."""
        from zonda import idioma, manual

        if not manual.pdf(idioma.ACTUAL).is_file():
            return self.aviso(
                tr("Falta el manual en PDF"),
                tr("Se arma con herramientas/manual/pdf.py. Mientras, está en:\n{fuente}", fuente=manual.fuente(idioma.ACTUAL)),
            )
        self.abrir_con_el_sistema(manual.pdf(idioma.ACTUAL))

    def abrir_con_el_sistema(self, ruta):
        """Abre un archivo o carpeta con la aplicación que tengas elegida para eso (el visor de PDF, el de archivos…)."""
        try:
            Gtk.show_uri_on_window(self.win, Path(ruta).as_uri(), Gtk.get_current_event_time())
        except GLib.Error as e:
            log.warning("no pude abrir %s", ruta, exc_info=True)
            self.aviso(tr("No se pudo abrir"), f"{ruta}\n\n{e.message}")

    def editar_comandos(self):
        from zonda.ui.comandos import VentanaComandos

        return VentanaComandos(self)

    def editar_pedidos(self):
        from zonda.ui.pedidos import VentanaPedidos

        return VentanaPedidos(self)

    def acerca_de(self):
        from zonda.ui.acerca import VentanaAcerca

        return VentanaAcerca(self)

    def _contar_novedades(self, habia_datos):
        from zonda.ui import novedades

        self.ventana_novedades = novedades.al_abrir(self, habia_datos)
        return False

    def ver_novedades(self):
        from zonda.ui import novedades

        self.ventana_novedades = novedades.todas(self)
        return self.ventana_novedades

    def correr(self, cwd, argv, al_terminar, entrada=None, extra_env=None, solo_stdout=False):
        """Ejecuta git o un agente sin congelar la ventana. al_terminar(ok, salida) se llama al final.
        solo_stdout: la salida es solo lo que imprime en stdout (lo de stderr se agrega solo si falla)."""
        entorno = entorno_sin_preguntas(extra_env)
        banderas = Gio.SubprocessFlags.STDOUT_PIPE | (
            Gio.SubprocessFlags.STDERR_PIPE if solo_stdout else Gio.SubprocessFlags.STDERR_MERGE
        )
        if entrada is not None:
            banderas |= Gio.SubprocessFlags.STDIN_PIPE
        try:
            lanzador = Gio.SubprocessLauncher.new(banderas)
            lanzador.set_cwd(str(cwd))
            lanzador.set_environ([f"{k}={v}" for k, v in entorno.items()])
            proc = lanzador.spawnv(argv)
        except GLib.Error as e:
            mensaje = e.message
            GLib.idle_add(lambda: al_terminar(False, mensaje) and False)
            return

        def fin(p, resultado, *_):
            errores = ""
            try:
                _, salida, errores = p.communicate_utf8_finish(resultado)
            except GLib.Error as e:
                salida = e.message
            ok = p.get_successful()
            if solo_stdout and not ok and errores:
                salida = f"{salida or ''}\n{errores}".strip()
            al_terminar(ok, salida or "")

        proc.communicate_utf8_async(entrada, None, fin)

    def aviso_salida(self, titulo, salida, proyecto=None, comando=None, extra=""):
        """Aviso con lo que dijo git, y la opción de repetirlo en una terminal (ahí sí te puede pedir la clave)."""
        if any(
            s in salida
            for s in (
                "terminal prompts disabled",
                "Authentication failed",
                "could not read Username",
                "Permission denied (publickey",
            )
        ):
            extra = (extra + "\n" if extra else "") + (
                tr(
                    "Git necesita tu usuario/contraseña o tu clave. Hazlo una vez en una terminal y queda guardado "
                    "para las próximas."
                )
            )
        elif "Host key verification failed" in salida:
            extra = (extra + "\n" if extra else "") + (
                tr(
                    "Es la primera vez que te conectas a ese servidor (o cambió su huella). Conéctate una vez desde "
                    "una terminal para aceptarla, y después funciona desde acá."
                )
            )
        d = Gtk.MessageDialog(
            transient_for=self.win, modal=True, message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.NONE, text=titulo
        )
        if extra:
            d.format_secondary_text(extra)
        texto = Gtk.TextView(editable=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=6, top_margin=6)
        texto.get_buffer().set_text(salida.strip()[-4000:] or tr("(sin detalles)"))
        marco = Gtk.ScrolledWindow(
            min_content_height=110, max_content_height=300, min_content_width=520, propagate_natural_height=True
        )
        marco.add(texto)
        d.get_message_area().pack_start(marco, True, True, 0)
        marco.show_all()
        if proyecto and comando:
            d.add_button(tr("Hacerlo en una terminal"), 1)
        d.add_button(tr("Cerrar"), Gtk.ResponseType.CLOSE)
        respuesta = d.run()
        d.destroy()
        if respuesta == 1:
            proyecto.agregar_panel(comando, "v")

    def rama_cambiada(self, p):
        """Después de cambiar de rama: todo lo que muestra la rama o los archivos se actualiza."""
        for selector in (p.selector_rama, p.revisor.selector if p.revisor else None):
            if selector:
                selector.actualizar()
        if p.revisor and p.vistas.get_visible_child_name() == "cambios":
            p.revisor.actualizar()
        if self.explorador.visible and self.explorador.p is p:
            self.explorador.actualizar()
        if p.revisor:
            p.revisor.panel_git.actualizar()
        for panel in p.paneles:
            panel.actualizar_cabecera()

    def refrescar_git(self, p):
        """Después de un commit, push o pull: actualiza el explorador, el historial, los contadores y el resumen de la
        tarea."""
        if self.explorador.visible and self.explorador.p is p:
            self.explorador.actualizar()
        if p.revisor:
            p.revisor.panel_git.actualizar()
        if p.padre:
            p.actualizar_git()
        if p.revisor and p.vistas.get_visible_child_name() == "cambios":
            p.revisor.actualizar_sync()

    def _fetch_automatico(self):
        """Cada 5 minutos, en silencio: así los ↓ de Pull están al día (un fetch por repositorio)."""
        vistos = set()
        for p in self.todos():
            raiz = p.raiz_repo() if p.abierto else None
            if not raiz or not os.path.isdir(raiz) or not git_ok(raiz, "remote"):
                continue
            comun = git_ok(raiz, "rev-parse", "--git-common-dir") or ".git"
            clave = os.path.realpath(os.path.join(raiz, comun))
            if clave in vistos:
                continue
            vistos.add(clave)
            p.git_fetch(lambda ok, p=p: self.refrescar_git(p), silencioso=True)

    def aviso(self, titulo, detalle, mono=False):
        d = Gtk.MessageDialog(
            transient_for=self.padre_dialogos(),
            modal=True,
            message_type=Gtk.MessageType.INFO,
            buttons=Gtk.ButtonsType.OK,
            text=titulo,
        )
        if mono:
            d.format_secondary_markup(f"<tt>{GLib.markup_escape_text(detalle)}</tt>")
        else:
            d.format_secondary_text(detalle)
        d.run()
        d.destroy()

    def poner_opcion(self, clave, valor):
        """☰ → Ajustes. Dejar de guardar las pantallas borra lo que ya estaba guardado (primero pregunta: si dices que no,
        no cambia nada)."""
        if OPCIONES.get(clave) == valor:
            return
        if clave == "guardar_pantallas" and not valor:
            guardadas = list(SCROLL.glob("*.txt"))
            if guardadas and not self.confirmar(
                tr("¿Dejar de guardar lo que muestra cada terminal?"),
                tr(
                    "Se borra lo que ya estaba guardado ({terminals}). Al volver a abrir, las terminales empiezan vacías.",
                    terminals=plural(len(guardadas), "terminal"),
                ),
                tr("Dejar de guardar"),
            ):
                return
            for archivo in guardadas:
                archivo.unlink(missing_ok=True)
        OPCIONES[clave] = valor
        if clave == "proyectos_arriba":
            self.arriba.poner(valor)
        if clave == "costo_hoy":
            self.costo.actualizar()
            self.uso_plan.opcion_cambiada()
        if clave == "imagenes_remotas" and self.notas.rel and not self.notas.editando and self.notas.disco:
            self.notas.render(frac=self.notas.frac)  # la nota abierta, con o sin sus imágenes de internet
        if self.ajustes:
            self.ajustes.aplicar_tema()  # la forma de la lista, elegida en sus tarjetas
        self.sesion_cambiada()

    def abrir_enlace(self, uri, tiempo=None):
        """Abre un enlace que viene de afuera (una nota, la terminal). Las páginas web, los correos y los archivos que
        solo se miran se abren directo; lo demás puede ejecutar un programa, así que primero se pregunta; y el código
        en una URL (javascript:…) no se abre. Devuelve si se abrió."""
        que = enlaces.que_hacer(uri)
        if que == "nada":
            log.warning("enlace con código, no se abre: %.80s", uri)
            return False
        archivo = enlaces.esquema(uri) == "file"
        if que == "preguntar" and not self.confirmar(
            tr("¿Abrir este archivo?") if archivo else tr("¿Abrir este enlace?"),
            tr(
                "{path}\n\nSe abre con el programa que tenga asignado tu sistema para ese tipo de archivo, y eso "
                "puede ejecutar algo (un script, un lanzador). Ábrelo solo si sabes qué es.",
                path=bonita(unquote(urlsplit(uri).path)),
            )
            if archivo
            else tr(
                "{uri}\n\nNo es una página web: se abre con el programa que tenga asignado tu sistema, y eso puede "
                "ejecutar algo. Ábrelo solo si sabes qué es.",
                uri=enlaces.limpiar(uri),
            ),
            tr("Abrir"),
            destructivo=False,
        ):
            return False
        try:
            Gtk.show_uri_on_window(self.win, enlaces.limpiar(uri), tiempo or Gtk.get_current_event_time())
        except GLib.Error as e:
            self.aviso(tr("No se pudo abrir"), f"{uri}\n\n{e.message}")
            return False
        return True

    def confirmar(self, titulo, detalle, accion, destructivo=True):
        d = Gtk.MessageDialog(
            transient_for=self.padre_dialogos(),
            modal=True,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.NONE,
            text=titulo,
        )
        d.format_secondary_text(detalle)
        d.add_button(tr("Cancelar"), Gtk.ResponseType.CANCEL)
        b = d.add_button(accion, Gtk.ResponseType.OK)
        b.get_style_context().add_class("destructive-action" if destructivo else "suggested-action")
        r = d.run()
        d.destroy()
        return r == Gtk.ResponseType.OK

    def _autoarranque(self, activo):
        if activo:
            escribir_autoarranque()
        else:
            AUTOSTART.unlink(missing_ok=True)

    # --- sesión ---
    def estado_sesion(self, recordar=False):
        ventana = {
            "escala": round(self.escala, 3),
            "barra": self.division.get_position(),
            "tema": TEMA["actual"],
            "modo": MODO["actual"],
            "agente": AGENTE["defecto"],
            "maximizada": self.win.is_maximized(),
            "explorador": {"visible": self.explorador.visible, "ancho": self.explorador.ancho()},
            "git": dict(self.git_cambios),
            "notas": self.notas.a_sesion(),
            "adhesivas": {"visible": self.adhesivas.visible},
            "opciones": dict(OPCIONES),
        }
        if not self.win.is_maximized():
            ventana["ancho"], ventana["alto"] = self.win.get_size()
        sel = self.seleccionado()
        elegidos = dict(self.elegidos, **({self.sesion_actual: sel.clave} if sel else {}))
        return {
            "version": 1,
            "ventana": ventana,
            "seleccionado": sel.clave if sel else None,
            "sesiones": sesiones.a_guardar(self.sesiones, self.sesion_actual, elegidos, self.estilos),
            "proyectos": {**self.sesion_sin_cargar, **{p.clave: p.a_sesion(recordar) for p in self.todos()}},
        }

    def sesion_cambiada(self):
        self.ultimo_guardado = None

    def guardar(self, pantallas=False, recordar=False):
        """recordar: ver Panel.a_dict. Al guardar solo y al apagar; si cierras tú, vale lo que hay en ese momento."""
        estado = self.estado_sesion(recordar)
        if estado != self.ultimo_guardado:
            escribir_json(SESION, estado)
            self.ultimo_guardado = estado
        if pantallas:
            for p in self.todos():
                for panel in p.paneles:
                    panel.guardar_pantalla()
            self.ultimo_scroll = time.time()

    def _autoguardar(self):
        if not self.saliendo:
            try:
                self.guardar(pantallas=time.time() - self.ultimo_scroll > 30, recordar=True)
            except Exception:  # un error (disco lleno, un panel raro) apagaba este reloj: no se guardaba más hasta reiniciar
                log.exception("error al guardar la sesión")
        return True

    def _cada_segundo(self):
        if self.saliendo:
            return False
        self.segundos += 1
        try:
            self._revisar_estados()
        except Exception:  # si algo falla, que no se detenga: de este reloj dependen los estados y git
            log.exception("error al revisar los estados")
        return True

    def _revisar_estados(self):
        for p in self.todos():
            cambio = False
            for panel in p.paneles:
                if panel.tipo == "agente":
                    cambio |= panel.leer_evento()
                    panel.leer_contexto()
                    # Los demás no avisan al salir: si ya no corre, deja de figurar como trabajando o esperando
                    if (
                        self.segundos % 5 == 0
                        and panel.agente != "claude"
                        and panel.estado != "inactivo"
                        and not panel.agente_vivo()
                    ):
                        cambio |= panel.poner_estado("inactivo")
                elif panel.pid:
                    anterior = panel.cwd
                    if panel.cwd_actual() != anterior:
                        panel.actualizar_cabecera()
            if cambio:
                p.refrescar_fila()
            if p.padre and p.abierto and self.segundos % 5 == 0:
                p.actualizar_git()
        self.barra_sesiones.actualizar()  # lo que te espera en las otras sesiones (solo se rehace si cambió)
        self.bandeja.actualizar()
        self.arriba.actualizar()  # la rama y lo demás de la barra de íconos, si está a la vista (idem)
        if self.segundos % 5 == 0:
            self.explorador.refrescar_estados()
            sel = self.seleccionado()
            if sel and sel.selector_rama:
                sel.selector_rama.actualizar()  # por si cambiaste de rama en una terminal o lo hizo el agente
            if sel and sel.revisor and sel.abierto and sel.vistas.get_visible_child_name() == "cambios":
                sel.revisor.refresco_suave()
        if self.segundos % 300 == 0:
            self._fetch_automatico()
        self.notas.tic(self.segundos)
        self._sincronizar_proyectos()
        self.adhesivas.tic(self.segundos)

    def salir(self, apagando=False):
        """apagando: lo pide el sistema (se apaga la PC o se cierra la sesión), no tú."""
        if self.saliendo:
            return
        unica.cerrando()
        self.notas.guardar_nota(preguntar=False)
        self.adhesivas.al_salir()
        try:
            self.guardar(pantallas=True, recordar=apagando)
        except Exception:  # sin esto, Zonda no se cerraba y sus terminales quedaban corriendo
            log.exception("no pude guardar la sesión al salir")
        self.saliendo = True
        cerrados = []
        for p in self.todos():
            for panel in p.paneles:
                try:
                    if cerrado := panel.matar():
                        cerrados.append(cerrado)
                except Exception:  # un panel que no se deja cerrar no puede impedir que Zonda se cierre
                    log.exception("no pude cerrar el panel %s al salir", panel.id)
        try:
            rematar_al_salir(cerrados)
        except Exception:
            log.exception("no pude rematar lo que quedó de los paneles")
        self.quit()

    def _al_cerrar_ventana(self, *_):
        trabajando = [p.clave for p in self.todos() if any(x.estado == "trabajando" for x in p.paneles)]
        if trabajando and not self.confirmar(
            tr("Hay agentes trabajando en: ") + ", ".join(trabajando),
            tr("Si cierras ahora se corta lo que está haciendo. Lo demás se guarda."),
            tr("Cerrar igual"),
        ):
            return True
        self.salir()
        return False

    def _abierta_de_nuevo(self, *_):
        """En Mac, abriste Zonda otra vez: la segunda avisa y termina (unica.py), y esta viene al frente."""
        self.win.deiconify()
        self.win.present()
        traer_al_frente()
        self._ir_al_pedido()
        return True

    def _ir_al_pedido(self):
        """Si se abrió tocando el aviso de un proyecto, va a ese. Si ya no está, se queda donde estabas."""
        self._ir_a_la_clave(unica.pedido())

    def _ir_a_la_clave(self, clave):
        p = next((p for p in self.todos() if p.clave == clave), None)
        if p:
            self.ir_a(p)

    def _tocaron_aviso(self, clave, ficha):
        """Tocaste el aviso de un proyecto (Linux). Con la ficha, Zonda se llama a sí misma por D-Bus como la llamaría el
        escritorio: es como GTK 3 la recibe y la usa para poner la ventana adelante (no hay otra forma pública)."""
        bus, ruta = self.get_dbus_connection(), self.get_dbus_object_path()
        if not (ficha and bus and ruta):
            self._abrir_en(clave)
            return
        datos = ("ir-a-proyecto", [GLib.Variant("s", clave)], {"desktop-startup-id": GLib.Variant("s", ficha)})

        def respondio(bus, resultado):
            try:
                bus.call_finish(resultado)
            except GLib.Error:
                log.warning("no pude pasarle el aviso a GTK", exc_info=True)
                self._abrir_en(clave)

        bus.call(
            bus.get_unique_name(),
            ruta,
            "org.freedesktop.Application",
            "ActivateAction",
            GLib.Variant("(sava{sv})", datos),
            None,
            Gio.DBusCallFlags.NONE,
            5_000,
            None,
            respondio,
        )

    def _abrir_en(self, clave):
        """Trae la ventana al frente, en ese proyecto (si todavía está)."""
        self._ir_a_la_clave(clave)
        self.win.deiconify()
        self.win.present()

    def _senal(self, *_):
        self.salir(apagando=True)
        return False

    def _capturar(self):
        import cairo

        a = self.win.get_allocation()
        sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, a.width, a.height)
        self.win.draw(cairo.Context(sup))
        sup.write_to_png(os.environ["ZONDA_CAPTURA"])
        return False
