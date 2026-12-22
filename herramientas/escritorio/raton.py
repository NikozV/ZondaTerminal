"""Un mouse y un teclado de verdad para el GNOME aparte de escritorio.sh: pasan por el compositor, como los tuyos.

Usa el escritorio remoto de Mutter (org.gnome.Mutter.RemoteDesktop) del bus de ese GNOME, así que solo anda adentro
de escritorio.sh. Las coordenadas son de la pantalla de 1300×850 (la barra de arriba de GNOME ocupa las primeras).
"""

from gi.repository import Gio, GLib

IZQ, DER = 272, 273  # BTN_LEFT y BTN_RIGHT de Linux


class Raton:
    def __init__(self, bombear):
        """bombear(segundos) deja correr la app entre evento y evento (Escenario.bombear en las pruebas)."""
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        self.bombear = bombear
        escritorio = ("org.gnome.Mutter.RemoteDesktop", "/org/gnome/Mutter/RemoteDesktop", "org.gnome.Mutter.RemoteDesktop")
        self.sesion = self._llamar(*escritorio, "CreateSession")[0]
        self._sesion("Start")
        self.x = self.y = 0
        self.mover(-5000, -5000)  # a la esquina de arriba a la izquierda, para saber dónde está

    def _llamar(self, destino, ruta, interfaz, metodo, args=None):
        return self.bus.call_sync(destino, ruta, interfaz, metodo, args, None, 0, 5000, None).unpack()

    def _sesion(self, metodo, args=None):
        destino, interfaz = "org.gnome.Mutter.RemoteDesktop", "org.gnome.Mutter.RemoteDesktop.Session"
        return self._llamar(destino, self.sesion, interfaz, metodo, args)

    def mover(self, dx, dy):
        self._sesion("NotifyPointerMotionRelative", GLib.Variant("(dd)", (dx, dy)))
        self.bombear(0.02)

    def ir(self, x, y, pasos=12):
        """Lleva el puntero a (x, y) de a poco, como una mano (sirve para arrastrar)."""
        x0, y0 = self.x, self.y
        for i in range(1, pasos + 1):
            nx, ny = round(x0 + (x - x0) * i / pasos), round(y0 + (y - y0) * i / pasos)
            self.mover(nx - self.x, ny - self.y)
            self.x, self.y = nx, ny

    def boton(self, boton, apretado):
        self._sesion("NotifyPointerButton", GLib.Variant("(ib)", (boton, apretado)))
        self.bombear(0.08)

    def clic(self, boton=IZQ):
        self.boton(boton, True)
        self.boton(boton, False)
        self.bombear(0.3)

    def tecla(self, keysym, apretada):
        self._sesion("NotifyKeyboardKeysym", GLib.Variant("(ub)", (keysym, apretada)))
        self.bombear(0.05)

    def foto(self, ruta):
        """Una captura de toda la pantalla de ese GNOME."""
        args = GLib.Variant("(bbs)", (True, False, str(ruta)))
        captura = "org.gnome.Shell.Screenshot"
        self._llamar(captura, "/org/gnome/Shell/Screenshot", captura, "Screenshot", args)
