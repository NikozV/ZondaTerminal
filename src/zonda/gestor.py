"""Zonda instalada con un gestor de paquetes (apt, AUR, dnf, Snap): las actualizaciones quedan a su cargo.

Cada paquete deja al instalarse un archivo GESTOR con su nombre (empaquetado/instalar_sistema.sh). Con esa marca, Zonda no
se instala nada encima: avisa que hay una versión nueva y dice con qué comando se actualiza. Le pregunta la versión a ese
gestor y no a GitHub: si allí salió pero al gestor todavía no le llegó, el comando no encontraría nada.

Sin la marca (instalar.sh, la Beta o corriendo desde el repo), todo sigue como siempre: ver actualizar.py.
"""

import json
import os
import re
import subprocess
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from zonda import AQUI, BETA
from zonda.idioma import tr

REPO_APT = os.environ.get("ZONDA_REPO_APT") or "https://nikozv.github.io/ZondaTerminal/apt"
AUR = "https://aur.archlinux.org/rpc/v5/info?arg[]=zonda"
TOPE = 5_000_000  # bytes: ninguna de estas listas se acerca


@dataclass(frozen=True)
class Gestor:
    nombre: str  # como se lo dice en los avisos
    comando: str = ""  # con qué se actualiza; vacío si lo hace solo
    buscar: Callable[[], str | None] | None = None  # la versión que ofrece; lanza OSError si no se pudo consultar


def _numero(version):
    """La versión de Zonda en la de un paquete: "0.22.0-1" → "0.22.0"; None si no es una."""
    m = re.match(r"(\d+\.\d+\.\d+)(?![\d.])", (version or "").strip())
    return m.group(1) if m else None


def _mayor(versiones):
    buenas = [v for v in map(_numero, versiones) if v]
    return max(buenas, key=lambda v: tuple(map(int, v.split(".")))) if buenas else None


def _bajar(url):
    with urllib.request.urlopen(url, timeout=20) as r:  # noqa: S310  # direcciones fijas, de acá arriba
        return r.read(TOPE).decode("utf-8", "replace")


def _en_apt():
    """Se lee la lista del repo, y no la que apt tiene guardada: esa puede ser vieja, y renovarla pide sudo."""
    parrafos = _bajar(f"{REPO_APT}/dists/estable/main/binary-amd64/Packages").split("\n\n")
    campos = [dict(re.findall(r"^(Package|Version): (.+)$", p, re.M)) for p in parrafos]
    return _mayor(c.get("Version") for c in campos if c.get("Package") == "zonda")


def _en_aur():
    try:
        return _mayor(str(p.get("Version")) for p in json.loads(_bajar(AUR))["results"] if p.get("Name") == "zonda")
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        raise OSError(tr("AUR contestó algo que no se entiende")) from e


def _en_dnf():
    argv = ["dnf", "-q", "repoquery", "--queryformat", "%{version}\n", "zonda"]
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=120, env=dict(os.environ, LC_ALL="C"))
    except subprocess.TimeoutExpired as e:
        raise OSError(tr("dnf no respondió a tiempo")) from e
    if r.returncode:
        raise OSError((r.stderr or r.stdout).strip() or tr("dnf repoquery falló"))
    return _mayor(r.stdout.splitlines())


GESTORES = {
    "apt": Gestor("apt", "sudo apt update && sudo apt install --only-upgrade zonda", _en_apt),
    "aur": Gestor("AUR", "yay -S zonda", _en_aur),
    "dnf": Gestor("dnf", "sudo dnf upgrade --refresh zonda", _en_dnf),
    "snap": Gestor("Snap"),
}


def leer(marca):
    """El gestor que dejó esa marca, o None si no hay (o no se conoce)."""
    try:
        return GESTORES.get(Path(marca).read_text(encoding="utf-8").strip())
    except (OSError, UnicodeDecodeError):
        return None


INSTALADO = None if BETA else leer(AQUI / "GESTOR")


def en_disco():
    """La versión que hay instalada ahora: es otra que la abierta si el gestor ya la actualizó."""
    try:
        m = re.search(r'^__version__ = "([^"]+)"', (AQUI / "__init__.py").read_text(encoding="utf-8"), re.M)
    except (OSError, UnicodeDecodeError):  # justo la está cambiando
        return None
    return _numero(m.group(1)) if m else None
