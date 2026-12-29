"""El modo hook, como lo llaman de verdad los agentes: el lanzador con --hook, en otro proceso."""

import json
import subprocess
import sys

from conftest import REPO

PANEL = "0123456789ab"


def hook(tmp_path, *args, entrada="", **entorno):
    r = subprocess.run(
        [sys.executable, str(REPO / "bin" / "zonda"), "--hook", *args],
        input=entrada,
        text=True,
        capture_output=True,
        timeout=20,
        env={"ZONDA_DIR": str(tmp_path), "ZONDA_PANE": PANEL, "PATH": "/usr/bin:/bin", **entorno},
    )
    evento = tmp_path / "eventos" / f"{PANEL}.json"
    return r, (json.loads(evento.read_text()) if evento.exists() else None)


def test_claude(tmp_path):
    r, ev = hook(tmp_path, entrada=json.dumps({"hook_event_name": "Stop", "session_id": "s-1", "transcript_path": "/t"}))
    assert r.stdout == ""  # lo que imprima un hook de Claude le llega a Claude
    assert (ev["agente"], ev["evento"], ev["session_id"], ev["transcript"]) == ("claude", "Stop", "s-1", "/t")


def test_gemini_responde_json(tmp_path):
    r, ev = hook(tmp_path, "gemini", entrada=json.dumps({"hook_event_name": "AfterAgent", "session_id": "g-1"}))
    assert json.loads(r.stdout) == {}
    assert (ev["agente"], ev["evento"]) == ("gemini", "AfterAgent")


def test_codex_por_argumento(tmp_path):
    _, ev = hook(tmp_path, "codex", json.dumps({"type": "agent-turn-complete", "thread-id": "c-9"}))
    assert (ev["agente"], ev["evento"], ev["session_id"]) == ("codex", "agent-turn-complete", "c-9")


def test_codex_la_conversacion_del_titulo_no_cuenta(tmp_path):
    """Codex le pide el título al modelo en otra conversación, que también avisa pero no se guarda: no hay cómo retomarla."""
    mia, del_titulo = "11111111-2222-3333-4444-555555555555", "99999999-2222-3333-4444-555555555555"
    dia = tmp_path / "codex" / "sessions" / "2026" / "12" / "29"
    dia.mkdir(parents=True)
    (dia / f"rollout-2026-12-29T10-00-00-{mia}.jsonl").write_text("{}")

    def aviso(sid, pedido):
        datos = {"type": "agent-turn-complete", "thread-id": sid, "input-messages": [pedido]}
        return hook(tmp_path, "codex", json.dumps(datos), CODEX_HOME=str(tmp_path / "codex"))[1]

    assert aviso(del_titulo, "Generate a concise, single-line task title of at most 36 characters") is None  # llegó primero
    assert aviso(mia, "hola")["session_id"] == mia
    assert aviso(del_titulo, "Generate a concise, single-line task title of at most 36 characters")["session_id"] == mia
    assert aviso(del_titulo, "otro pedido interno")["session_id"] == mia
    (dia / f"rollout-2026-12-29T10-00-00-{mia}.jsonl").unlink()
    assert aviso(del_titulo, "hola")["session_id"] == del_titulo  # si Codex guarda en otro lado, los avisos siguen


def test_panel_invalido_no_escribe(tmp_path):
    r = subprocess.run(
        [sys.executable, str(REPO / "bin" / "zonda"), "--hook"],
        input="{}",
        text=True,
        capture_output=True,
        env={"ZONDA_DIR": str(tmp_path), "ZONDA_PANE": "../../x"},
    )
    assert r.returncode == 0 and not (tmp_path / "eventos").exists()


def test_el_hook_no_carga_gtk():
    codigo = "import sys; sys.path.insert(0, 'src'); import zonda.hooks; print('gi' in sys.modules)"
    salida = subprocess.run([sys.executable, "-c", codigo], cwd=REPO, capture_output=True, text=True).stdout.strip()
    assert salida == "False"


def test_un_error_no_corta_al_agente_y_queda_registrado(tmp_path):
    r, ev = hook(tmp_path, entrada='{"hook_event_name": "Stop"')  # JSON cortado
    assert r.returncode == 0 and ev is None
    assert "JSONDecodeError" in (tmp_path / "zonda.log").read_text()
