"""La mudanza desde Orquesta, el nombre anterior de la app.

La primera vez que abres Zonda, tus proyectos, sesiones, conversaciones de los agentes y lo que había en
cada terminal pasan de ~/.config/orquesta a ~/.config/zonda (se mueve la carpeta entera: no queda copia vieja que se
desincronice). Después se borra la instalación vieja (el paquete, los comandos `orquesta` y `orq` y su acceso en el
menú), y si Orquesta se abría al iniciar sesión, ahora lo hace Zonda.

Si Orquesta sigue abierta no se toca nada: sus agentes le siguen avisando a la carpeta vieja y la sesión se guarda
ahí cada pocos segundos. Hay que cerrarla primero.

Las tareas que ya tengas en ~/orquesta-tareas se quedan donde están (config.TAREAS las sigue usando): mover un
worktree rompe sus enlaces con git.
"""

import logging
import os
import shutil
from pathlib import Path

from zonda import BETA, config

log = logging.getLogger(__name__)

XDG_CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or config.HOME / ".config")
VIEJA = config.HOME / ".config" / "orquesta"  # donde la guardaba Orquesta (sin mirar XDG_CONFIG_HOME)
CACHE_VIEJA = Path(os.environ.get("XDG_CACHE_HOME") or config.HOME / ".cache") / "orquesta"
AUTOSTART_VIEJO = XDG_CONFIG / "autostart" / "orquesta.desktop"
LOCAL = config.HOME / ".local"
# Lo que instalaba el instalador de Orquesta, con un texto que lo identifica (para no borrar algo que no es nuestro).
INSTALACION_VIEJA = [
    (LOCAL / "bin" / "orquesta", "Lanzador de Orquesta"),
    (LOCAL / "bin" / "orq", "Orquesta"),
    (LOCAL / "share" / "applications" / "ar.orquesta.App.desktop", "Name=Orquesta"),
]
PAQUETE_VIEJO = LOCAL / "share" / "orquesta"


def orquesta_abierta():
    """¿Está corriendo la Orquesta vieja? (Sin contar sus hooks: esos terminan enseguida.)"""
    if not os.path.isdir("/proc"):  # Mac: Orquesta nunca existió ahí
        return False
    for entrada in os.listdir("/proc"):
        if not entrada.isdigit() or int(entrada) == os.getpid():
            continue
        try:
            with open(f"/proc/{entrada}/cmdline", "rb") as f:
                args = [a.decode(errors="replace") for a in f.read().split(b"\0") if a]
        except OSError:
            continue
        if "--hook" in args:
            continue
        if any(a.endswith(("/bin/orquesta", "/orquesta/cli.py")) for a in args[:3]) or args[1:3] == ["-m", "orquesta"]:
            return True
    return False


def mudar():
    """Muda los datos si hace falta. Devuelve "hecha", "nada" (no había nada que mudar) o "esperar" (Orquesta sigue
    abierta: no se tocó nada)."""
    if os.environ.get("ZONDA_DIR"):  # una carpeta elegida a mano (las pruebas, las capturas): no es tu instalación
        return "nada"
    if BETA:  # la mudanza es de la estable: la Beta no toca sus datos
        return "nada"
    hay_que_mudar = VIEJA.is_dir()
    hay_restos = (
        hay_que_mudar or AUTOSTART_VIEJO.exists() or PAQUETE_VIEJO.exists() or any(r.exists() for r, _ in INSTALACION_VIEJA)
    )
    if not hay_restos:
        return "nada"
    if orquesta_abierta():
        return "esperar"
    if hay_que_mudar:
        if not config.DIR.exists():
            VIEJA.rename(config.DIR)  # en el mismo disco: se mueve de una vez
        else:  # ya había algo en la nueva (por ejemplo, de `zt`): se suma lo que falte, sin pisar nada
            for cosa in VIEJA.iterdir():
                if not (config.DIR / cosa.name).exists():
                    cosa.rename(config.DIR / cosa.name)
            if not any(VIEJA.iterdir()):
                VIEJA.rmdir()
        log.info("datos mudados de %s a %s", VIEJA, config.DIR)
        registro = config.DIR / "orquesta.log"
        if registro.exists() and not (config.DIR / "zonda.log").exists():
            registro.rename(config.DIR / "zonda.log")
        for viejo in ("claude-hooks.json", "gemini-settings.json"):  # nombran al comando viejo: se rehacen al abrir
            (config.DIR / viejo).unlink(missing_ok=True)
        if CACHE_VIEJA.is_dir() and not (CACHE_VIEJA.parent / "zonda").exists():
            CACHE_VIEJA.rename(CACHE_VIEJA.parent / "zonda")
    if AUTOSTART_VIEJO.exists():
        from zonda.sistema import escribir_autoarranque

        escribir_autoarranque()
        AUTOSTART_VIEJO.unlink()
    borrar_instalacion_vieja()
    return "hecha" if hay_que_mudar else "nada"


def borrar_instalacion_vieja():
    for ruta, firma in INSTALACION_VIEJA:
        try:
            if ruta.is_file() and firma in ruta.read_text(encoding="utf-8", errors="replace"):
                ruta.unlink()
                log.info("borrado %s (de Orquesta)", ruta)
        except OSError:
            log.warning("no pude borrar %s", ruta, exc_info=True)
    if (PAQUETE_VIEJO / "orquesta" / "__init__.py").exists():
        shutil.rmtree(PAQUETE_VIEJO, ignore_errors=True)
        log.info("borrado %s (de Orquesta)", PAQUETE_VIEJO)
