"""instalar.sh en un Mac, con un HOME de mentira: nunca toca tu instalación."""

import os
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import zonda

REPO = Path(__file__).resolve().parents[2]
RSVG = shutil.which("rsvg-convert", path="/opt/homebrew/bin:/usr/local/bin:/opt/local/bin")
pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="es el instalador de Mac")


@pytest.fixture
def instalar(tmp_path):
    casa = tmp_path / "casa con espacios"
    casa.mkdir()

    def correr(*args, **variables):
        entorno = (
            {k: v for k, v in os.environ.items() if k not in ("ZONDA_DIR", "ZONDA_TAREAS")} | {"HOME": str(casa)} | variables
        )
        r = subprocess.run(["bash", str(REPO / "instalar.sh"), *args], env=entorno, capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, r.stderr
        return casa, r.stdout

    return correr


@pytest.mark.parametrize(
    ("args", "nombre", "comando", "id_app"),
    [((), "Zonda", "zonda", "ar.zonda.Terminal"), (("--beta",), "Zonda Beta", "zonda-beta", "ar.zonda.Terminal.Beta")],
)
def test_deja_la_app_y_su_comando(instalar, args, nombre, comando, id_app):
    casa, salida = instalar(*args)
    assert f"abre «{nombre}» desde tus Aplicaciones" in salida
    app = casa / "Applications" / f"{nombre}.app" / "Contents"
    datos = plistlib.loads((app / "Info.plist").read_bytes())
    assert (datos["CFBundleName"], datos["CFBundleIdentifier"]) == (nombre, id_app)
    assert datos["CFBundleShortVersionString"] == zonda.__version__
    # La app abre el comando, con el Python que tiene GTK. --hook sin panel no abre nada: solo prepara su registro
    primera = (casa / ".local/bin" / comando).read_text().splitlines()[0]
    subprocess.run([primera.removeprefix("#!"), "-c", "import gi"], check=True)
    subprocess.run(
        [str(app / "MacOS" / "zonda"), "--hook"], env=os.environ | {"HOME": str(casa)}, input="", text=True, check=True
    )
    assert (casa / ".local/bin/zt").exists() == (not args)


@pytest.mark.skipif(not RSVG, reason="sin rsvg-convert no se arma el ícono")
def test_al_actualizarse_la_app_conserva_su_icono(instalar):
    """El actualizador de una Zonda abierta desde Spotlight corre el instalador con el PATH pelado de macOS."""
    casa, salida = instalar("--beta", PATH="/usr/bin:/bin:/usr/sbin:/sbin")
    icono = casa / "Applications/Zonda Beta.app/Contents/Resources/zonda.icns"
    assert icono.read_bytes()[:4] == b"icns", salida


def test_la_beta_convive_con_la_estable(instalar):
    casa, _ = instalar()
    instalar("--beta")
    assert sorted(a.name for a in (casa / "Applications").iterdir()) == ["Zonda Beta.app", "Zonda.app"]
    assert sorted(a.name for a in (casa / ".local/bin").iterdir()) == ["zonda", "zonda-beta", "zt"]
