"""Cuentas de los agentes: cada proyecto puede usar la suya (la del trabajo, la personal…).

Cada agente guarda su login, sus ajustes y sus conversaciones en una carpeta, y deja elegir otra con una variable:
Claude Code con CLAUDE_CONFIG_DIR (por defecto ~/.claude), Codex con CODEX_HOME (~/.codex) y Gemini CLI con
GEMINI_CLI_HOME (hace de carpeta personal: Gemini guarda lo suyo en un .gemini adentro). Con una carpeta por cuenta,
cada una tiene su propio login y su propia suscripción. Se configuran en cuentas.json, dentro de la carpeta de datos
de Zonda:

  {"version": 1, "cuentas": [
    {"id": "personal", "nombre": "Claude - Personal", "dir": "~/.claude-personal"},
    {"id": "codex-trabajo", "nombre": "Codex - Trabajo", "agente": "codex", "dir": "~/.codex-trabajo"}]}

Sin «agente», la cuenta es de Claude (al principio solo había cuentas de Claude). Sin ese archivo (o sin cuentas)
todo sigue como siempre: cada agente usa su carpeta de siempre. En la lista de agentes, «Codex CLI» a secas es esa,
la de siempre; cada cuenta suma una opción con su nombre, debajo de su agente.
"""

import logging
import os
import re
from pathlib import Path

from zonda import config
from zonda.config import NOMBRE_VALIDO, leer_json

log = logging.getLogger(__name__)

ARCHIVO = config.DIR / "cuentas.json"
VARIABLES = {"claude": "CLAUDE_CONFIG_DIR", "codex": "CODEX_HOME", "gemini": "GEMINI_CLI_HOME"}
SEPARADOR = "@"  # en los menús, «claude@personal» = Claude Code con la cuenta «personal»


def cargar(archivo=None):
    """Las cuentas bien escritas, en su orden: [{"id", "nombre", "dir"}]. Las mal escritas se saltan (con un aviso
    en el registro) y un archivo roto o ausente es lo mismo que no tener cuentas."""
    datos = leer_json(Path(archivo or ARCHIVO), None)
    if datos is None:
        return []
    lista = datos.get("cuentas") if isinstance(datos, dict) else None
    if not isinstance(lista, list):
        log.warning("cuentas.json no tiene una lista «cuentas»: no se usa")
        return []
    cuentas, ids = [], set()
    for c in lista:
        cuenta = _valida(c)
        if cuenta is None:
            log.warning("cuenta mal escrita en cuentas.json, se salta: %r", c)
        elif cuenta["id"] in ids:
            log.warning("cuenta repetida en cuentas.json, vale la primera: %s", cuenta["id"])
        else:
            ids.add(cuenta["id"])
            cuentas.append(cuenta)
    return cuentas


def _valida(c):
    if not isinstance(c, dict):
        return None
    ident, carpeta = c.get("id"), c.get("dir")
    if not isinstance(ident, str) or not NOMBRE_VALIDO.match(ident):
        return None
    if not isinstance(carpeta, str) or not carpeta.strip():
        return None
    carpeta = os.path.expanduser(carpeta.strip())
    if not os.path.isabs(carpeta):
        return None  # relativa a qué: cada panel arranca en otra carpeta
    agente = c.get("agente", "claude")
    if agente not in VARIABLES:
        return None
    nombre = c.get("nombre")
    nombre = nombre.strip() if isinstance(nombre, str) and nombre.strip() else ident
    return {"id": ident, "nombre": nombre, "dir": os.path.normpath(carpeta), "agente": agente}


def de(agente, cuentas=None):
    """Las cuentas de ese agente, en su orden."""
    return [c for c in (cargar() if cuentas is None else cuentas) if c["agente"] == agente]


def buscar(ident, cuentas=None, agente=None):
    """La cuenta con ese id, o None: si no hay, si la borraste de cuentas.json o si es de otro agente que el que
    dices (un proyecto de Codex no usa la carpeta de una cuenta de Claude)."""
    if not ident:
        return None
    cuenta = next((c for c in (cargar() if cuentas is None else cuentas) if c["id"] == ident), None)
    return cuenta if cuenta and (agente is None or cuenta["agente"] == agente) else None


def entorno(ident, cuentas=None, agente=None):
    """Las variables que necesita el agente para usar esa cuenta: {} si es la de siempre (o si ya no existe).

    Crea su carpeta si todavía no está: Codex no arranca con un CODEX_HOME que no existe, y así la primera vez que
    usas la cuenta solo te pide el login."""
    cuenta = buscar(ident, cuentas, agente)
    if not cuenta:
        return {}
    try:
        os.makedirs(cuenta["dir"], mode=0o700, exist_ok=True)
    except OSError as e:
        log.warning("no pude crear la carpeta de la cuenta %s: %s", cuenta["id"], e)
    return {VARIABLES[cuenta["agente"]]: cuenta["dir"]}


def carpeta(ident, cuentas=None, agente=None):
    """La carpeta de esa cuenta (Path), o None si es la de siempre."""
    cuenta = buscar(ident, cuentas, agente)
    return Path(cuenta["dir"]) if cuenta else None


def nombre(ident, cuentas=None, agente=None):
    """El nombre que pusiste para esa cuenta, o None."""
    cuenta = buscar(ident, cuentas, agente)
    return cuenta["nombre"] if cuenta else None


def corto(ident, cuentas=None, agente=None):
    """El nombre de la cuenta sin el del agente adelante, para el botón cuando muestra solo el ícono: «Claude -
    Personal» → «Personal», «Codex CLI (Trabajo)» → «Trabajo». None si es la de siempre (o si ya no está)."""
    completo = nombre(ident, cuentas, agente)
    if not completo:
        return None
    sin_agente = re.sub(r"^\s*(claude(\s+code)?|codex(\s+cli)?|gemini(\s+cli)?)\b", "", completo, flags=re.IGNORECASE)
    resto = sin_agente.strip(" -–—:·|/()") or ident
    return resto if len(resto) <= 12 else resto[:11].rstrip() + "…"


def carpetas(cuentas=None, agente="claude"):
    """Las carpetas de las cuentas de ese agente, sin repetir."""
    vistas = []
    for c in de(agente, cuentas):
        if c["dir"] not in vistas:
            vistas.append(c["dir"])
    return [Path(c) for c in vistas]


def opcion(agente, cuenta=None):
    """El id de una opción de los menús de agente: «claude» o «claude@personal»."""
    return f"{agente}{SEPARADOR}{cuenta}" if cuenta else agente


def separar(ident):
    """(agente, cuenta) de un id de opción: «claude@personal» → ("claude", "personal"); «codex» → ("codex", None)."""
    agente, _, cuenta = (ident or "").partition(SEPARADOR)
    return agente, (cuenta or None)
