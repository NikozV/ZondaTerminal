"""Ayudas para mostrar texto: rutas cortas, plurales y links."""

from zonda.config import HOME
from zonda.idioma import tr

URL = r"https?://[^\s<>\"'`]*[^\s<>\"'`.,;:)\]]"


def bonita(ruta):
    ruta, h = str(ruta), str(HOME)
    return "~" + ruta[len(h) :] if ruta == h or ruta.startswith(h + "/") else ruta


def plural(n, palabra, varias=None):
    """«1 rama», «3 ramas»; con varias, el plural que no se arma con una s («1 local», «2 locales»)."""
    return f"{n} {tr(palabra if n == 1 else varias or palabra + 's')}"
