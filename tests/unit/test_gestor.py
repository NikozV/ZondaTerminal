"""Zonda instalada con un gestor de paquetes: se sabe cuál, se le pregunta la versión a él y no se instala nada encima."""

import json
import re
import subprocess
import sys

import pytest

from conftest import REPO
from zonda import actualizar, gestor

PAQUETES = """Package: otra
Version: 99.0.0

Package: zonda
Version: 0.22.0
Architecture: all

Package: zonda
Version: 0.23.1-1
"""


def test_la_marca_dice_con_que_se_instalo(tmp_path):
    marca = tmp_path / "GESTOR"
    assert gestor.leer(marca) is None  # instalar.sh no la deja
    marca.write_text("apt\n")
    assert gestor.leer(marca) is gestor.GESTORES["apt"]
    marca.write_text("uno-que-no-existe\n")
    assert gestor.leer(marca) is None


def test_la_version_es_la_del_repo_apt(tmp_path, monkeypatch):
    lista = tmp_path / "dists/estable/main/binary-amd64/Packages"
    lista.parent.mkdir(parents=True)
    lista.write_text(PAQUETES)
    monkeypatch.setattr(gestor, "REPO_APT", tmp_path.as_uri())
    assert gestor.GESTORES["apt"].buscar() == "0.23.1"
    lista.write_text("Package: zonda\nVersion: <b>1.0.0</b>\n")
    assert gestor.GESTORES["apt"].buscar() is None
    lista.unlink()
    with pytest.raises(OSError):
        gestor.GESTORES["apt"].buscar()


def test_la_version_de_aur(monkeypatch):
    respuesta = {"results": [{"Name": "zonda", "Version": "0.22.0-2"}]}
    monkeypatch.setattr(gestor, "_bajar", lambda _url: json.dumps(respuesta))
    assert gestor.GESTORES["aur"].buscar() == "0.22.0"
    monkeypatch.setattr(gestor, "_bajar", lambda _url: '{"results": []}')  # todavía no está
    assert gestor.GESTORES["aur"].buscar() is None
    for rota in ("<html>", "[]", '{"results": [1]}'):
        monkeypatch.setattr(gestor, "_bajar", lambda _url, r=rota: r)
        with pytest.raises(OSError):
            gestor.GESTORES["aur"].buscar()


def test_la_version_de_dnf(tmp_path, monkeypatch):
    dnf = tmp_path / "dnf"
    dnf.write_text("#!/bin/sh\nprintf '0.22.0\\n0.23.0\\n'\n")
    dnf.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    assert gestor.GESTORES["dnf"].buscar() == "0.23.0"
    dnf.write_text("#!/bin/sh\necho 'sin red' >&2\nexit 1\n")
    with pytest.raises(OSError, match="sin red"):
        gestor.GESTORES["dnf"].buscar()


def test_se_reinicia_la_del_gestor(monkeypatch):
    monkeypatch.setattr(gestor, "INSTALADO", gestor.GESTORES["apt"])
    monkeypatch.setattr(actualizar.config, "SCRIPT", "/usr/bin/zonda")
    monkeypatch.setattr(actualizar, "ES_MAC", False)
    assert actualizar.como_abrir() == ["/usr/bin/zonda"]


@pytest.mark.skipif(sys.platform == "darwin", reason="los paquetes son de Linux")
@pytest.mark.parametrize("cual", ["apt", "aur", "dnf"])
def test_lo_que_va_en_un_paquete(tmp_path, cual):
    """La Zonda de /usr usa su paquete y no el de instalar.sh en tu usuario, y sabe quién la instaló."""
    raiz, casa = tmp_path / "raiz", tmp_path / "casa"
    subprocess.run([REPO / "empaquetado/instalar_sistema.sh", raiz, cual], check=True)
    vieja = casa / ".local/share/zonda/zonda"
    vieja.mkdir(parents=True)
    (vieja / "__init__.py").write_text("raise SystemExit('usó la de tu usuario')\n")
    (vieja / "cli.py").write_text("")
    codigo = (
        "import runpy, sys; sys.argv = [sys.argv[1], '--hook']; sys.stdin = open('/dev/null')\n"
        "try: runpy.run_path(sys.argv[0], run_name='__main__')\n"
        "except SystemExit: pass\n"
        "from zonda import AQUI, gestor; print(AQUI, gestor.INSTALADO.nombre)"
    )
    r = subprocess.run(
        [sys.executable, "-B", "-c", codigo, raiz / "usr/bin/zonda"],
        env={"HOME": str(casa), "PATH": "/usr/bin:/bin", "ZONDA_DIR": str(tmp_path / "cfg")},
        capture_output=True,
        text=True,
    )
    assert r.stdout.split() == [str(raiz / "usr/share/zonda/zonda"), gestor.GESTORES[cual].nombre], r.stderr
    acceso = (raiz / "usr/share/applications/ar.zonda.Terminal.desktop").read_text()
    assert "Exec=/usr/bin/zonda\n" in acceso
    assert (raiz / "usr/share/icons/hicolor/scalable/apps/ar.zonda.Terminal.svg").is_file()
    assert not list(raiz.rglob("__pycache__")) and not (raiz / "usr/share/zonda/zonda/CANAL").exists()


def test_los_paquetes_dicen_la_version_de_zonda():
    """AUR y Fedora la llevan escrita: si queda vieja, arman la versión anterior."""
    from zonda import __version__

    repo = REPO / "empaquetado"
    spec = (repo / "fedora" / "zonda.spec").read_text(encoding="utf-8")
    assert re.search(r"^Version:\s+(\S+)$", spec, re.M)[1] == __version__
    assert re.search(r"^%changelog\n\*.* - (\S+)-\d+$", spec, re.M)[1] == __version__
    assert re.search(r"^pkgver=(\S+)$", (repo / "aur" / "PKGBUILD").read_text(encoding="utf-8"), re.M)[1] == __version__


def test_el_paquete_de_fedora_pide_gobject_introspection():
    """Trae cairo-1.0.typelib: en Fedora 44 nadie más la pide, y sin ella Zonda no abre."""
    spec = (REPO / "empaquetado" / "fedora" / "zonda.spec").read_text(encoding="utf-8")
    assert "gobject-introspection" in re.findall(r"^Requires:\s+(\S+)", spec, re.M)
