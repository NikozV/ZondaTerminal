"""Los atajos en Mac: con Cmd, como en iTerm. Se prueban haciendo de cuenta que la tecla principal es Cmd."""

import pytest

from zonda.ui import atajos
from zonda.ui.gtk import Gdk

CMD, SHIFT = Gdk.ModifierType.MOD2_MASK, Gdk.ModifierType.SHIFT_MASK
OPCION, CONTROL = Gdk.ModifierType.MOD1_MASK, Gdk.ModifierType.CONTROL_MASK


@pytest.fixture(autouse=True)
def cmd(monkeypatch):
    monkeypatch.setattr(atajos, "primario", lambda: CMD)


@pytest.mark.parametrize(
    ("estado", "tecla", "en_linux"),
    [
        (CMD, "t", (CMD | SHIFT, "t")),  # nueva terminal
        (CMD, "d", (CMD | SHIFT, "e")),  # dividir al lado y abajo, como iTerm
        (CMD | SHIFT, "d", (CMD | SHIFT, "o")),
        (CMD | SHIFT, "Return", (CMD | SHIFT, "x")),
        (CMD | SHIFT, "g", (CMD | SHIFT, "d")),  # Terminales / Cambios
        (CMD | OPCION, "Left", (OPCION, "Left")),
        (CMD, "3", (OPCION, "3")),
        (CMD | SHIFT, "braceleft", (CMD, "Page_Up")),  # con Shift, [ llega como {
        (CMD | SHIFT | OPCION, "Down", (CMD | SHIFT, "Page_Down")),
        (CMD, "comma", (CMD, "comma")),  # los que son iguales: Ajustes, los atajos, la letra
        (CMD | SHIFT, "question", (CMD | SHIFT, "question")),
        (CMD, "plus", (CMD, "plus")),
        (0, "F1", (0, "F1")),
    ],
)
def test_cada_atajo_es_el_suyo_de_linux(estado, tecla, en_linux):
    mods, k = atajos.en_linux(estado, Gdk.keyval_from_name(tecla))
    assert (int(mods), Gdk.keyval_name(k)) == (int(en_linux[0]), en_linux[1])


@pytest.mark.parametrize(
    ("estado", "tecla", "codigo"),
    [
        (CMD, "Left", b"\x01"),
        (CMD, "Right", b"\x05"),
        (CMD, "BackSpace", b"\x15"),
        (CMD, "s", None),
        (CMD | SHIFT, "Left", None),
        (CMD | OPCION, "Left", None),  # cambia de panel
        (OPCION, "Left", None),
        (0, "Left", None),
    ],
)
def test_cmd_va_por_lineas(estado, tecla, codigo):
    assert atajos.por_linea(estado, Gdk.keyval_from_name(tecla)) == codigo


@pytest.mark.parametrize(
    ("estado", "tecla"),
    [
        (CONTROL, "c"),  # corta un comando
        (CONTROL | SHIFT, "t"),
        (CONTROL | CMD, "f"),  # la pantalla completa de Mac
        (OPCION, "Left"),  # salta una palabra
        (OPCION, "2"),  # escribe un signo
        (SHIFT, "a"),
        (CMD | SHIFT, "t"),  # el de Linux, cambiando Ctrl por Cmd: en Mac va sin Shift
        (CMD | SHIFT, "w"),
    ],
)
def test_lo_demas_no_es_de_zonda(estado, tecla):
    assert atajos.en_linux(estado, Gdk.keyval_from_name(tecla)) is None
