"""Actualizaciones: Zonda se fija si en GitHub hay una versión nueva y, si quieres, la instala.

Una versión es un tag vX.Y.Z del repo (se crean al pasar develop a main). Se consulta con `git ls-remote`, el mismo
protocolo que usa git para un fetch: no pasa por la API de GitHub, que limita las consultas, y no hace falta cuenta.
Se consulta al rato de abrir Zonda y después cada 6 horas.

Instalar es lo mismo que hiciste a mano: se baja ese tag (git clone --depth 1) a la caché y se corre su
instalar.sh. Antes se comprueba que el tag traiga de verdad esa versión. La versión nueva se usa al reiniciar Zonda.

Si la instalaste con un gestor de paquetes, de actualizarla se encarga él: ver gestor.py.

Si corres Zonda desde su repo (desarrollando), no se instala nada encima: te avisa y actualizas con git.

La Zonda Beta no mira los tags sino el último commit de develop (cada hora): cuando cambia, ofrece instalarlo. Se
baja develop y se corre su `instalar.sh --beta`, que anota en el paquete de qué commit salió.
"""

import logging
import os
import re
import shutil
import subprocess
from pathlib import Path

from zonda import BETA, COMMIT, NOMBRE, SUFIJO, __version__, config, fiestas, gestor
from zonda.config import HOME
from zonda.idioma import tr
from zonda.plataforma import ES_MAC

log = logging.getLogger(__name__)

REPO = os.environ.get("ZONDA_REPO_ACTUALIZACIONES") or "https://github.com/NikozV/ZondaTerminal.git"
PAGINA = "https://github.com/NikozV/ZondaTerminal"
CADA = 3600 if BETA else 6 * 3600  # segundos entre consultas
INSTALADA_EN = HOME / ".local" / "share" / f"zonda{SUFIJO}"  # donde la deja instalar.sh
LANZADOR = f"zonda{SUFIJO}"  # el comando que deja instalar.sh en ~/.local/bin
RAMA_BETA = "develop"
RE_TAG = re.compile(r"^refs/tags/v(\d+)\.(\d+)\.(\d+)$")
RE_COMMIT = re.compile(r"^[0-9a-f]{40}$")


def tupla(version):
    """ "0.10.0" o "v0.10.0" → (0, 10, 0); None si no es una versión."""
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", (version or "").strip())
    return tuple(int(x) for x in m.groups()) if m else None


def ultima(salida_ls_remote):
    """La versión más nueva ("0.10.0") entre los tags que listó git ls-remote, o None si no hay ninguna."""
    versiones = []
    for linea in salida_ls_remote.splitlines():
        partes = linea.split("\t")
        m = RE_TAG.match(partes[-1].strip()) if len(partes) == 2 else None
        if m:
            versiones.append(tuple(int(x) for x in m.groups()))
    return ".".join(map(str, max(versiones))) if versiones else None


def es_nueva(version, actual=__version__):
    a, b = tupla(version), tupla(actual)
    return bool(a and b and a > b)


def consultar_habilitado():
    """Con una carpeta de datos elegida a mano (las pruebas, las capturas del manual) no se consulta GitHub, salvo
    que también se haya elegido de dónde (las pruebas de las actualizaciones)."""
    elegido = os.environ.get("ZONDA_REPO_ACTUALIZACIONES") or os.environ.get("ZONDA_REPO_APT")
    return not os.environ.get("ZONDA_DIR") or bool(elegido)


def _entorno():
    # Que nunca se quede esperando un usuario o una clave: el repo es público
    return dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_ASKPASS="/bin/true", LC_ALL="C")


def buscar(tope=20):
    """La versión más nueva publicada ("0.10.0"). Lanza OSError si no se pudo consultar (sin red, por ejemplo)."""
    try:
        r = subprocess.run(
            ["git", "ls-remote", "--tags", "--refs", "--", REPO],
            capture_output=True,
            text=True,
            timeout=tope,
            env=_entorno(),
        )
    except subprocess.TimeoutExpired as e:
        raise OSError(tr("GitHub no respondió a tiempo")) from e
    if r.returncode:
        raise OSError((r.stderr or r.stdout).strip() or tr("git ls-remote falló"))
    return ultima(r.stdout)


def ultimo_commit(salida_ls_remote, rama=RAMA_BETA):
    """El commit en que está la rama, según git ls-remote, o None si no apareció."""
    for linea in salida_ls_remote.splitlines():
        partes = linea.split("\t")
        if len(partes) == 2 and partes[1].strip() == f"refs/heads/{rama}" and RE_COMMIT.match(partes[0]):
            return partes[0]
    return None


def commit_nuevo(commit, actual=None):
    """¿Ese commit de develop es otro que el instalado? Una Beta que no sabe de qué commit salió acepta cualquiera."""
    actual = COMMIT if actual is None else actual
    return bool(commit) and commit != actual


def buscar_beta(tope=20):
    """El último commit de develop. Lanza OSError si no se pudo consultar."""
    try:
        r = subprocess.run(
            ["git", "ls-remote", "--heads", "--", REPO, f"refs/heads/{RAMA_BETA}"],
            capture_output=True,
            text=True,
            timeout=tope,
            env=_entorno(),
        )
    except subprocess.TimeoutExpired as e:
        raise OSError(tr("GitHub no respondió a tiempo")) from e
    if r.returncode:
        raise OSError((r.stderr or r.stdout).strip() or tr("git ls-remote falló"))
    return ultimo_commit(r.stdout)


