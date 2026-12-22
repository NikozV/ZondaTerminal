"""Al pie de la lista de proyectos: la sesión abierta, con su círculo de color (o su imagen), y arriba de ella una
tarjeta por cada otra sesión donde algo te espera («Trabajo · te espera»: un clic te lleva). Un clic en la sesión
abre el globo para cambiar de sesión, crear otra, editarla o borrarla."""

import math
import uuid

from zonda import config, sesiones
from zonda.archivos import escribir_bytes
from zonda.colores import COLORES_PROYECTO, tono
from zonda.textos import plural
from zonda.ui.gtk import Gdk, GdkPixbuf, GLib, Gtk, Pango, PangoCairo
from zonda.ui.tema import pintar

TAM_IMAGEN = 128  # la copia que se guarda: alcanza para el círculo más grande (el del diálogo)
NOMBRES_COLOR = {hexa: nombre for nombre, hexa in COLORES_PROYECTO}
_imagenes = {}  # archivo → pixbuf (cada imagen nueva tiene otro nombre: no hace falta invalidar)


def carpeta_imagenes():
    return config.DIR / "sesiones"


def cargar_imagen(archivo):
    """La imagen guardada de una sesión, o None si no tiene o no se puede leer."""
    if not archivo or not sesiones.RE_IMAGEN.fullmatch(archivo):
        return None
    if archivo not in _imagenes:
        try:
            _imagenes[archivo] = GdkPixbuf.Pixbuf.new_from_file(str(carpeta_imagenes() / archivo))
        except GLib.Error:
            _imagenes[archivo] = None
    return _imagenes[archivo]


