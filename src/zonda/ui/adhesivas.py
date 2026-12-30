"""La columna de notas adhesivas, a la derecha de la ventana: las del proyecto elegido, las generales y, arriba de todo,
las de otros proyectos cuyo recordatorio llegó. Su botón (el papelito amarillo, arriba) la muestra y la oculta."""

import logging
from datetime import datetime, timedelta

from zonda import adhesivas
from zonda.colores import RAMPAS, TEMA, tono_css
from zonda.config import OPCIONES
from zonda.idioma import tr
from zonda.plataforma import teclas
from zonda.sistema import SONIDO_RECORDATORIO, avisar
from zonda.textos import plural
from zonda.ui.gtk import Gdk, GLib, Gtk, Pango
from zonda.ui.zumbido import llamar, zumbar

log = logging.getLogger(__name__)

ANCHO = 250
PRUEBA_SEG = 5  # cuánto espera «Probar un recordatorio»: te da tiempo a minimizar Zonda y ver cómo te avisa
DESHACER_SEG = 8  # cuánto queda a la vista «Nota borrada · Deshacer»
TINTA = "#2b2618"

CSS = (
    """
.columna-adhesivas { border-left: 1px solid alpha(@theme_fg_color, 0.1); }
.titulo-adhesivas { font-size: smaller; font-weight: 600; opacity: 0.75; }
.columna-adhesivas .agregar-adhesiva { padding: 2px 6px; min-height: 0; min-width: 0; }
.cuenta-adhesivas { background: #f0883e; color: #15131c; border-radius: 8px; padding: 0 6px;
                    font-size: smaller; font-weight: 600; }
.adhesiva { border-radius: 3px; padding: 8px 8px 4px 8px; margin: 3px; box-shadow: 0 1px 3px alpha(black, 0.4); }
.adhesiva.vencida { box-shadow: 0 0 0 2px #f0883e; }
/* La tinta va solo en las piezas del papel (las de la clase tinta): el menú del clic derecho y los globos (emojis,
   colores) cuelgan de ellas y heredarían la letra oscura sobre su fondo oscuro. */
.adhesiva textview.tinta, .adhesiva textview.tinta > text { background: transparent; background-color: transparent; }
.adhesiva textview.tinta > text { color: TINTA; caret-color: TINTA; }
.adhesiva textview.tinta > text selection { background-color: alpha(TINTA, 0.25); color: TINTA; }
.adhesiva button.tinta { background: transparent; background-image: none; border: none; box-shadow: none;
                         padding: 2px 4px; min-height: 0; min-width: 0; opacity: 0.65; }
.adhesiva button.tinta:hover, .adhesiva button.tinta:focus { background: alpha(TINTA, 0.12); opacity: 1; }
.adhesiva label.tinta, .adhesiva image.tinta { color: TINTA; text-shadow: none; -gtk-icon-shadow: none; }
.adhesiva label.tinta { font-size: smaller; }
.adhesiva .con-recordatorio { opacity: 1; font-weight: 600; }
"""
    + "".join(f".adhesiva.{nombre} {{ background: {hexa}; }}\n" for nombre, hexa in adhesivas.COLORES.items())
).replace("TINTA", TINTA)


def icono():
    """El papelito amarillo; en un tema de un solo color (Fósforo, Ámbar), el simbólico, que toma el de la letra."""
    return "zonda-adhesiva-symbolic" if TEMA["actual"] in RAMPAS else "zonda-adhesiva"


def _tinta(*widgets):
    """Las piezas del papel, que van con su tinta (ver el CSS)."""
    for w in widgets:
        w.get_style_context().add_class("tinta")
    return widgets[0]


def _boton(nombre_icono, ayuda, al_pulsar):
    imagen = _tinta(Gtk.Image.new_from_icon_name(nombre_icono, 1))
    b = _tinta(Gtk.Button(relief=Gtk.ReliefStyle.NONE, tooltip_text=ayuda, image=imagen))
    b.connect("clicked", al_pulsar)
    return b


