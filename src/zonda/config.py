"""Rutas de los datos de Zonda, lectura y escritura de JSON y textos chicos."""

import json
import os
import re
import sys
from pathlib import Path

from zonda import BETA, SUFIJO

HOME = Path.home()
DIR = Path(os.environ.get("ZONDA_DIR") or HOME / ".config" / f"zonda{SUFIJO}")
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
AUTOSTART = Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config") / "autostart" / f"zonda{SUFIJO}.desktop"

NOMBRE_VALIDO = re.compile(r"^[\w.-]+$")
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


def leer_json(ruta, defecto):
    try:
        return json.loads(Path(ruta).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return defecto


def escribir_json(ruta, datos):
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_name(f".{ruta.name}.tmp")
    tmp.write_text(json.dumps(datos, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(ruta)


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


# ☰ → Opciones (se guardan en la sesión)
OPCIONES = {
    "proyectos_arriba": False,  # la lista de proyectos en una tira arriba y una barra de íconos a la izquierda (ui/arriba.py)
    "guardar_pantallas": True,  # guardar lo que muestra cada terminal, para verlo al volver a abrir
    "correr_comandos": True,  # al abrir, volver a correr los comandos de los paneles (npm run dev…)
    "imagenes_remotas": True,  # en las notas, cargar las imágenes de internet (como Obsidian)
    "costo_hoy": True,  # arriba, lo que llevas hoy en Claude Code a precio de la API
    "sonido_recordatorios": True,  # una campanita cuando llega el recordatorio de una nota adhesiva
    "zumbido_recordatorios": True,  # y la ventana tiembla, como en el Messenger (ui/zumbido.py)
}
