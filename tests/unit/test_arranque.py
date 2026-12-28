"""Las terminales arrancan de a una: primero las del proyecto que estás mirando."""

from types import SimpleNamespace

import pytest

from zonda import app as modulo


@pytest.fixture
def zonda(monkeypatch):
    """Tres proyectos de dos paneles, en cola en el orden de la lista. El reloj lo mueve la prueba (siguiente)."""
    pendientes, arrancados = [], []
    monkeypatch.setattr(modulo.GLib, "timeout_add", lambda _ms, fn: pendientes.append(fn))
    proyectos = {}
    for nombre in ("uno", "dos", "tres"):
        p = proyectos[nombre] = SimpleNamespace(nombre=nombre, paneles=[])
        for n in (1, 2):
            panel = SimpleNamespace(proyecto=p)
            panel.arrancar = lambda restaurado, que=f"{nombre}{n}": arrancados.append(que)
            p.paneles.append(panel)
    z = SimpleNamespace(cola=[x for p in proyectos.values() for x in p.paneles], cola_activa=True, saliendo=False)
    z.elegido = None
    z.seleccionado = lambda: z.elegido
    z._arrancar_siguiente = lambda: modulo.Zonda._arrancar_siguiente(z)
    z.siguiente = lambda: pendientes.pop()()
    z.proyectos, z.arrancados = proyectos, arrancados
    return z


def test_primero_el_elegido_y_los_demas_en_su_orden(zonda):
    zonda.elegido = zonda.proyectos["tres"]
    zonda._arrancar_siguiente()
    while zonda.cola:
        zonda.siguiente()
    assert zonda.arrancados == ["tres1", "tres2", "uno1", "uno2", "dos1", "dos2"]
    assert not zonda.cola_activa


def test_si_eliges_otro_mientras_tanto_pasa_adelante(zonda):
    zonda.elegido = zonda.proyectos["uno"]
    zonda._arrancar_siguiente()
    zonda.elegido = zonda.proyectos["tres"]
    zonda.siguiente()
    assert zonda.arrancados == ["uno1", "tres1"]


def test_sin_ninguno_elegido_van_en_el_orden_de_la_lista(zonda):
    zonda._arrancar_siguiente()
    zonda.siguiente()
    assert zonda.arrancados == ["uno1", "uno2"]
