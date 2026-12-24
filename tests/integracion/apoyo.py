"""Ayudas para los escenarios de interfaz: arrancan Zonda de verdad, la manejan, contestan los diálogos y verifican.

Cada escenario es un programa aparte (GTK necesita su propio proceso). Lo lanza tests/integracion/test_escenarios.py
con una carpeta de datos temporal y agentes falsos en el PATH. Termina con código 0 si todas las verificaciones pasan.
"""

import contextlib
import os
import signal
import sys
import time
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
# ZONDA_SRC: otra copia del paquete (la prueba de la Beta usa una con la marca que deja instalar.sh --beta)
sys.path.insert(0, os.environ.get("ZONDA_SRC") or str(REPO / "src"))

# Nunca tus ajustes de verdad: sin esto, GTK guarda en tu dconf (lo comparten todas tus apps) el tamaño del diálogo de
# archivos y lo que hayas tocado en él
if os.environ.get("GSETTINGS_BACKEND") != "memory":
    sys.exit("Los escenarios corren con GSETTINGS_BACKEND=memory (lo pone test_escenarios.correr)")

from zonda import config  # noqa: E402

config.SCRIPT = REPO / "bin" / "zonda"  # los hooks llaman al lanzador del repo

from zonda.app import Zonda  # noqa: E402
from zonda.ui.gtk import Gdk, GLib, Gtk  # noqa: E402


