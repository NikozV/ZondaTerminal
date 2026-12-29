"""OpenCode: el plugin que le avisa a Zonda (con las API de sus dos versiones), cómo se carga y los pedidos de una vez."""

import json
import os
import shutil
import subprocess
from types import SimpleNamespace

import pytest

from zonda import agentes, opencode
from zonda.ui.panel import Panel

PANEL = "0123456789ab"
SID = "ses_d3d5e8a2affeoD2lk6SKYWBB2d"

# Simula cada versión: rutas, conversaciones, un subagente (hija) y los eventos de otro panel (ajena). Cada paso imprime
# lo último que quedó anotado.
BANCO = """
import fs from "node:fs"
import plugin from "PLUGIN/tui.js"
const archivo = `${process.env.ZONDA_DATOS}/eventos/${process.env.ZONDA_PANE}.json`
const pasos = []
const ver = (que) => {
  let x = null
  try { x = JSON.parse(fs.readFileSync(archivo, "utf8")) } catch {}
  pasos.push([que, x && x.evento, x && x.session_id, x && x.mensaje])
}
const pausa = (ms) => new Promise((r) => setTimeout(r, ms))
const padres = { ses_hija: "ses_mia" }
let ruta = null, ocupada = false, modelos = [], parar
let mandar
if (process.argv[2] === "1") {
  const oyen = {}
  let cerrar
  await plugin.tui({
    route: { get current() { return ruta ? { name: "session", params: { sessionID: ruta } } : { name: "home" } } },
    state: { ready: true, get provider() { return modelos.map((id) => ({ id, models: {} })) }, session: {
      get: (id) => ({ id, parentID: padres[id] }), status: () => ({ type: ocupada ? "busy" : "idle" }),
      permission: () => [], question: () => [],
    } },
    event: { on: (tipo, f) => { (oyen[tipo] ??= []).push(f) } },
    lifecycle: { onDispose: (f) => { cerrar = f } },
  })
  const e = (tipo, properties) => (oyen[tipo] ?? []).forEach((f) => f({ type: tipo, properties }))
  mandar = {
    empieza: (s) => e("session.status", { sessionID: s, status: { type: "busy" } }),
    termina: (s) => { e("session.status", { sessionID: s, status: { type: "idle" } }); e("session.idle", { sessionID: s }) },
    permiso: (s) => e("permission.asked", { id: "per_1", sessionID: s, permission: "bash", patterns: ["rm  -r\\nx"] }),
    contesta: (s) => e("permission.replied", { sessionID: s, requestID: "per_1" }),
    pregunta: (s) => e("question.asked", { id: "que_1", sessionID: s }),
    responde: (s) => e("question.replied", { sessionID: s, requestID: "que_1" }),
  }
  parar = () => cerrar()
} else {
  let oye
  parar = plugin.setup({
    ui: { router: { current: () => (ruta ? { type: "session", sessionID: ruta } : { type: "home" }) } },
    data: {
      location: { model: { list: () => modelos.map((id) => ({ id, providerID: "p" })) } },
      session: { root: (id) => padres[id] ?? id, status: () => (ocupada ? "running" : "idle"), permission: { list: () => [] } },
      listen: (f) => { oye = f; return () => { oye = () => {} } },
    },
  })
  const e = (type, data) => oye({ details: { type, data } })
  mandar = {
    empieza: (s) => e("session.execution.started", { sessionID: s }),
    termina: (s) => e("session.execution.succeeded", { sessionID: s }),
    permiso: (s) => e("permission.asked", { id: "per_1", sessionID: s, action: "bash", resources: ["rm  -r\\nx"] }),
    contesta: (s) => e("permission.replied", { sessionID: s, requestID: "per_1" }),
    pregunta: (s) => e("form.created", { form: { id: "frm_1", sessionID: s } }),
    responde: (s) => e("form.replied", { sessionID: s, id: "frm_1" }),
  }
}
ver("inicio")
modelos = ["gratis"]; await pausa(1100); ver("llegan los primeros modelos")
modelos = ["gratis", "el-tuyo"]; await pausa(1100); ver("y después el tuyo")
await pausa(1200); ver("ya no cambian")
mandar.empieza("ses_ajena"); mandar.permiso("ses_ajena"); ver("ajena"); mandar.contesta("ses_ajena")
ruta = "ses_mia"; mandar.empieza("ses_mia"); ver("empieza")
mandar.permiso("ses_hija"); ver("permiso"); mandar.contesta("ses_hija"); ver("contesta")
mandar.pregunta("ses_mia"); ver("pregunta"); mandar.responde("ses_mia"); ver("responde")
mandar.termina("ses_hija"); ver("termina la hija")
mandar.termina("ses_mia"); ver("termina")
mandar.empieza("ses_ajena"); ver("otra ajena")
ruta = "ses_hija"; await pausa(700); ver("mira a la hija")
ruta = "ses_otra"; await pausa(700); ver("cambia")
ocupada = true; ruta = "ses_andando"; await pausa(700); ver("cambia a una que trabaja")
parar()  // si el reloj siguiera, node no terminaría
console.log(JSON.stringify(pasos))
"""