class Papel:
    """Una nota: su texto, que se escribe ahí mismo, y al pie la campanita, de quién es, el color y borrarla."""

    def __init__(self, columna, nota, de=None):
        """de: el proyecto del que es, si no se está viendo (un recordatorio de otro, o de uno que ya no está)."""
        self.columna, self.nota = columna, nota
        self.menu = self.globo = None  # que vivan mientras están abiertos
        self.caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.caja.get_style_context().add_class("adhesiva")
        self.caja.get_style_context().add_class(nota.color)
        if de:
            self.caja.pack_start(self._de_quien(de), False, False, 0)
        self.vista = _tinta(Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=False))
        self.vista.set_size_request(-1, 38)  # dos renglones, aunque esté vacía: que se note dónde escribir
        self.buf = self.vista.get_buffer()
        self.buf.set_text(nota.texto)
        self.buf.connect("changed", self._al_escribir)
        self.vista.connect("key-press-event", self._tecla)
        self.caja.pack_start(self.vista, False, False, 0)
        pie = Gtk.Box(spacing=0)
        self.campana = _tinta(Gtk.Button(relief=Gtk.ReliefStyle.NONE, tooltip_text=tr("Recordármelo…")))
        dentro = Gtk.Box(spacing=5)
        dentro.pack_start(_tinta(Gtk.Image.new_from_icon_name("alarm-symbolic", Gtk.IconSize.MENU)), False, False, 0)
        self.hora = _tinta(Gtk.Label())
        dentro.pack_start(self.hora, False, False, 0)
        self.campana.add(dentro)
        self.campana.connect("clicked", lambda *_: self.abrir_recordatorio())
        pie.pack_start(self.campana, False, False, 0)
        self.borrar = _boton("user-trash-symbolic", tr("Borrar la nota"), lambda *_: columna.borrar(nota))
        self.paleta = _boton("preferences-color-symbolic", tr("Cambiar el color"), lambda *_: self.abrir_colores())
        pie.pack_end(self.borrar, False, False, 0)
        pie.pack_end(self.paleta, False, False, 0)
        proyecto = columna.proyecto_elegido()
        self.mover = None
        a_general = columna.es_de_un_proyecto(nota)
        if a_general or proyecto:
            ayuda = (
                tr("Pasarla a General: se ve en todos los proyectos")
                if a_general
                else tr("Pegarla solo en «{proyecto}»", proyecto=proyecto)
            )
            self.mover = _boton("view-pin-symbolic", ayuda, lambda *_: columna.mover(nota))
            pie.pack_end(self.mover, False, False, 0)
        self.caja.pack_start(pie, False, False, 0)
        self.refrescar_hora(datetime.now())

    def _de_quien(self, nombre):
        p = next((p for p in self.columna.app.proyectos if p.nombre == nombre), None)
        etiqueta = _tinta(Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END))
        etiqueta.set_markup(f"<b>{GLib.markup_escape_text(nombre)}</b>")
        if not p:  # ya no está en Zonda: no hay adónde ir
            return etiqueta
        b = _tinta(
            Gtk.Button(relief=Gtk.ReliefStyle.NONE, halign=Gtk.Align.START, tooltip_text=tr("Ir a «{nombre}»", nombre=nombre))
        )
        b.add(etiqueta)
        b.connect("clicked", lambda *_: self.columna.app.ir_a(p))
        return b

    def _al_escribir(self, buf):
        self.nota.texto = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
        self.columna.guardar_pronto()

    def _tecla(self, _vista, ev):
        if ev.keyval == Gdk.KEY_Escape:  # de vuelta a la terminal
            p = self.columna.app.seleccionado()
            if p:
                p.enfocar()
            return True
        return False

    def refrescar_hora(self, ahora):
        cuando = self.nota.cuando
        texto = adhesivas.describir(cuando, ahora) if cuando else ""
        if self.hora.get_text() != texto:
            self.hora.set_text(texto)
        for widget, clase, va in (
            (self.caja, "vencida", self.nota.vencida(ahora)),
            (self.campana, "con-recordatorio", cuando is not None),
        ):
            ctx = widget.get_style_context()
            (ctx.add_class if va else ctx.remove_class)(clase)

    def abrir_recordatorio(self):
        ahora = datetime.now()
        menu = self.menu = Gtk.Menu()
        if self.nota.cuando:
            texto = tr("Listo, ya está") if self.nota.vencida(ahora) else tr("Quitar el recordatorio")
            item = Gtk.MenuItem(label=texto)
            item.connect("activate", lambda *_: self.columna.recordar(self.nota, None))
            menu.append(item)
            menu.append(Gtk.SeparatorMenuItem())
        for texto, cuando in adhesivas.opciones(ahora):
            item = Gtk.MenuItem(label=texto)
            item.connect("activate", lambda _i, c=cuando: self.columna.recordar(self.nota, c))
            menu.append(item)
        otro = Gtk.MenuItem(label=tr("Otro día y hora…"))
        otro.connect("activate", lambda *_: GLib.idle_add(lambda: self.columna.elegir_hora(self.nota) and False))
        menu.append(otro)
        menu.show_all()
        menu.attach_to_widget(self.columna.caja, None)  # y no al papel: el menú heredaría su tinta oscura
        menu.popup_at_widget(self.campana, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)

    def abrir_colores(self):
        pop = self.globo = Gtk.Popover(relative_to=self.paleta, position=Gtk.PositionType.TOP)
        fila = Gtk.Box(spacing=4, margin=6)
        for nombre, hexa in adhesivas.COLORES.items():
            b = Gtk.Button(relief=Gtk.ReliefStyle.NONE, tooltip_text=nombre.capitalize())
            muestra = Gtk.Label()
            muestra.set_markup(f"<span foreground='{tono_css(hexa)}' size='x-large'>■</span>")
            b.add(muestra)
            b.connect("clicked", lambda _b, n=nombre: (pop.popdown(), self.poner_color(n)))
            fila.pack_start(b, False, False, 0)
        pop.add(fila)
        fila.show_all()
        pop.popup()

    def poner_color(self, color):
        ctx = self.caja.get_style_context()
        ctx.remove_class(self.nota.color)
        ctx.add_class(color)
        self.nota.color = color
        self.columna.guardar_pronto()


