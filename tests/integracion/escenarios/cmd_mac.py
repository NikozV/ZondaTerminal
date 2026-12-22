"""Las teclas con Cmd dentro de la terminal de un Mac, con teclas de AppKit: las que Zonda no usa no le mandan nada al
programa, y las de iTerm (⌘K, ⌘←, ⌘→ y ⌘Borrar) hacen lo suyo en zsh."""

import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402
from teclado_mac import al_frente, apretar  # noqa: E402

from zonda.ui.gtk import Gtk, Vte  # noqa: E402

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


def etiquetas(widget):
    if isinstance(widget, Gtk.Label):
        yield widget.get_text()
    if isinstance(widget, Gtk.Container):
        for hijo in widget.get_children():
            yield from etiquetas(hijo)


def pasos(e):
    app = e.app
    app.win.present()
    al_frente()
    if not e.esperar(app.win.is_active, "la ventana está adelante", 5):
        return
    p = app.seleccionado()
    e.esperar(lambda: p.paneles and p.paneles[0].pid, "abre la terminal")
    p.enfocar()
    term = p.paneles[0].term
    lector = LLEGO.with_name("lector.py")
    lector.write_text(LECTOR)
    term.feed_child(f"'{sys.executable}' '{lector}' '{LLEGO}'\n".encode())
    e.esperar(lambda: LLEGO.exists() and LLEGO.read_bytes() == b"listo", "el programa espera teclas", 10)

    def tecla(atajo):
        if not app.win.is_active():
            al_frente()
            e.bombear(0.6)
        apretar(atajo)
        e.bombear(0.2)

    def llega(atajo, esperado, que):
        antes = LLEGO.stat().st_size
        tecla(atajo)
        bytes_ = LLEGO.read_bytes()[antes:]
        e.verificar(bytes_ == esperado, que, bytes_)

    e.seccion("Las que Zonda no usa no llegan")
    for atajo in ("⌘s", "⌘a", "⌘r", "⌘↑", "⌘↓", "⇧⌘←", "⌘Enter", "⌘Suprimir", "⌃⌘f"):
        llega(atajo, b"", f"{atajo} no manda nada")

    e.seccion("Las de iTerm")
    llega("⌘←", b"\x01", "⌘← es Ctrl+A")
    llega("⌘→", b"\x05", "⌘→ es Ctrl+E")
    llega("⌘Borrar", b"\x15", "⌘Borrar es Ctrl+U")
    llega("⌘k", b"\x0c", "⌘K es Ctrl+L")
    llega("a", b"a", "sin Cmd, todo igual")
    term.feed_child(b"q")
    e.bombear(0.8)  # que el programa la lea sola y se cierre

    def texto():
        return (term.get_text_format(Vte.Format.TEXT) or "").strip()

    def arriba():
        """Cuántas líneas quedaron arriba, fuera de la vista."""
        a = term.get_vadjustment()
        return int(a.get_upper() - a.get_lower() - a.get_page_size())

    def escribir(t, espera=0.3):
        term.feed_child(t.encode())
        e.bombear(espera)

    e.seccion("Y en zsh hacen eso de verdad")
    escribir("PS1='%% ' zsh -f\n", 1)

    def en_zsh(antes, atajos, despues, esperado, que):
        escribir(antes)
        for atajo in atajos.split():
            tecla(atajo)
        escribir(despues + "\n", 0.4)
        lineas = texto().splitlines()
        e.verificar(esperado in lineas[-3:], que, lineas[-3:])

    en_zsh("uno dos", "⌘←", "echo x", "xuno dos", "⌘← va al principio de la línea")
    en_zsh("echo uno dos", "⌘← ⌘→", "x", "uno dosx", "⌘→ va al final")
    en_zsh("basura", "⌘Borrar", "echo limpia", "limpia", "⌘Borrar borra hasta el principio")

    e.seccion("⌘K limpia la terminal")
    escribir("seq 300\n", 0.6)
    escribir("echo a-med")
    e.verificar(arriba() > 100, "hay mucho para limpiar", arriba())
    tecla("⌘k")
    e.bombear(0.4)
    e.verificar(texto() == "% echo a-med", "queda solo lo que estabas escribiendo", texto()[-200:])
    e.verificar(arriba() == 0, "y nada arriba", arriba())
    escribir("ias\n", 0.4)
    e.verificar("a-medias" in texto().splitlines(), "se puede seguir escribiendo", texto()[-200:])

    escribir("seq 300; sleep 3; echo listo-$((1+1))\n", 0.8)
    tecla("⌘k")
    e.verificar(texto() == "" and arriba() == 0, "con un programa que solo imprime, también", (texto()[-200:], arriba()))
    e.esperar(lambda: "listo-2" in texto(), "que sigue como si nada", 6)
    e.verificar("^L" not in texto(), "y no recibe nada", texto()[-200:])

    escribir("echo antes-del-agente; claude\n", 1.2)
    tecla("⌘k")
    e.verificar("antes-del-agente" in texto().splitlines(), "con un agente no toca su pantalla", texto()[-200:])
    escribir("\x04", 0.4)
    escribir("exit\n")

    e.seccion("Están en la lista de atajos")
    tecla("⌘,")
    e.bombear(0.8)
    ventanas = [w for w in Gtk.Window.list_toplevels() if w is not app.win and w.get_visible() and w.get_title()]
    textos = {t for w in ventanas for t in etiquetas(w)}
    e.verificar({"⌘K", "Limpiar la terminal", "⌘Borrar"} <= textos, "⌘K y ⌘Borrar, en Ajustes → Atajos", len(textos))


sys.exit(Escenario().correr(pasos))
