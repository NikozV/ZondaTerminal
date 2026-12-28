"""Rutas de los datos de Zonda, lectura y escritura de JSON y textos chicos."""

import json
import os
import re
import sys
import time
from pathlib import Path

from zonda import BETA, ID_APP, SUFIJO
from zonda.archivos import escribir_texto, leer_texto
from zonda.plataforma import ES_MAC, archivo_autoarranque

HOME = Path.home()
# Las terminales de Zonda les pasan su carpeta a los hooks como ZONDA_DATOS, que solo lee el modo hook: como ZONDA_DIR,
# una Zonda abierta desde esa terminal (o la Beta desde la estable) se abría aparte sobre los mismos datos.
_DATOS_DEL_PANEL = os.environ.get("ZONDA_DATOS") if sys.argv[1:2] == ["--hook"] else None
DIR = Path(os.environ.get("ZONDA_DIR") or _DATOS_DEL_PANEL or HOME / ".config" / f"zonda{SUFIJO}")
PROYECTOS = DIR / "proyectos.json"
SESION = DIR / "sesion.json"
EVENTOS = DIR / "eventos"
SCROLL = DIR / "scroll"
HOOKS = DIR / "claude-hooks.json"
GEMINI_SETTINGS = DIR / "gemini-settings.json"


def _tareas():
    if os.environ.get("ZONDA_TAREAS"):
        return Path(os.environ["ZONDA_TAREAS"])
    if BETA:
        return HOME / "zonda-tareas-beta"
    # Las tareas creadas cuando la app se llamaba Orquesta se quedan ahí: mover un worktree rompe sus enlaces con git.
    vieja, nueva = HOME / "orquesta-tareas", HOME / "zonda-tareas"
    if vieja.is_dir() and any(vieja.iterdir()) and not nueva.exists():
        return vieja
    return nueva


TAREAS = _tareas()
# El ejecutable de Zonda (lo usan los hooks y el autoarranque). Lo fija zonda.cli al arrancar.
SCRIPT = Path(sys.argv[0]).resolve()
AUTOSTART = archivo_autoarranque(HOME, os.environ.get("XDG_CONFIG_HOME") or HOME / ".config", ID_APP, SUFIJO)

# Un nombre de proyecto o de tarea es también una carpeta (zonda-tareas/proyecto/tarea) y una rama: «..» sacaba la tarea
# de zonda-tareas, y uno que empieza con «-» se lee como una opción. \Z y no $, que deja pasar un salto de línea al final.
NOMBRE_VALIDO = re.compile(r"^(?![.-])[\w.-]+\Z")
LARGO_NOMBRE = 64


def problema_con_nombre(nombre):
    """Por qué no sirve un nombre de proyecto o de tarea, o None si sirve."""
    if not nombre:
        return "Escribe un nombre."
    if len(nombre) > LARGO_NOMBRE:
        return f"El nombre puede tener hasta {LARGO_NOMBRE} caracteres."
    if nombre[0] in ".-":
        return "El nombre no puede empezar con «.» ni con «-»."
    if not NOMBRE_VALIDO.match(nombre):
        return "El nombre solo puede tener letras, números, '.', '-' y '_'."
    return None


LINEAS_GUARDADAS = 3000
PREPARACION = [  # si el proyecto tiene este archivo, se sugiere este comando para preparar cada tarea
    ("pnpm-lock.yaml", "pnpm install"),
    ("yarn.lock", "yarn install"),
    ("bun.lock", "bun install"),
    ("bun.lockb", "bun install"),
    ("package-lock.json", "npm install"),
    ("uv.lock", "uv sync"),
    ("poetry.lock", "poetry install"),
    ("requirements.txt", "python3 -m venv .venv && .venv/bin/pip install -r requirements.txt"),
]


def leer_json(ruta, defecto, tope=None):
    """El JSON de un archivo, o `defecto` si no se puede leer: no está, está roto, es una tubería o viene tan anidado que
    Python no puede con él. tope: cuántos caracteres leer como mucho (uno más largo queda cortado, y no vale)."""
    try:
        return json.loads(leer_texto(ruta, tope, estricto=True))
    except (OSError, ValueError, RecursionError):
        return defecto


def escribir_json(ruta, datos):
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    # Con un temporal de nombre fijo (.proyectos.json.tmp), dos Zondas o dos guardados a la vez se pisaban a medio escribir.
    # Los de Zonda quedan 0600 (antes 0664, aunque la carpeta sea 0700); los de los agentes, como estaban.
    privado = Path(os.path.abspath(ruta)).is_relative_to(os.path.abspath(DIR))
    texto = json.dumps(datos, indent=2, ensure_ascii=False)
    try:
        texto.encode("utf-8")
    except UnicodeEncodeError:
        # Una ruta que no es UTF-8 (una carpeta vieja en Latin-1): escapada se guarda y vuelve igual al leerla. Antes no se
        # guardaba nada, de ningún proyecto, mientras una terminal estuviera ahí.
        texto = json.dumps(datos, indent=2)
    escribir_texto(ruta, texto + "\n", privado=privado)


def _entrada_valida(datos):
    return isinstance(datos, dict) and all(isinstance(datos.get(k), str) and datos[k] for k in ("nombre", "ruta"))


