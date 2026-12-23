"""El gorrito del ícono: se pone y se saca solo por la fecha, y nunca pisa un ícono que no sea de Zonda."""

import os
import runpy
import subprocess
import sys
from datetime import date

import pytest

from conftest import REPO
from zonda import ICONO, fiestas


@pytest.mark.parametrize(
    ("dia", "gorro"),
    [("2026-12-07", False), ("2026-12-08", True), ("2026-12-31", True), ("2027-01-06", True), ("2027-01-07", False)],
)
def test_del_8_de_diciembre_a_reyes(monkeypatch, dia, gorro):
    monkeypatch.setenv("ZONDA_HOY", dia)
    assert fiestas.en_fiestas(date.fromisoformat(dia)) is gorro
    assert fiestas.icono() == (fiestas.CON_GORRO if gorro else ICONO)


def test_en_las_pruebas_y_las_capturas_siempre_el_original(monkeypatch):
    monkeypatch.delenv("ZONDA_HOY", raising=False)
    assert fiestas.icono() == ICONO
    assert fiestas.poner_en_el_menu() is False  # con ZONDA_DIR no se toca el menú de verdad


def test_el_del_menu_va_y_vuelve(monkeypatch, tmp_path):
    destino = tmp_path / "hicolor" / "scalable" / "apps" / "zonda.svg"
    destino.parent.mkdir(parents=True)
    assert fiestas.poner_en_el_menu(destino) is False  # no está instalada
    destino.write_bytes(ICONO.read_bytes())
    monkeypatch.setenv("ZONDA_HOY", "2026-12-24")
    assert fiestas.poner_en_el_menu(destino) is True
    assert destino.read_bytes() == fiestas.CON_GORRO.read_bytes()
    assert fiestas.poner_en_el_menu(destino) is False  # ya está
    monkeypatch.setenv("ZONDA_HOY", "2027-01-07")
    assert fiestas.poner_en_el_menu(destino) is True
    assert destino.read_bytes() == ICONO.read_bytes()


def test_un_icono_tuyo_no_se_toca(monkeypatch, tmp_path):
    monkeypatch.setenv("ZONDA_HOY", "2026-12-24")
    destino = tmp_path / "hicolor" / "scalable" / "apps" / "zonda.svg"
    destino.parent.mkdir(parents=True)
    destino.write_text("<svg>el mío</svg>")
    assert fiestas.poner_en_el_menu(destino) is False
    assert destino.read_text() == "<svg>el mío</svg>"


EN_EL_DOCK = """
import ctypes, sys
import gi
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf
from zonda import plataforma

ctypes.CDLL("/System/Library/Frameworks/AppKit.framework/AppKit")  # en Zonda ya lo cargó GTK
mandar, _clase, app = plataforma._appkit()
mandar(app, b"setActivationPolicy:", ctypes.c_bool, 2)  # sin aparecer en el Dock de quien corre las pruebas


def puesto():
    tiff = mandar(mandar(app, b"applicationIconImage", ctypes.c_void_p), b"TIFFRepresentation", ctypes.c_void_p)
    return ctypes.string_at(mandar(tiff, b"bytes", ctypes.c_void_p), mandar(tiff, b"length", ctypes.c_long))


siempre = puesto()
png = GdkPixbuf.Pixbuf.new_from_file_at_size(sys.argv[1], 512, 512).save_to_bufferv("png", [], [])[1]
plataforma.poner_icono_dock(png)
con_gorro = puesto()
assert con_gorro != siempre, "no cambió"
plataforma.poner_icono_dock(b"no es una imagen")
assert puesto() == con_gorro, "algo que no es una imagen no lo cambia"
plataforma.poner_icono_dock(None)
assert puesto() == siempre, "no volvió el de la app"
"""


@pytest.mark.skipif(sys.platform != "darwin", reason="es el Dock de Mac")
def test_en_mac_el_del_dock_va_y_vuelve():
    r = subprocess.run(
        [sys.executable, "-c", EN_EL_DOCK, str(fiestas.CON_GORRO)],
        env=os.environ | {"PYTHONPATH": str(REPO / "src")},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert r.returncode == 0, r.stderr


@pytest.mark.parametrize("nombre", ["zonda.svg", "zonda-beta.svg"])
def test_los_dibujos_salen_de_los_originales(nombre):
    """Si cambia el ícono, hay que volver a correr herramientas/icono_navidad.py."""
    con_gorro = runpy.run_path(str(REPO / "herramientas" / "icono_navidad.py"))["con_gorro"]
    iconos = ICONO.parent
    assert (iconos / "navidad" / nombre).read_text("utf-8") == con_gorro((iconos / nombre).read_text("utf-8"))
