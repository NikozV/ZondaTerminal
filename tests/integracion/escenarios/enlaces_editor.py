"""Seguir los enlaces desde el editor de notas: Ctrl+clic (⌘ en Mac) o Alt+Enter, sin la vista con formato."""

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402

from zonda.ui.gtk import Gdk, Gtk, primario  # noqa: E402

VAULT = Path(sys.argv[1])
RELLENO = "".join(f"Renglón {n} de relleno.\n\n" for n in range(60))
ORIGEN = f"""# Origen

{RELLENO}
Ir a [[Destino]], a [[Destino#Segunda parte|la otra parte]] o al [[Destino#^marca]].

Con [otra forma](Destino.md), a [ningún lado](no-existe.md) y a https://example.com/hola.

De ejemplo: `[[Destino]]`.

```
[[Destino]] en un bloque
```

Una nueva: [[Recién creada]]. Más abajo: [[#Final]]. Mala: [mala](javascript:alert(1)).

{RELLENO}
## Final

Fin.
"""
DESTINO = f"# Destino\n\n{RELLENO}\n## Segunda parte\n\n{RELLENO}\nUn párrafo con marca. ^marca\n\n{RELLENO}"


def pasos(e):
    app, n = e.app, e.app.notas
    (VAULT / "Origen.md").write_text(ORIGEN)
    (VAULT / "Destino.md").write_text(DESTINO)
    n.poner_modo("completo")
    e.esperar(lambda: n.boveda and n.filas and not n.escaneando and "Origen.md" in n.boveda.i.notas, "lee el vault")
    buf, vista = n.texto.get_buffer(), n.texto

    def linea_del_cursor():
        it = buf.get_iter_at_mark(buf.get_insert())
        fin = it.copy()
        if not fin.ends_line():
            fin.forward_to_line_end()
        return buf.get_text(it, fin, True)

    def en_origen():
        n.abrir("Origen.md")
        n.poner_edicion(True)
        quieto()

    def quieto():
        """Hasta que el editor llega a donde estabas en la nota."""
        fin = time.time() + 10
        while n.llevando is not None and time.time() < fin:
            e.bombear(0.05)
        e.bombear(0.3)

    def primer_renglon():
        _, y = vista.window_to_buffer_coords(Gtk.TextWindowType.WIDGET, 0, 0)
        return vista.get_iter_at_location(0, y + 4)[1].get_line()

    def lugar(texto, adentro=3):
        """El iter que está `adentro` letras después de donde empieza ese texto."""
        todo = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True)
        return buf.get_iter_at_offset(todo.index(texto) + adentro)

    def clic(texto, estado=None):
        it = lugar(texto)
        vista.scroll_to_iter(it, 0, True, 0, 0.5)
        e.bombear(0.3)
        r = vista.get_iter_location(it)
        x, y = vista.buffer_to_window_coords(Gtk.TextWindowType.WIDGET, r.x + r.width // 4, r.y + r.height // 2)
        a = vista.get_allocation()
        for tipo in (Gdk.EventType.BUTTON_PRESS, Gdk.EventType.BUTTON_RELEASE):
            e.mouse(tipo, vista, dx=x - a.width / 2, dy=y - a.height / 2, estado=primario() if estado is None else estado)
        e.bombear(0.4)

    def alt_enter():
        tecla = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
        tecla.keyval, tecla.state, tecla.window = (
            Gdk.KEY_Return,
            Gdk.ModifierType.MOD1_MASK,
            vista.get_window(Gtk.TextWindowType.TEXT),
        )
        r = vista.emit("key-press-event", tecla)
        e.bombear(0.4)
        return r

    e.seccion("Ctrl+clic (⌘ en Mac)")
    en_origen()
    clic("[[Destino]], a", 0)
    e.verificar(n.rel == "Origen.md", "un clic solo no abre nada", n.rel)
    e.verificar(linea_del_cursor().startswith("estino]], a"), "pone el cursor", linea_del_cursor()[:30])
    antes = n._frac_editor()
    renglon = primer_renglon()
    clic("[[Destino]], a")
    e.verificar((n.rel, n.editando) == ("Destino.md", True), "abre la nota, en el editor", (n.rel, n.editando))
    n.navegar(-1)
    quieto()
    e.verificar(
        n.rel == "Origen.md" and abs(n._frac_editor() - antes) < 0.05, "atrás vuelve a donde estabas", (antes, n._frac_editor())
    )
    e.verificar(abs(primer_renglon() - renglon) <= 1, "con el mismo renglón arriba", (renglon, primer_renglon()))
    n.abrir("Destino.md")
    n.navegar(-1)
    n.abrir("Destino.md")  # sin darle tiempo a llegar
    n.navegar(-1)
    quieto()
    e.verificar(abs(primer_renglon() - renglon) <= 1, "también si pasas rápido de una a otra", (renglon, primer_renglon()))
    n.abrir("Destino.md")
    n.navegar(-1)
    e.mouse(Gdk.EventType.BUTTON_PRESS, vista, dx=0, dy=0)
    e.verificar(n.llevando is None, "si tocas algo antes, no te mueve la página")
    e.mouse(Gdk.EventType.BUTTON_RELEASE, vista, dx=0, dy=0)
    en_origen()
    clic("[otra forma]")
    e.verificar(n.rel == "Destino.md", "también [texto](nota.md)", n.rel)

    e.seccion("A una parte de la nota")
    en_origen()
    clic("[[Destino#Segunda")
    e.verificar(n.rel == "Destino.md" and linea_del_cursor() == "## Segunda parte", "a un título", linea_del_cursor())
    y = vista.get_iter_location(buf.get_iter_at_mark(buf.get_insert())).y

    def a_la_vista():  # se desliza hasta ahí: con la máquina cargada tarda en llegar
        visto = vista.get_visible_rect()
        return visto.y <= y < visto.y + visto.height

    e.esperar(a_la_vista, "y queda a la vista")
    en_origen()
    clic("[[Destino#^marca")
    e.verificar(linea_del_cursor().endswith("^marca"), "a un bloque", linea_del_cursor())
    en_origen()
    buf.insert(buf.get_end_iter(), "sin guardar todavía")
    clic("[[#Final]]")
    e.verificar(n.rel == "Origen.md" and linea_del_cursor() == "## Final", "a un título de la misma nota", linea_del_cursor())
    n.deshacer()
    fin = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True)
    distinto = next((i for i, (x, y) in enumerate(zip(fin, ORIGEN, strict=False)) if x != y), min(len(fin), len(ORIGEN)))
    e.verificar(fin == ORIGEN, "y se puede seguir deshaciendo", (len(fin), len(ORIGEN), fin[distinto - 20 : distinto + 40]))

    e.seccion("Con la lista de [[ abierta")
    en_origen()
    buf.insert_at_cursor("[[Des")
    e.bombear(0.3)
    e.verificar(n.pop_enlace.get_visible(), "al escribir [[ sale la lista")
    clic("[otra forma]")
    e.verificar(n.rel == "Destino.md" and not n.pop_enlace.get_visible(), "al ir a otra nota se cierra", n.rel)
    en_origen()

    e.seccion("Lo que no es una nota")
    abiertos = []
    original, app.abrir_enlace = app.abrir_enlace, lambda uri, *_: abiertos.append(uri)
    clic("https://example.com/hola")
    e.verificar(abiertos == ["https://example.com/hola"], "una página web va por donde siempre", abiertos)
    clic("[mala](")
    clic("[ningún lado]")
    e.verificar(len(abiertos) == 1 and n.rel == "Origen.md", "un javascript: o una ruta que no existe no abren nada", abiertos)
    app.abrir_enlace = original
    clic("`[[Destino]]`")
    clic("[[Destino]] en un bloque")
    e.verificar(n.rel == "Origen.md", "en el código es un ejemplo", n.rel)
    clic("[[Recién creada]]")
    e.verificar(n.rel == "Recién creada.md" and (VAULT / "Recién creada.md").exists(), "si la nota no existe, la crea", n.rel)

    e.seccion("Alt+Enter")
    en_origen()
    buf.place_cursor(lugar("[[Destino]], a"))
    e.verificar(alt_enter() and n.rel == "Destino.md", "con el cursor en el enlace", n.rel)
    en_origen()
    buf.place_cursor(lugar("[[Destino]], a", len("[[Destino]]")))
    e.verificar(alt_enter() and n.rel == "Destino.md", "o justo después", n.rel)
    en_origen()
    antes = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True)
    buf.place_cursor(lugar("[mala]("))
    e.verificar(alt_enter() and n.rel == "Origen.md", "en un javascript: no abre nada", n.rel)
    despues = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True)
    e.verificar(despues == antes, "y no parte el enlace con un Enter", linea_del_cursor())
    estado = n.lbl_estado.get_text()
    e.verificar(estado == "no abro «javascript:alert(1)»", "avisa que no lo abre", estado)


sys.exit(Escenario().correr(pasos))
