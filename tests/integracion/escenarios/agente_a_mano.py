"""Un agente abierto a mano en una terminal (escribiendo `claude`) se retoma al reabrir, con su conversación."""

import json
import os
import signal
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402

from zonda import cuentas  # noqa: E402
from zonda.config import SESION, leer_json  # noqa: E402
from zonda.sistema import proceso_al_frente  # noqa: E402
from zonda.ui import panel as panel_py  # noqa: E402

CLAUDE = Path(os.environ["CLAUDE_CONFIG_DIR"])
REGISTRO = Path(os.environ["FAKE_OUT"])
SID, OTRA = "11111111-2222-3333-4444-555555555555", "99999999-2222-3333-4444-555555555555"


def llamadas():
    return [x for x in REGISTRO.read_text().splitlines() if x.startswith("CLAUDE")] if REGISTRO.exists() else []


def pasos(e):
    p = e.app.seleccionado()
    e.esperar(lambda: len(p.paneles) == 1 and p.paneles[0].pid, "abre una terminal")
    panel = p.paneles[0]
    e.bombear(1)
    e.verificar(panel.a_dict()["cmd"] == "", "sin nada corriendo se guarda como terminal")

    e.seccion("Con claude abierto a mano")
    panel.term.feed_child(b"claude\n")
    e.esperar(lambda: len(llamadas()) == 1, "arranca claude")
    pid = proceso_al_frente(panel.term.get_pty().get_fd())
    anotado = CLAUDE / "sessions" / f"{pid}.json"  # lo que Claude Code anota de cada proceso
    anotado.write_text(json.dumps({"pid": pid, "sessionId": OTRA}))
    anotado.write_text(json.dumps({"pid": pid, "sessionId": SID}))  # hiciste /resume: vale la de ahora
    datos = panel.a_dict()
    e.verificar((datos["cmd"], datos["sesion"]) == ("claude", SID), "se guarda como agente, con su conversación", datos)
    e.verificar(datos["id"] == panel.id and panel.tipo == "terminal", "el panel abierto no cambia")
    e.app.guardar()
    guardado = json.loads((Path(os.environ["ZONDA_DIR"]) / "sesion.json").read_text())
    e.verificar(guardado["proyectos"]["uno"]["paneles"][0]["sesion"] == SID, "queda en la sesión guardada")

    e.seccion("Al reabrir")
    p.cerrar()
    p.abrir()
    e.esperar(lambda: len(llamadas()) == 2, "vuelve a abrir claude")
    e.verificar(llamadas()[-1:] == [f"CLAUDE --resume {SID}"], "retoma esa conversación", llamadas())
    e.verificar(p.paneles[0].tipo == "agente", "y ya es un panel de agente")

    e.seccion("Si saliste de claude antes de cerrar")
    p.agregar_panel("")
    terminal = next(x for x in p.paneles if x.tipo == "terminal")
    e.esperar(lambda: terminal.pid, "abre otra terminal")
    e.bombear(1)
    terminal.term.feed_child(b"claude\n")
    e.esperar(lambda: len(llamadas()) == 3, "arranca claude")
    e.verificar(
        (terminal.a_dict()["cmd"], terminal.a_dict()["continuar"]) == ("claude", False),
        "sin saber cuál es, no retoma la del otro panel",
        terminal.a_dict(),
    )
    terminal.term.feed_child(b"\x04")
    e.esperar(lambda: terminal.a_dict()["cmd"] == "", "sigue siendo una terminal")

    e.seccion("Con otra cuenta, como un alias que elige su carpeta")
    trabajo = CLAUDE.parent / "claude-trabajo"
    (trabajo / "sessions").mkdir(parents=True)
    cuentas.guardar([cuentas.armar("Trabajo", "claude", str(trabajo), "trabajo")])
    terminal.term.feed_child(f"CLAUDE_CONFIG_DIR='{trabajo}' claude\n".encode())
    e.esperar(lambda: len(llamadas()) == 4, "arranca claude")
    pid = proceso_al_frente(terminal.term.get_pty().get_fd())
    (trabajo / "sessions" / f"{pid}.json").write_text(json.dumps({"pid": pid, "sessionId": OTRA}))
    datos = terminal.a_dict()
    e.verificar((datos["cuenta"], datos["sesion"]) == ("trabajo", OTRA), "se guarda con esa cuenta y su conversación", datos)

    terminal.term.feed_child(b"\x04")
    e.esperar(lambda: terminal.a_dict()["cmd"] == "", "sales de ese también")

    e.seccion("Al apagar la PC, el agente puede irse antes que Zonda")
    guardado = lambda: next(x for x in leer_json(SESION, {})["proyectos"]["uno"]["paneles"] if x["id"] == terminal.id)  # noqa: E731
    e.app.guardar(recordar=True)
    e.verificar(guardado()["sesion"] == OTRA, "recién ido, todavía se recuerda", guardado())
    e.app.guardar()
    e.verificar(guardado()["cmd"] == "", "si cierras tú, vale lo que hay: una terminal", guardado())
    panel_py.RECUERDA = 0
    e.app.guardar(recordar=True)
    e.verificar(guardado()["cmd"] == "", "y pasados unos segundos también", guardado())
    panel_py.RECUERDA = 10

    e.seccion("Dos agentes iguales abiertos a mano")
    p.agregar_panel("")
    otra = next(x for x in p.paneles if x.tipo == "terminal" and x is not terminal)
    e.esperar(lambda: otra.pid, "abre otra terminal")
    e.bombear(1)
    codex = lambda: [x for x in REGISTRO.read_text().splitlines() if x.startswith("CODEX")]  # noqa: E731
    for n, x in enumerate((terminal, otra), 1):
        x.term.feed_child(b"codex\n")
        e.esperar(lambda n=n: len(codex()) == n, f"arranca codex ({n})")
    datos = [x.a_dict() for x in p.paneles if x.tipo == "terminal"]
    e.verificar([d["cmd"] for d in datos] == ["codex", "codex"], "se guardan los dos", datos)
    e.verificar([d["continuar"] for d in datos] == [True, False], "solo uno retoma la última de la carpeta", datos)

    e.seccion("Se apaga la PC")
    os.kill(proceso_al_frente(terminal.term.get_pty().get_fd()), signal.SIGKILL)
    e.bombear(0.5)
    e.app._senal()
    e.verificar(guardado()["cmd"] == "codex", "el codex que se fue antes igual queda para retomar", guardado())


sys.exit(Escenario().correr(pasos))
