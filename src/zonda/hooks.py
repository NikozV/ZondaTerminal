"""Modo hook: lo ejecutan los agentes en cada evento. No carga GTK, para ser rápido."""

import json
import logging
import os
import re
import subprocess
import sys
import time

from zonda.archivos import escribir_texto
from zonda.config import EVENTOS, carpeta_privada, leer_json
from zonda.contexto import archivo_codex, desde_estado, final_de, statusline_propia, ultimo_uso_claude

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Modo hook: lo ejecuta el agente en cada evento. Rápido y sin imprimir nada
# (lo que imprime un hook de SessionStart/UserPromptSubmit le llega a Claude).
#   zonda --hook            Claude Code (hooks, JSON por stdin)
#   zonda --hook gemini     Gemini CLI (hooks, JSON por stdin; espera JSON en la salida)
#   zonda --hook codex JSON Codex (notify: el JSON llega como último argumento)
#   zonda --hook estado     la barra de estado de Claude Code: anota su contexto y muestra tu barra, si tenías
# ---------------------------------------------------------------------------


def modo_estado():
    """Claude Code llama a su barra de estado (statusLine) cada vez que cambia algo, con el tamaño de su ventana de
    contexto y cuánto usa. Se anota para el anillo del panel y se devuelve lo que imprima tu propia barra."""
    crudo = sys.stdin.read()
    try:
        panel = os.environ.get("ZONDA_PANE", "")
        datos = json.loads(crudo or "{}")
        info = desde_estado(datos)
        transcript = datos.get("transcript_path") if isinstance(datos, dict) else None
        if info and not info["usados"] and isinstance(transcript, str) and os.path.isfile(transcript):
            # Al retomar una conversación, Claude Code no informa el uso hasta el próximo mensaje: sale del último
            info["usados"] = ultimo_uso_claude(final_de(transcript))
            info["porcentaje"] = min(100.0, 100 * info["usados"] / info["ventana"])
        if info and re.fullmatch(r"[0-9a-f]{8,32}", panel):
            carpeta_privada(EVENTOS)
            escribir_texto(EVENTOS / f"{panel}.contexto.json", json.dumps(info), privado=True)
    except Exception:  # nunca puede cortar al agente
        log.exception("barra de estado")
    propia = statusline_propia()
    if propia:
        try:  # tu comando, como lo correría Claude Code: por el shell y con la misma entrada
            r = subprocess.run(propia["command"], shell=True, input=crudo, capture_output=True, text=True, timeout=5)  # noqa: S602
            sys.stdout.write(r.stdout)
        except (OSError, subprocess.TimeoutExpired):
            pass


def _interna_de_codex(datos, panel):
    """¿El aviso es de una conversación que Codex abrió por su cuenta, como la que le pone título a la tuya? No la guarda:
    si Zonda la anotara, al reabrir no encontraría nada que retomar. Se la reconoce por no tener archivo, y por su pedido o
    porque la que ya estaba anotada sí lo tiene (solo por el archivo, un Codex que cambie dónde guarda no avisaría más)."""
    if archivo_codex(datos.get("thread-id")):
        return False
    pedidos = datos.get("input-messages")
    if isinstance(pedidos, list) and pedidos and "task title" in str(pedidos[0])[:200]:
        return True
    antes = evento_valido(leer_json(EVENTOS / f"{panel}.json", {})) or {}
    return antes.get("agente") == "codex" and archivo_codex(antes.get("session_id")) is not None


def modo_hook():
    agente = sys.argv[2] if len(sys.argv) > 2 else "claude"
    if agente == "estado":
        return modo_estado()
    try:
        panel = os.environ.get("ZONDA_PANE", "")
        if not re.fullmatch(r"[0-9a-f]{8,32}", panel):
            return
        if agente == "codex":
            crudo = sys.argv[3] if len(sys.argv) > 3 else "{}"
            datos = json.loads(crudo)
            reenviar = os.environ.get("ZONDA_NOTIFY_CODEX")
            if reenviar:  # el notify que ya tenías en ~/.codex/config.toml sigue funcionando
                try:
                    subprocess.Popen(
                        json.loads(reenviar) + [crudo],
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        start_new_session=True,
                    )
                except (OSError, ValueError, TypeError):
                    pass
            if _interna_de_codex(datos, panel):
                return
            info = {
                "evento": datos.get("type"),
                "session_id": datos.get("thread-id"),
                "transcript": None,
                "mensaje": None,
                "tipo": None,
            }
        else:
            datos = json.load(sys.stdin)
            info = {
                "evento": datos.get("hook_event_name"),
                "session_id": datos.get("session_id"),
                "transcript": datos.get("transcript_path"),
                "mensaje": datos.get("message"),
                "tipo": datos.get("notification_type"),
            }
        info.update(agente=agente, t=time.time())
        carpeta_privada(EVENTOS)
        escribir_texto(EVENTOS / f"{panel}.json", json.dumps(info), privado=True)
    except Exception:  # un hook nunca puede cortar al agente: el problema queda en el registro
        log.exception("hook de %s", agente)
    finally:
        if agente == "gemini":
            print("{}")  # Gemini lee la salida de sus hooks como JSON


def evento_valido(info):
    """El evento que dejó un hook, solo si tiene la forma esperada: un objeto con textos (o nada) en cada campo.
    Si no, None. Los archivos de eventos los escribe un hook, pero cualquier programa tuyo podría dejar uno roto."""
    if not isinstance(info, dict):
        return None
    for clave in ("agente", "evento", "session_id", "transcript", "mensaje", "tipo"):
        if info.get(clave) is not None and not isinstance(info[clave], str):
            return None
    return info
