"""Cuánto contexto usa el agente de un panel: el anillo junto a la lupa, como en Claude desktop.

- Claude Code: Zonda le pone una barra de estado (statusLine) que en cada actualización recibe el tamaño de su
  ventana de contexto y cuánto usa: la misma cuenta que hace Claude Code. El hook (`zonda --hook estado`) lo guarda
  en eventos/<panel>.contexto.json. Si tú tenías tu propia barra de estado, se sigue viendo: el hook la corre y
  devuelve lo que imprime.
- Codex: sus conversaciones (~/.codex/sessions) guardan eventos token_count con el uso y la ventana del modelo.
- Gemini CLI no lo informa y de OpenCode todavía no se lee: sus paneles no llevan anillo.
"""

import json
import os
import re
from pathlib import Path

from zonda.config import HOME
from zonda.idioma import decimal, tr


def desde_estado(datos):
    """Lo que importa de la entrada de la barra de estado de Claude Code, o None si no trae su ventana."""
    if not isinstance(datos, dict):
        return None
    ventana_datos = datos.get("context_window")
    if not isinstance(ventana_datos, dict):
        return None
    ventana = _entero(ventana_datos.get("context_window_size"))
    if not ventana:
        return None
    uso = ventana_datos.get("current_usage") if isinstance(ventana_datos.get("current_usage"), dict) else {}
    usados = sum(_entero(uso.get(k)) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    porcentaje = ventana_datos.get("used_percentage")
    porcentaje = float(porcentaje) if isinstance(porcentaje, (int, float)) else 100 * usados / ventana
    costo = (datos.get("cost") or {}).get("total_cost_usd") if isinstance(datos.get("cost"), dict) else None
    modelo = (datos.get("model") or {}).get("display_name") if isinstance(datos.get("model"), dict) else None
    return {
        "porcentaje": max(0.0, min(100.0, porcentaje)),
        "usados": usados or round(porcentaje * ventana / 100),
        "ventana": ventana,
        "costo": float(costo) if isinstance(costo, (int, float)) else None,
        "modelo": modelo if isinstance(modelo, str) else None,
    }


def ultimo_uso_claude(texto):
    """Los tokens en contexto según el último mensaje del agente en una conversación de Claude Code (su JSONL):
    lo que leyó (con caché) para responder. Sin contar los subagentes, que tienen su propio contexto."""
    for linea in reversed(texto.splitlines()):
        if '"usage"' not in linea:
            continue
        try:
            fila = json.loads(linea)
        except ValueError:
            continue
        if not isinstance(fila, dict) or fila.get("type") != "assistant" or fila.get("isSidechain"):
            continue
        uso = (fila.get("message") or {}).get("usage") if isinstance(fila.get("message"), dict) else None
        if isinstance(uso, dict):
            return sum(_entero(uso.get(k)) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    return 0


def desde_codex(texto):
    """El último uso que anotó Codex en su conversación (eventos token_count), o None."""
    for linea in reversed(texto.splitlines()):
        if '"token_count"' not in linea:
            continue
        try:
            evento = json.loads(linea)
        except ValueError:
            continue
        carga = evento.get("payload") if isinstance(evento, dict) else None
        info = carga.get("info") if isinstance(carga, dict) and carga.get("type") == "token_count" else None
        if not isinstance(info, dict):
            continue
        ventana = _entero(info.get("model_context_window"))
        ultimo = info.get("last_token_usage") if isinstance(info.get("last_token_usage"), dict) else {}
        usados = _entero(ultimo.get("total_tokens")) or _entero(ultimo.get("input_tokens")) + _entero(ultimo.get("output_tokens"))
        if ventana:
            return {
                "porcentaje": max(0.0, min(100.0, 100 * usados / ventana)),
                "usados": usados,
                "ventana": ventana,
                "costo": None,
                "modelo": None,
            }
    return None


def valido(info):
    """Un dato de contexto con la forma esperada (lo lee la app de un archivo que escribe el hook)."""
    return (
        isinstance(info, dict)
        and isinstance(info.get("porcentaje"), (int, float))
        and isinstance(info.get("ventana"), int)
        and info["ventana"] > 0
        and isinstance(info.get("usados"), int)
    )


def archivo_codex(sid):
    """La conversación guardada de Codex con ese id, o None."""
    if not sid or not re.fullmatch(r"[0-9a-fA-F-]{8,64}", sid):
        return None
    hogar = Path(os.environ.get("CODEX_HOME") or HOME / ".codex")
    return next(iter(sorted((hogar / "sessions").glob(f"*/*/*/rollout-*-{sid}.jsonl"))), None)


def final_de(ruta, tope=262_144):
    """Los últimos `tope` bytes de un archivo, como texto (para no leer conversaciones enteras de varios MB)."""
    with open(ruta, "rb") as f:
        f.seek(0, os.SEEK_END)
        f.seek(max(0, f.tell() - tope))
        return f.read().decode("utf-8", "replace")


def statusline_propia(settings=None):
    """La barra de estado que configuraste en Claude Code ({"command": …, "padding": …}), o None. La de Zonda no
    cuenta (si no, se llamaría a sí misma)."""
    settings = Path(settings or Path(os.environ.get("CLAUDE_CONFIG_DIR") or HOME / ".claude") / "settings.json")
    try:
        datos = json.loads(settings.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    linea = datos.get("statusLine") if isinstance(datos, dict) else None
    if not isinstance(linea, dict) or not isinstance(linea.get("command"), str) or not linea["command"].strip():
        return None
    if "--hook estado" in linea["command"]:
        return None
    return linea


def _entero(valor):
    return int(valor) if isinstance(valor, (int, float)) and not isinstance(valor, bool) and valor > 0 else 0


def cantidad(n):
    """420000 → «420 mil», 1000000 → «1 millón», 1200000 → «1,2 millones»."""
    if n >= 1_000_000:
        m = round(n / 1_000_000, 1)
        texto = decimal(f"{m:g}")
        return tr("{n} millón", n=texto) if m == 1 else tr("{n} millones", n=texto)
    if n >= 1000:
        return tr("{n} mil", n=round(n / 1000))
    return str(n)


def descripcion(info):
    """El texto del tooltip del anillo."""
    lineas = [
        tr(
            "Contexto: {porcentaje:.0f} %  ({cantidad} de {cantidad2} tokens)",
            porcentaje=info["porcentaje"],
            cantidad=cantidad(info["usados"]),
            cantidad2=cantidad(info["ventana"]),
        )
    ]
    if info["porcentaje"] >= 80:
        lineas.append(tr("Casi lleno: el agente va a resumir la conversación para seguir (o usa /compact)."))
    if info.get("costo"):
        costo = decimal(f"{info['costo']:.2f}")
        lineas.append(tr("Esta conversación: US$ {costo} (a precio de la API)", costo=costo))
    if info.get("modelo"):
        lineas.append(tr("Modelo: {modelo}", modelo=info["modelo"]))
    return "\n".join(lineas)
