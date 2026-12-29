import json
import os
import subprocess
import sys
import time

import pytest

from zonda import agentes as a
from zonda.plataforma import ES_MAC


def test_que_agente_corre_cada_comando():
    assert a.agente_de("claude --model opus") == "claude"
    assert a.agente_de("/opt/x/codex") == "codex"
    assert a.agente_de("gemini -m flash") == "gemini"
    assert a.agente_de("npm run dev") is None
    assert (a.tipo_de(""), a.tipo_de("codex"), a.tipo_de("npm run dev")) == ("terminal", "agente", "comando")


def test_que_agente_es_un_proceso_por_sus_argumentos():
    assert a.agente_corriendo(["claude", "--resume", "abc"]) == "claude"
    assert a.agente_corriendo(["/home/ana/.local/bin/claude"]) == "claude"
    assert a.agente_corriendo(["node", "--no-warnings", "/usr/lib/node_modules/@openai/codex/bin/codex.js"]) == "codex"
    assert a.agente_corriendo(["node", "/usr/local/bin/gemini", "-y"]) == "gemini"
    assert a.agente_corriendo(["python3", "/pruebas/falsos/claude"]) == "claude"
    assert a.agente_corriendo(["/Python.app/Contents/MacOS/Python", "/pruebas/falsos/claude"]) == "claude"  # en Mac
    assert a.agente_corriendo(["vim", "claude"]) is None  # editar un archivo que se llama claude no es Claude
    assert a.agente_corriendo(["bash"]) is None
    for tuyo in (["python", "gemini.py"], ["python3", "/casa/claude.py"], ["node", "codex.js"]):  # tus programas
        assert a.agente_corriendo(tuyo) is None, tuyo
    assert a.agente_corriendo([]) is None


def proceso(monkeypatch, argumentos, **entorno):
    monkeypatch.setattr(a, "comando_de", lambda pid: argumentos)
    monkeypatch.setattr(a, "entorno_de", lambda pid: entorno)


def test_agente_abierto_a_mano_con_su_conversacion(tmp_path, monkeypatch):
    sid = "11111111-2222-3333-4444-555555555555"
    (tmp_path / "sessions").mkdir()
    (tmp_path / "sessions" / "7.json").write_text(json.dumps({"sessionId": sid}))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    proceso(monkeypatch, ["claude"], CLAUDE_CONFIG_DIR=str(tmp_path))
    datos = a.abierto_a_mano(7)
    assert (datos["cmd"], datos["sesion"], datos["transcript"], datos["continuar"]) == ("claude", sid, None, False)
    archivo = tmp_path / "projects" / "-x" / f"{sid}.jsonl"
    archivo.parent.mkdir(parents=True)
    archivo.write_text("{}")
    assert a.abierto_a_mano(7)["transcript"] == str(archivo)
    assert a.abierto_a_mano(8)["continuar"]  # si Claude no anotó cuál es, la última de la carpeta
    (tmp_path / "sessions" / "7.json").write_text(json.dumps({"sessionId": "../../algo"}))  # nada de rutas raras
    assert a.abierto_a_mano(7)["sesion"] is None


@pytest.mark.skipif(ES_MAC, reason="en Mac no se miran los archivos abiertos")
def test_codex_abierto_a_mano_con_la_conversacion_que_tiene_abierta(tmp_path, monkeypatch):
    """Codex mantiene abierto el archivo de su conversación. Acá lo tiene un proceso de verdad, o uno que él lanzó."""
    primera, segunda = "11111111-2222-3333-4444-555555555555", "99999999-2222-3333-4444-555555555555"
    dia = tmp_path / "sessions" / "2026" / "12" / "29"
    dia.mkdir(parents=True)
    rutas = [dia / f"rollout-2026-12-29T10-00-00-{sid}.jsonl" for sid in (primera, segunda)]
    proceso(monkeypatch, ["codex"], HOME="/casa")
    assert a.abierto_a_mano(os.getpid())["continuar"]  # sin ninguna abierta (el servicio de la 0.180), como siempre
    abrir = "import sys,time; f=[open(r,'a') for r in sys.argv[1:]]; print(flush=True); time.sleep(60)"
    lanzar = "import subprocess,sys; subprocess.run([sys.executable, '-c', *sys.argv[1:]])"
    for argumentos in ([abrir], [lanzar, abrir]):
        p = subprocess.Popen(
            [sys.executable, "-c", *argumentos, *map(str, rutas)], stdout=subprocess.PIPE, start_new_session=True
        )
        try:
            p.stdout.readline()
            for ultima, sid in ((0, primera), (1, segunda)):  # después de un /new o un /resume tiene las dos
                os.utime(rutas[ultima], (time.time() + 10 * (ultima + 1),) * 2)
                datos = a.abierto_a_mano(p.pid)
                assert (datos["sesion"], datos["continuar"]) == (sid, False)
            os.utime(rutas[1], (1, 1))
        finally:
            os.killpg(p.pid, 9)
            p.wait()
            p.stdout.close()
    assert a.archivos_abiertos(p.pid) == []


