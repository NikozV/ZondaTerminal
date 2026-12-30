"""El uso de tu plan de ChatGPT (Plus, Pro…) en Codex: cuánto llevas de la ventana de 5 horas y de la semana, como
`/status` en Codex.

No se le pregunta a nadie: Codex anota esa cifra en cada conversación, con cada respuesta (un evento `token_count`
con `rate_limits` en $CODEX_HOME/sessions/AAAA/MM/DD/rollout-*.jsonl). Acá se lee la última. Así no se toca su login:
Codex renueva sus tokens rotándolos, y si otro programa los renovara, Codex quedaría deslogueado.

Por eso el dato es de tu último uso de Codex: si hace una hora que no lo usas, es el de hace una hora. Lo que sí se
sabe es cuándo se reinicia cada ventana; pasada esa hora, lo usado vuelve a cero.

Con una clave de API no hay plan ni límites: Codex no anota ventanas y acá no hay nada que mostrar.

Sin GTK: lo usan la app y las pruebas.
"""

import json
import logging
import os
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

from zonda.config import HOME
from zonda.idioma import tr
from zonda.uso import al_minuto, fecha

log = logging.getLogger(__name__)

DIAS = 45  # carpetas de días que se miran, de la más nueva para atrás: más viejo, la semana ya se reinició
ANTIGUO = timedelta(days=8)  # un dato más viejo que esto no dice nada de hoy: la ventana más larga es la semana
TOPE = 4 * 1024 * 1024  # de cada archivo se lee como mucho esto desde el final (las líneas pueden ser enormes)
BLOQUE = 64 * 1024
_LEIDOS = {}  # carpeta → {conversación: ((fecha, tamaño), su última foto o None)}: solo se relee la que cambió
# (minutos que dura, clave, título): Codex nombra cada ventana por su duración, con un margen del 5 %, y lo mismo acá.
# Las claves de 5 horas y de la semana son las de uso.py, así la barra de arriba las trata igual que las de Claude.
DURACIONES = [
    (300, "five_hour", tr("Sesión actual")),
    (1440, "daily", tr("Hoy")),
    (10080, "seven_day", tr("Esta semana")),
    (43200, "monthly", tr("Este mes")),
    (525600, "annual", tr("Este año")),
]
PLANES = {
    "free": "Free",
    "go": "Go",
    "plus": "Plus",
    "pro": "Pro",
    "prolite": "Pro Lite",
    "promax": "Pro Max",
    "team": "Team",
    "business": "Business",
    "enterprise": "Enterprise",
    "edu": "Edu",
}


def carpeta_por_defecto():
    """La de CODEX_HOME o ~/.codex. Con una carpeta de datos elegida a mano (las pruebas, las capturas), solo una
    elegida a mano: nunca tus conversaciones de verdad."""
    if os.environ.get("CODEX_HOME"):
        return Path(os.environ["CODEX_HOME"])
    return None if os.environ.get("ZONDA_DIR") else HOME / ".codex"


def tiene_conversaciones(carpeta):
    return bool(carpeta) and (Path(carpeta) / "sessions").is_dir()


def _numericas(carpeta):
    """Las subcarpetas con nombre de número (AAAA, MM, DD), de la más nueva a la más vieja."""
    try:
        hijas = [h for h in os.scandir(carpeta) if h.name.isdigit() and h.is_dir(follow_symlinks=False)]
    except OSError:
        return []
    return sorted(hijas, key=lambda h: int(h.name), reverse=True)


def archivos(carpeta, dias=DIAS):
    """Las conversaciones de los últimos `dias` días que tienen algo, de la que se escribió último a la más vieja.
    Por la fecha del archivo y no por la carpeta: una conversación retomada sigue escribiendo en la de su día."""
    encontrados = []
    vistos = 0
    for anio in _numericas(Path(carpeta) / "sessions"):
        for mes in _numericas(anio.path):
            for dia in _numericas(mes.path):
                vistos += 1
                try:
                    for f in os.scandir(dia.path):
                        if f.name.startswith("rollout-") and f.name.endswith(".jsonl") and f.is_file(follow_symlinks=False):
                            encontrados.append((f.stat(follow_symlinks=False).st_mtime, f.path))
                except OSError:
                    continue
                if vistos >= dias:
                    break
            if vistos >= dias:
                break
        if vistos >= dias:
            break
    return [Path(ruta) for _fecha, ruta in sorted(encontrados, reverse=True)]


def lineas_al_reves(ruta, tope=TOPE):
    """Las líneas completas del archivo, de la última a la primera, leyendo desde el final hasta `tope` bytes. La
    última se saltea si Codex la está escribiendo (no termina en salto de línea)."""
    try:
        with open(ruta, "rb") as f:
            f.seek(0, os.SEEK_END)
            fin = f.tell()
            pos, resto, leidos = fin, b"", 0
            cola = True  # hasta el último salto de línea: la que Codex está escribiendo (o nada)
            while pos > 0 and leidos < tope:
                cuanto = min(BLOQUE, pos)
                pos -= cuanto
                leidos += cuanto
                f.seek(pos)
                trozo = f.read(cuanto) + resto
                partes = trozo.split(b"\n")
                resto = partes[0]  # puede seguir más atrás
                completas = partes[1:]
                if cola:
                    if not completas:
                        continue  # todavía no apareció un salto: todo esto es la línea a medio escribir
                    completas, cola = completas[:-1], False
                yield from reversed(completas)
            if pos == 0 and resto and not cola:
                yield resto  # la primera del archivo
    except OSError:
        return


