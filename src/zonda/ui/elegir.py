"""El diálogo para elegir una carpeta o un archivo. Uno solo para toda la app, y el de cada sistema: en Mac es el del
Finder, con sus favoritos y su búsqueda; en Linux, el de GTK."""

from zonda.ui.gtk import Gtk


def _elegir(titulo, ventana, accion, aceptar, desde, filtro=None):
    d = Gtk.FileChooserNative.new(titulo, ventana, accion, aceptar, "Cancelar")
    d.set_modal(True)
    d.set_create_folders(accion == Gtk.FileChooserAction.SELECT_FOLDER)
    if filtro:
        d.add_filter(filtro)
    if desde:
        d.set_current_folder(str(desde))
    ruta = d.get_filename() if d.run() == Gtk.ResponseType.ACCEPT else None
    d.destroy()
    return ruta


def elegir_carpeta(titulo, ventana, desde=None):
    """La ruta de la carpeta elegida, o None si cancelas."""
    return _elegir(titulo, ventana, Gtk.FileChooserAction.SELECT_FOLDER, "Usar esta carpeta", desde)


def elegir_imagen(titulo, ventana, desde=None):
    """La ruta de la imagen elegida, o None si cancelas. Solo deja elegir las que Zonda sabe abrir."""
    filtro = Gtk.FileFilter()
    filtro.set_name("Imágenes")
    filtro.add_pixbuf_formats()
    return _elegir(titulo, ventana, Gtk.FileChooserAction.OPEN, "Elegir", desde, filtro)
