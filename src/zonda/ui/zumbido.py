"""El zumbido: la ventana tiembla un momento, como en el viejo Messenger, para que veas que llegó un recordatorio. Si
estás en otra cosa, además se mueve su ícono en el dock."""

import math

from zonda.sistema import pedir_atencion
from zonda.ui.gtk import GLib, cairo

DURA = 0.6  # segundos
FUERZA = 9  # píxeles, al empezar
_ZUMBANDO = {}  # ventana → su corrimiento, mientras tiembla
_LLAMANDO = {}  # ventana → su manejador, mientras se mueve su ícono


def corrimiento(t):
    """Cuánto está corrida la ventana (x, y) a los t segundos: va y viene rápido, y se va apagando."""
    if not 0 <= t < DURA:
        return 0.0, 0.0
    fuerza = FUERZA * (1 - t / DURA)
    return fuerza * math.sin(2 * math.pi * 13 * t), fuerza * 0.5 * math.sin(2 * math.pi * 9 * t)


def zumbar(ventana):
    """La hace temblar. Se dibuja corrida, en lugar de moverla: en Wayland una app no puede mover su ventana, y así no
    cambia de tamaño nada de adentro (a una terminal le llegaría, y el agente redibujaría su pantalla).

    El tiempo corre desde que se dibuja: minimizada o en otro escritorio no se dibuja, y tiembla cuando vuelves.
    Si en el sistema apagaste las animaciones, no hace nada."""
    if ventana in _ZUMBANDO or not _hay_animaciones(ventana):
        return False
    _ZUMBANDO[ventana] = (0.0, 0.0)
    inicio = None

    def dibujar(_ventana, cr):
        cr.save()  # la franja que queda libre al correrse: vacía, para que se vea lo que hay detrás
        cr.set_operator(cairo.OPERATOR_CLEAR)
        cr.paint()
        cr.restore()
        cr.translate(*_ZUMBANDO.get(ventana, (0, 0)))  # antes que GTK: todo lo que dibuja después sale corrido
        return False

    def cuadro(_ventana, reloj):
        nonlocal inicio
        ahora = reloj.get_frame_time() / 1e6
        inicio = ahora if inicio is None else inicio
        if ventana.get_window():
            ventana.get_window().set_opaque_region(None)  # GTK la declara opaca: el escritorio no dibujaría lo de atrás
        ventana.queue_draw()
        if ahora - inicio < DURA:
            _ZUMBANDO[ventana] = corrimiento(ahora - inicio)
            return GLib.SOURCE_CONTINUE
        del _ZUMBANDO[ventana]
        ventana.disconnect(manejador)
        ventana.queue_resize()  # GTK vuelve a declararla opaca
        return GLib.SOURCE_REMOVE

    manejador = ventana.connect("draw", dibujar)
    ventana.add_tick_callback(cuadro)
    return True


def zumbando(ventana):
    return ventana in _ZUMBANDO


def llamar(ventana):
    """Mueve el ícono de Zonda en el dock hasta que vuelvas a la ventana. Si ya estás en ella, no hace falta."""
    if ventana.is_active() or not _hay_animaciones(ventana):
        return False
    if ventana in _LLAMANDO:
        pedir_atencion(False)  # el dock solo reacciona si cambia: así se mueve también con el siguiente
    else:
        _LLAMANDO[ventana] = ventana.connect("notify::is-active", _volviste)
    pedir_atencion(True)
    return True


def _volviste(ventana, _propiedad):
    if ventana.is_active():
        ventana.disconnect(_LLAMANDO.pop(ventana))
        pedir_atencion(False)


def llamando(ventana):
    return ventana in _LLAMANDO


def _hay_animaciones(ventana):
    return ventana.get_settings().get_property("gtk-enable-animations")