def foto(linea):
    """(cuándo, rate_limits) si la línea es un `token_count` con el límite de Codex y al menos una ventana; si no,
    None. Hay otros límites (los de un modelo en particular): esos no son los de tu plan."""
    if b'"token_count"' not in linea or b'"rate_limits"' not in linea:
        return None  # la mayoría de las líneas: sin decodificar el JSON
    try:
        datos = json.loads(linea)
    except (ValueError, RecursionError):
        return None
    carga = datos.get("payload") if isinstance(datos, dict) else None
    if not isinstance(carga, dict) or carga.get("type") != "token_count":
        return None
    limites = carga.get("rate_limits")
    if not isinstance(limites, dict) or limites.get("limit_id") not in (None, "codex"):
        return None
    if not any(_valida(limites.get(k)) for k in ("primary", "secondary")):
        return None
    cuando = fecha(datos.get("timestamp"))
    return (cuando, limites) if cuando else None


def _valida(v):
    return isinstance(v, dict) and isinstance(v.get("used_percent"), (int, float)) and not isinstance(v["used_percent"], bool)


def ultima_foto(carpeta, dias=DIAS):
    """(cuándo, rate_limits) de la última respuesta de Codex que anotó el uso del plan, o None.

    Se llama cada minuto. Con una clave de API ninguna conversación tiene el dato y hay que mirarlas todas: se recuerda
    lo leído de cada una, y no se vuelve a abrir mientras no cambie."""
    mejor = None
    antes, ahora = _LEIDOS.get(str(carpeta), {}), {}
    for ruta in archivos(carpeta, dias):
        try:
            info = ruta.stat()
        except OSError:
            continue
        if mejor and datetime.fromtimestamp(info.st_mtime, UTC) < mejor[0]:
            break  # los que siguen se escribieron antes: no pueden tener una más nueva
        marca = (info.st_mtime_ns, info.st_size)
        leido = antes.get(ruta)
        if not leido or leido[0] != marca:
            leido = (marca, next((f for linea in lineas_al_reves(ruta) if (f := foto(linea))), None))
        ahora[ruta] = leido
        if leido[1] and (not mejor or leido[1][0] > mejor[0]):
            mejor = leido[1]
    _LEIDOS[str(carpeta)] = ahora
    return mejor


def ventana(v, cuando, ahora):
    """Una ventana de Codex como las de uso.py: {"clave", "titulo", "usado", "reinicio", "pasado", "duracion"}."""
    minutos = v.get("window_minutes")
    minutos = minutos if isinstance(minutos, int) and not isinstance(minutos, bool) and minutos > 0 else None
    clave, titulo = "otra", tr("Uso")
    if minutos:
        for duracion, c, t in DURACIONES:
            if abs(minutos - duracion) <= duracion * 0.05:
                clave, titulo = c, t
                break
    reinicio = None
    try:
        if isinstance(v.get("resets_at"), int) and not isinstance(v["resets_at"], bool):
            reinicio = datetime.fromtimestamp(v["resets_at"], UTC)
        elif isinstance(v.get("resets_in_seconds"), int) and not isinstance(v["resets_in_seconds"], bool):
            reinicio = cuando + timedelta(seconds=v["resets_in_seconds"])  # Codex 0.41 a 0.47: desde esa respuesta
        reinicio = al_minuto(reinicio)
    except (OverflowError, ValueError, OSError):  # una fecha imposible: lo usado se muestra igual, sin el reinicio
        reinicio = None
    usado = min(100.0, max(0.0, float(v["used_percent"])))
    duracion = minutos * 60 if minutos else None
    pasado = None
    if reinicio and duracion:
        pasado = min(1.0, max(0.0, 1 - (reinicio - ahora).total_seconds() / duracion))
    if reinicio and reinicio <= ahora:  # se reinició después de esa respuesta: desde entonces no usaste nada acá
        usado, reinicio, pasado = 0.0, None, None
    return {"clave": clave, "titulo": titulo, "usado": usado, "reinicio": reinicio, "pasado": pasado, "duracion": duracion}


def leer(carpeta, ahora=None):
    """El uso de la cuenta de Codex de esa carpeta: {"plan", "ventanas", "del"} (del: cuándo lo anotó Codex), o None
    si no hay un plan (clave de API, nunca lo usaste, o lo último es de hace más de una semana)."""
    ahora = ahora or datetime.now(UTC)
    encontrada = ultima_foto(carpeta)
    if not encontrada or ahora - encontrada[0] > ANTIGUO:
        return None
    cuando, limites = encontrada
    ventanas = [ventana(limites[k], cuando, ahora) for k in ("primary", "secondary") if _valida(limites.get(k))]
    ventanas.sort(key=lambda v: v["duracion"] or 0)  # la más corta arriba: es la que se acaba primero
    plan = limites.get("plan_type")
    vale = isinstance(plan, str) and plan != "unknown" and re.fullmatch(r"[a-zA-Z0-9_ -]{1,30}", plan)
    plan = PLANES.get(plan, plan.capitalize()) if vale else None
    return {"plan": f"ChatGPT {plan}" if plan else None, "ventanas": ventanas, "del": cuando}