@pytest.mark.skipif(not shutil.which("node"), reason="hace falta node para correr el plugin")
@pytest.mark.parametrize("version", ["1", "2"])
def test_el_plugin_anota_la_conversacion_a_la_vista(tmp_path, version):
    banco = tmp_path / "banco.mjs"
    banco.write_text(BANCO.replace("PLUGIN", opencode.PLUGIN.as_uri()))
    entorno = {**os.environ, "ZONDA_PANE": PANEL, "ZONDA_DATOS": str(tmp_path)}
    r = subprocess.run(["node", str(banco), version], env=entorno, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    permiso = "OpenCode quiere usar bash: rm -r x"
    assert json.loads(r.stdout) == [
        ["inicio", None, None, None],
        ["llegan los primeros modelos", None, None, None],
        ["y después el tuyo", None, None, None],
        ["ya no cambian", "SessionStart", None, None],  # recién ahora se le puede enviar algo
        ["ajena", "SessionStart", None, None],  # la 2 manda los avisos de todos los paneles
        ["empieza", "BeforeAgent", "ses_mia", None],
        ["permiso", "Notification", "ses_mia", permiso],  # el de un subagente es de esta conversación
        ["contesta", "BeforeAgent", "ses_mia", None],
        ["pregunta", "Notification", "ses_mia", "OpenCode te hace una pregunta"],
        ["responde", "BeforeAgent", "ses_mia", None],
        ["termina la hija", "BeforeAgent", "ses_mia", None],
        ["termina", "AfterAgent", "ses_mia", None],
        ["otra ajena", "AfterAgent", "ses_mia", None],
        ["mira a la hija", "AfterAgent", "ses_mia", None],  # para retomar, la conversación entera
        ["cambia", "SessionStart", "ses_otra", None],
        ["cambia a una que trabaja", "BeforeAgent", "ses_andando", None],
    ]
    archivo = tmp_path / "eventos" / f"{PANEL}.json"
    assert archivo.stat().st_mode & 0o777 == 0o600 and archivo.parent.stat().st_mode & 0o777 == 0o700
    assert [a.name for a in archivo.parent.iterdir()] == [archivo.name]  # sin temporales


@pytest.mark.skipif(not shutil.which("node"), reason="hace falta node para correr el plugin")
def test_fuera_de_zonda_el_plugin_no_hace_nada(tmp_path):
    codigo = f'import p from "{(opencode.PLUGIN / "tui.js").as_uri()}"; await p.tui({{}}); p.setup({{}}); console.log("bien")'
    for panel in ("", "../../x"):
        entorno = {**os.environ, "ZONDA_PANE": panel, "ZONDA_DATOS": str(tmp_path)}
        argv = ["node", "--input-type=module", "-e", codigo]
        r = subprocess.run(argv, env=entorno, capture_output=True, text=True, timeout=30)
        assert (r.stdout, list(tmp_path.iterdir())) == ("bien\n", []), r.stderr


@pytest.fixture
def ajustes(tmp_path, monkeypatch):
    """Escribe un cli.json tuyo y devuelve lo que Zonda le pasaría a OpenCode 2 (o None si no toca nada)."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    for variable in ("OPENCODE_CLI_CONFIG_CONTENT", "OPENCODE_TUI_CONFIG", "OPENCODE_CONFIG_CONTENT"):
        monkeypatch.delenv(variable, raising=False)

    def con(texto=None):
        if texto is not None:
            (tmp_path / "opencode").mkdir(exist_ok=True)
            (tmp_path / "opencode" / "cli.json").write_text(texto)
        valor = opencode.entorno().get("OPENCODE_CLI_CONFIG_CONTENT")
        return json.loads(valor) if valor else None

    return con


def test_el_plugin_se_suma_a_los_tuyos(ajustes, tmp_path):
    zonda = str(opencode.PLUGIN)
    assert ajustes() == {"plugins": [zonda]}
    texto = """{
      // mis plugins, de "a uno"
      "url": "https://x.y//z,]", /* otro */
      "plugins": ["-opencode.notifications", "./plugins/uno", {"package": "../dos", "options": {"a": 1}}, "npm-x",],
    }"""
    esperado = [
        "-opencode.notifications",
        f"{tmp_path}/opencode/plugins/uno",
        {"package": f"{tmp_path}/dos", "options": {"a": 1}},
    ]
    assert ajustes(texto) == {"plugins": [*esperado, "npm-x", zonda]}
    assert ajustes("{ roto") is None  # antes que perder los tuyos, OpenCode sin avisos
    assert ajustes('{"plugins": "raro"}') is None


def test_lo_que_ya_tienes_en_el_entorno_se_respeta(ajustes, monkeypatch):
    zonda = str(opencode.PLUGIN)
    assert opencode.entorno()["OPENCODE_TUI_CONFIG"] == str(opencode.TUI)
    monkeypatch.setenv("OPENCODE_TUI_CONFIG", "/mio/tui.json")
    assert "OPENCODE_TUI_CONFIG" not in opencode.entorno()
    # Una Zonda abierta desde una terminal de otra: el plugin no queda dos veces
    monkeypatch.setenv("OPENCODE_CLI_CONFIG_CONTENT", '{"tabs": {"mode": "off"}, "plugins": ["x", "/otra/plugin_opencode"]}')
    assert ajustes() == {"tabs": {"mode": "off"}, "plugins": ["x", zonda]}
    monkeypatch.setenv("OPENCODE_CLI_CONFIG_CONTENT", "no es json")
    assert ajustes() is None


def test_la_linea_que_abre_opencode():
    def linea(sid=None, continuar=False, inicial=None):
        panel = SimpleNamespace(cmd="opencode", sesion_agente=sid, agente="opencode", continuar=continuar, por_enviar=None)
        return Panel._linea_agente(panel, inicial), panel.por_enviar

    assert linea() == linea(continuar=True) == ("opencode", None)  # nunca --continue: podía ser la de otra carpeta
    assert linea(inicial="hola") == ("opencode", "hola")  # nunca --prompt: se le pega cuando cargó tus modelos
    retoma = f"opencode --session {SID} || {{ clear; opencode; }}"
    assert linea(SID, True) == (retoma, None)
    assert linea(SID, inicial="sigue") == (retoma, "sigue")
    assert linea("ses_x; rm -r ~") == ("opencode", None)


def correr_pedido(tmp_path, version):
    """Corre el pedido con un opencode que solo dice cómo lo llamaron."""
    falso = tmp_path / "opencode"
    falso.write_text(
        f'#!/bin/sh\n[ "$1" = --version ] && {{ cat; echo "{version}"; exit; }}\n'
        'echo "$@"; echo "db=$OPENCODE_DB"; echo "$OPENCODE_CONFIG_CONTENT"; cat\n'
    )
    falso.chmod(0o755)
    argv, entrada = agentes.pedido_agente("opencode", "explícame esto")
    entorno = {**os.environ, "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}"}
    r = subprocess.run(argv, input=entrada, env=entorno, capture_output=True, text=True, timeout=10)
    return r.stdout.splitlines()


def test_un_pedido_de_una_vez_no_tiene_herramientas(ajustes, tmp_path, monkeypatch):
    monkeypatch.setenv("OPENCODE_CONFIG_CONTENT", '{"provider": {"mio": {}}, "agent": {"build": {}}}')
    linea, db, config, entrada = correr_pedido(tmp_path, "1.19.6")
    assert (linea, db, entrada) == ("run --agent zonda --title Zonda", "db=:memory:", "explícame esto")
    config = json.loads(config)
    assert config["agent"]["zonda"]["permission"] == {"*": "deny"}
    assert config["provider"] == {"mio": {}} and "build" in config["agent"]  # lo tuyo sigue

    linea, db, config, entrada = correr_pedido(tmp_path, "opencode v2.7.0")
    assert linea == "run --standalone --archived --agent zonda --title Zonda"
    assert (db, entrada) == ("db=", "explícame esto")  # la 2 guarda tus claves en su base: en memoria no podría entrar
    assert json.loads(config)["agents"]["zonda"]["permissions"] == [{"action": "*", "resource": "*", "effect": "deny"}]


def test_la_conversacion_de_uno_abierto_a_mano(tmp_path, monkeypatch):
    monkeypatch.setattr(opencode, "EVENTOS", tmp_path)
    assert opencode.sesion_de(PANEL, 7) is None
    info = {"agente": "opencode", "session_id": SID, "pid": 7}
    for datos, esperado in (
        (info, SID),
        ({**info, "pid": 8}, None),  # la anotó otro que corrió antes en esa terminal
        ({**info, "agente": "claude"}, None),
        ({**info, "session_id": "$(x)"}, None),
        ([], None),
    ):
        (tmp_path / f"{PANEL}.json").write_text(json.dumps(datos))
        assert opencode.sesion_de(PANEL, 7) == esperado


def test_opencode_abierto_a_mano(monkeypatch):
    def abierto(*argumentos):
        monkeypatch.setattr(agentes, "comando_de", lambda pid: ["opencode", *argumentos])
        monkeypatch.setattr(agentes, "entorno_de", lambda pid: {})
        return agentes.abierto_a_mano(7)

    datos = abierto("-m", "falso/m", "--auto", "--session", SID)
    assert (datos["cmd"], datos["cuenta"], datos["continuar"]) == ("opencode -m falso/m", None, False)  # --auto da permisos
    assert abierto("run", "hola") is None and abierto("serve") is None and abierto("--version") is None
