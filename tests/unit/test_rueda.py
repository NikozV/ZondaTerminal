"""El trackpad de Mac en la terminal: de píxeles a vueltas de rueda."""

import pytest

from zonda.ui.rueda import vueltas


@pytest.mark.parametrize("filas", [5, 24, 37, 60])
def test_lo_que_se_ve_sigue_a_los_dedos(filas):
    """VTE corre por vuelta la décima parte de las filas (al menos una): con cualquier alto, 170 px son 10 líneas de 17."""
    por_vuelta = max(1, -(-filas // 10))
    assert vueltas(170, 17, filas) * por_vuelta == pytest.approx(10)
    assert vueltas(-170, 17, filas) == -vueltas(170, 17, filas)


def test_quieto():
    assert vueltas(0, 17, 24) == 0
