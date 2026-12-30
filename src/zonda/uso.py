"""El uso de tu plan de Claude (Pro, Max…): cuánto llevas de la sesión de 5 horas y de la semana, como /usage en
Claude Code.

Se le pregunta a Anthropic con el login que guarda Claude Code (en Linux, en .credentials.json de su carpeta; en Mac, en el
Llavero): el mismo pedido que hace /usage. El token solo viaja a api.anthropic.com; no se anota en el registro ni se guarda
en otro lado.
Si el login venció, no se renueva desde acá (eso cambiaría el login de Claude Code y podría cerrarle la sesión):
se espera a que Claude Code lo renueve la próxima vez que lo uses.

Con una clave de API no hay plan ni límites: ahí sirve la cifra de «Hoy US$» (costo.py).

Sin GTK: lo usan la app y las pruebas.
"""

import hashlib
import json
import logging
import os
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path

from zonda import __version__
from zonda.config import HOME
from zonda.idioma import tr
from zonda.plataforma import ES_MAC, clave_del_llavero

log = logging.getLogger(__name__)

URL = "https://api.anthropic.com/api/oauth/usage"
CABECERA_BETA = "oauth-2025-04-20"
CADA = 300  # segundos entre consultas: el dato cambia despacio y el pedido tiene su límite
TOPE = 10  # segundos de espera por respuesta
HORA, DIA = 3600, 86400
# Las ventanas que muestra /usage, en su orden: (clave en la respuesta, título, duración)
VENTANAS = [
    ("five_hour", tr("Sesión actual"), 5 * HORA),
    ("seven_day", tr("Esta semana"), 7 * DIA),
    ("seven_day_opus", tr("Esta semana · Opus"), 7 * DIA),
    ("seven_day_sonnet", tr("Esta semana · Sonnet"), 7 * DIA),
]
PLANES = {"pro": "Pro", "max": "Max", "team": "Team", "enterprise": "Enterprise"}
DIAS = [tr("lun"), tr("mar"), tr("mié"), tr("jue"), tr("vie"), tr("sáb"), tr("dom")]


class SinDato(Exception):
    """No se pudo saber el uso. motivo: "vencido" (el login), "limite" (demasiados pedidos), "red" o "formato"."""

    def __init__(self, motivo):
        super().__init__(motivo)
        self.motivo = motivo


def carpeta_por_defecto():
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or HOME / ".claude")


def _guardados(carpeta):
    """Los textos donde puede estar el login de esa carpeta. En Mac, primero el Llavero: Claude Code lo guarda ahí con el
    nombre a secas para ~/.claude, y con el comienzo del sha256 de la ruta si la carpeta se eligió con CLAUDE_CONFIG_DIR."""
    if ES_MAC:
        huella = hashlib.sha256(str(carpeta).encode()).hexdigest()[:8]
        for final in ("", f"-{huella}") if Path(carpeta) == HOME / ".claude" else (f"-{huella}",):
            yield clave_del_llavero(f"Claude Code-credentials{final}")
    try:
        yield (Path(carpeta) / ".credentials.json").read_text(encoding="utf-8")
    except (OSError, ValueError):
        return


def credenciales(carpeta):
    """{"token", "vence" (segundos, o None), "plan"} del login de Claude Code en esa carpeta, o None si no hay login
    con un plan (por ejemplo, si usas una clave de API)."""
    return next((cred for texto in _guardados(carpeta) if texto and (cred := _del_login(texto))), None)


def _del_login(texto):
    try:
        datos = json.loads(texto)
    except ValueError:
        return None
    oauth = datos.get("claudeAiOauth") if isinstance(datos, dict) else None
    if not isinstance(oauth, dict) or not isinstance(oauth.get("accessToken"), str) or not oauth["accessToken"]:
        return None
    vence = oauth.get("expiresAt")
    plan = oauth.get("subscriptionType")
    return {
        "token": oauth["accessToken"],
        "vence": vence / 1000 if isinstance(vence, (int, float)) and vence > 0 else None,
        "plan": PLANES.get(plan, plan.capitalize()) if isinstance(plan, str) and plan else None,
    }


def vencido(cred, ahora=None):
    return bool(cred["vence"]) and cred["vence"] <= (ahora or time.time()) + 30


def direccion():
    """Adónde se pregunta. Las pruebas pueden apuntar a un servidor propio, solo en esta misma PC."""
    propia = os.environ.get("ZONDA_URL_USO", "")
    if propia.startswith(("http://127.0.0.1:", "http://localhost:")):
        return propia
    return URL


class _SinRedirigir(urllib.request.HTTPRedirectHandler):
    """Una redirección es un error: al seguirla, urllib le mandaría tu token al otro sitio."""

    def redirect_request(self, *_args, **_kwargs):
        return None


_ABRIR = urllib.request.build_opener(_SinRedirigir)


