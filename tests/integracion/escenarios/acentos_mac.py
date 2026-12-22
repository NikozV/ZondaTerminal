"""Acentos y signos con Option en la terminal de un Mac, con teclas de AppKit: qué bytes le llegan al programa."""

import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402
from teclado_mac import al_frente, apretar  # noqa: E402

from zonda.config import OPCIONES  # noqa: E402
from zonda.ui.gtk import Vte  # noqa: E402

LLEGO = Path(sys.argv[1])
# Un programa que anota lo que recibe, byte por byte, sin que la terminal lo interprete
LECTOR = """
import atexit, os, sys, termios, tty
atexit.register(termios.tcsetattr, 0, termios.TCSANOW, termios.tcgetattr(0))
tty.setraw(0)
with open(sys.argv[1], "ab", 0) as f:
    f.write(b"listo")
    while (b := os.read(0, 64)) != b"q":
        f.write(b)
"""


def pasos(e):
    app = e.app
    app.win.present()
    al_frente()
    if not e.esperar(app.win.is_active, "la ventana está adelante", 5):
        return
    p = app.seleccionado()
    e.esperar(lambda: p.paneles and p.paneles[0].pid, "abre la terminal")
    p.enfocar()
    lector = LLEGO.with_name("lector.py")
    lector.write_text(LECTOR)
    p.paneles[0].term.feed_child(f"'{sys.executable}' '{lector}' '{LLEGO}'\n".encode())
    e.esperar(lambda: LLEGO.exists() and LLEGO.read_bytes() == b"listo", "el programa espera teclas", 10)

    def llega(teclas, esperado, que):
        if not app.win.is_active():
            al_frente()
            e.bombear(0.6)
        antes = LLEGO.stat().st_size
        for t in teclas.split():
            apretar(t)
            e.bombear(0.15)
        e.bombear(0.15)
        bytes_ = LLEGO.read_bytes()[antes:]
        e.verificar(bytes_ == esperado, que, bytes_)

    e.seccion("Option escribe, como en cualquier app de Mac")
    llega("⌥e e", "é".encode(), "⌥e e es é")
    llega("⌥e ⇧a", "Á".encode(), "⌥e ⇧a es Á")
    llega("⌥n n", "ñ".encode(), "⌥n n es ñ")
    llega("⌥u u", "ü".encode(), "⌥u u es ü")
    llega("⇧⌥/", "¿".encode(), "⇧⌥/ es ¿, sin un Esc adelante")
    llega("⌥1", "¡".encode(), "⌥1 es ¡")
    llega("a e", b"ae", "sin Option, todo igual")

    e.seccion("Por palabras, como en Terminal.app")
    llega("⌥←", b"\x1bb", "⌥← es Esc b")
    llega("⌥→", b"\x1bf", "⌥→ es Esc f")
    llega("⌥Borrar", b"\x1b\x7f", "⌥Borrar es Esc y borrar")
    llega("⌥Suprimir", b"\x1bd", "⌥Suprimir es Esc d")
    llega("← ⌃a", b"\x1b[D\x01", "sin Option, todo igual")

    e.seccion("Con «Option como Meta»")
    app.poner_opcion("option_meta", True)
    e.verificar(OPCIONES["option_meta"], "se prende en Ajustes")
    llega("⌥b", b"\x1bb", "⌥b es Esc b")
    llega("⇧⌥/", b"\x1b?", "⇧⌥/ es Esc ?")
    llega("⌥e e", b"\x1bee", "⌥e es Esc e, y no espera otra letra")
    app.poner_opcion("option_meta", False)
    llega("⌥n n", "ñ".encode(), "al apagarlo, vuelven los acentos")
    term = p.paneles[0].term
    term.feed_child(b"q")
    e.bombear(0.8)  # que el programa la lea sola y se cierre

    e.seccion("Y en zsh hacen eso de verdad")
    term.feed_child(b"PS1='%% ' zsh -f\n")
    e.bombear(1)

    def en_zsh(antes, teclas, esperado, que):
        """Escribe una línea, aprieta las teclas y mira cómo quedó al darle Enter."""
        term.feed_child(f"echo {antes}".encode())
        e.bombear(0.3)
        for t in teclas.split():
            apretar(t)
            e.bombear(0.15)
        apretar("Enter")
        e.bombear(0.4)
        lineas = (term.get_text_format(Vte.Format.TEXT) or "").rstrip().splitlines()
        e.verificar(esperado in lineas[-3:], que, lineas[-3:])

    en_zsh("uno dos", "⌥← x", "uno xdos", "⌥← salta a la palabra anterior")
    en_zsh("uno dos", "⌥← ⌥← ⌥→ x", "uno xdos", "⌥→ salta a la siguiente (zsh va a donde empieza)")
    en_zsh("uno dos", "⌥Borrar x", "uno x", "⌥Borrar borra la anterior")
    en_zsh("uno dos", "⌥← ⌥Suprimir x", "uno x", "⌥Suprimir borra la que sigue")
    en_zsh("a", "⌥n n ⌥e u", "añú", "y los acentos se escriben")
    term.feed_child(b"exit\n")


sys.exit(Escenario().correr(pasos))
