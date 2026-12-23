"""Los avisos en Mac: los manda una app aparte, y si no puede, van como antes. Acá esa app es un script de mentira: nunca
llega un aviso de verdad."""

import os
import subprocess

import pytest

from zonda import avisos_mac


@pytest.fixture
def antes(monkeypatch):
    """Lo que se mandó por osascript."""
    mandados = []
    monkeypatch.setattr(avisos_mac, "_como_antes", lambda titulo, texto: mandados.append((titulo, texto)))
    return mandados


@pytest.fixture
def falso(monkeypatch, tmp_path):
    """Un programa de avisos de mentira: anota con qué lo llamaron y sale con ese código."""

    def poner(codigo=0, dice=""):
        programa = tmp_path / "avisos"
        programa.write_text(f"#!/bin/sh\nprintf '%s\\n' \"$@\" > '{tmp_path}/llamada'\necho '{dice}'\nexit {codigo}\n")
        programa.chmod(0o755)
        monkeypatch.setattr(avisos_mac, "programa", lambda: str(programa))
        return tmp_path / "llamada"

    return poner


def test_lo_manda_la_app_con_el_proyecto(falso, antes):
    llamada = falso(0)
    avisos_mac._mandar(avisos_mac.programa(), "tienda", 'terminó "todo"; $x', "tienda", "tienda/tarea 1")
    assert llamada.read_text().splitlines() == ["avisar", "tienda", 'terminó "todo"; $x', "tienda", "tienda/tarea 1"]
    assert antes == []


@pytest.mark.parametrize(
    ("codigo", "como_antes"),
    [(3, True), (1, True), (4, False)],
    ids=["sin permiso", "falló", "los apagaste"],
)
def test_si_no_pudo_va_como_antes_salvo_que_los_hayas_apagado(falso, antes, codigo, como_antes):
    falso(codigo)
    avisos_mac._mandar(avisos_mac.programa(), "tienda", "Claude terminó", "tienda", "tienda")
    assert antes == ([("tienda", "Claude terminó")] if como_antes else [])


def test_si_la_app_no_esta_va_como_antes(monkeypatch, antes):
    monkeypatch.setattr(avisos_mac, "programa", lambda: None)
    avisos_mac.mandar("tienda", "Claude terminó", "tienda", "tienda")
    avisos_mac._mandar("/no/existe", "blog", "Codex terminó", "blog", "blog")
    assert antes == [("tienda", "Claude terminó"), ("blog", "Codex terminó")]


@pytest.mark.parametrize(("dice", "estado"), [("permitido", "permitido"), ("sin-pedir", "sin-pedir"), ("cualquiera", None)])
def test_el_estado_es_uno_de_los_que_conoce(falso, dice, estado):
    llamada = falso(0, dice)
    assert avisos_mac.estado() == estado
    assert llamada.read_text() == "estado\n"


def test_solo_con_la_zonda_instalada_en_un_mac(monkeypatch, tmp_path):
    app = tmp_path / "Applications" / f"{avisos_mac.NOMBRE}.app/Contents/Helpers/{avisos_mac.NOMBRE}.app/Contents/MacOS/avisos"
    app.parent.mkdir(parents=True)
    monkeypatch.setattr(avisos_mac, "HOME", tmp_path)
    monkeypatch.setattr(avisos_mac, "ES_MAC", True)
    monkeypatch.delenv("ZONDA_DIR")
    assert avisos_mac.programa() is None  # no se compiló
    app.write_text("")
    app.chmod(0o755)
    assert avisos_mac.programa() == str(app)
    monkeypatch.setenv("ZONDA_DIR", str(tmp_path))
    assert avisos_mac.programa() is None  # las pruebas y las capturas no mandan avisos
    monkeypatch.delenv("ZONDA_DIR")
    monkeypatch.setattr(avisos_mac, "ES_MAC", False)
    assert avisos_mac.programa() is None and avisos_mac.estado() is None and avisos_mac.pedir_permiso() is None


def test_como_antes_es_osascript(monkeypatch):
    pedidos = []
    monkeypatch.setattr(subprocess, "Popen", lambda argv, **_: pedidos.append(argv))
    avisos_mac._como_antes("tienda", "Claude terminó")
    assert pedidos[0][0] == "osascript" and pedidos[0][-2:] == ["tienda", "Claude terminó"]
    assert os.environ.get("ZONDA_DIR")  # la carpeta de prueba sigue puesta