class ColumnaAdhesivas:
    def __init__(self, app, visible):
        self.app, self.visible_al_inicio = app, visible
        self.tablero = adhesivas.Tablero()
        self.papeles = {}  # id de la nota → su Papel, los que se ven
        self.mostrado = None  # con qué se armó la columna: si cambia, se rehace
        self.guardado = self.reloj_deshacer = 0
        self.borrada = None  # (nota, dónde estaba), mientras se puede deshacer
        self.estilo = Gtk.CssProvider()
        # Por encima de los temas (Brisa y los retro pintan todos los botones y textos): el papel es siempre de papel
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), self.estilo, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2
        )
        self.boton = Gtk.ToggleButton(tooltip_text=teclas(tr("Notas adhesivas y recordatorios (Ctrl+Shift+A)")))
        dentro = Gtk.Box(spacing=5)
        self.imagen = Gtk.Image()
        self.cuenta = Gtk.Label(no_show_all=True, valign=Gtk.Align.CENTER)
        self.cuenta.get_style_context().add_class("cuenta-adhesivas")
        dentro.pack_start(self.imagen, False, False, 0)
        dentro.pack_start(self.cuenta, False, False, 0)
        self.boton.add(dentro)
        self.caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, no_show_all=True)
        self.caja.set_size_request(ANCHO, -1)
        self.caja.get_style_context().add_class("columna-adhesivas")
        self.caja.get_style_context().add_class("barra-lateral")  # el mismo fondo que la lista de proyectos
        desplazable = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.contenido = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, margin=6)
        desplazable.add(self.contenido)
        self.barra = Gtk.Box(spacing=6, margin=8, no_show_all=True)
        texto = Gtk.Label(label=tr("Nota borrada"), xalign=0)
        texto.show()
        self.boton_deshacer = Gtk.Button(label=tr("Deshacer"))
        self.boton_deshacer.show()
        self.boton_deshacer.connect("clicked", lambda *_: self.deshacer())
        self.barra.pack_start(texto, True, True, 0)
        self.barra.pack_start(self.boton_deshacer, False, False, 0)
        self.caja.pack_start(desplazable, True, True, 0)
        self.caja.pack_start(self.barra, False, False, 0)
        desplazable.show_all()
        self.boton.connect("toggled", lambda b: self._mostrar_columna(b.get_active()))

    def empezar(self):
        """Con los proyectos ya cargados: la columna, como la dejaste, y el papelito de cada proyecto con notas."""
        self.boton.set_active(self.visible_al_inicio)
        self.revisar()

    # --- mostrar ---
    @property
    def visible(self):
        return self.boton.get_active()

    def alternar(self):
        self.boton.set_active(not self.visible)

    def _mostrar_columna(self, si):
        self.caja.set_visible(si)
        if si:
            self.rehacer()
        elif self.app.win and self.app.seleccionado():
            self.app.seleccionado().enfocar()
        self.app.sesion_cambiada()

    def aplicar_tema(self):
        self.estilo.load_from_data(tono_css(CSS).encode())
        self.imagen.set_from_icon_name(icono(), Gtk.IconSize.BUTTON)

    def proyecto_elegido(self):
        """El nombre del proyecto que estás viendo (el de una tarea es su proyecto), o None."""
        p = self.app.seleccionado()
        return (p.padre or p).nombre if p else None

    def revisar(self):
        """Rehace la columna si cambió lo que tiene que mostrar: el proyecto elegido o la lista de proyectos."""
        if self.mostrado != self._que_mostrar():
            self.rehacer()

    def _que_mostrar(self):
        return self.proyecto_elegido(), tuple(p.nombre for p in self.app.proyectos)

    def rehacer(self):
        """Arma la columna de nuevo, sin sacarte de la nota que estás escribiendo."""
        ahora = datetime.now()
        self.mostrado = self._que_mostrar()
        elegido, nombres = self.mostrado
        self._marcar(ahora)
        # is_focus y no has_focus: también si Zonda no está al frente, para que al volver sigas donde estabas
        escribiendo = next(((i, p.buf.props.cursor_position) for i, p in self.papeles.items() if p.vista.is_focus()), None)
        for hijo in self.contenido.get_children():
            hijo.destroy()
        self.papeles = {}
        if not self.visible:
            return
        if self.tablero.apartado:
            self._aviso(tr("No se pudieron leer tus notas: el archivo quedó aparte, en {name}.", name=self.tablero.apartado.name))
        ajenas = [n for n in self.tablero.vencidas(ahora) if n.proyecto in nombres and n.proyecto != elegido]
        if ajenas:
            self._titulo(tr("De otros proyectos"))
            for n in ajenas:
                self._papel(n, de=n.proyecto)
        if elegido:
            self._titulo(elegido, lambda *_: self.nueva(elegido), tr("Nueva nota en «{elegido}»", elegido=elegido))
            notas = self.tablero.en_proyecto(elegido)
            for n in notas:
                self._papel(n)
            if not notas:
                self._aviso(tr("Lo que no te quieres olvidar de este proyecto."))
        self._titulo("General", lambda *_: self.nueva(None), tr("Nueva nota general: se ve en todos los proyectos"))
        notas = self.tablero.generales(nombres)
        for n in notas:
            self._papel(n, de=n.proyecto)
        if not notas:
            self._aviso(tr("Lo que quieres tener a la vista siempre."))
        self.contenido.show_all()
        if escribiendo and escribiendo[0] in self.papeles:
            self.enfocar(escribiendo[0], escribiendo[1])

    def _titulo(self, texto, al_agregar=None, ayuda=None):
        fila = Gtk.Box(margin_start=4, margin_top=2)
        etiqueta = Gtk.Label(label=texto, xalign=0, ellipsize=Pango.EllipsizeMode.END)
        etiqueta.get_style_context().add_class("titulo-adhesivas")
        fila.pack_start(etiqueta, True, True, 0)
        if al_agregar:
            mas = _boton("list-add-symbolic", ayuda, al_agregar)
            mas.get_style_context().add_class("agregar-adhesiva")
            fila.pack_start(mas, False, False, 0)
        self.contenido.pack_start(fila, False, False, 0)

    def _aviso(self, texto):
        etiqueta = Gtk.Label(label=texto, xalign=0, wrap=True, max_width_chars=26, margin_start=4, margin_bottom=8)
        etiqueta.get_style_context().add_class("dim-label")
        self.contenido.pack_start(etiqueta, False, False, 0)

    def _papel(self, nota, de=None):
        papel = self.papeles[nota.id] = Papel(self, nota, de)
        self.contenido.pack_start(papel.caja, False, False, 0)

    def enfocar(self, ident, posicion=-1):
        papel = self.papeles[ident]
        papel.vista.grab_focus()
        papel.buf.place_cursor(papel.buf.get_iter_at_offset(posicion))

    def _marcar(self, ahora):
        """El número del botón (los recordatorios que llegaron) y el papelito de cada proyecto que tiene notas."""
        vencidas = len(self.tablero.vencidas(ahora))
        self.cuenta.set_text(str(vencidas))
        self.cuenta.set_visible(vencidas > 0)
        for p in self.app.proyectos:
            p.poner_cuenta_notas(sum(1 for n in self.tablero.en_proyecto(p.nombre) if n.texto.strip() or n.cuando))

    # --- qué se hace con ellas ---
    def nueva(self, proyecto):
        nota = self.tablero.crear(proyecto)
        self.rehacer()
        self.enfocar(nota.id)
        return nota

    def es_de_un_proyecto(self, nota):
        """Si está pegada en uno que sigue en Zonda: la de uno que sacaste ya se ve en General."""
        return any(p.nombre == nota.proyecto for p in self.app.proyectos)

    def mover(self, nota):
        """El chinche: de su proyecto a General, o de General al proyecto que estás viendo."""
        nota.proyecto = None if self.es_de_un_proyecto(nota) else self.proyecto_elegido()
        self._cambio()

    def recordar(self, nota, cuando):
        nota.recordar(cuando)
        self._cambio()

    def borrar(self, nota):
        lugar = self.tablero.borrar(nota)
        self.borrada = (nota, lugar) if nota.texto.strip() else None  # una vacía se borra igual, sin ofrecer deshacer
        self._mostrar_deshacer(self.borrada is not None)
        self._cambio()

    def deshacer(self):
        if self.borrada:
            self.tablero.reponer(*self.borrada)
        self.borrada = None
        self._mostrar_deshacer(False)
        self._cambio()

    def _mostrar_deshacer(self, si):
        if self.reloj_deshacer:
            GLib.source_remove(self.reloj_deshacer)
            self.reloj_deshacer = 0
        self.barra.set_visible(si)
        if si:
            self.reloj_deshacer = GLib.timeout_add_seconds(DESHACER_SEG, self._vencio_deshacer)

    def _vencio_deshacer(self):
        self.reloj_deshacer, self.borrada = 0, None
        self.barra.hide()
        return False

    def elegir_hora(self, nota):
        """«Otro día y hora…»: un calendario y la hora."""
        d, grid, error = self.app.dialogo(tr("Recordármelo"), tr("Guardar"))
        antes = nota.cuando if nota.cuando and nota.cuando > datetime.now() else datetime.now() + timedelta(days=1)
        calendario = Gtk.Calendar(year=antes.year, month=antes.month - 1, day=antes.day)
        hora = Gtk.SpinButton.new_with_range(0, 23, 1)
        minuto = Gtk.SpinButton.new_with_range(0, 59, 5)
        for campo, valor in ((hora, antes.hour if nota.cuando else 9), (minuto, antes.minute if nota.cuando else 0)):
            campo.set_value(valor)
            campo.set_activates_default(True)
            campo.connect("output", lambda c: c.set_text(f"{c.get_value_as_int():02}") or True)
            campo.set_orientation(Gtk.Orientation.HORIZONTAL)
        fila = Gtk.Box(spacing=6)
        for w in (hora, Gtk.Label(label=":"), minuto):
            fila.pack_start(w, False, False, 0)
        self.app.filas(grid, [(tr("Día"), calendario), (tr("Hora"), fila)], error)
        d.show_all()
        while d.run() == Gtk.ResponseType.OK:
            ano, mes, dia = calendario.get_date()
            cuando = datetime(ano, mes + 1, dia, hora.get_value_as_int(), minuto.get_value_as_int())
            if cuando > datetime.now():
                self.recordar(nota, cuando)
                break
            error.set_text(tr("Esa hora ya pasó: elige una que esté por venir."))
        d.destroy()

    def _cambio(self):
        self.guardar_pronto()
        self.rehacer()

    # --- guardar y avisar ---
    def guardar_pronto(self):
        """Medio segundo después de lo último que escribiste, y no en cada tecla."""
        if self.guardado:
            GLib.source_remove(self.guardado)
        self.guardado = GLib.timeout_add(500, self.guardar_ya)

    def guardar_ya(self):
        if self.guardado:
            self.guardado = 0
            try:
                self.tablero.guardar()
            except OSError:
                log.exception("no pude guardar las notas adhesivas")
            self._marcar(datetime.now())
        return False

    def al_salir(self):
        if self.guardado:
            GLib.source_remove(self.guardado)
            self.guardar_ya()

    def tic(self, segundos):
        """Cada segundo: los recordatorios que llegaron a su hora (o vencieron con Zonda cerrada) y «hace 5 min»."""
        ahora = datetime.now()
        nuevas = self.tablero.por_avisar(ahora)
        if nuevas:
            self._avisar(nuevas)
            self._cambio()
        else:
            self.revisar()
        if segundos % 20 == 0:
            for papel in self.papeles.values():
                papel.refrescar_hora(ahora)

    def _avisar(self, notas):
        """En el escritorio, con su sonido y su zumbido (☰ → Ajustes → Notas y recordatorios): uno solo, aunque lleguen
        varios juntos."""
        sonido = SONIDO_RECORDATORIO if OPCIONES["sonido_recordatorios"] else None
        if OPCIONES["zumbido_recordatorios"]:
            zumbar(self.app.win)
            llamar(self.app.win)
        if len(notas) > 3:  # volviste después de unos días: un aviso, no una pila
            texto = tr("Tienes {recordatorios} que ya llegaron", recordatorios=plural(len(notas), "recordatorio"))
            return avisar(tr("Recordatorios"), texto, grupo="adhesivas", sonido=sonido)
        for n in notas:
            titulo = tr("Recordatorio · {proyecto}", proyecto=n.proyecto) if n.proyecto else tr("Recordatorio")
            avisar(titulo, n.texto.strip() or tr("Una nota sin texto"), grupo=f"adhesiva:{n.id}", sonido=sonido)
            sonido = None

    def probar(self):
        """☰ → Ajustes → Notas y recordatorios → Probar: uno de mentira, con el sonido y el zumbido como los tengas."""

        def llego():
            self._avisar([adhesivas.Nota(texto=tr("Así te avisa una nota adhesiva"), id="prueba")])
            return GLib.SOURCE_REMOVE

        GLib.timeout_add(PRUEBA_SEG * 1000, llego)
