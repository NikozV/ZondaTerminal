"""☰ → Ajustes → Apariencia → «Arriba, con barra de íconos»: los proyectos de la sesión abierta pasan a una tira bajo la barra de
título, y lo de la barra de cada proyecto (y las sesiones) a una barra angosta de íconos a la izquierda, como la barra
lateral de Firefox. Se aplica al momento y se puede volver a la lista de siempre sin perder nada.

La lista de la izquierda no se destruye: queda oculta y sigue mandando (orden, filtro por sesión, cuál está elegido).
La tira solo muestra lo mismo de otra forma: a cada ficha se le pasa el contenido de la fila de su proyecto (avatar,
nombre, aviso y spinner), así los avisos se siguen actualizando solos, y al volver se le devuelve a su fila."""

from pathlib import Path

from zonda import cuentas
from zonda.agentes import AGENTES
from zonda.idioma import tr
from zonda.plataforma import ES_MAC, teclas
from zonda.textos import bonita, plural
from zonda.ui.gtk import Gdk, GLib, Gtk

ANCHO_NOMBRE = 24  # en la tira, un nombre larguísimo se corta con «…» para dejar lugar a los demás
PASO_RUEDA = 60  # cuánto corre la tira cada golpe de la rueda del mouse


def mostrar(widget, visible):
    """Muestra u oculta, y que un show_all() de más arriba no lo vuelva a mostrar mientras está oculto."""
    widget.set_no_show_all(not visible)
    widget.set_visible(visible)


def corto(texto, largo=7):
    """Lo que entra debajo de un ícono de la barra: «feature/login» → «login», «proyectos» → «proyec…»."""
    texto = (texto or "").rsplit("/", 1)[-1]
    return texto if len(texto) <= largo else texto[: largo - 1] + "…"


def prestar_globo(pop, junto_a):
    """Abre un globo de la barra del proyecto (oculta en este modo) al costado de un botón de la barra de íconos. Al
    cerrarse vuelve a su botón, para cuando vuelvas a la lista de siempre."""
    dueno, posicion = pop.get_relative_to(), pop.get_position()
    pop.set_relative_to(junto_a)
    pop.set_position(Gtk.PositionType.RIGHT)

    def volver(*_):
        pop.disconnect(ident)
        # Después de que termina de cerrarse, y solo si no lo volviste a abrir mientras tanto
        GLib.idle_add(lambda: pop.get_visible() or (pop.set_relative_to(dueno), pop.set_position(posicion)) and False)

    ident = pop.connect("closed", volver)
    pop.popup()


