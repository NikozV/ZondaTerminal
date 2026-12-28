"""El scroll con el trackpad en un Mac, con gestos de AppKit: lo que se ve sigue a los dedos en el historial, en un
programa que usa el mouse, en `less` y en la tira de proyectos."""

import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402
from teclado_mac import desplazar, entrar  # noqa: E402

LLEGO = Path(sys.argv[1])
# Un programa que prende un modo de la terminal y anota lo que recibe
LECTOR = """
import atexit, os, sys, termios, tty
atexit.register(termios.tcsetattr, 0, termios.TCSANOW, termios.tcgetattr(0))
tty.setraw(0)
os.write(1, sys.argv[2].encode().decode("unicode_escape").encode())
with open(sys.argv[1], "wb", 0) as f:
    f.write(b"listo")
    while (b := os.read(0, 4096)) != b"q":
        f.write(b)
os.write(1, b"\\x1b[?1000l\\x1b[?1006l\\x1b[?1049l")
"""


def pasos(e):
    p = e.app.seleccionado()
    e.esperar(lambda: p.paneles and p.paneles[0].pid, "abre la terminal")
    e.bombear(1)
    term = p.paneles[0].term
    alto = term.get_char_height()
    lector = LLEGO.with_name("lector.py")
    lector.write_text(LECTOR)

    def gesto(widget, pixeles, veces=10):
        entrar(widget)
        e.bombear(0.1)
        for _ in range(veces):
            desplazar(widget, pixeles)
            e.bombear(0.02)
        e.bombear(0.3)

    def cerca(valor, esperado, margen):
        return abs(valor - esperado) <= margen

    e.seccion("En lo que ya salió")
    term.feed_child(b"seq 3000\n")
    e.bombear(1)
    ajuste = term.get_vadjustment()
    abajo = ajuste.get_value()
    gesto(term, 17)
    subio = abajo - ajuste.get_value()
    e.verificar(cerca(subio, 170 / alto, 0.5), "170 píxeles suben 170 píxeles", f"{subio:.1f} líneas de {alto} px")
    gesto(term, 1)
    subio = abajo - ajuste.get_value()
    e.verificar(cerca(subio, 180 / alto, 0.5), "un gesto lento también cuenta", f"{subio:.1f} líneas")
    gesto(term, -30)
    e.verificar(ajuste.get_value() == abajo, "y para abajo vuelve", ajuste.get_value() - abajo)

    def llega(modo, marca):
        LLEGO.unlink(missing_ok=True)
        term.feed_child(f"'{sys.executable}' '{lector}' '{LLEGO}' '{modo}'\n".encode())
        e.esperar(lambda: LLEGO.exists() and LLEGO.read_bytes() == b"listo", "el programa espera", 10)
        e.bombear(0.3)
        gesto(term, 17, 30)
        bytes_ = LLEGO.read_bytes()
        term.feed_child(b"q")
        e.bombear(0.5)
        return bytes_.count(marca)

    e.seccion("En los programas")
    lineas = 510 / alto
    n = llega(r"\x1b[?1049h\x1b[?1000h\x1b[?1006h", b"\x1b[<64;")
    e.verificar(lineas / 7 <= n <= lineas / 2, "con el mouse (Claude, vim): una vuelta cada pocas líneas", f"{n} en {lineas:.0f}")
    n = llega(r"\x1b[?1049h", b"\x1b[A")
    e.verificar(cerca(n, lineas, 1.5), "sin el mouse (less): una flecha por línea", f"{n} en {lineas:.0f}")

    e.seccion("En la tira de proyectos")
    tira = e.app.arriba.desplazable
    ajuste = tira.get_hadjustment()
    e.verificar(ajuste.get_upper() - ajuste.get_page_size() > 60, "no entran todos", ajuste.get_upper())
    ajuste.set_value(0)
    gesto(tira, -5)
    e.verificar(cerca(ajuste.get_value(), 50, 1), "50 píxeles la corren 50", ajuste.get_value())


sys.exit(Escenario().correr(pasos))
