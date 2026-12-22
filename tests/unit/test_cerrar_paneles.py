"""Cerrar un panel cierra todo lo que corría en él, aunque un programa ignore SIGHUP y SIGTERM (un agente colgado)."""

import os
import signal
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest

from zonda.ui.panel import Panel, rematar, rematar_al_salir

pytestmark = pytest.mark.skipif(sys.platform == "darwin", reason="usa /proc para ver si el proceso sigue")

# Una «shell» con su propia sesión (como las de VTE) que deja corriendo un programa que no se deja cerrar
TERCO = "import signal, time; [signal.signal(s, signal.SIG_IGN) for s in (signal.SIGHUP, signal.SIGTERM)]; time.sleep(60)"


@pytest.fixture
def panel_con_un_terco():
    shell = subprocess.Popen(
        ["sh", "-c", f'{sys.executable} -c "{TERCO}" & echo $!; wait'],
        stdout=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    terco = int(shell.stdout.readline())
    time.sleep(0.3)  # que alcance a ignorar las señales
    yield SimpleNamespace(pid=shell.pid, id="prueba"), shell, terco
    for pid in (terco, shell.pid):
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
    shell.wait()


def vivo(pid):
    """Si sigue corriendo (un zombi ya terminó: solo falta que lo recojan)."""
    try:
        with open(f"/proc/{pid}/stat") as f:
            stat = f.read()
    except OSError:
        return False
    return stat[stat.rfind(")") + 2] != "Z"


def esperar(condicion, tope=5):
    limite = time.monotonic() + tope
    while time.monotonic() < limite:
        if condicion():
            return True
        time.sleep(0.05)
    return condicion()


def test_lo_que_ignora_sigterm_se_remata(panel_con_un_terco):
    panel, shell, terco = panel_con_un_terco
    cerrado = Panel.matar(panel)
    assert cerrado == (shell.pid, cerrado[1]) and terco in cerrado[1]
    assert shell.wait(5) is not None  # la shell sí se cierra
    time.sleep(0.3)
    assert vivo(terco), "el programa terco ignoró SIGHUP y SIGTERM (si no, la prueba no prueba nada)"
    rematar(shell.pid)  # lo que hace el panel a los ESPERA_KILL segundos
    assert esperar(lambda: not vivo(terco)), "SIGKILL lo cierra"


def test_al_salir_se_espera_un_rato_y_se_remata(panel_con_un_terco):
    panel, shell, terco = panel_con_un_terco
    cerrado = Panel.matar(panel)
    shell.wait(5)
    rematar_al_salir([cerrado], espera=0.5)
    assert esperar(lambda: not vivo(terco)), "al salir de Zonda no queda nada corriendo"


def test_al_salir_sin_nada_terco_no_se_espera():
    with subprocess.Popen(["sleep", "30"], start_new_session=True) as shell:
        cerrado = Panel.matar(SimpleNamespace(pid=shell.pid, id="prueba"))
        shell.wait(5)
        antes = time.monotonic()
        rematar_al_salir([cerrado], espera=3)
        assert time.monotonic() - antes < 0.5


def test_un_panel_ya_cerrado_no_hace_nada():
    assert Panel.matar(SimpleNamespace(pid=None, id="prueba")) is None