class ProyectosArriba:
    """La tira de proyectos de arriba y la barra de íconos de la izquierda. Ocultas hasta que eliges la opción."""

    def __init__(self, app):
        self.app = app
        self.activo = False
        self.fichas = {}  # proyecto → su ficha en la tira
        self.firma = None  # los proyectos de la tira, en orden: si no cambian, no se rehace
        self.elegido = None
        self.pedido = 0

        self.tira = Gtk.Box()
        self.tira.get_style_context().add_class("tira-proyectos")
        self.caja_fichas = Gtk.Box()
        self.agregar = Gtk.Button.new_from_icon_name("list-add-symbolic", Gtk.IconSize.BUTTON)
        self.agregar.set_relief(Gtk.ReliefStyle.NONE)
        self.agregar.set_valign(Gtk.Align.CENTER)
        self.agregar.set_can_focus(False)
        self.agregar.set_tooltip_text(teclas(tr("Agregar un proyecto (Ctrl+Shift+N)")))
        self.agregar.get_style_context().add_class("agregar-proyecto")
        self.agregar.connect("clicked", lambda *_: app.dialogo_agregar())
        self.caja_fichas.pack_start(self.agregar, False, False, 4)
        # Cada ficha con su ancho natural (con el viewport de siempre se aplastarían a puros «…»): si no entran, la
        # tira se desplaza
        vista = Gtk.Viewport(hscroll_policy=Gtk.ScrollablePolicy.NATURAL, shadow_type=Gtk.ShadowType.NONE)
        vista.add(self.caja_fichas)
        self.desplazable = Gtk.ScrolledWindow(
            hscrollbar_policy=Gtk.PolicyType.EXTERNAL, vscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True
        )
        self.desplazable.add(vista)
        self.desplazable.connect("scroll-event", self._rueda)
        self.tira.pack_start(self.desplazable, True, True, 0)
        self.tira.show_all()
        mostrar(self.tira, False)

        self.barra = BarraIconos(app)
        mostrar(self.barra.caja, False)
        app.lista.connect("row-selected", lambda *_: self.actualizar())

    # --- prender y apagar ---
    def poner(self, activo):
        """Pasa a la tira con la barra de íconos (True) o vuelve a la lista de siempre (False), al momento."""
        if activo == self.activo:
            return
        self.activo = activo
        mostrar(self.tira, activo)
        mostrar(self.barra.caja, activo)
        mostrar(self.app.division.get_child1(), not activo)  # la lista de la izquierda, con las sesiones al pie
        if activo:
            self.firma = self.elegido = None
            self.actualizar()
        else:
            for p in list(self.fichas):
                self._devolver(p)
            self.firma = self.elegido = None
            for p in self.app.todos():
                mostrar(p.recorte_barra, True)

    def pedir(self):
        """Algo cambió en la lista (orden, sesión, un proyecto que entra o sale): la tira se pone al día antes de que
        se dibuje la ventana."""
        if self.activo and not self.pedido:
            self.pedido = GLib.idle_add(self._pedido, priority=GLib.PRIORITY_HIGH_IDLE)

    def _pedido(self):
        self.pedido = 0
        self.actualizar()
        return False

    # --- la tira ---
    def actualizar(self):
        """Pone la tira y la barra de íconos al día. Barato si nada cambió: lo llama también el reloj de cada segundo."""
        if not self.activo:
            return
        visibles = self.app.visibles()
        firma = tuple(visibles)
        if firma != self.firma:
            self.firma = firma
            for p in list(self.fichas):
                if p not in visibles:
                    self._devolver(p)
            for i, p in enumerate(visibles):
                self.caja_fichas.reorder_child(self.fichas.get(p) or self._tomar(p), i)
            self.caja_fichas.reorder_child(self.agregar, len(visibles))
        for p in self.app.todos():  # los que entraron recién traen su barra a la vista
            if p.recorte_barra.get_visible():
                mostrar(p.recorte_barra, False)
        elegido = self.app.seleccionado()
        if elegido is not self.elegido:
            self.elegido = elegido
            for p, ficha in self.fichas.items():
                (ficha.get_style_context().add_class if p is elegido else ficha.get_style_context().remove_class)("elegido")
            if elegido in self.fichas:
                GLib.idle_add(self._a_la_vista, self.fichas[elegido])
        self.barra.actualizar(elegido)

    def _tomar(self, p):
        """La ficha de un proyecto, como una pestaña: lo de su fila en una sola línea (el nombre, lo que cambió si es una
        tarea, y el aviso en corto) dentro de un botón. La ruta y el aviso entero van en el tooltip."""
        ficha = Gtk.Button(relief=Gtk.ReliefStyle.NONE, can_focus=False)
        ficha.proyecto = p
        ctx = ficha.get_style_context()
        # fila-proyecto: los nombres y avisos toman el mismo estilo que en la lista, en todos los temas
        for clase in ("ficha", "fila-proyecto") + (("ficha-tarea",) if p.padre else ()):
            ctx.add_class(clase)
        if not p.abierto:
            ctx.add_class("cerrado")
        caja = p.caja_fila
        if caja.get_parent():
            caja.get_parent().remove(caja)
        caja.set_valign(Gtk.Align.CENTER)
        ficha.add(caja)
        mostrar(p.lbl_ruta, False)
        p.lbl_nombre.set_max_width_chars(ANCHO_NOMBRE)
        p.punto.set_tooltip_text(None)  # en la tira, un clic en el avatar elige el proyecto (el color, con clic derecho)
        ficha.ayuda = (
            tr("tarea {nombre} · rama {rama} ← {base}", nombre=p.nombre, rama=p.rama, base=p.base) if p.padre else bonita(p.ruta)
        )
        ficha.set_tooltip_text(ficha.ayuda)
        ficha.connect("clicked", lambda *_: self.elegir(p))
        ficha.connect("button-press-event", self._al_apretar)
        self.caja_fichas.pack_start(ficha, False, False, 0)
        ficha.show()
        self.fichas[p] = p.ficha = ficha
        p.poner_nombre_fila()
        p.detalle_ficha.set_visible(bool(p.padre and p.resumen_git))  # una tarea: +6 −1 · 1 commit
        p.aplicar_color()
        p.refrescar_fila()
        return ficha

    def _devolver(self, p):
        """Le devuelve a la fila de la lista lo que estaba en la ficha."""
        ficha = self.fichas.pop(p)
        ficha.remove(p.caja_fila)
        ficha.destroy()
        p.ficha = None
        p.caja_fila.set_valign(Gtk.Align.FILL)
        p.fila.add(p.caja_fila)
        mostrar(p.lbl_ruta, True)
        p.detalle_ficha.hide()
        p.aviso_ficha.hide()
        p.lbl_nombre.set_max_width_chars(-1)
        p.punto.set_tooltip_text(tr("Elegir un color para identificarlo"))
        p.poner_nombre_fila()
        p.aplicar_color()
        p.refrescar_fila()

    def elegir(self, p):
        """Un clic en una ficha: como un clic en su fila (si el Vault ocupa toda la ventana, vuelve a sus terminales)."""
        if self.app.seleccionado() is not p:
            self.app.lista.select_row(p.fila)
        elif self.app.notas.modo == "completo":
            self.app.notas.poner_modo("oculto")

    @staticmethod
    def _al_apretar(ficha, ev):
        if ev.type == Gdk.EventType.BUTTON_PRESS and ev.button == Gdk.BUTTON_SECONDARY:
            ficha.proyecto.mostrar_menu(ev)  # el mismo menú del clic derecho que en la lista
            return True
        return False

    def _rueda(self, _w, ev):
        """La rueda del mouse (para arriba o para abajo) corre la tira de costado."""
        ajuste = self.desplazable.get_hadjustment()
        hay, dx, dy = ev.get_scroll_deltas()
        if hay:
            paso = (dx + dy) * (1 if ES_MAC else PASO_RUEDA / 2)  # en Mac ya vienen en píxeles
        else:
            _, direccion = ev.get_scroll_direction()
            paso = {
                Gdk.ScrollDirection.UP: -PASO_RUEDA,
                Gdk.ScrollDirection.LEFT: -PASO_RUEDA,
                Gdk.ScrollDirection.DOWN: PASO_RUEDA,
                Gdk.ScrollDirection.RIGHT: PASO_RUEDA,
            }.get(direccion, 0)
        tope = ajuste.get_upper() - ajuste.get_page_size()
        ajuste.set_value(max(0, min(tope, ajuste.get_value() + paso)))
        return True

    def _a_la_vista(self, ficha):
        """Si elegiste un proyecto que quedó fuera de la tira (con Ctrl+RePág, por ejemplo), la corre hasta él."""
        a = ficha.get_allocation()
        ajuste = self.desplazable.get_hadjustment()
        if a.width > 1:
            if a.x < ajuste.get_value():
                ajuste.set_value(a.x)
            elif a.x + a.width > ajuste.get_value() + ajuste.get_page_size():
                ajuste.set_value(a.x + a.width - ajuste.get_page_size())
        return False