def test_agente_abierto_a_mano_solo_si_es_una_charla(monkeypatch):
    for linea in (
        "claude -p hola",
        "claude mcp list",
        "claude --model opus mcp list",
        "claude --version",
        "claude remote-control",
        "codex exec x",
        "codex -m modelo exec x",
        "gemini -p hola",
        "vim claude",
        "",
    ):
        proceso(monkeypatch, linea.split(), HOME="/casa")
        assert a.abierto_a_mano(7) is None, linea
    for argumentos in (
        ["codex"],
        ["codex", "resume"],
        ["codex", "-p", "perfil"],
        ["codex", "arregla el test"],
        ["node", "/usr/lib/node_modules/@openai/codex/bin/codex.js", "--model", "x"],
        ["claude", "arregla el test"],
        ["claude", "--model", "opus", "sigue con el exec"],
    ):
        proceso(monkeypatch, argumentos, HOME="/casa")
        assert a.agente_de(a.abierto_a_mano(7)["cmd"]) == a.agente_corriendo(argumentos), argumentos
    assert a.abierto_a_mano(None) is None


def test_agente_abierto_a_mano_con_otra_cuenta(tmp_path, monkeypatch):
    monkeypatch.delenv("CODEX_HOME", raising=False)
    cuenta = {"id": "trabajo", "nombre": "Trabajo", "dir": str(tmp_path), "agente": "codex"}
    monkeypatch.setattr(a.cuentas, "cargar", lambda *_: [cuenta])
    proceso(monkeypatch, ["codex"], CODEX_HOME=f"{tmp_path}/")
    assert a.abierto_a_mano(7)["cuenta"] == "trabajo"
    proceso(monkeypatch, ["codex"], CODEX_HOME="/otra")
    assert a.abierto_a_mano(7) is None  # Zonda no la conoce: la abriría con otra
    proceso(monkeypatch, ["codex"], CODEX_HOME=str(a.HOME / ".codex"))
    assert a.abierto_a_mano(7)["cuenta"] is None  # la de siempre, escrita
    monkeypatch.setattr(a, "entorno_de", lambda pid: None)
    assert a.abierto_a_mano(7) is None  # no se sabe cuál es


def test_estado_por_el_titulo_de_la_terminal():
    assert a.estado_por_titulo("⠼ proyecto") == "trabajando"  # Codex trabajando
    assert a.estado_por_titulo("[ ! ] Action Required | proyecto") == "atencion"
    assert a.estado_por_titulo("✦  Working… (proyecto)") == "trabajando"  # Gemini
    assert a.estado_por_titulo("✋  Action Required (proyecto)") == "atencion"
    assert a.estado_por_titulo("◇  Ready (proyecto)") == "quieto"
    assert a.estado_por_titulo("") is None


def test_pedido_de_una_vez_va_por_stdin():
    for agente, esperado in (("claude", ["claude", "-p"]), ("codex", ["codex", "exec"]), ("gemini", ["gemini"])):
        argv, entrada = a.pedido_agente(agente, "explícame esto")
        assert argv[: len(esperado)] == esperado and entrada == "explícame esto"
    assert "--ephemeral" in a.pedido_agente("codex", "x")[0]  # Codex no guarda la conversación


