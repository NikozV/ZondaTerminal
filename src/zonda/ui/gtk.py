"""El único lugar donde se eligen las versiones de GTK y sus librerías. Los demás módulos importan de acá."""

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("Vte", "2.91")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("PangoCairo", "1.0")
import cairo  # noqa: E402, F401
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, GObject, Gtk, Pango, PangoCairo, Vte  # noqa: E402

try:  # WebKitGTK para ver las notas con formato (si no está, las notas se abren para editar)
    gi.require_version("WebKit2", "4.1")
    from gi.repository import WebKit2  # noqa: E402
except (ValueError, ImportError):
    try:
        gi.require_version("WebKit2", "4.0")
        from gi.repository import WebKit2  # noqa: E402
    except (ValueError, ImportError):
        WebKit2 = None


def primario():
    """La tecla de los atajos de la app: Ctrl en Linux, Cmd en Mac (lo que GTK llama «acelerador primario»)."""
    pantalla = Gdk.Display.get_default()
    if pantalla is None:
        return Gdk.ModifierType.CONTROL_MASK
    return Gdk.Keymap.get_for_display(pantalla).get_modifier_mask(Gdk.ModifierIntent.PRIMARY_ACCELERATOR)


__all__ = ["Gdk", "GdkPixbuf", "Gio", "GLib", "GObject", "Gtk", "Pango", "PangoCairo", "Vte", "WebKit2", "cairo", "primario"]