class BarraIconos:
    """La barra angosta de la izquierda: lo de la barra del proyecto elegido, con íconos sueltos, y al pie las
    sesiones. Cada botón actúa sobre el proyecto elegido."""

    def __init__(self, app):
        self.app = app
        self.firma = None
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        b = self._boton
        self.terminales = b(
            teclas(tr("Terminales (Ctrl+Shift+D alterna con Cambios)")),
            lambda p, _b: p.mostrar_vista("terminales"),
            "utilities-terminal-symbolic",
        )
        self.cambios = b("", lambda p, _b: p.mostrar_vista("cambios"), "zonda-git-symbolic")
        self.linea_git = self._linea()
        self.rama = b("", lambda p, boton: p.selector_rama.abrir_junto_a(boton), glifo="⎇")
        self.linea_rama = self._linea()
        self.agente = b(
            "",
            lambda p, _b: p.agregar_panel(p.cmd_agente(), "h"),
            glifo="✳",
            menu=lambda p, boton: p._menu_agente(boton, al_costado=True),
        )
        self.terminal = b(
            teclas(tr("Nueva terminal (Ctrl+Shift+T) — sale al lado. Clic derecho: abajo")),
            lambda p, _b: p.agregar_panel("", "h"),
            "tab-new-symbolic",
            menu=self._menu_terminal,
        )
        self.comando = b(
            tr("Comando: un panel que ejecuta algo (ej: npm run dev)"),
            lambda p, boton: prestar_globo(p.pop_comando, boton),
            "media-playback-start-symbolic",
        )
        self.tarea = b(
            teclas(tr("Nueva tarea (Ctrl+Shift+B): un git worktree con su propia rama, su agente y su terminal")),
            lambda p, _b: app.dialogo_nueva_tarea(p),
            "list-add-symbolic",
        )
        self.tarea.get_style_context().add_class("accion")
        arriba = (self.terminales, self.cambios, self.linea_git, self.rama, self.linea_rama, self.agente, self.terminal)
        for w in (*arriba, self.comando, self.tarea):
            caja.pack_start(w, False, False, 0)
        # Al pie, de abajo hacia arriba: las sesiones y lo de menos uso del proyecto
        self.carpeta = b(
            tr("Abrir la carpeta"),
            lambda p, _b: Gtk.show_uri_on_window(app.win, Path(p.ruta).as_uri(), Gtk.get_current_event_time()),
            "folder-open-symbolic",
        )
        self.cerrar = b(
            tr("Cerrar: detiene sus procesos. Al reabrir vuelve todo como estaba."),
            lambda p, _b: p.cerrar(confirmar=True),
            "system-shutdown-symbolic",
        )
        self.fusionar = b("", lambda p, _b: p.fusionar(), "object-select-symbolic")
        self.fusionar.get_style_context().add_class("accion")
        self.quitar = b("", lambda p, _b: app.quitar_proyecto(p), "user-trash-symbolic")  # en una tarea, la borra
        caja.pack_end(app.barra_sesiones.iconos, False, False, 0)
        caja.pack_end(self._linea(), False, False, 0)
        for w in (self.quitar, self.fusionar, self.cerrar, self.carpeta):
            caja.pack_end(w, False, False, 0)
        # Con muchas sesiones y una ventana bajita, la barra se desplaza en vez de cortarse
        self.caja = Gtk.ScrolledWindow(
            hscrollbar_policy=Gtk.PolicyType.NEVER, vscrollbar_policy=Gtk.PolicyType.EXTERNAL, propagate_natural_width=True
        )
        self.caja.get_style_context().add_class("barra-iconos")
        self.caja.add(caja)
        self.caja.show_all()
        self.proyectos = [*arriba, self.comando, self.tarea, self.carpeta, self.cerrar, self.fusionar, self.quitar]

    def _boton(self, ayuda, accion, icono=None, glifo=None, menu=None):
        """Un ícono suelto. accion(proyecto, botón) con el clic; menu(proyecto, botón), si hay, con el clic derecho."""
        boton = Gtk.Button(relief=Gtk.ReliefStyle.NONE, can_focus=False, tooltip_text=ayuda)
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        if icono:
            caja.pack_start(Gtk.Image.new_from_icon_name(icono, Gtk.IconSize.BUTTON), False, False, 0)
        if glifo:
            boton.glifo = Gtk.Label(label=glifo)
            boton.glifo.get_style_context().add_class("glifo")
            caja.pack_start(boton.glifo, False, False, 0)
        # Lo chiquito de abajo: la rama, la cuenta del agente o cuántos comentarios hay
        boton.rotulo = Gtk.Label(no_show_all=True)
        boton.rotulo.get_style_context().add_class("rotulo")
        caja.pack_start(boton.rotulo, False, False, 0)
        boton.add(caja)
        boton.connect("clicked", lambda b: self._con_elegido(accion, b))
        if menu:

            def apretar(b, ev):
                if ev.type == Gdk.EventType.BUTTON_PRESS and ev.button == Gdk.BUTTON_SECONDARY:
                    self._con_elegido(menu, b)
                    return True
                return False

            boton.connect("button-press-event", apretar)
        return boton

    def _con_elegido(self, fn, boton):
        p = self.app.seleccionado()
        if p:
            fn(p, boton)

    @staticmethod
    def _linea():
        linea = Gtk.Box()
        linea.get_style_context().add_class("linea")
        return linea

    @staticmethod
    def _rotular(boton, texto):
        if boton.rotulo.get_text() != texto:
            boton.rotulo.set_text(texto)
        boton.rotulo.set_visible(bool(texto))

    def _menu_terminal(self, p, boton):
        menu = Gtk.Menu()
        for etiqueta, orientacion in ((tr("Terminal al lado   →"), "h"), (tr("Terminal abajo   ↓"), "v")):
            item = Gtk.MenuItem(label=etiqueta)
            item.connect("activate", lambda _i, o=orientacion: p.agregar_panel("", o))
            menu.append(item)
        menu.show_all()
        menu.attach_to_widget(boton, None)
        menu.popup_at_widget(boton, Gdk.Gravity.NORTH_EAST, Gdk.Gravity.NORTH_WEST, None)
        self.menu = menu

    def actualizar(self, p):
        """Lo que se ve según el proyecto elegido (un proyecto con git, uno sin git, una tarea o ninguno)."""
        vista = p.vistas.get_visible_child_name() if p else None
        rama = p.selector_rama.rama if p and p.selector_rama else ""
        firma = (
            p,
            vista,
            rama,
            p and p.agente,
            p and p.cuenta,
            p and len(p.comentarios),
            p and p.abierto,
        )
        if firma == self.firma:
            return
        self.firma = firma
        for w in self.proyectos:
            mostrar(w, bool(p))
        if not p:
            return
        git = bool(p.vistas.get_child_by_name("cambios"))
        for w in (self.terminales, self.cambios, self.linea_git, self.rama, self.linea_rama):
            mostrar(w, git)
        for boton, nombre in ((self.terminales, "terminales"), (self.cambios, "cambios")):
            ctx = boton.get_style_context()
            (ctx.add_class if vista == nombre else ctx.remove_class)("activo")
        n = len(p.comentarios)
        self._rotular(self.cambios, str(n) if n else "")
        self.cambios.set_tooltip_text(
            tr("Cambios: lo que cambió, para revisarlo y commitear")
            + (tr(" ({comentarios} para el agente)", comentarios=plural(n, "comentario")) if n else "")
        )
        self._rotular(self.rama, corto(rama))
        self.rama.set_tooltip_text(
            tr("Rama: {rama}. ", rama=rama)
            + (tr("Una tarea trabaja siempre en su rama.") if p.padre else tr("Clic para cambiar de rama o crear una."))
        )
        self.agente.glifo.set_text(AGENTES[p.agente]["glifo"])
        self._rotular(self.agente, corto(cuentas.corto(p.cuenta, agente=p.agente) or ""))
        self.agente.set_tooltip_text(
            tr(
                "Nuevo panel con {nombre_largo} — sale al lado. Clic derecho: abajo, u otro agente para ",
                nombre_largo=p.nombre_largo(),
            )
            + (tr("esta tarea") if p.padre else tr("este proyecto"))
        )
        mostrar(self.tarea, bool(not p.padre and p.git_top))
        mostrar(self.fusionar, bool(p.padre))
        if p.padre:
            self.fusionar.set_tooltip_text(
                tr("Fusionar en {base}: hace merge de la rama {rama}, en la carpeta principal", base=p.base, rama=p.rama)
            )
            self.quitar.set_tooltip_text(tr("Borrar la tarea: su carpeta (y si quieres, su rama)"))
        else:
            self.quitar.set_tooltip_text(tr("Quitar el proyecto de la lista (la carpeta no se toca)"))
        self.cerrar.set_sensitive(p.abierto)
