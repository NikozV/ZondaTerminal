"""El zumbido: cuánto se corre la ventana en cada momento."""

import pytest

from zonda.ui import zumbido
from zonda.ui.zumbido import DURA, FUERZA, corrimiento


def test_va_y_viene_y_se_apaga():
    xs = [corrimiento(i / 1000)[0] for i in range(int(DURA * 1000))]
    assert max(xs) > FUERZA / 2 and min(xs) < -FUERZA / 2  # a los dos lados
    assert max(map(abs, xs)) <= FUERZA
    mitad = len(xs) // 2
    assert max(map(abs, xs[mitad:])) < max(map(abs, xs[:mitad]))


def test_empieza_y_termina_en_su_lugar():
    assert corrimiento(0) == corrimiento(DURA) == corrimiento(DURA + 5) == (0, 0)


class _Ventana:
    """Lo que `llamar` usa de una ventana: si estás en ella y el aviso de que eso cambió."""

    def __init__(self, activa=False, animaciones=True):
        self.activa, self.animaciones, self.manejadores = activa, animaciones, {}

    def is_active(self):
        return self.activa

    def get_settings(self):
        return self

    def get_property(self, _nombre):
        return self.animaciones

    def connect(self, _senal, funcion):
        self.manejadores[len(self.manejadores) + 1] = funcion
        return len(self.manejadores)

    def disconnect(self, manejador):
        del self.manejadores[manejador]

    def cambiar(self, activa):
        self.activa = activa
        for funcion in list(self.manejadores.values()):
            funcion(self, None)


@pytest.fixture
def pedidos(monkeypatch):
    lista = []
    monkeypatch.setattr(zumbido, "pedir_atencion", lista.append)
    return lista


def test_el_icono_se_mueve_hasta_que_vuelves(pedidos):
    v = _Ventana()
    assert zumbido.llamar(v) and zumbido.llamando(v) and pedidos == [True]
    v.cambiar(False)
    assert zumbido.llamando(v)
    v.cambiar(True)
    assert pedidos == [True, False] and not zumbido.llamando(v) and not v.manejadores


def test_otro_recordatorio_lo_mueve_de_nuevo(pedidos):
    v = _Ventana()
    zumbido.llamar(v)
    zumbido.llamar(v)
    assert pedidos == [True, False, True] and len(v.manejadores) == 1
    v.cambiar(True)
    assert pedidos[-1] is False


def test_si_estas_en_zonda_o_sin_animaciones_no_se_mueve(pedidos):
    assert not zumbido.llamar(_Ventana(activa=True)) and not zumbido.llamar(_Ventana(animaciones=False))
    assert pedidos == []
