"""Sesiones: nombres válidos, lo guardado que no cierra, lo que te espera en las otras, y `zt agregar --sesion`."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from zonda import sesiones

REPO = Path(__file__).resolve().parents[2]


def test_nombres():
    assert sesiones.normalizar("  Mi   trabajo ") == "Mi trabajo"
    assert sesiones.error_nombre("", []) == "Ponle un nombre."
    assert sesiones.error_nombre("   ", []) == "Ponle un nombre."
    assert "más corto" in sesiones.error_nombre("x" * 31, [])
    assert sesiones.error_nombre("x" * 30, []) is None
    assert sesiones.error_nombre("trabajo", ["Trabajo"]) == "Ya hay una sesión «trabajo»."  # sin importar mayúsculas
    assert sesiones.error_nombre("TRABAJO", ["Trabajo"], actual="Trabajo") is None  # renombrarla a sí misma
    assert sesiones.error_nombre("Clientes «A»", ["Trabajo"]) is None


@pytest.mark.parametrize(
    ("guardado", "de_proyectos", "esperado"),
    [
        (None, [], (["Principal"], "Principal", {})),  # la primera vez: una sola
        (None, [None, None], (["Principal"], "Principal", {})),  # proyectos de antes, sin sesión
        (
            {"orden": ["Trabajo", "Personal"], "actual": "Personal", "elegidos": {"Trabajo": "api", "Vieja": "x"}},
            ["Trabajo", "Personal"],
            (["Trabajo", "Personal"], "Personal", {"Trabajo": "api"}),
        ),
        ({"orden": ["Trabajo"], "actual": "Borrada"}, ["Trabajo"], (["Trabajo"], "Trabajo", {})),  # la abierta ya no está
        ({"orden": ["Trabajo"]}, ["Trabajo", "Clientes"], (["Trabajo", "Clientes"], "Trabajo", {})),  # la nombra un proyecto
        ({"orden": ["", 3, "  x ", "Trabajo", "Trabajo"]}, [], (["Trabajo"], "Trabajo", {})),  # lo inválido se descarta
        ("basura", [], (["Principal"], "Principal", {})),
    ],
)
def test_lo_guardado_se_arregla_solo(guardado, de_proyectos, esperado):
    assert sesiones.desde_guardado(guardado, de_proyectos) == esperado


def test_a_guardar_y_volver():
    guardado = json.loads(json.dumps(sesiones.a_guardar(["A", "B"], "B", {"A": "web"})))
    assert sesiones.desde_guardado(guardado, ["A"]) == (["A", "B"], "B", {"A": "web"})


def test_lo_que_te_espera_en_las_otras_sesiones():
    estados = [
        ("Trabajo", "api", "listo"),
        ("Trabajo", "api/login", "atencion"),
        ("Trabajo", "web", "trabajando"),  # trabajando no pide que vuelvas
        ("Personal", "zonda", "listo"),  # la abierta no cuenta: lo ves en la lista
        ("Clientes", "x", ""),
    ]
    pendientes = sesiones.pendientes(estados, actual="Personal")
    assert pendientes == {"Trabajo": [("api", "listo"), ("api/login", "atencion")]}
    assert sesiones.describir(pendientes["Trabajo"]) == "api te espera, api/login necesita tu permiso"


def zt(carpeta, *args):
    entorno = dict(os.environ, ZONDA_DIR=str(carpeta))
    return subprocess.run([sys.executable, str(REPO / "bin" / "zt"), *args], env=entorno, capture_output=True, text=True)


def test_zt_agrega_en_una_sesion(tmp_path):
    (tmp_path / "web").mkdir()
    cfg = tmp_path / "cfg"
    assert zt(cfg, "agregar", "web", str(tmp_path / "web")).returncode == 0
    r = zt(cfg, "agregar", "api", str(tmp_path / "web"), "--sesion", "  Mi  trabajo ")
    assert r.returncode == 0 and "(sesión «Mi trabajo»)" in r.stdout
    proyectos = json.loads((cfg / "proyectos.json").read_text())["proyectos"]
    assert [p.get("sesion") for p in proyectos] == [None, "Mi trabajo"]  # sin sesión: Zonda la pone en la abierta
    lista = zt(cfg, "lista").stdout
    assert "[la abierta]" in lista and "[Mi trabajo]" in lista
    r = zt(cfg, "agregar", "otro", str(tmp_path / "web"), "-s", "   ")
    assert r.returncode == 1 and "entre 1 y 30" in r.stderr + r.stdout
