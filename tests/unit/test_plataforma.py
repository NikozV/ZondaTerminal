"""Lo que cambia entre Linux y Mac. Lo de Mac se prueba acá haciendo de cuenta (ES_MAC = True) en lo que no
necesita un Mac de verdad; lo demás lo prueba herramientas/mac/probar.sh en un Mac."""

import os
import plistlib
import subprocess
import sys
import time

import pytest

from zonda import plataforma as p
from zonda.sistema import valor_exec


@pytest.fixture
def mac(monkeypatch):
    monkeypatch.setattr(p, "ES_MAC", True)


def test_los_atajos_se_escriben_con_cmd_en_mac(mac):
    assert p.teclas("Nueva terminal (Ctrl+Shift+T)") == "Nueva terminal (Cmd+Shift+T)"
    assert p.teclas("Ctrl+clic   abrir un enlace") == "Cmd+clic   abrir un enlace"


def test_en_linux_quedan_con_ctrl():
    if sys.platform != "darwin":
        assert p.teclas("Ctrl+Shift+T") == "Ctrl+Shift+T"


def test_avisos_en_mac_sin_meter_el_texto_en_el_applescript(mac):
    argv = p.comando_aviso('Título con "comillas"', "texto; y $más")
    assert argv[0] == "osascript"
    assert argv[-2:] == ['Título con "comillas"', "texto; y $más"]  # van como argumentos, tal cual
    assert "comillas" not in " ".join(argv[:-2])


def test_abrir_al_iniciar_sesion_en_mac_es_un_launchagent(mac, tmp_path):
    archivo = p.archivo_autoarranque(tmp_path, tmp_path / ".config", "ar.zonda.Terminal")
    assert archivo == tmp_path / "Library" / "LaunchAgents" / "ar.zonda.Terminal.plist"
    datos = plistlib.loads(
        p.contenido_autoarranque("/Users/ana/.local/bin/zonda", "Zonda", "ar.zonda.Terminal", valor_exec).encode()
    )
    assert datos == {"Label": "ar.zonda.Terminal", "ProgramArguments": ["/Users/ana/.local/bin/zonda"], "RunAtLoad": True}


def test_obsidian_en_mac(mac, tmp_path):
    config, asars = p.rutas_obsidian(tmp_path, tmp_path / ".config")
    assert config == tmp_path / "Library" / "Application Support" / "obsidian"
    assert any("Obsidian.app" in str(a) for a in asars)


def test_la_carpeta_desde_lsof():
    assert p.leer_lsof("p123\nfcwd\nn/Users/ana/proyecto con espacios\n") == "/Users/ana/proyecto con espacios"
    assert p.leer_lsof("") is None


def test_procesos_de_verdad(tmp_path):
    """La carpeta, el comando y la sesión de un proceso (en Linux, de /proc; en Mac, de libproc y ps)."""
    hijo = subprocess.Popen(["sleep", "5"], cwd=tmp_path, start_new_session=True)
    try:
        time.sleep(0.2)
        assert os.path.realpath(p.carpeta_de(hijo.pid)) == os.path.realpath(tmp_path)
        assert os.path.basename(p.comando_de(hijo.pid)[0]) == "sleep"
        assert hijo.pid in p.procesos_de_sesion(os.getsid(hijo.pid))
    finally:
        hijo.kill()
        hijo.wait()
