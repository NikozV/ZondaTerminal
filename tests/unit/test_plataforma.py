"""Lo que cambia entre Linux y Mac. Lo de Mac se prueba acá haciendo de cuenta (ES_MAC = True) en lo que no
necesita un Mac de verdad; lo demás lo prueba herramientas/mac/probar.sh en un Mac."""

import os
import plistlib
import subprocess
import sys
import time

import pytest

from zonda import avisos_mac, sistema
from zonda import plataforma as p
from zonda.sistema import valor_exec


@pytest.fixture
def mac(monkeypatch):
    monkeypatch.setattr(p, "ES_MAC", True)


@pytest.mark.parametrize(
    ("en_linux", "en_mac"),
    [
        ("Nueva terminal (Ctrl+Shift+T)", "Nueva terminal (⌘T)"),
        ("Terminales (Ctrl+Shift+D alterna con Cambios)", "Terminales (⇧⌘G alterna con Cambios)"),
        ("Ctrl+RePág / AvPág", "⇧⌘[ / ⇧⌘]"),
        ("Subir   (Ctrl+Shift+RePág)", "Subir   (⌥⇧⌘↑)"),
        ("Ctrl+Shift+C / V", "⌘C / ⌘V"),
        ("Alt+1 … Alt+9", "⌘1 … ⌘9"),
        ("Alt+← / Alt+→", "⌘[ / ⌘]"),
        ("Alt+flechas", "⌥⌘ + flechas"),
        ("Ctrl+clic", "⌘ + clic"),
        ("Ctrl + / − / 0", "⌘ + / − / 0"),
        ("Commit (Ctrl+Enter)", "Commit (⌘Enter)"),
        ("Ajustes (o `Ctrl+,`)", "Ajustes (o `⌘,`)"),
    ],
)
def test_los_atajos_se_escriben_como_en_mac(mac, en_linux, en_mac):
    assert p.teclas(en_linux) == en_mac


def test_no_hay_dos_atajos_iguales_en_mac():
    assert len(set(p.ATAJOS_MAC.values())) == len(p.ATAJOS_MAC)


def test_en_linux_quedan_con_ctrl():
    if sys.platform != "darwin":
        assert p.teclas("Ctrl+Shift+T") == "Ctrl+Shift+T"


def test_avisos_en_mac_sin_meter_el_texto_en_el_applescript(mac):
    argv = p.comando_aviso('Título con "comillas"', "texto; y $más")
    assert argv[0] == "osascript"
    assert argv[-2:] == ['Título con "comillas"', "texto; y $más"]  # van como argumentos, tal cual
    assert "comillas" not in " ".join(argv[:-2])


def test_el_recordatorio_en_mac_suena_y_avisa(monkeypatch):
    hecho = []
    monkeypatch.delenv("ZONDA_DIR", raising=False)
    monkeypatch.setattr(sistema, "ES_MAC", True)
    monkeypatch.setattr(sistema, "tocar", lambda sonido: hecho.append(sonido))
    monkeypatch.setattr(avisos_mac, "mandar", lambda titulo, texto, grupo, proyecto: hecho.append([titulo, texto, proyecto]))
    sistema.avisar("Recordatorio", "Llamar a Marta", sonido=sistema.SONIDO_RECORDATORIO)
    sistema.avisar("tienda", "Claude terminó", grupo="tienda", proyecto="tienda")
    assert hecho == [
        sistema.SONIDO_RECORDATORIO,
        ["Recordatorio", "Llamar a Marta", None],
        ["tienda", "Claude terminó", "tienda"],
    ]


def test_en_mac_el_icono_salta_en_el_dock(monkeypatch):
    pedidos = []
    monkeypatch.setattr(sistema, "ES_MAC", True)
    monkeypatch.setattr(sistema, "mover_icono_dock", pedidos.append)
    monkeypatch.setenv("ZONDA_DIR", "/tmp/otra")
    sistema.pedir_atencion(True)
    assert pedidos == []  # en las pruebas no se mueve nada
    monkeypatch.delenv("ZONDA_DIR")
    sistema.pedir_atencion(True)
    sistema.pedir_atencion(False)
    assert pedidos == [True, False]


def test_si_ps_no_contesta_se_sabe_que_no_se_pueden_ver(mac, monkeypatch):
    """Quien cierra un panel tiene que enterarse: con una lista vacía no cerraría ni su shell."""

    def colgado(*_a, **_k):
        raise subprocess.TimeoutExpired("ps", 5)

    monkeypatch.setattr(p.subprocess, "run", colgado)
    with pytest.raises(OSError, match="ps no contestó"):
        p.procesos_de_sesion(1)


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


def test_los_argumentos_y_las_variables_de_un_proceso_de_verdad():
    codigo = "import time; time.sleep(5)"
    hijo = subprocess.Popen([sys.executable, "-c", codigo], env=os.environ | {"CLAUDE_CONFIG_DIR": "/casa/mi cuenta"})
    try:
        time.sleep(0.5)
        assert p.comando_de(hijo.pid)[1:] == ["-c", codigo]  # enteros, aunque tengan espacios
        assert p.entorno_de(hijo.pid)["CLAUDE_CONFIG_DIR"] == "/casa/mi cuenta"
    finally:
        hijo.kill()
        hijo.wait()
    assert p.comando_de(hijo.pid) == [] and p.entorno_de(hijo.pid) is None


@pytest.mark.skipif(not p.ES_MAC, reason="solo en Mac")
def test_en_mac_no_se_abre_un_ps_por_cada_terminal(monkeypatch):
    monkeypatch.setattr(p.subprocess, "run", lambda *_, **__: pytest.fail("abrió otro programa"))
    assert p.comando_de(os.getpid()) and p.entorno_de(os.getpid())


def test_leer_lo_que_da_mac_de_un_proceso():
    def crudo(cuantos, *partes):
        return cuantos.to_bytes(4, sys.byteorder) + b"/bin/claude\0\0\0\0" + b"".join(x + b"\0" for x in partes)

    assert p.leer_procargs(crudo(2, b"claude", b"arregla el test", b"A=1", b"B=x=y")) == (
        ["claude", "arregla el test"],
        ["A=1", "B=x=y"],
    )
    # Un programa que se cambia el nombre deja en cero lo que sobra de sus argumentos
    assert p.leer_procargs(crudo(3, b"gemini", b"", b"", b"", b"A=1")) == (["gemini"], ["A=1"])
    assert p.leer_procargs(b"") is None and p.leer_procargs(crudo(0)) is None


def test_el_llavero_solo_en_mac(monkeypatch):
    pedidos = []

    def security(argv, **_):
        pedidos.append(argv)
        esta = argv[argv.index("-a") + 1] == "ana" and argv[argv.index("-s") + 1] == "esta"  # por usuario y por nombre
        return subprocess.CompletedProcess(argv, 0 if esta else 44, "secreto\n" if esta else "", "")

    monkeypatch.setattr(p.subprocess, "run", security)
    monkeypatch.setattr(p.getpass, "getuser", lambda: "ana")
    monkeypatch.setattr(p, "ES_MAC", False)
    assert p.clave_del_llavero("esta") is None and pedidos == []
    monkeypatch.setattr(p, "ES_MAC", True)
    assert p.clave_del_llavero("esta") == "secreto"
    assert p.clave_del_llavero("no esta") is None
