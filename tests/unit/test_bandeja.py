"""La bandeja de agentes: quién va primero y qué dice."""

import pytest

from zonda import bandeja as b


def test_en_que_grupo_va_cada_uno():
    assert b.grupo_de("atencion", False) == "permiso"
    assert b.grupo_de("listo", True) == "termino"
    assert b.grupo_de("listo", False) == "visto"
    assert b.grupo_de("trabajando", True) == "trabajando"
    assert b.grupo_de("inactivo", True) is None


def test_primero_lo_que_te_espera_y_hace_mas():
    a = [
        b.Agente("visto", 10, "v1"),
        b.Agente("visto", 20, "v2"),
        b.Agente("trabajando", 5, "t"),
        b.Agente("termino", 9, "f2"),
        b.Agente("termino", 3, "f1"),
        b.Agente("permiso", 30, "p"),
    ]
    assert [x.panel for x in b.ordenar(a)] == ["p", "f1", "f2", "t", "v2", "v1"]
    assert b.te_esperan(a) == 3


@pytest.mark.parametrize(
    ("segundos", "texto"),
    [(-50, "ahora"), (59, "ahora"), (60, "1 min"), (3600, "1 h"), (7500, "2 h 5 min"), (90_000, "1 día"), (200_000, "2 días")],
)
def test_cuanto_hace(segundos, texto):
    assert b.cuanto(segundos) == texto


def test_lo_que_dice():
    assert b.describir("permiso", 200) == "necesita tu permiso hace 3 min"
    assert b.describir("trabajando", 7200) == "trabajando desde hace 2 h"
    assert b.describir("termino", 5) == "terminó recién"
    assert b.describir("trabajando", 5) == "empezó recién"