def imagen_cuadrada(ruta):
    """La imagen que elegiste, recortada en cuadrado al centro y achicada. Lanza GLib.Error si no es una imagen."""
    pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(ruta, 4 * TAM_IMAGEN, 4 * TAM_IMAGEN, True)
    pb = pb.apply_embedded_orientation() or pb  # las fotos del teléfono vienen giradas
    lado = min(pb.get_width(), pb.get_height())
    recorte = pb.new_subpixbuf((pb.get_width() - lado) // 2, (pb.get_height() - lado) // 2, lado, lado)
    return recorte.scale_simple(TAM_IMAGEN, TAM_IMAGEN, GdkPixbuf.InterpType.HYPER)


def guardar_imagen(pixbuf):
    """Guarda una copia en la carpeta de Zonda (así no depende de que la original siga ahí) y devuelve su nombre."""
    carpeta = carpeta_imagenes()
    carpeta.mkdir(mode=0o700, parents=True, exist_ok=True)
    archivo = f"{uuid.uuid4().hex}.png"
    _ok, datos = pixbuf.save_to_bufferv("png", [], [])
    escribir_bytes(carpeta / archivo, datos)
    _imagenes[archivo] = pixbuf
    return archivo


def borrar_imagen(archivo):
    if archivo and sesiones.RE_IMAGEN.fullmatch(archivo):
        (carpeta_imagenes() / archivo).unlink(missing_ok=True)
        _imagenes.pop(archivo, None)


def apariencia(app, nombre):
    """(color, imagen) de la sesión."""
    return sesiones.color_de(nombre, app.sesiones, app.estilos), cargar_imagen((app.estilos.get(nombre) or {}).get("imagen"))


class Avatar(Gtk.DrawingArea):
    """El círculo de una sesión: su inicial sobre su color, o su imagen recortada en redondo."""

    def __init__(self, tam):
        super().__init__(valign=Gtk.Align.CENTER, halign=Gtk.Align.CENTER)
        self.tam = tam
        self.set_size_request(tam, tam)
        self.letra, self.color, self.imagen = "", sesiones.COLORES[0], None
        self.connect("draw", self._dibujar)

    def poner(self, nombre, color, imagen=None):
        self.letra, self.color, self.imagen = sesiones.inicial(nombre) if nombre else "", color, imagen
        self.queue_draw()

    def _dibujar(self, _widget, cr):
        t = self.tam
        x, y = (self.get_allocated_width() - t) / 2, (self.get_allocated_height() - t) / 2
        cr.arc(x + t / 2, y + t / 2, t / 2, 0, 2 * math.pi)
        if self.imagen:
            cr.clip()
            cr.translate(x, y)
            cr.scale(t / self.imagen.get_width(), t / self.imagen.get_height())
            Gdk.cairo_set_source_pixbuf(cr, self.imagen, 0, 0)
            cr.paint()
            return False
        fondo = Gdk.RGBA()
        fondo.parse(tono(self.color))
        cr.set_source_rgb(fondo.red, fondo.green, fondo.blue)
        cr.fill()
        if self.letra:
            capa = PangoCairo.create_layout(cr)
            fuente = Pango.FontDescription.from_string("Sans Bold")
            fuente.set_absolute_size(t * 0.5 * Pango.SCALE)
            capa.set_font_description(fuente)
            capa.set_text(self.letra, -1)
            tinta, _logico = capa.get_pixel_extents()
            letra = Gdk.RGBA()
            letra.parse(tono("#15131c"))
            cr.set_source_rgb(letra.red, letra.green, letra.blue)
            cr.move_to(x + t / 2 - tinta.x - tinta.width / 2, y + t / 2 - tinta.y - tinta.height / 2)
            PangoCairo.show_layout(cr, capa)
        return False


def _tenue(widget):
    widget.get_style_context().add_class("dim-label")
    return widget


class BarraSesiones:
    def __init__(self, app):
        self.app = app
        self.mostrado = None  # lo último que se dibujó, para no rehacer la barra cada segundo si nada cambió
        self.globo = None
        self.filas, self.acciones = {}, []  # las del globo abierto (las pruebas las miran)
        self.caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.caja.get_style_context().add_class("barra-sesiones")
        self.otras = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, no_show_all=True)
        self.boton = Gtk.Button(relief=Gtk.ReliefStyle.NONE)
        self.boton.get_style_context().add_class("boton-sesion")
        fila = Gtk.Box(spacing=10)
        self.avatar = Avatar(30)
        # El nombre y, debajo, cuántos proyectos tiene: en una sola línea no entran en el ancho de la lista
        textos = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        self.etiqueta = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END)
        self.etiqueta.get_style_context().add_class("nombre-sesion")
        self.cantidad = _tenue(Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END))
        self.cantidad.get_style_context().add_class("cantidad-sesion")
        textos.pack_start(self.etiqueta, False, False, 0)
        textos.pack_start(self.cantidad, False, False, 0)
        fila.pack_start(self.avatar, False, False, 0)
        fila.pack_start(textos, True, True, 0)
        fila.pack_start(Gtk.Image.new_from_icon_name("pan-down-symbolic", Gtk.IconSize.MENU), False, False, 0)
        self.boton.add(fila)
        self.boton.connect("clicked", lambda *_: self.abrir_menu())
        self.caja.pack_start(self.otras, False, False, 0)
        self.caja.pack_start(self.boton, False, False, 0)
        # Las mismas sesiones como círculos, para el pie de la barra de íconos (☰ → Opciones, ui/arriba.py)
        self.iconos = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)

    def pendientes(self):
        estados = ((self.app.sesion_de(p), p.clave, p.estado()[0]) for p in self.app.todos())
        return sesiones.pendientes(estados, self.app.sesion_actual)

    def cantidad_de(self, nombre):
        return sum(1 for p in self.app.proyectos if p.sesion == nombre)

    def actualizar(self):
        """Rehace la barra si cambió algo: la sesión abierta, sus nombres, colores o imágenes, o lo que te espera."""
        app = self.app
        pendientes = self.pendientes()
        cantidad = self.cantidad_de(app.sesion_actual)
        estilos = tuple(sorted((s, tuple(sorted(e.items()))) for s, e in app.estilos.items()))
        ahora = (app.sesion_actual, tuple(app.sesiones), cantidad, estilos, tuple((s, tuple(v)) for s, v in pendientes.items()))
        if ahora == self.mostrado:
            return
        self.mostrado = ahora
        self.avatar.poner(app.sesion_actual, *apariencia(app, app.sesion_actual))
        self.etiqueta.set_text(app.sesion_actual)
        self.cantidad.set_text(plural(cantidad, "proyecto"))
        self.boton.set_tooltip_text(
            f"Sesión «{app.sesion_actual}»: cada sesión tiene sus proyectos. "
            "Clic para cambiar de sesión, crear otra o editarla (Ctrl+Shift+S pasa a la siguiente)."
        )
        for hijo in self.otras.get_children():
            hijo.destroy()
        for nombre in app.sesiones:  # en el orden de las sesiones
            if pendientes.get(nombre):
                tarjeta = self._tarjeta(nombre, pendientes[nombre])
                self.otras.pack_start(tarjeta, False, False, 0)
                tarjeta.show_all()
        self.otras.set_visible(bool(self.otras.get_children()))
        self._llenar_iconos(pendientes, cantidad)

    def _llenar_iconos(self, pendientes, cantidad):
        """Un círculo por sesión, en su orden: la abierta con un aro (un clic abre el globo de siempre) y las otras con
        un punto si algo te espera ahí (un clic te lleva)."""
        app = self.app
        for hijo in self.iconos.get_children():
            hijo.destroy()
        for nombre in app.sesiones:
            actual = nombre == app.sesion_actual
            boton = Gtk.Button(relief=Gtk.ReliefStyle.NONE, can_focus=False, halign=Gtk.Align.CENTER)
            boton.get_style_context().add_class("sesion-icono")
            boton.nombre = nombre
            capa = Gtk.Overlay()
            avatar = Avatar(26)
            avatar.poner(nombre, *apariencia(app, nombre))
            capa.add(avatar)
            lista = pendientes.get(nombre)
            if actual:
                boton.get_style_context().add_class("actual")
                boton.set_tooltip_text(
                    f"Sesión «{nombre}» · {plural(cantidad, 'proyecto')}. Clic para cambiar de sesión, crear otra o "
                    "editarla (Ctrl+Shift+S pasa a la siguiente)."
                )
                boton.connect("clicked", lambda b: self.abrir_menu(junto_a=b, posicion=Gtk.PositionType.RIGHT))
            else:
                que = f": {sesiones.describir(lista)}" if lista else ""
                boton.set_tooltip_text(f"Sesión «{nombre}»{que}. Clic para ir.")
                boton.connect("clicked", lambda _b, n=nombre: app.cambiar_sesion(n))
            if lista:
                punto = Gtk.Box(halign=Gtk.Align.END, valign=Gtk.Align.START)
                punto.get_style_context().add_class("insignia")
                if any(e == "atencion" for _p, e in lista):
                    punto.get_style_context().add_class("permiso")
                capa.add_overlay(punto)
            boton.add(capa)
            self.iconos.pack_start(boton, False, False, 0)
        self.iconos.show_all()

    def _tarjeta(self, nombre, lista):
        """«Trabajo te espera →»: otra sesión donde un agente terminó (en verde) o pide permiso (en naranja)."""
        permiso = any(e == "atencion" for _p, e in lista)
        boton = Gtk.Button(relief=Gtk.ReliefStyle.NONE)
        boton.get_style_context().add_class("tarjeta-sesion")
        fila = Gtk.Box(spacing=7)
        avatar = Avatar(18)
        avatar.poner(nombre, *apariencia(self.app, nombre))
        cual = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END)
        cual.set_markup(f"<b>{GLib.markup_escape_text(nombre)}</b>")
        que = Gtk.Label(label=sesiones.resumen(lista), xalign=0, ellipsize=Pango.EllipsizeMode.END)
        que.get_style_context().add_class("estado-atencion" if permiso else "estado-listo")
        fila.pack_start(avatar, False, False, 0)
        fila.pack_start(cual, False, False, 0)
        fila.pack_start(que, True, True, 0)
        fila.pack_start(Gtk.Image.new_from_icon_name("go-next-symbolic", Gtk.IconSize.MENU), False, False, 0)
        boton.add(fila)
        boton.set_tooltip_text(f"En «{nombre}»: {sesiones.describir(lista)}. Clic para ir.")
        boton.connect("clicked", lambda *_: self.app.cambiar_sesion(nombre))
        return boton

    def abrir_menu(self, junto_a=None, posicion=Gtk.PositionType.TOP):
        """El globo de la sesión: las sesiones (la abierta marcada) y crear, editar o borrar. Un globo y no un menú:
        se dibuja dentro de la ventana, como el de «Hoy US$». Sale sobre la sesión del pie de la lista, o junto_a otro
        botón (el círculo de la barra de íconos)."""
        app = self.app
        pop = Gtk.Popover(relative_to=junto_a or self.boton, position=posicion)
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, margin=6, width_request=260)
        pendientes = self.pendientes()

        def despues(fn):
            # Primero se cierra el globo y después se hace lo pedido (que puede abrir un diálogo)
            return lambda *_: (pop.popdown(), GLib.idle_add(lambda: fn() and False))

        caja.pack_start(_tenue(Gtk.Label(label="Sesiones", xalign=0, margin_start=8, margin_bottom=2)), False, False, 0)
        self.filas = {}
        for nombre in app.sesiones:
            boton = Gtk.Button(relief=Gtk.ReliefStyle.NONE)
            boton.get_style_context().add_class("fila-sesion")
            fila = Gtk.Box(spacing=10)
            avatar = Avatar(24)
            avatar.poner(nombre, *apariencia(app, nombre))
            fila.pack_start(avatar, False, False, 0)
            fila.pack_start(Gtk.Label(label=nombre, xalign=0, ellipsize=Pango.EllipsizeMode.END), False, False, 0)
            fila.pack_start(_tenue(Gtk.Label(label=plural(self.cantidad_de(nombre), "proyecto"), xalign=0)), True, True, 0)
            if pendientes.get(nombre):
                punto = Gtk.Label(label=f"● {len(pendientes[nombre])}")
                permiso = any(e == "atencion" for _p, e in pendientes[nombre])
                punto.get_style_context().add_class("estado-atencion" if permiso else "estado-listo")
                fila.pack_start(punto, False, False, 0)
            marca = Gtk.Image.new_from_icon_name("object-select-symbolic", Gtk.IconSize.MENU)
            marca.set_opacity(1 if nombre == app.sesion_actual else 0)
            fila.pack_start(marca, False, False, 0)
            boton.add(fila)
            boton.connect("clicked", despues(lambda n=nombre: app.cambiar_sesion(n)))
            caja.pack_start(boton, False, False, 0)
            self.filas[nombre] = boton
        caja.pack_start(Gtk.Separator(margin_top=4, margin_bottom=4), False, False, 0)
        actual = app.sesion_actual
        self.acciones = []
        for texto, fn, activo in (
            ("Nueva sesión…", app.dialogo_sesion, True),
            (f"Editar «{actual}»…", lambda: app.dialogo_sesion(editar=actual), True),
            (f"Borrar «{actual}»…", lambda: app.borrar_sesion(actual), len(app.sesiones) > 1),
        ):
            boton = Gtk.ModelButton(text=texto)
            boton.set_sensitive(activo)
            boton.connect("clicked", despues(fn))
            caja.pack_start(boton, False, False, 0)
            self.acciones.append(boton)
        pop.add(caja)
        caja.show_all()
        pop.popup()
        self.globo = pop
        return pop


