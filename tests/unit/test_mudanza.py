"""La mudanza desde Orquesta (el nombre anterior): tus datos pasan a la carpeta nueva sin perder nada."""

import subprocess
import sys
import time

import pytest

from zonda import config, mudanza

pytestmark = pytest.mark.skipif(sys.platform == "darwin", reason="la mudanza desde Orquesta es solo de Linux")


@pytest.fixture
def casa(tmp_path, monkeypatch):
    """Una carpeta personal de mentira con una instalación de Orquesta."""
    vieja, nueva = tmp_path / ".config" / "orquesta", tmp_path / ".config" / "zonda"
    vieja.mkdir(parents=True)
    (vieja / "proyectos.json").write_text('{"proyectos": [{"nombre": "web"}]}')
    (vieja / "sesion.json").write_text('{"version": 1}')
    (vieja / "orquesta.log").write_text("un error viejo\n")
    (vieja / "claude-hooks.json").write_text('{"hooks": "~/.local/bin/orquesta --hook"}')
    (vieja / "scroll").mkdir()
    (vieja / "scroll" / "a1.txt").write_text("lo que había en pantalla")
    monkeypatch.delenv("ZONDA_DIR", raising=False)
    monkeypatch.setattr(config, "DIR", nueva)
    monkeypatch.setattr(config, "AUTOSTART", tmp_path / ".config" / "autostart" / "zonda.desktop")
    monkeypatch.setattr(mudanza, "VIEJA", vieja)
    monkeypatch.setattr(mudanza, "CACHE_VIEJA", tmp_path / ".cache" / "orquesta")
    monkeypatch.setattr(mudanza, "AUTOSTART_VIEJO", tmp_path / ".config" / "autostart" / "orquesta.desktop")
    monkeypatch.setattr(mudanza, "PAQUETE_VIEJO", tmp_path / ".local" / "share" / "orquesta")
    bin_ = tmp_path / ".local" / "bin"
    monkeypatch.setattr(mudanza, "INSTALACION_VIEJA", [(bin_ / "orquesta", "Lanzador de Orquesta"), (bin_ / "orq", "Orquesta")])
    monkeypatch.setattr(mudanza, "orquesta_abierta", lambda: False)
    return tmp_path


def test_pasa_todo_a_la_carpeta_nueva(casa):
    assert mudanza.mudar() == "hecha"
    nueva = config.DIR
    assert not mudanza.VIEJA.exists()
    assert '"web"' in (nueva / "proyectos.json").read_text()
    assert (nueva / "sesion.json").exists() and (nueva / "scroll" / "a1.txt").read_text() == "lo que había en pantalla"
    assert (nueva / "zonda.log").read_text() == "un error viejo\n"
    assert not (nueva / "claude-hooks.json").exists(), "nombra al comando viejo: se rehace al abrir"
    assert mudanza.mudar() == "nada", "la segunda vez no hay nada que hacer"


def test_con_orquesta_abierta_no_toca_nada(casa, monkeypatch):
    monkeypatch.setattr(mudanza, "orquesta_abierta", lambda: True)
    assert mudanza.mudar() == "esperar"
    assert (mudanza.VIEJA / "sesion.json").exists() and not config.DIR.exists()


def test_si_ya_habia_algo_en_la_nueva_suma_lo_que_falta_sin_pisar(casa):
    config.DIR.mkdir(parents=True)
    (config.DIR / "proyectos.json").write_text('{"proyectos": [{"nombre": "agregado con zt"}]}')
    assert mudanza.mudar() == "hecha"
    assert "agregado con zt" in (config.DIR / "proyectos.json").read_text()
    assert (config.DIR / "sesion.json").exists() and (config.DIR / "scroll" / "a1.txt").exists()
    assert (mudanza.VIEJA / "proyectos.json").exists(), "lo que no se pudo pasar queda en la vieja, no se pierde"


def test_borra_la_instalacion_vieja_solo_si_es_de_orquesta(casa):
    bin_ = casa / ".local" / "bin"
    bin_.mkdir(parents=True)
    (bin_ / "orquesta").write_text('"""Lanzador de Orquesta: busca el paquete…"""')
    (bin_ / "orq").write_text("#!/bin/sh\necho otro programa que se llama igual\n")
    (mudanza.PAQUETE_VIEJO / "orquesta").mkdir(parents=True)
    (mudanza.PAQUETE_VIEJO / "orquesta" / "__init__.py").write_text("")
    mudanza.AUTOSTART_VIEJO.parent.mkdir(parents=True)
    mudanza.AUTOSTART_VIEJO.write_text("[Desktop Entry]\nName=Orquesta\n")
    mudanza.mudar()
    assert not (bin_ / "orquesta").exists() and not mudanza.PAQUETE_VIEJO.exists()
    assert (bin_ / "orq").exists(), "no es nuestro: no se toca"
    assert not mudanza.AUTOSTART_VIEJO.exists() and "Zonda" in config.AUTOSTART.read_text()


def test_reconoce_a_orquesta_abierta_pero_no_a_sus_hooks(tmp_path):
    lanzador = tmp_path / "bin" / "orquesta"
    lanzador.parent.mkdir()
    lanzador.write_text("import time\ntime.sleep(20)\n")
    hook = subprocess.Popen([sys.executable, str(lanzador), "--hook"])
    try:
        time.sleep(0.3)
        assert not mudanza.orquesta_abierta(), "un hook termina enseguida: no cuenta"
    finally:
        hook.kill()
        hook.wait()
    app = subprocess.Popen([sys.executable, str(lanzador)])
    try:
        time.sleep(0.3)
        assert mudanza.orquesta_abierta()
    finally:
        app.kill()
        app.wait()
