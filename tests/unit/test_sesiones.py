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
    assert sesiones.desde_guardado(guardado, de_proyectos)[:3] == esperado


def test_a_guardar_y_volver():
    estilos = {"A": {"color": "#57ab5a"}, "B": {"color": "#e5534b", "imagen": "0" * 32 + ".png"}}
    guardado = json.loads(json.dumps(sesiones.a_guardar(["A", "B"], "B", {"A": "web"}, estilos)))
    assert sesiones.desde_guardado(guardado, ["A"]) == (["A", "B"], "B", {"A": "web"}, estilos)


def test_los_estilos_raros_se_descartan():
    guardado = {
        "orden": ["A", "B", "C"],
        "estilos": {
            "A": {"color": "#ABCDEF", "imagen": "../../.ssh/id_rsa"},  # una ruta no: solo la copia de Zonda
            "B": {"color": "rojo", "imagen": "f" * 32 + ".png"},
            "C": "basura",
            "Borrada": {"color": "#000000"},
        },
    }
    assert sesiones.desde_guardado(guardado, [])[3] == {"A": {"color": "#abcdef"}, "B": {"imagen": "f" * 32 + ".png"}}


def test_colores_e_inicial():
    orden = ["Principal", "Trabajo", "Personal"]
    assert sesiones.color_de("Principal", orden, {}) == sesiones.COLORES[0]  # sin elegir: según su lugar
    assert sesiones.color_de("Personal", orden, {}) == sesiones.COLORES[2]
    assert sesiones.color_de("Trabajo", orden, {"Trabajo": {"color": "#123456"}}) == "#123456"
    assert sesiones.color_libre([]) == sesiones.COLORES[0]
    assert sesiones.color_libre([sesiones.COLORES[0].upper(), sesiones.COLORES[1]]) == sesiones.COLORES[2]
    assert sesiones.color_libre(sesiones.COLORES) in sesiones.COLORES  # todos usados: repite
    assert sesiones.inicial("trabajo") == "T"
    assert sesiones.inicial("«Clientes»") == "C"
    assert sesiones.inicial("2026") == "2"
    assert sesiones.inicial("«»") == "·"


def test_el_resumen_de_la_tarjeta():
    assert sesiones.resumen([("api", "listo")]) == "te espera"
    assert sesiones.resumen([("api", "atencion")]) == "necesita tu permiso"
    assert sesiones.resumen([("api", "listo"), ("web", "atencion")]) == "2 te esperan"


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


def test_nombres_que_no_sirven_para_un_proyecto(tmp_path):
    """«..» sacaba las tareas de zonda-tareas, «-x» se lee como una opción, y zt dejaba pasar «web\\n»."""
    from zonda.config import problema_con_nombre

    for bueno in ("web", "tienda-web", "v1.2", "año_2026", "a" * 64):
        assert problema_con_nombre(bueno) is None, bueno
    malos = {".": "empezar", "..": "empezar", ".oculto": "empezar", "-x": "empezar", "--help": "empezar", "a" * 65: "64"}
    malos |= {"web\n": "solo puede", "con espacio": "solo puede", "a/b": "solo puede", "": "Escribe"}
    for malo, motivo in malos.items():
        assert motivo in (problema_con_nombre(malo) or ""), malo
    (tmp_path / "web").mkdir()
    cfg = tmp_path / "cfg"
    for malo in ("..", "-x", "web\n", "a" * 65):
        r = zt(cfg, "agregar", "--", malo, str(tmp_path / "web"))  # con -- llega hasta la revisión de zt
        assert r.returncode == 1 and "solo puede tener" in r.stdout + r.stderr, malo
    assert not (cfg / "proyectos.json").exists()