class ElegirApariencia:
    """En el diálogo de una sesión: su color (los mismos de los proyectos) y, si quieres, una imagen en lugar de la
    inicial. La imagen se guarda recién al aceptar el diálogo."""

    def __init__(self, ventana, nombre, color, imagen, error):
        self.ventana, self.nombre, self.color, self.imagen, self.error = ventana, nombre, color, imagen, error
        self.cambio_imagen = False
        self.colores = Gtk.Box(spacing=6)
        self.muestras = {}
        for hexa in sesiones.COLORES:
            boton = Gtk.Button(tooltip_text=NOMBRES_COLOR.get(hexa, hexa))
            boton.connect("clicked", lambda _b, h=hexa: self.elegir_color(h))
            self.colores.pack_start(boton, False, False, 0)
            self.muestras[hexa] = boton
        self.caja_imagen = Gtk.Box(spacing=10)
        self.vista = Avatar(44)
        elegir = Gtk.Button(label="Elegir imagen…")
        elegir.connect("clicked", lambda *_: self.elegir_imagen())
        self.quitar = Gtk.Button(label="Quitar")
        self.quitar.connect("clicked", lambda *_: self.poner_imagen(None))
        self.caja_imagen.pack_start(self.vista, False, False, 0)
        self.caja_imagen.pack_start(elegir, False, False, 0)
        self.caja_imagen.pack_start(self.quitar, False, False, 0)
        self._pintar()

    def poner_nombre(self, nombre):
        self.nombre = nombre
        self._pintar()

    def elegir_color(self, hexa):
        self.color = hexa
        self._pintar()

    def poner_imagen(self, imagen):
        self.imagen, self.cambio_imagen = imagen, True
        self._pintar()

    def cargar(self, ruta):
        """La imagen de ese archivo, recortada en redondo. Si no se puede abrir, lo dice abajo del diálogo."""
        try:
            self.poner_imagen(imagen_cuadrada(ruta))
            self.error.set_text("")
        except GLib.Error:
            self.error.set_text("No se pudo abrir esa imagen.")

    def elegir_imagen(self):
        d = Gtk.FileChooserDialog(title="Elegir una imagen para la sesión", transient_for=self.ventana, modal=True)
        d.add_buttons("Cancelar", Gtk.ResponseType.CANCEL, "Elegir", Gtk.ResponseType.ACCEPT)
        filtro = Gtk.FileFilter()
        filtro.set_name("Imágenes")
        filtro.add_pixbuf_formats()
        d.add_filter(filtro)
        fotos = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES)
        if fotos:
            d.set_current_folder(fotos)
        if d.run() == Gtk.ResponseType.ACCEPT and d.get_filename():
            self.cargar(d.get_filename())
        d.destroy()

    def _pintar(self):
        for hexa, boton in self.muestras.items():
            borde = "@theme_fg_color" if hexa == self.color else "transparent"
            pintar(
                boton,
                f"* {{ background: {hexa}; background-image: none; min-width: 24px; min-height: 24px; "
                f"border-radius: 14px; padding: 0; border: 2px solid {borde}; box-shadow: none; }}",
            )
        self.vista.poner(self.nombre, self.color, self.imagen)
        self.quitar.set_sensitive(self.imagen is not None)
