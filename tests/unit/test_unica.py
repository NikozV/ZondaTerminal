"""Una sola Zonda por carpeta de datos (en Mac): el candado y la llamada a la que ya está abierta."""

import os
import select
import signal
import subprocess
import sys
import time

import pytest

from conftest import REPO
from zonda import cli, config, unica
from zonda import plataforma as cli_plataforma

# Una «Zonda» que toma el candado, abre un programa que la sobrevive (como un ssh-agent) y anota cuando la llaman
ZONDA = """
import os, signal, subprocess, sys, time
from zonda import unica
tomada = unica.tomar()
# Antes de contestar: la prueba llama apenas lee el pid, y si la señal llegaba antes, nadie anotaba nada y se colgaba
# Con os.write: un print adentro de una señal que interrumpe a otro print es un error, y terminaba el programa
signal.signal(unica.LLAMADA, lambda *_: os.write(1, b"me llamaron\\n"))
def cerrarse(*_):  # como Zonda al salir: avisa, y tarda en terminar
    unica.cerrando()
    os.write(1, b"me cierro\\n")
    time.sleep(0.6)
    sys.exit()
signal.signal(signal.SIGTERM, cerrarse)
print(tomada, flush=True)
hijo = subprocess.Popen(["sleep", "20"], start_new_session=True, close_fds=False)
print(hijo.pid, flush=True)
while True:
    time.sleep(0.05)
"""


@pytest.fixture
def abrir(tmp_path, monkeypatch):
    monkeypatch.setattr(unica, "CANDADO", tmp_path / "abierta.lock")
    monkeypatch.setattr(unica, "PEDIDO", tmp_path / "ir-a")
    monkeypatch.setitem(unica._ESTADO, "candado", None)
    de_antes = signal.getsignal(unica.LLAMADA)
    abiertas, hijos = [], []

    def nueva():
        entorno = os.environ | {"ZONDA_DIR": str(tmp_path), "PYTHONPATH": str(REPO / "src")}
        p = subprocess.Popen([sys.executable, "-c", ZONDA], env=entorno, stdout=subprocess.PIPE, text=True)
        abiertas.append(p)
        assert p.stdout.readline() == "True\n"
        hijos.append(int(p.stdout.readline()))
        return p

    yield nueva
    for p in abiertas:
        p.kill()
        p.wait()
        p.stdout.close()
    for pid in hijos:
        os.kill(pid, signal.SIGKILL)
    if unica._ESTADO["candado"]:
        unica._ESTADO["candado"].close()
    signal.signal(unica.LLAMADA, de_antes)


def test_la_segunda_no_abre_y_llama_a_la_primera(abrir):
    primera = abrir()
    assert unica.entrar() is False
    assert primera.stdout.readline() == "me llamaron\n"
    assert primera.poll() is None  # la señal no la termina


def test_si_la_primera_muere_de_golpe_se_puede_volver_a_abrir(abrir):
    primera = abrir()  # y deja un programa suyo corriendo, que no se queda con el candado
    primera.kill()
    primera.wait()
    assert unica.tomar()
    assert unica.CANDADO.read_text() == str(os.getpid())


def test_mientras_arranca_la_llamada_no_la_termina(abrir):
    assert unica.tomar()
    os.kill(os.getpid(), unica.LLAMADA)
    time.sleep(0.05)


def test_si_la_primera_se_esta_cerrando_la_segunda_espera_y_se_abre(abrir):
    primera = abrir()
    primera.terminate()
    assert primera.stdout.readline() == "me cierro\n"
    assert not unica.tomar()  # todavía no terminó
    assert unica.entrar() is True
    assert unica.CANDADO.read_text() == str(os.getpid())
    assert select.select([primera.stdout], [], [], 0)[0] == []  # y no la llamó


def test_si_no_hay_a_quien_llamar_lo_dice(abrir):
    assert not unica.llamar()
    abrir()
    unica.CANDADO.write_text("")
    assert unica.entrar(tope=0.1) is None


def test_si_no_se_puede_poner_el_candado_zonda_abre_igual(abrir, monkeypatch, tmp_path):
    monkeypatch.setattr(unica, "CANDADO", tmp_path / "no existe" / "abierta.lock")
    assert unica.tomar()


def test_al_tocar_un_aviso_le_dice_a_la_primera_a_que_proyecto_ir(abrir, monkeypatch):
    monkeypatch.setattr(cli_plataforma, "ES_MAC", True)
    monkeypatch.setattr(config, "SCRIPT", config.SCRIPT)  # main() lo cambia: que vuelva al de antes
    primera = abrir()
    assert cli.main([str(REPO / "bin" / "zonda"), "--ir-a", "tienda/tarea 1"]) == 0
    assert primera.stdout.readline() == "me llamaron\n"
    assert unica.pedido() == "tienda/tarea 1"
    assert unica.pedido() is None  # una sola vez
    assert cli.main([str(REPO / "bin" / "zonda")]) == 0  # abrirla a mano no lleva a ningún proyecto
    assert unica.pedido() is None


def test_un_pedido_que_nadie_leyo_vence(abrir):
    unica.pedir("tienda")
    hace_rato = time.time() - unica.VENCE - 5
    os.utime(unica.PEDIDO, (hace_rato, hace_rato))
    assert unica.pedido() is None
    assert not unica.PEDIDO.exists()  # y no queda para la próxima


def test_no_llama_a_quien_se_quedo_con_el_numero(abrir, monkeypatch):
    """El número que dejó una Zonda cerrada de golpe puede ser de otro programa: si cambia enseguida, no se lo llama."""
    ajeno = subprocess.Popen(["sleep", "20"])
    unica.CANDADO.write_text(str(ajeno.pid))
    monkeypatch.setattr(unica.time, "sleep", lambda _: unica.CANDADO.write_text(""))
    try:
        assert not unica.llamar()
        assert ajeno.poll() is None
    finally:
        ajeno.kill()
        ajeno.wait()
