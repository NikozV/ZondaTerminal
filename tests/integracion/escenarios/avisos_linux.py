"""En Linux, tocar el aviso de un proyecto trae a Zonda al frente en ese proyecto, aunque esté en otra sesión. Con un
D-Bus propio y un escritorio de mentira: tus avisos no se tocan."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from gi.repository import Gio, GLib  # noqa: E402

BUS = Gio.TestDBus.new(Gio.TestDBusFlags.NONE)
EJECUCION = os.environ.get("XDG_RUNTIME_DIR")
BUS.up()  # antes que la app: así se conecta a este
if EJECUCION:
    os.environ["XDG_RUNTIME_DIR"] = EJECUCION  # up() la borra, y ahí está la pantalla invisible
from apoyo import Escenario  # noqa: E402

from zonda import sistema  # noqa: E402

RUTA = "/org/freedesktop/Notifications"
INTERFAZ = "org.freedesktop.Notifications"
XML = f"""<node><interface name="{INTERFAZ}"><method name="Notify">
<arg type="s" direction="in"/><arg type="u" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/>
<arg type="s" direction="in"/><arg type="as" direction="in"/><arg type="a{{sv}}" direction="in"/><arg type="i" direction="in"/>
<arg type="u" direction="out"/></method></interface></node>"""


class Escritorio:
    def __init__(self):
        self.avisos = []
        opciones = Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION
        self.bus = Gio.DBusConnection.new_for_address_sync(BUS.get_bus_address(), opciones, None, None)
        self.bus.register_object(RUTA, Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0], self._notify, None, None)
        nombre = GLib.Variant("(su)", (INTERFAZ, 4))
        dbus = "org.freedesktop.DBus"
        self.bus.call_sync(dbus, "/org/freedesktop/DBus", dbus, "RequestName", nombre, None, Gio.DBusCallFlags.NONE, -1, None)

    def _notify(self, _bus, _de, _ruta, _interfaz, _metodo, parametros, invocacion):
        self.avisos.append(parametros.unpack())
        invocacion.return_value(GLib.Variant("(u)", (len(self.avisos),)))

    def tocar(self, n, ficha=None):
        """Lo que manda GNOME cuando tocas el aviso n."""
        if ficha:
            self.bus.emit_signal(None, RUTA, INTERFAZ, "ActivationToken", GLib.Variant("(us)", (n, ficha)))
        self.bus.emit_signal(None, RUTA, INTERFAZ, "ActionInvoked", GLib.Variant("(us)", (n, "default")))


def pasos(e):
    app = e.app
    escritorio = Escritorio()
    presentada = []
    presentar = app.win.present
    app.win.present = lambda: presentada.append(app.seleccionado().clave) or presentar()

    e.seccion("El aviso se puede tocar")
    otra = next(p for p in app.proyectos if p.clave == "docs")
    app.sesiones.append("Otra")
    app.mover_a_sesion(otra, "Otra")
    datos = os.environ.pop("ZONDA_DIR")  # con ella los avisos van a un archivo; el D-Bus de acá es de mentira
    try:
        sistema.escuchar_avisos(app._tocaron_aviso)
        sistema.avisar("web", "Claude terminó y te espera", grupo="web", proyecto="web")
        sistema.avisar("docs", "Claude terminó y te espera", grupo="docs", proyecto="docs")
    finally:
        os.environ["ZONDA_DIR"] = datos
    e.esperar(lambda: len(sistema._PROYECTO_DEL_AVISO) == 2, "llegan los dos")
    e.verificar(escritorio.avisos[0][5] == ["default", "Abrir"], "con la acción de tocarlos", escritorio.avisos)

    e.seccion("Tocarlo lleva al proyecto")
    e.verificar(app.sesion_actual == "Principal", "estás en la otra sesión")
    escritorio.tocar(2, "una-ficha_TIME123")
    e.esperar(lambda: presentada == ["docs"], "Zonda viene al frente en ese proyecto")
    e.verificar(app.sesion_actual == "Otra", "y en su sesión", app.sesion_actual)
    escritorio.tocar(1)
    e.esperar(lambda: presentada == ["docs", "web"], "también si el escritorio no da permiso para ponerse adelante")
    app.proyectos.remove(otra)
    escritorio.tocar(2, "otra-ficha")
    e.esperar(lambda: presentada == ["docs", "web", "web"], "si el proyecto ya no está, abre Zonda donde estabas")
    app.proyectos.append(otra)


sys.exit(Escenario().correr(pasos))