def consultar(token):
    """La respuesta de Anthropic tal cual (un dict). Lanza SinDato si no se pudo."""
    pedido = urllib.request.Request(  # noqa: S310 (la dirección es fija, o una local de las pruebas)
        direccion(),
        headers={
            "Authorization": f"Bearer {token}",
            "anthropic-beta": CABECERA_BETA,
            "Accept": "application/json",
            "User-Agent": f"zonda-terminal/{__version__}",
        },
    )
    try:
        with _ABRIR.open(pedido, timeout=TOPE) as r:
            datos = json.loads(r.read(1_000_000))
    except urllib.error.HTTPError as e:
        # Solo el código: el pedido lleva el token y no tiene que terminar en el registro
        log.info("el uso del plan respondió %s", e.code)
        raise SinDato("vencido" if e.code in (401, 403) else "limite" if e.code == 429 else "red") from None
    except (urllib.error.URLError, OSError, TimeoutError):
        raise SinDato("red") from None
    except ValueError:
        raise SinDato("formato") from None
    if not isinstance(datos, dict):
        raise SinDato("formato")
    return datos


def fecha(texto):
    """Un instante ISO 8601 («2026-12-11T18:00:00.12+00:00», con Z o sin zona = UTC), o None."""
    if not isinstance(texto, str) or not texto:
        return None
    try:
        momento = datetime.fromisoformat(texto.replace("Z", "+00:00"))
    except ValueError:
        return None
    return momento if momento.tzinfo else momento.replace(tzinfo=UTC)


def al_minuto(momento):
    """Redondeado al minuto: Anthropic dice que se reinicia a las 22:59:59.66, un instante antes de las 23:00, y
    /usage lo muestra como «11pm». Cortar los segundos lo dejaría en «22:59»."""
    return (momento + timedelta(seconds=30)).replace(second=0, microsecond=0) if momento else None


def ventanas(datos, ahora=None):
    """Las ventanas de la respuesta que tienen dato: [{"clave", "titulo", "usado" (0-100), "reinicio" (datetime o
    None), "pasado" (0-1: cuánto pasó de la ventana, o None)}]."""
    ahora = ahora or datetime.now(UTC)
    salida = []
    for clave, titulo, duracion in VENTANAS:
        v = datos.get(clave)
        if not isinstance(v, dict) or not isinstance(v.get("utilization"), (int, float)) or isinstance(v["utilization"], bool):
            continue
        reinicio = al_minuto(fecha(v.get("resets_at")))
        pasado = None
        if reinicio:
            pasado = min(1.0, max(0.0, 1 - (reinicio - ahora).total_seconds() / duracion))
        salida.append(
            {
                "clave": clave,
                "titulo": titulo,
                "usado": min(100.0, max(0.0, float(v["utilization"]))),
                "reinicio": reinicio,
                "pasado": pasado,
            }
        )
    return salida


def leer(carpeta, ahora=None):
    """El uso de la cuenta de esa carpeta: {"plan", "ventanas"}. None si no tiene un plan. Lanza SinDato."""
    cred = credenciales(carpeta)
    if not cred:
        return None
    if vencido(cred):
        raise SinDato("vencido")
    return {"plan": cred["plan"], "ventanas": ventanas(consultar(cred["token"]), ahora)}


def porcentaje(usado):
    return tr("{n} %", n=round(usado))


def falta(segundos):
    """«faltan 4 h 23 min», «falta 1 día y 5 h», «faltan 3 días». Redondeado, no cortado: 1 día y 7 h 59 min es
    «1 día y 8 h», y 2 días y 23 h, «3 días»."""
    minutos = max(0, int(segundos / 60 + 0.5))
    if minutos >= 24 * 60:
        horas = int(minutos / 60 + 0.5)
        if horas >= 2 * 24:
            return tr("faltan {dias} días", dias=int(horas / 24 + 0.5))
        return tr("falta 1 día y {horas} h", horas=horas - 24) if horas > 24 else tr("falta 1 día")
    horas, minutos = divmod(minutos, 60)
    if horas:
        return (
            tr("faltan {horas} h {minutos} min", horas=horas, minutos=minutos) if minutos else tr("faltan {horas} h", horas=horas)
        )
    return tr("faltan {minutos} min", minutos=minutos) if minutos != 1 else tr("falta 1 min")


def reinicio(cuando, ahora=None):
    """«Se reinicia hoy a las 15:00 · faltan 4 h 23 min» (en la hora de tu PC)."""
    ahora = (ahora or datetime.now(UTC)).astimezone()
    local = cuando.astimezone()
    if local.date() == ahora.date():
        dia = tr("hoy")
    elif (local.date() - ahora.date()).days == 1:
        dia = tr("mañana")
    else:
        dia = tr("el {dia} {numero}", dia=DIAS[local.weekday()], numero=local.day)
    return tr(
        "Se reinicia {dia} a las {local:%H:%M} · {falta}", dia=dia, local=local, falta=falta((cuando - ahora).total_seconds())
    )
