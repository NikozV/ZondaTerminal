"""El diálogo para elegir una carpeta o un archivo. Uno solo para toda la app, y el de cada sistema: en Mac es el del
Finder, con sus favoritos y su búsqueda; en Linux, el de GTK."""

from zonda.idioma import tr
from zonda.ui.gtk import Gio, Gtk

GUARDADO = "org.gtk.Settings.FileChooser"


def _mostrar_ocultas(d):
    """Muestra las ocultas en este diálogo y devuelve lo que hay que llamar al cerrarlo: el de GTK lo guarda como
    preferencia para todas las apps, y hay que dejarla como estaba."""
    fuente = Gio.SettingsSchemaSource.get_default()
    guardado = Gio.Settings.new(GUARDADO) if fuente and fuente.lookup(GUARDADO, True) else None
    antes = guardado and guardado.get_boolean("show-hidden")
    d.set_show_hidden(True)
    return lambda: guardado and guardado.get_boolean("show-hidden") != antes and guardado.set_boolean("show-hidden", antes)


def _elegir(titulo, ventana, accion, aceptar, desde, filtro=None, ocultas=False):
    d = Gtk.FileChooserNative.new(titulo, ventana, accion, aceptar, tr("Cancelar"))
    d.set_modal(True)
    d.set_create_folders(accion == Gtk.FileChooserAction.SELECT_FOLDER)
    restaurar = _mostrar_ocultas(d) if ocultas else None
    if filtro:
        d.add_filter(filtro)
    if desde:
        d.set_current_folder(str(desde))
    ruta = d.get_filename() if d.run() == Gtk.ResponseType.ACCEPT else None
    d.destroy()
    if restaurar:
        restaurar()
    return ruta


def elegir_carpeta(titulo, ventana, desde=None, ocultas=False):
    """La ruta de la carpeta elegida, o None si cancelas. Con `ocultas` se ven también las que empiezan con un punto."""
    return _elegir(titulo, ventana, Gtk.FileChooserAction.SELECT_FOLDER, tr("Usar esta carpeta"), desde, ocultas=ocultas)


def elegir_imagen(titulo, ventana, desde=None):
    """La ruta de la imagen elegida, o None si cancelas. Solo deja elegir las que Zonda sabe abrir."""
    filtro = Gtk.FileFilter()
    filtro.set_name(tr("Imágenes"))
    filtro.add_pixbuf_formats()
    return _elegir(titulo, ventana, Gtk.FileChooserAction.OPEN, tr("Elegir"), desde, filtro)