def test_conversacion_codex_guardada(tmp_path, monkeypatch):
    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    sid = "01a23cfb-d49a-70a2-b7f8-6676e92657ac"
    carpeta = tmp_path / "sessions" / "2026" / "12" / "03"
    carpeta.mkdir(parents=True)
    (carpeta / f"rollout-2026-12-03T14-37-46-{sid}.jsonl").write_text("{}")
    assert a.conversacion_codex(sid)
    assert not a.conversacion_codex("01a23cfb-0000-0000-0000-000000000000")
    assert not a.conversacion_codex("../../algo")  # nada de rutas raras
    otra = tmp_path / "otra-cuenta"
    assert not a.conversacion_codex(sid, otra)  # la conversación es de la cuenta en cuya carpeta quedó
    (otra / "sessions" / "2026" / "12" / "04").mkdir(parents=True)
    (otra / "sessions" / "2026" / "12" / "04" / f"rollout-2026-12-04T09-00-00-{sid}.jsonl").write_text("{}")
    assert a.conversacion_codex(sid, otra)


def test_notify_original_de_codex(tmp_path, monkeypatch):
    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    assert a.notify_codex_original() is None
    (tmp_path / "config.toml").write_text('notify = ["notify-send", "Codex"]\n')
    assert a.notify_codex_original() == ["notify-send", "Codex"]
    otra = tmp_path / "otra-cuenta"
    otra.mkdir()
    assert a.notify_codex_original(otra) is None  # cada cuenta tiene su config.toml
    (otra / "config.toml").write_text('notify = ["mi-aviso"]\n')
    assert a.notify_codex_original(otra) == ["mi-aviso"]


def test_settings_de_gemini_suman_hooks_sin_perder_los_del_sistema(tmp_path, monkeypatch):
    sistema = tmp_path / "sistema.json"
    sistema.write_text(json.dumps({"general": {"x": 1}, "hooks": {"AfterAgent": [{"hooks": [{"command": "mio"}]}]}}))
    monkeypatch.setenv("GEMINI_CLI_SYSTEM_SETTINGS_PATH", str(sistema))
    monkeypatch.setattr(a, "GEMINI_SETTINGS", tmp_path / "gemini-settings.json")
    a.escribir_hooks_gemini()
    datos = json.loads((tmp_path / "gemini-settings.json").read_text())
    assert datos["general"] == {"x": 1}
    comandos = [h["command"] for g in datos["hooks"]["AfterAgent"] for h in g["hooks"]]
    assert comandos[0] == "mio" and comandos[1].endswith("--hook gemini")
    assert set(a.EVENTOS_GEMINI) <= set(datos["hooks"])


def test_el_agente_a_mano_conserva_lo_que_lo_limita(monkeypatch):
    """Uno abierto en modo plan no puede volver con más permisos; y los permisos de más no vuelven solos."""
    for linea, esperado in (
        ("claude --permission-mode plan", "claude --permission-mode plan"),
        ("claude --permission-mode=plan arregla", "claude --permission-mode=plan"),
        ("claude --disallowedTools Bash Edit --model opus hola", "claude --disallowedTools Bash Edit --model opus"),
        ("claude --dangerously-skip-permissions", "claude"),
        ("claude --permission-mode bypassPermissions", "claude"),
        ("claude --model", "claude"),
        ("claude -- --model x", "claude"),
        ("codex -s read-only -a untrusted -p trabajo", "codex -s read-only -a untrusted -p trabajo"),
        ("codex -s danger-full-access -a never", "codex"),
        ("node /x/node_modules/gemini-cli/gemini.js --approval-mode plan -s", "gemini --approval-mode plan -s"),
        ("gemini --yolo --approval-mode=yolo", "gemini"),
    ):
        proceso(monkeypatch, linea.split(), HOME="/casa")
        assert a.abierto_a_mano(7)["cmd"] == esperado, linea
    proceso(monkeypatch, ["claude", "--model", "x; rm -rf ~"], HOME="/casa")
    assert a.abierto_a_mano(7)["cmd"] == "claude --model 'x; rm -rf ~'"


def test_la_beta_no_retoma_la_ultima_de_la_carpeta(monkeypatch):
    monkeypatch.setattr(a, "BETA", True)
    proceso(monkeypatch, ["codex"], HOME="/casa")
    assert not a.abierto_a_mano(7)["continuar"]
