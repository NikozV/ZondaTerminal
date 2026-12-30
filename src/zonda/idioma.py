"""El idioma de la interfaz: español o inglés.

Los textos se escriben en español en el código, dentro de tr(): `tr("Cerrar")`, `tr("Tema {nombre}", nombre=n)`. En inglés
se busca cada uno en idiomas/en.json, que tiene el texto en español y su traducción; uno que falte sale en español (y una
prueba lo dice). El idioma se elige al arrancar, porque muchos textos se arman al cargar los módulos: cambiarlo en Ajustes
vale al reiniciar.
"""

import functools
import json
import logging
import os
import sys
from pathlib import Path

from zonda.carpeta import DIR

log = logging.getLogger(__name__)

ARCHIVO = DIR / "idioma"  # «es» o «en»; sin archivo, el del sistema
IDIOMAS = {"es": "Español", "en": "English"}  # cada uno se llama como se llama en su idioma


def del_sistema(entorno=None):
    """Español si tu sistema está en español; si no, inglés. Sin nada elegido (C, POSIX) también es inglés."""
    entorno = os.environ if entorno is None else entorno
    for variable in ("LC_ALL", "LC_MESSAGES", "LANG"):  # en este orden las mira cualquier programa
        if valor := entorno.get(variable):
            if valor.split(".")[0] in ("C", "POSIX"):
                return "en"
            preferidos = [*entorno.get("LANGUAGE", "").split(":"), valor]  # LANGUAGE es una lista: vale el primero
            return "es" if next(p for p in preferidos if p).lower().startswith("es") else "en"
    return _del_mac() or "en"


def _del_mac():
    """En Mac, una app abierta desde el Dock no recibe LANG: se le pregunta al sistema."""
    if sys.platform != "darwin":  # sin plataforma.ES_MAC: plataforma.py ya usa tr()
        return None
    import subprocess

    try:
        r = subprocess.run(["defaults", "read", "-g", "AppleLanguages"], capture_output=True, text=True, timeout=2)
    except (OSError, subprocess.SubprocessError):
        return None
    primero = next((x.strip(' ",') for x in r.stdout.splitlines() if x.strip(' ",()')), "")
    return ("es" if primero.lower().startswith("es") else "en") if primero else None


def elegido():
    """El que elegiste en Ajustes, o None si es el del sistema."""
    try:
        valor = ARCHIVO.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        return None
    return valor if valor in IDIOMAS else None


def elegir(cual):
    """Guarda el idioma para la próxima vez que abra Zonda; None, el del sistema."""
    from zonda.archivos import escribir_texto

    if cual in IDIOMAS:
        ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
        escribir_texto(ARCHIVO, cual + "\n", privado=True)
    else:
        ARCHIVO.unlink(missing_ok=True)


def proximo():
    """El idioma con el que va a abrir Zonda la próxima vez."""
    forzado = os.environ.get("ZONDA_IDIOMA")  # las pruebas y las capturas del manual
    return forzado if forzado in IDIOMAS else elegido() or del_sistema()


@functools.cache
def para_programas():
    """Lo que se suma al entorno de git para que sus fechas («hace 2 días») y sus mensajes salgan en el idioma de Zonda.
    Nada si ya es el del sistema. No va en os.environ: tus terminales siguen en el idioma de tu sistema."""
    return {} if ACTUAL == del_sistema() else {"LANGUAGE": ACTUAL}


def leer_textos(cual):
    if cual == "es":
        return {}
    try:
        return json.loads((Path(__file__).resolve().parent / "idiomas" / f"{cual}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        log.exception("no se pudieron leer los textos en %s", cual)
        return {}


ACTUAL = proximo()
_TEXTOS = leer_textos(ACTUAL)


def tr(texto, **valores):
    """El texto en el idioma de la interfaz. Con valores, los pone en sus {llaves}."""
    texto = _TEXTOS.get(texto, texto)
    return texto.format(**valores) if valores else texto


def segun(n, uno, varios, **valores):
    """Una frase entera que cambia si es uno o son varios: segun(3, "{n} commit sale", "{n} commits salen")."""
    return tr(uno if n == 1 else varios, n=n, **valores)


def decimal(numero):
    """Un número ya escrito a la inglesa (1,234.5), con los signos del idioma: en español, 1.234,5."""
    return numero if ACTUAL == "en" else numero.translate(str.maketrans(",.", ".,"))
