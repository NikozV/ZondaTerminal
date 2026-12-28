"""Shift+Enter en un agente es otra línea (Ctrl+J), en su panel o abierto a mano; en lo demás sigue siendo Enter."""

import os
import shlex
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402

from zonda.ui.gtk import Gdk  # noqa: E402

CARPETA = Path(sys.argv[1])  # con un «claude» y un «otro» que anotan al lado lo que reciben, byte por byte


def apretar(term, tecla, estado):
    ev = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
    ev.window, ev.send_event, ev.keyval, ev.state = term.get_window(), True, tecla, Gdk.ModifierType(estado)
    mapa = Gdk.Keymap.get_for_display(Gdk.Display.get_default())
    ev.hardware_keycode = mapa.get_entries_for_keyval(tecla)[1][0].keycode
    term.event(ev)


def pasos(e):
    p = e.app.seleccionado()
    e.esperar(lambda: len(p.paneles) == 2 and all(x.pid for x in p.paneles), "abre un agente y una terminal")
    agente, terminal = p.paneles
    e.verificar(
        (agente.tipo, terminal.tipo) == ("agente", "terminal"), "son un agente y una terminal", (agente.tipo, terminal.tipo)
    )

    def llega(panel, programa, estado, esperado, que):
        anotado = CARPETA / f"{programa}.recibe"
        antes = anotado.stat().st_size
        apretar(panel.term, Gdk.KEY_Return, estado)
        e.esperar(lambda: anotado.stat().st_size > antes, f"{que}: llega algo", 5)
        e.bombear(0.2)
        bytes_ = anotado.read_bytes()[antes:]
        e.verificar(bytes_ == esperado, que, bytes_)

    def abrir(programa):
        anotado = CARPETA / f"{programa}.recibe"
        anotado.unlink(missing_ok=True)
        terminal.term.feed_child(f"{shlex.quote(sys.executable)} {shlex.quote(str(CARPETA / programa))}\n".encode())
        e.esperar(lambda: anotado.exists() and anotado.read_bytes() == b"listo", f"«{programa}» espera teclas", 10)

    shift, option = Gdk.ModifierType.SHIFT_MASK, Gdk.ModifierType.MOD1_MASK

    e.seccion("En el panel de un agente")
    anotado = CARPETA / "claude.recibe"
    e.esperar(lambda: anotado.exists() and anotado.read_bytes() == b"listo", "el agente espera teclas", 15)
    llega(agente, "claude", shift, b"\n", "Shift+Enter es otra línea")
    llega(agente, "claude", 0, b"\r", "Enter envía")
    llega(agente, "claude", option, b"\x1b\r", "Alt+Enter, como siempre")
    agente.term.feed_child(b"q")
    e.esperar(agente._volvio_la_terminal, "sales del agente")
    e.verificar(not agente._agente_al_frente(), "y en su panel, Shift+Enter ya es un Enter")

    e.seccion("Abierto a mano en una terminal")
    abrir("claude")
    llega(terminal, "claude", shift, b"\n", "Shift+Enter es otra línea")
    llega(terminal, "claude", 0, b"\r", "Enter envía")
    terminal.term.feed_child(b"q")
    e.bombear(0.5)

    e.seccion("Con otro programa")
    abrir("otro")
    llega(terminal, "otro", shift, b"\r", "Shift+Enter es Enter, como siempre")
    terminal.term.feed_child(b"q")


sys.exit(Escenario().correr(pasos))
