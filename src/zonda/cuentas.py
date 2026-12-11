"""Cuentas de Claude Code: cada proyecto puede usar la suya (la del trabajo, la personal…).

Claude Code guarda su sesión, sus ajustes y sus conversaciones en una carpeta (CLAUDE_CONFIG_DIR, por defecto
~/.claude). Con una carpeta por cuenta, cada una tiene su propio login y su propia suscripción. Se configuran en
cuentas.json, dentro de la carpeta de datos de Zonda:

  {"version": 1, "cuentas": [
    {"id": "trabajo",  "nombre": "Claude - Trabajo",  "dir": "~/.claude"},
    {"id": "personal", "nombre": "Claude - Personal", "dir": "~/.claude-personal"}]}

Sin ese archivo (o sin cuentas) todo sigue como siempre: Claude usa la carpeta de siempre. En la lista de agentes,
«Claude Code» a secas es esa, la de siempre; cada cuenta suma una opción con su nombre.
"""

import logging
import os
import re
from pathlib import Path

from zonda import config
from zonda.config import NOMBRE_VALIDO, leer_json

log = logging.getLogger(__name__)

ARCHIVO = config.DIR / "cuentas.json"
VARIABLE = "CLAUDE_CONFIG_DIR"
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
    nombre = c.get("nombre")
    nombre = nombre.strip() if isinstance(nombre, str) and nombre.strip() else ident
    return {"id": ident, "nombre": nombre, "dir": os.path.normpath(carpeta)}


def buscar(ident, cuentas=None):
    """La cuenta con ese id, o None (si no hay, o si la borraste de cuentas.json)."""
    if not ident:
        return None
    return next((c for c in (cargar() if cuentas is None else cuentas) if c["id"] == ident), None)


def entorno(ident, cuentas=None):
    """Las variables que necesita Claude para usar esa cuenta: {} si es la de siempre (o si ya no existe)."""
    cuenta = buscar(ident, cuentas)
    return {VARIABLE: cuenta["dir"]} if cuenta else {}


def nombre(ident, cuentas=None):
    """El nombre que pusiste para esa cuenta, o None."""
    cuenta = buscar(ident, cuentas)
    return cuenta["nombre"] if cuenta else None


def corto(ident, cuentas=None):
    """El nombre de la cuenta sin «Claude» adelante, para el botón cuando muestra solo el ícono: «Claude - Personal»
    → «Personal». None si es la de siempre (o si ya no está en cuentas.json)."""
    completo = nombre(ident, cuentas)
    if not completo:
        return None
    resto = re.sub(r"^\s*claude(\s+code)?\b", "", completo, flags=re.IGNORECASE).strip(" -–—:·|/()") or ident
    return resto if len(resto) <= 12 else resto[:11].rstrip() + "…"


def carpetas(cuentas=None):
    """Las carpetas de todas las cuentas, sin repetir."""
    vistas = []
    for c in cargar() if cuentas is None else cuentas:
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
