"""Cuentas de los agentes: cada proyecto puede usar la suya (la del trabajo, la personal…).

Cada agente guarda su login, sus ajustes y sus conversaciones en una carpeta, y deja elegir otra con una variable:
Claude Code con CLAUDE_CONFIG_DIR (por defecto ~/.claude), Codex con CODEX_HOME (~/.codex) y Gemini CLI con
GEMINI_CLI_HOME (hace de carpeta personal: Gemini guarda lo suyo en un .gemini adentro). Con una carpeta por cuenta,
cada una tiene su propio login y su propia suscripción. OpenCode no tiene una variable así (reparte lo suyo en varias
carpetas), y él mismo guarda la clave de cada proveedor: por eso no está en VARIABLES ni se le ofrecen cuentas.

Se configuran en cuentas.json, dentro de la carpeta de datos de Zonda, que se escribe desde ☰ → Ajustes → Agentes (o a mano):

  {"version": 1, "cuentas": [
    {"id": "personal", "nombre": "Claude - Personal", "dir": "~/.claude-personal"},
    {"id": "codex-trabajo", "nombre": "Codex - Trabajo", "agente": "codex", "dir": "~/.codex-trabajo"}]}

Sin «agente», la cuenta es de Claude (al principio solo había cuentas de Claude). Sin ese archivo (o sin cuentas)
todo sigue como siempre: cada agente usa su carpeta de siempre. En la lista de agentes, «Codex CLI» a secas es esa,
la de siempre; cada cuenta suma una opción con su nombre, debajo de su agente.
"""

import json
import logging
import os
import re
import unicodedata
from pathlib import Path

from zonda import config
from zonda.archivos import escribir_texto
from zonda.config import NOMBRE_VALIDO, leer_json
from zonda.idioma import tr
from zonda.textos import bonita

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
    resto = _sin_agente(completo) or ident
    return resto if len(resto) <= 12 else resto[:11].rstrip() + "…"


def _sin_agente(texto):
    """«Claude - Personal» → «Personal»."""
    sin_agente = re.sub(r"^\s*(claude(\s+code)?|codex(\s+cli)?|gemini(\s+cli)?)\b", "", texto, flags=re.IGNORECASE)
    return sin_agente.strip(" -–—:·|/()")


def _slug(texto):
    """«Mi Trabajo (2)» → «mi-trabajo-2»: sin tildes, en minúsculas y solo con lo que vale en un id o una carpeta."""
    sin_tildes = "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9._]+", "-", sin_tildes.lower()).strip("-.")


def nuevo_id(nombre, ocupados):
    """Un id para una cuenta nueva, a partir de su nombre y que no esté en `ocupados`: «Claude - Personal» →
    «claude-personal» (o «claude-personal-2» si ya está)."""
    base = _slug(nombre) or "cuenta"
    ident, n = base, 2
    while ident in ocupados:
        ident, n = f"{base}-{n}", n + 1
    return ident


def carpeta_sugerida(agente, nombre):
    """La carpeta que se propone para una cuenta nueva: «Claude - Personal» → ~/.claude-personal."""
    resto = _slug(_sin_agente(nombre or ""))
    return f"~/.{agente}-{resto or 'otra'}"


def problema(nombre, agente, carpeta, cuentas, ident=None):
    """Qué le falta a una cuenta para guardarse (un texto para mostrar), o None si está bien. `ident` es el de la
    cuenta que estás editando (su propia carpeta no cuenta como repetida)."""
    if not nombre.strip():
        return tr("Ponle un nombre.")
    if agente not in VARIABLES:
        return tr("Elige su agente.")
    if not carpeta.strip():
        return tr("Elige su carpeta.")
    ruta = os.path.normpath(os.path.expanduser(carpeta.strip()))
    if not os.path.isabs(ruta):
        return tr("La carpeta tiene que ser una ruta completa, como ~/.claude-personal.")
    if os.path.exists(ruta) and not os.path.isdir(ruta):
        return tr("Eso es un archivo, no una carpeta.")
    otra = next((c for c in cuentas if c["id"] != ident and c["agente"] == agente and c["dir"] == ruta), None)
    if otra:
        return tr("Esa carpeta ya es de la cuenta «{nombre}».", nombre=otra["nombre"])
    return None


def armar(nombre, agente, carpeta, ident):
    """Una cuenta lista para guardar (ya validada con problema())."""
    return {"id": ident, "nombre": nombre.strip(), "dir": os.path.normpath(os.path.expanduser(carpeta.strip())), "agente": agente}


def guardar(lista, archivo=None):
    """Escribe cuentas.json con esas cuentas, en ese orden. Lo que el archivo tenía mal escrito (o repetido) se
    conserva al final, tal cual: cargar() lo salta, pero es tuyo y quizás lo estabas arreglando. Si el archivo está
    roto (no se puede leer), no se pisa: ValueError, para que lo arregles a mano."""
    ruta = Path(archivo or ARCHIVO)
    otras = []
    if ruta.exists():
        datos = leer_json(ruta, None)
        if not isinstance(datos, dict) or not isinstance(datos.get("cuentas"), list):
            raise ValueError(tr("{ruta} está mal escrito: arréglalo a mano (o bórralo) y vuelve a intentar.", ruta=bonita(ruta)))
        vistas = set()
        for c in datos["cuentas"]:
            valida = _valida(c)
            if valida is None or valida["id"] in vistas:
                otras.append(c)
            else:
                vistas.add(valida["id"])
    salida = [{"id": c["id"], "nombre": c["nombre"], "agente": c["agente"], "dir": bonita(c["dir"])} for c in lista] + otras
    ruta.parent.mkdir(parents=True, exist_ok=True)
    escribir_texto(ruta, json.dumps({"version": 1, "cuentas": salida}, indent=2, ensure_ascii=False) + "\n", privado=True)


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