class Escenario:
    def __init__(self):
        self.app = Zonda()
        self.fallas, self.dialogos = [], []
        self.respuestas = []  # para los MessageDialog, en orden (si no hay: OK, o Cerrar); o una función(diálogo) → respuesta
        self.manejadores = []  # (comienzo del título, función) para los Gtk.Dialog con campos
        self.pendientes = 0
        correr_original = self.app.correr

        def correr(cwd, argv, fin, *a, **k):  # cuenta los comandos en curso para poder esperarlos
            self.pendientes += 1

            def fin2(ok, salida):
                self.pendientes -= 1
                fin(ok, salida)

            correr_original(cwd, argv, fin2, *a, **k)

        self.app.correr = correr

    # --- tiempo ---
    def bombear(self, segundos=0.2):
        fin = time.time() + segundos
        while time.time() < fin:
            while Gtk.events_pending():
                Gtk.main_iteration()
            time.sleep(0.01)

    def esperar(self, condicion, que, tope=20):
        """Espera a que algo pase. Si no pasa a tiempo, es una falla (no se sigue como si nada)."""
        fin = time.time() + tope
        while time.time() < fin:
            if condicion():
                return self.verificar(True, que)
            self.bombear(0.05)
        self.verificar(False, f"a tiempo: {que}")
        return False

    def esperar_git(self, tope=30):
        self.esperar(lambda: self.pendientes == 0, "terminan los comandos de git", tope)
        self.bombear(0.3)

    # --- verificar ---
    def verificar(self, condicion, que, detalle=None):
        print(("  ✔ " if condicion else "  ✘ ") + que + ("" if condicion or detalle is None else f"   → {detalle!r}"), flush=True)
        if not condicion:
            self.fallas.append(que)
        return condicion

    def seccion(self, titulo):
        print(f"\n— {titulo}", flush=True)

    # --- diálogos ---
    def _responder(self):
        for w in Gtk.Window.list_toplevels():
            if not w.get_visible():
                continue
            if isinstance(w, Gtk.MessageDialog):
                self.dialogos.append(w.get_property("text"))
                if self.respuestas:
                    respuesta = self.respuestas.pop(0)
                    if callable(respuesta):
                        respuesta = respuesta(w)
                else:
                    respuesta = Gtk.ResponseType.OK if w.get_widget_for_response(Gtk.ResponseType.OK) else Gtk.ResponseType.CLOSE
                w.response(respuesta)
            elif isinstance(w, Gtk.Dialog) and self.manejadores and (w.get_title() or "").startswith(self.manejadores[0][0]):
                self.manejadores.pop(0)[1](w)
        return True

    def dialogos_desde(self, n):
        return self.dialogos[n:]

    # --- utilidades ---
    @staticmethod
    def widgets(w, tipo):
        out = [w] if isinstance(w, tipo) else []
        if isinstance(w, Gtk.Container):
            hijos = w.get_children()
            for h in reversed(hijos) if isinstance(w, Gtk.Grid) else hijos:  # Gtk.Grid los da al revés
                out += Escenario.widgets(h, tipo)
        return out

    # --- mouse ---
    @staticmethod
    def ventana_bajo(ventana, x, y):
        """La ventana de GDK que recibe un clic en (x, y) de `ventana`: la hija visible de más arriba que tiene ese
        punto, y dentro de ella lo mismo (como hace GDK con un clic de verdad). Un botón tiene una así, encima."""
        for hija in ventana.get_children():  # de la de más arriba a la de más abajo
            if hija.is_visible():
                hx, hy, ancho, alto = hija.get_geometry()
                if hx <= x < hx + ancho and hy <= y < hy + alto:
                    return Escenario.ventana_bajo(hija, x - hx, y - hy)
        return ventana

    def mouse(self, tipo, widget, boton=1, dx=0, dy=0, estado=0):
        """Un evento del mouse en el medio del widget (corrido dx, dy), repartido por GTK como uno de verdad: le llega
        al dueño de la ventana que está debajo del puntero, que puede no ser el widget. Así se prueba que el clic llega,
        y no solo lo que hace. Mientras el botón está apretado, todo le llega a la ventana donde se apretó. estado: las teclas
        apretadas (Ctrl, Shift…), para los clics."""
        ventana, a = Gtk.Widget.get_window(widget), widget.get_allocation()  # el de TextView pide otra cosa
        x, y = (0, 0) if widget.get_has_window() else (a.x, a.y)
        x, y = x + a.width / 2 + dx, y + a.height / 2 + dy
        _, rx, ry = ventana.get_origin()
        if tipo == Gdk.EventType.BUTTON_PRESS:
            self.agarre = self.ventana_bajo(ventana, x, y)
        destino = getattr(self, "agarre", None) or ventana
        _, ox, oy = destino.get_origin()
        ev = Gdk.Event.new(tipo)
        parte = ev.motion if tipo == Gdk.EventType.MOTION_NOTIFY else ev.button
        parte.window, parte.send_event, parte.time = destino, False, Gtk.get_current_event_time()
        parte.x, parte.y = rx + x - ox, ry + y - oy
        parte.x_root, parte.y_root = rx + x, ry + y
        if tipo == Gdk.EventType.MOTION_NOTIFY:
            parte.state = Gdk.ModifierType.BUTTON1_MASK
        else:
            parte.button, parte.state = boton, Gdk.ModifierType(estado)
        ev.set_device(Gdk.Display.get_default().get_default_seat().get_pointer())
        Gtk.main_do_event(ev)
        if tipo == Gdk.EventType.BUTTON_RELEASE:
            self.agarre = None
        self.bombear(0.05)

    def clic(self, widget, boton=1):
        self.mouse(Gdk.EventType.BUTTON_PRESS, widget, boton)
        self.mouse(Gdk.EventType.BUTTON_RELEASE, widget, boton)
        self.bombear(0.2)

    # --- correr ---
    def correr(self, pasos):
        def empezar():
            try:
                pasos(self)
            except Exception:
                traceback.print_exc()
                self.fallas.append("el escenario se cortó con una excepción")
            finally:
                self.app.salir()
            return False

        self.app.connect("activate", lambda *_: (GLib.timeout_add(100, self._responder), GLib.timeout_add(1200, empezar)))
        self.app.run([sys.argv[0]])
        print(f"\n{len(self.fallas)} fallas" + (":\n  - " + "\n  - ".join(self.fallas) if self.fallas else ""), flush=True)
        codigo = 1 if self.fallas else 0
        # broadwayd se cae (y Ubuntu muestra «error interno») si la app se desconecta: se lo cierra antes con
        # SIGKILL, que no deja informe, y se sale sin volver a tocar la pantalla.
        pid = os.environ.get("ZONDA_BROADWAYD_PID")
        if pid:
            sys.stderr.flush()
            with contextlib.suppress(OSError, ValueError):
                os.kill(int(pid), signal.SIGKILL)
            os._exit(codigo)
        return codigo
