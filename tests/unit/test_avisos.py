"""Los avisos del escritorio: de Zonda (agrupados y con su ícono), uno por proyecto, y nunca desde las pruebas."""

import subprocess

import pytest

from zonda import ID_APP, sistema


class _Proceso:
    """Un notify-send de mentira: anota con qué lo llamaron y contesta el id que le daría el escritorio."""

    llamadas = []

    def __init__(self, argumentos, **_):
        self.llamadas.append(argumentos)
        self.id = 40 + len(self.llamadas)

    def communicate(self, timeout=None):
        return f"{self.id}\n", None


@pytest.fixture
def escritorio(monkeypatch):
    monkeypatch.delenv("ZONDA_DIR", raising=False)
    monkeypatch.setattr(sistema, "_ULTIMO_AVISO", {})
    monkeypatch.setattr(_Proceso, "llamadas", [])
    monkeypatch.setattr(subprocess, "Popen", _Proceso)
    return _Proceso.llamadas


def test_el_aviso_dice_que_es_de_zonda():
    argumentos = sistema.argumentos_aviso("tienda", "Claude terminó")
    assert f"string:desktop-entry:{ID_APP}" in argumentos
    assert argumentos[-3:] == ["--", "tienda", "Claude terminó"]
    assert "-r" not in argumentos


def test_un_proyecto_que_empieza_con_guion_no_es_una_opcion():
    argumentos = sistema.argumentos_aviso("-rf", "hola")
    assert argumentos.index("--") < argumentos.index("-rf")


def test_los_del_mismo_proyecto_se_reemplazan(escritorio):
    sistema.avisar("tienda", "Claude terminó", grupo="tienda").join()
    sistema.avisar("blog", "Codex terminó", grupo="blog").join()
    sistema.avisar("tienda", "Claude necesita tu permiso", grupo="tienda").join()
    primero, otro, segundo = escritorio
    assert "-r" not in primero and "-r" not in otro
    assert segundo[segundo.index("-r") + 1] == "41"  # reemplaza el primero de «tienda», no el de «blog»


def test_sin_grupo_no_reemplaza(escritorio):
    sistema.avisar("Zonda", "uno").join()
    sistema.avisar("Zonda", "dos").join()
    assert all("-r" not in a for a in escritorio)


def test_las_pruebas_no_avisan_en_tu_escritorio(escritorio, monkeypatch, tmp_path):
    monkeypatch.setenv("ZONDA_DIR", str(tmp_path / "cfg"))
    assert sistema.avisar("tienda", "Claude terminó", grupo="tienda") is None
    monkeypatch.setenv("ZONDA_AVISOS", str(tmp_path / "avisos.log"))
    sistema.avisar("tienda", "Claude necesita tu permiso")
    assert escritorio == []
    assert (tmp_path / "avisos.log").read_text(encoding="utf-8") == "tienda | Claude necesita tu permiso\n"


def test_sin_notify_send_no_pasa_nada(escritorio, monkeypatch):
    def falta(*_, **__):
        raise FileNotFoundError("notify-send")

    monkeypatch.setattr(subprocess, "Popen", falta)
    assert sistema.avisar("tienda", "hola", grupo="tienda") is None