def instalada():
    """¿Esta Zonda es la instalada (la que deja instalar.sh), y no la del repo?"""
    import zonda

    return Path(zonda.__file__).resolve().parent.parent == INSTALADA_EN.resolve()


def carpeta_descarga():
    # Una por canal: la estable y la Beta pueden estar instalando a la vez
    return Path(os.environ.get("XDG_CACHE_HOME") or HOME / ".cache") / f"zonda{SUFIJO}" / "actualizacion"


def instalar(version, entorno=None):
    """Baja el tag vX.Y.Z y corre su instalar.sh. Devuelve (ok, mensaje). Tarda: correrla fuera del hilo de GTK."""
    carpeta = carpeta_descarga()
    shutil.rmtree(carpeta, ignore_errors=True)
    carpeta.parent.mkdir(parents=True, exist_ok=True)
    try:
        r = subprocess.run(
            ["git", "clone", "--quiet", "--depth", "1", "--single-branch", "--branch", f"v{version}", "--", REPO, str(carpeta)],
            capture_output=True,
            text=True,
            timeout=300,
            env=_entorno(),
        )
        if r.returncode:
            return False, tr(
                "No se pudo bajar la versión {version}:\n{strip}", version=version, strip=(r.stderr or r.stdout).strip()
            )
        init = carpeta / "src" / "zonda" / "__init__.py"
        trae = re.search(r'__version__ = "([^"]+)"', init.read_text(encoding="utf-8")) if init.is_file() else None
        if not trae or trae.group(1) != version or not (carpeta / "instalar.sh").is_file():
            return False, tr("El tag v{version} no trae la versión {version} de Zonda: no se instaló nada.", version=version)
        r = subprocess.run(
            ["bash", str(carpeta / "instalar.sh")],
            cwd=carpeta,
            capture_output=True,
            text=True,
            timeout=300,
            env=entorno,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, tr("No se pudo instalar la versión {version}: {e}", version=version, e=e)
    if r.returncode:
        return False, tr(
            "El instalador de la versión {version} falló:\n{stdout}", version=version, stdout=(r.stdout + r.stderr).strip()
        )
    log.info("instalada la versión %s", version)
    fiestas.poner_en_el_menu()  # instalar.sh deja el ícono original: el gorrito vuelve ya, no al reabrir Zonda
    return True, r.stdout.strip()


def instalar_beta(entorno=None):
    """Baja lo último de develop y corre su instalar.sh --beta. Devuelve (ok, mensaje, commit instalado)."""
    carpeta = carpeta_descarga()
    shutil.rmtree(carpeta, ignore_errors=True)
    carpeta.parent.mkdir(parents=True, exist_ok=True)
    try:
        r = subprocess.run(
            ["git", "clone", "--quiet", "--depth", "1", "--single-branch", "--branch", RAMA_BETA, "--", REPO, str(carpeta)],
            capture_output=True,
            text=True,
            timeout=300,
            env=_entorno(),
        )
        if r.returncode:
            return (
                False,
                tr("No se pudo bajar {rama_beta}:\n{strip}", rama_beta=RAMA_BETA, strip=(r.stderr or r.stdout).strip()),
                None,
            )
        commit = subprocess.run(
            ["git", "-C", str(carpeta), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=30, env=_entorno()
        ).stdout.strip()
        if not (carpeta / "instalar.sh").is_file() or not (carpeta / "src" / "zonda" / "__init__.py").is_file():
            return False, tr("{rama_beta} no trae a Zonda: no se instaló nada.", rama_beta=RAMA_BETA), None
        r = subprocess.run(
            ["bash", str(carpeta / "instalar.sh"), "--beta"],
            cwd=carpeta,
            capture_output=True,
            text=True,
            timeout=300,
            env=entorno,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, tr("No se pudo instalar lo último de {rama_beta}: {e}", rama_beta=RAMA_BETA, e=e), None
    if r.returncode:
        return (
            False,
            tr("El instalador de {rama_beta} falló:\n{stdout}", rama_beta=RAMA_BETA, stdout=(r.stdout + r.stderr).strip()),
            None,
        )
    log.info("instalado el commit %s de %s", commit, RAMA_BETA)
    fiestas.poner_en_el_menu()  # ídem
    return True, r.stdout.strip(), commit


def como_abrir():
    """Con qué se abre la Zonda instalada. En Mac, la app: con el comando, el Dock muestra a Python y no a Zonda. Con otra
    carpeta de datos (ZONDA_DIR) va el comando igual, porque la app no la recibiría."""
    app = HOME / "Applications" / f"{NOMBRE}.app"
    if ES_MAC and app.is_dir() and not os.environ.get("ZONDA_DIR"):
        return ["open", "-n", str(app)]
    if gestor.INSTALADO:  # la misma: en el PATH puede estar antes una que instalaste con instalar.sh
        return [str(config.SCRIPT)]
    return [shutil.which(LANZADOR) or str(HOME / ".local" / "bin" / LANZADOR)]


def comando_reinicio(pid, abrir):
    """Lo que vuelve a abrir Zonda cuando esta se cierre: espera a que termine este proceso (si no, la nueva solo le
    pasaría el foco a esta, porque Zonda es una sola por sesión) y la abre de nuevo, con lo que dice como_abrir()."""
    return [
        "sh",
        "-c",
        'while kill -0 "$1" 2>/dev/null; do sleep 0.2; done; shift; exec "$@"',
        "zonda-reinicio",
        str(pid),
        *abrir,
    ]
