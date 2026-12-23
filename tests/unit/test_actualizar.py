"""Actualizaciones: encontrar la versión más nueva entre los tags, bajarla e instalarla, y reiniciar."""

import plistlib
import subprocess
import sys
import time

import pytest

from conftest import RepoDePrueba
from zonda import actualizar


@pytest.fixture
def publicado(tmp_path, monkeypatch):
    """Un «GitHub» local: un repo con versiones publicadas como tags (y uno que no es versión)."""
    r = RepoDePrueba(tmp_path / "zonda-remoto")
    instalador = 'echo "instalada $(cat src/zonda/__init__.py)" > "$MARCA"\n'
    r.escribir("instalar.sh", instalador)
    for version in ("0.1.0", "9.9.9"):
        r.escribir("src/zonda/__init__.py", f'__version__ = "{version}"\n')  # escribir: commit() cambia los "__"
        r.commit(f"chore: versión {version}")
        r.git("tag", "-a", f"v{version}", "-m", f"versión {version}")
    r.git("tag", "experimento")
    r.escribir("src/zonda/__init__.py", '__version__ = "1.0.0"\n')
    r.commit("chore: dice otra versión")
    r.git("tag", "-a", "v10.0.0", "-m", "un tag que no coincide con su versión")
    monkeypatch.setattr(actualizar, "REPO", str(r.ruta))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    return r


def test_versiones():
    assert actualizar.tupla("v0.10.0") == (0, 10, 0)
    assert actualizar.tupla("0.9.0") == (0, 9, 0)
    assert actualizar.tupla("experimento") is None
    assert actualizar.es_nueva("0.10.0", "0.9.0")  # 10 > 9, aunque como texto sea al revés
    assert not actualizar.es_nueva("0.9.0", "0.9.0")
    assert not actualizar.es_nueva("0.8.1", "0.9.0")
    assert not actualizar.es_nueva(None)


def test_la_ultima_entre_los_tags():
    salida = (
        "a1\trefs/tags/v0.9.0\n"
        "b2\trefs/tags/v0.10.0\n"
        "c3\trefs/tags/v0.8.1\n"
        "d4\trefs/tags/experimento\n"
        "e5\trefs/tags/v1.0.0-beta\n"
    )
    assert actualizar.ultima(salida) == "0.10.0"
    assert actualizar.ultima("") is None


def test_buscar_pregunta_los_tags_publicados(publicado):
    assert actualizar.buscar() == "10.0.0"


def test_sin_red_avisa_el_error(tmp_path, monkeypatch):
    monkeypatch.setattr(actualizar, "REPO", str(tmp_path / "no-existe"))
    with pytest.raises(OSError):
        actualizar.buscar()


def test_instalar_baja_el_tag_y_corre_su_instalador(publicado, tmp_path):
    marca = tmp_path / "instalada.txt"
    ok, mensaje = actualizar.instalar("9.9.9", entorno={"MARCA": str(marca), "PATH": "/usr/bin:/bin"})
    assert ok, mensaje
    assert marca.read_text().strip() == 'instalada __version__ = "9.9.9"'


def test_un_tag_que_no_trae_su_version_no_se_instala(publicado, tmp_path):
    marca = tmp_path / "instalada.txt"
    ok, mensaje = actualizar.instalar("10.0.0", entorno={"MARCA": str(marca), "PATH": "/usr/bin:/bin"})
    assert not ok and "no se instaló nada" in mensaje
    assert not marca.exists()


def test_una_version_que_no_existe(publicado, tmp_path):
    ok, mensaje = actualizar.instalar("7.7.7", entorno={"MARCA": str(tmp_path / "m"), "PATH": "/usr/bin:/bin"})
    assert not ok and "No se pudo bajar" in mensaje