def _limpiar_entrada(datos):
    """La entrada sin lo que tiene una forma que no sirve, y si hubo que sacar algo."""
    limpia, completa = dict(datos), True
    paneles = limpia.get("paneles")
    if paneles is not None and not (isinstance(paneles, list) and all(isinstance(x, str) for x in paneles)):
        del limpia["paneles"]  # sin plantilla: abre la de siempre
        completa = False
    if "tareas" in limpia:
        tareas = limpia["tareas"] if isinstance(limpia["tareas"], list) else None
        buenas = [_limpiar_entrada(t) for t in tareas or [] if _entrada_valida(t)]
        limpia["tareas"] = [t for t, _ in buenas]
        completa = completa and tareas is not None and len(buenas) == len(tareas) and all(entera for _, entera in buenas)
    return limpia, completa


def leer_proyectos(ruta=None):
    """Las entradas de proyectos.json que se pueden usar, y si el archivo se leyó entero.

    Una entrada sin nombre o sin ruta (una edición a mano, un archivo cortado a la mitad) no puede impedir que abran
    los demás: se saltea. Si el archivo no se leyó entero, quien lo vaya a reescribir guarda antes una copia
    (respaldar), para que lo que no se pudo leer no se pierda."""
    ruta = Path(ruta or PROYECTOS)
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return [], True
    except (OSError, ValueError):
        return [], False
    lista = datos.get("proyectos", []) if isinstance(datos, dict) else None
    if not isinstance(lista, list):
        return [], False
    proyectos, completo = [], True
    for d in lista:
        if not _entrada_valida(d):
            completo = False
            continue
        limpia, entera = _limpiar_entrada(d)
        proyectos.append(limpia)
        completo = completo and entera
    return proyectos, completo


def respaldar(ruta, motivo="roto"):
    """Una copia de un archivo de datos que no se pudo leer entero (o cuyo cambio no se aplicó), al lado
    (nombre.roto-AAAAMMDD-HHMMSS). Devuelve dónde quedó, o None si no se pudo copiar."""
    ruta = Path(ruta)
    nombre = f"{ruta.name}.{motivo}-{time.strftime('%Y%m%d-%H%M%S')}"
    try:
        datos = ruta.read_bytes()
        for n in range(1, 100):  # dos en el mismo segundo no se pisan
            copia = ruta.with_name(nombre if n == 1 else f"{nombre}-{n}")
            try:
                with open(copia, "xb") as f:
                    f.write(datos)
                return copia
            except FileExistsError:
                continue
    except OSError:
        pass
    return None


def sugerir_preparacion(ruta):
    for archivo, cmd in PREPARACION:
        if (Path(ruta) / archivo).exists():
            return cmd
    return ""


def carpeta_estable():
    """Dónde guarda sus datos la Zonda estable: de ahí la Beta trae tus proyectos la primera vez. Con ZONDA_DIR (las
    pruebas) no se mira la tuya: solo la que elija la prueba con ZONDA_ESTABLE_DIR."""
    if os.environ.get("ZONDA_ESTABLE_DIR"):
        return Path(os.environ["ZONDA_ESTABLE_DIR"])
    return None if os.environ.get("ZONDA_DIR") else HOME / ".config" / "zonda"


def proyectos_de_la_estable(carpeta=None):
    """Los proyectos de la Zonda estable, para empezar la Beta con ellos. Sin sus tareas: esos worktrees son de la
    estable, y borrar una tarea desde la Beta lo borraría también allá."""
    carpeta = carpeta or carpeta_estable()
    datos = leer_json(carpeta / "proyectos.json", {}) if carpeta else {}
    lista = datos.get("proyectos") if isinstance(datos, dict) else None
    proyectos = []
    for p in lista if isinstance(lista, list) else []:
        if isinstance(p, dict) and isinstance(p.get("nombre"), str) and isinstance(p.get("ruta"), str):
            proyectos.append({k: v for k, v in p.items() if k not in ("tareas", "rama", "base", "worktree")})
    return proyectos


def carpeta_privada(carpeta):
    """Crea la carpeta (si hace falta) y la deja solo para ti (0700): ahí quedan tus sesiones y lo último que mostró
    cada terminal, que puede incluir claves o tokens que pasaron por la pantalla."""
    carpeta = Path(carpeta)
    carpeta.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(carpeta, 0o700)
    return carpeta


# ☰ → Ajustes (se guardan en la sesión)
OPCIONES = {
    "proyectos_arriba": False,  # la lista de proyectos en una tira arriba y una barra de íconos a la izquierda (ui/arriba.py)
    "guardar_pantallas": True,  # guardar lo que muestra cada terminal, para verlo al volver a abrir
    "correr_comandos": True,  # al abrir, volver a correr los comandos de los paneles (npm run dev…)
    "imagenes_remotas": True,  # en las notas, cargar las imágenes de internet (como Obsidian)
    "costo_hoy": True,  # arriba, lo que llevas hoy en Claude Code a precio de la API
    "avisar_plan": True,  # un aviso al pasar el 80 % y el 95 % de un período del plan (avisos_plan.py)
    "sonido_recordatorios": True,  # una campanita cuando llega el recordatorio de una nota adhesiva
    "zumbido_recordatorios": True,  # y la ventana tiembla, como en el Messenger (ui/zumbido.py)
}
if ES_MAC:
    OPCIONES["option_meta"] = False  # en la terminal, Option como Meta (Esc y la tecla) en vez de escribir acentos y signos
