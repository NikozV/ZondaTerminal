"""Reabrir el último panel cerrado: en su lugar, con lo que mostraba o con su conversación."""

import os
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402

from zonda.config import SCROLL  # noqa: E402
from zonda.divisiones import serializar  # noqa: E402
from zonda.ui.gtk import Gdk, Gio, Vte, primario  # noqa: E402

REGISTRO = Path(os.environ["FAKE_OUT"])
SID = "11111111-2222-3333-4444-555555555555"


def pantalla(panel):
    flujo = Gio.MemoryOutputStream.new_resizable()
    panel.term.write_contents_sync(flujo, Vte.WriteFlags.DEFAULT, None)
    flujo.close()
    return flujo.steal_as_bytes().get_data().decode("utf-8", "replace")


def pasos(e):
    app = e.app
    uno, dos = app.proyectos

    def tecla():
        ev = SimpleNamespace(state=primario() | Gdk.ModifierType.SHIFT_MASK, keyval=Gdk.KEY_R)
        e.verificar(app._atajos(app.win, ev), "Ctrl+Shift+R")
        e.bombear(0.3)

    e.esperar(lambda: uno.paneles and uno.paneles[0].pid, "abre una terminal")
    a = uno.paneles[0]
    e.verificar(not app.se_puede_reabrir(), "al empezar no hay nada para reabrir")
    a._al_abrir_menu(SimpleNamespace(get_active=lambda: True))
    e.verificar(not a.item_reabrir.get_sensitive(), "y el menú lo muestra apagado")
    tecla()
    e.verificar(uno.paneles == [a], "el atajo no hace nada")

    e.seccion("Una terminal vuelve a su lugar, con lo que mostraba")
    b = uno.agregar_panel("", "h", junto_a=a)
    c = uno.agregar_panel("", "v", junto_a=a)
    e.esperar(lambda: b.pid and c.pid, "tres terminales")
    e.bombear(0.8)
    a.term.feed_child(b"cd sub && echo MARCA_$((40+2))\n")
    e.esperar(lambda: "MARCA_42" in pantalla(a), "una mostró algo, en otra carpeta")
    antes, ident, shell = serializar(uno.raiz), a.id, a.pid
    uno.cerrar_panel(a)
    e.verificar(len(uno.paneles) == 2 and not (SCROLL / f"{ident}.txt").exists(), "al cerrarla no queda nada en el disco")
    e.verificar(app.se_puede_reabrir(), "se puede reabrir")
    app.lista.select_row(dos.fila)
    tecla()
    e.verificar(app.seleccionado() is uno, "va a su proyecto")
    vuelta = next((p for p in uno.paneles if p.id == ident), None)
    e.verificar(serializar(uno.raiz) == antes, "queda donde estaba", serializar(uno.raiz))
    e.esperar(lambda: vuelta.pid and vuelta.pid != shell, "con una terminal nueva")
    e.verificar("MARCA_42" in pantalla(vuelta), "muestra lo que había")
    e.esperar(lambda: vuelta.cwd_actual().endswith("/sub"), "y está en la misma carpeta")
    e.verificar((SCROLL / f"{ident}.txt").stat().st_mode & 0o777 == 0o600, "lo guardado es solo para ti")

    e.seccion("Varios, del último al primero")
    uno.cerrar_panel(b)
    uno.cerrar_panel(c)
    tecla()
    tecla()
    e.verificar(serializar(uno.raiz) == antes, "vuelven todos a su lugar", serializar(uno.raiz))

    e.seccion("Un agente vuelve con su conversación")
    agente = uno.agregar_panel("claude", "h")
    e.esperar(lambda: "CLAUDE" in REGISTRO.read_text() if REGISTRO.exists() else False, "arranca claude")
    agente.sesion_agente, agente.transcript = SID, str(REGISTRO)
    uno.cerrar_panel(agente)
    tecla()
    e.esperar(lambda: f"CLAUDE --resume {SID}" in REGISTRO.read_text(), "retoma la suya")
    agente = next(p for p in uno.paneles if p.tipo == "agente")
    uno.cerrar_panel(agente)
    otro = uno.agregar_panel("claude", "h")
    otro.sesion_agente = SID
    cuantos = len(uno.paneles)
    tecla()
    e.verificar(len(uno.paneles) == cuantos, "si ya la retomaste en otro panel, no se abre dos veces")

    e.seccion("El único panel de un proyecto")
    app.lista.select_row(dos.fila)
    e.esperar(lambda: dos.paneles and dos.paneles[0].pid, "otro proyecto, con una terminal")
    ident = dos.paneles[0].id
    dos.cerrar_panel(dos.paneles[0])
    e.verificar(not dos.abierto and "Ctrl+Shift+R" in dos.msg_cerrado.get_text(), "queda cerrado, y dice cómo reabrirlo")
    tecla()
    e.verificar(dos.abierto and [p.id for p in dos.paneles] == [ident], "se abre con ese panel")
    e.esperar(lambda: dos.paneles[0].pid, "y arranca")

    e.seccion("Un proyecto que ya no está")
    dos.cerrar_panel(dos.paneles[0])
    app._sacar(dos)
    e.verificar(not app.se_puede_reabrir(), "no se puede reabrir nada suyo")
    tecla()
    e.verificar(app.proyectos == [uno], "y el atajo no falla")


sys.exit(Escenario().correr(pasos))