def test_al_instalar_el_menu_vuelve_al_icono_del_dia(publicado, tmp_path, monkeypatch):
    """instalar.sh deja en el menú el ícono original: en las fiestas, el gorrito se iría hasta reabrir Zonda."""
    puestos = []
    monkeypatch.setattr(actualizar.fiestas, "poner_en_el_menu", lambda: puestos.append(True))
    ok, _mensaje = actualizar.instalar("7.7.7", entorno={"MARCA": str(tmp_path / "m"), "PATH": "/usr/bin:/bin"})
    assert not ok and not puestos  # si no se instaló nada, el menú quedó como estaba
    ok, mensaje = actualizar.instalar("9.9.9", entorno={"MARCA": str(tmp_path / "m"), "PATH": "/usr/bin:/bin"})
    assert ok, mensaje
    assert puestos == [True]


def test_reiniciar_espera_a_que_se_cierre_y_vuelve_a_abrir(tmp_path):
    marca = tmp_path / "abierta"
    lanzador = tmp_path / "zonda"
    lanzador.write_text(f"#!/bin/sh\necho abierta > {marca}\n")
    lanzador.chmod(0o755)
    vieja = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(0.6)"])
    subprocess.Popen(actualizar.comando_reinicio(vieja.pid, [str(lanzador)]))
    time.sleep(0.3)
    assert not marca.exists()  # mientras la vieja sigue abierta, no se abre otra
    vieja.wait()
    fin = time.time() + 5
    while time.time() < fin and not marca.exists():
        time.sleep(0.05)
    assert marca.read_text().strip() == "abierta"


def test_en_mac_se_abre_la_app_y_en_linux_el_comando(monkeypatch, tmp_path):
    monkeypatch.delenv("ZONDA_DIR", raising=False)
    monkeypatch.setattr(actualizar, "HOME", tmp_path)
    monkeypatch.setattr(actualizar.shutil, "which", lambda _comando: None)
    comando = [str(tmp_path / ".local/bin" / actualizar.LANZADOR)]
    monkeypatch.setattr(actualizar, "ES_MAC", True)
    assert actualizar.como_abrir() == comando  # sin la app en Aplicaciones
    app = tmp_path / "Applications" / f"{actualizar.NOMBRE}.app"
    app.mkdir(parents=True)
    assert actualizar.como_abrir() == ["open", "-n", str(app)]
    monkeypatch.setenv("ZONDA_DIR", str(tmp_path / "otros datos"))
    assert actualizar.como_abrir() == comando  # la app no recibiría esa carpeta
    monkeypatch.delenv("ZONDA_DIR")
    monkeypatch.setattr(actualizar, "ES_MAC", False)
    assert actualizar.como_abrir() == comando


@pytest.mark.skipif(sys.platform != "darwin", reason="es cómo se abre una app de Mac")
def test_reiniciar_abre_una_app_de_mac(tmp_path):
    marca, app = tmp_path / "abierta", tmp_path / "con espacios" / "Prueba.app"
    (app / "Contents/MacOS").mkdir(parents=True)
    programa = app / "Contents/MacOS/prueba"
    programa.write_text(f"#!/bin/sh\necho abierta > '{marca}'\n")
    programa.chmod(0o755)
    datos = {"CFBundleExecutable": "prueba", "CFBundleIdentifier": "ar.zonda.prueba", "CFBundlePackageType": "APPL"}
    (app / "Contents/Info.plist").write_bytes(plistlib.dumps(datos | {"LSUIElement": True}))  # sin aparecer en el Dock
    vieja = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(0.6)"])
    subprocess.Popen(actualizar.comando_reinicio(vieja.pid, ["open", "-n", str(app)]))
    time.sleep(0.3)
    assert not marca.exists()
    vieja.wait()
    fin = time.time() + 15
    while time.time() < fin and not marca.exists():
        time.sleep(0.05)
    assert marca.exists()


def test_en_las_pruebas_no_se_consulta_github(monkeypatch):
    # conftest elige una carpeta de datos a mano: ni las pruebas ni las capturas del manual salen a internet
    monkeypatch.delenv("ZONDA_REPO_ACTUALIZACIONES", raising=False)
    assert not actualizar.consultar_habilitado()
    monkeypatch.setenv("ZONDA_REPO_ACTUALIZACIONES", "/un/repo/de/prueba")
    assert actualizar.consultar_habilitado()


def test_desde_el_repo_no_es_la_instalada():
    assert not actualizar.instalada()  # las pruebas corren desde src/: nunca se instala encima
