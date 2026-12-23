"""El teclado en Mac: los atajos, con Cmd y casi siempre sin Shift, como en iTerm; y Option en la terminal. Y, en los dos
sistemas, Shift+Enter en los agentes.

El código nombra cada atajo como en Linux (Ctrl+Shift+T). En Mac, lo que aprietas se traduce a ese nombre y lo demás
sigue igual. La tabla está en zonda/plataforma.py (ATAJOS_MAC): de ahí salen también los textos que ves.
"""

import functools

from zonda.plataforma import ATAJOS_MAC
from zonda.ui.gtk import Gdk, primario

_TECLAS = {
    "Enter": Gdk.KEY_Return,
    "RePág": Gdk.KEY_Page_Up,
    "AvPág": Gdk.KEY_Page_Down,
    "←": Gdk.KEY_Left,
    "→": Gdk.KEY_Right,
    "↑": Gdk.KEY_Up,
    "↓": Gdk.KEY_Down,
}
_SIMBOLOS = {"⌘": "Ctrl", "⇧": "Shift", "⌥": "Alt"}
# Con Shift, estas teclas llegan como el otro signo que tienen dibujado
_SIN_SHIFT = {Gdk.KEY_braceleft: Gdk.KEY_bracketleft, Gdk.KEY_braceright: Gdk.KEY_bracketright, Gdk.KEY_KP_Enter: Gdk.KEY_Return}


def leer(atajo):
    """(modificadores, tecla) de un atajo escrito como en Linux («Ctrl+Shift+T») o como en Mac («⇧⌘D»). El
    modificador «Ctrl» es el principal de cada sistema: en Mac, Cmd."""
    *mods, tecla = atajo.split("+")
    while tecla[0] in _SIMBOLOS:
        mods.append(_SIMBOLOS[tecla[0]])
        tecla = tecla[1:]
    return frozenset(mods), _TECLAS.get(tecla) or Gdk.unicode_to_keyval(ord(tecla.lower()))


@functools.cache
def _tabla():
    return {leer(en_mac): leer(en_linux) for en_linux, en_mac in ATAJOS_MAC.items()}


# Con Cmd, estas van por líneas, como en iTerm: al principio (Ctrl+A), al final (Ctrl+E) y borrar hasta el principio
# (Ctrl+U). Las entienden zsh, bash y los agentes.
_POR_LINEA = {Gdk.KEY_Left: b"\x01", Gdk.KEY_Right: b"\x05", Gdk.KEY_BackSpace: b"\x15"}


def solo_cmd(estado):
    """¿Está apretada Cmd, y ninguna otra?"""
    todas = Gdk.ModifierType.SHIFT_MASK | Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK | primario()
    return estado & todas == primario()


def por_linea(estado, tecla):
    """Lo que hay que mandarle a la terminal por ⌘←, ⌘→ o ⌘Borrar, o None."""
    return _POR_LINEA.get(tecla) if solo_cmd(estado) else None


def en_linux(estado, tecla):
    """Lo que apretaste en Mac, como (modificadores, tecla) de Linux, o None si no es un atajo de Zonda.

    Solo cuentan los que llevan Cmd: con Ctrl u Option solos, la tecla es de la terminal (Ctrl+C corta un comando,
    Option+← salta una palabra, Option+2 escribe un signo)."""
    mascaras = {"Ctrl": primario(), "Shift": Gdk.ModifierType.SHIFT_MASK, "Alt": Gdk.ModifierType.MOD1_MASK}
    mods = frozenset(nombre for nombre, mascara in mascaras.items() if estado & mascara)
    if estado & Gdk.ModifierType.CONTROL_MASK or (mods and "Ctrl" not in mods):
        return None
    tecla = _SIN_SHIFT.get(tecla, tecla)
    if (mods, tecla) in _tabla():
        mods, tecla = _tabla()[mods, tecla]
    elif mods == {"Ctrl", "Shift"} and Gdk.KEY_a <= tecla <= Gdk.KEY_z:
        return None  # ⇧⌘T y compañía: en Linux son atajos, pero en Mac esos van sin Shift
    estado = Gdk.ModifierType(0)
    for nombre in mods:
        estado |= mascaras[nombre]
    return estado, tecla


# Con Shift+Enter, VTE manda lo mismo que con Enter, y los agentes lo toman como «enviar». Ctrl+J es la que Claude, Codex
# y Gemini entienden como «otra línea» en cualquier terminal.
OTRA_LINEA = b"\n"


def es_otra_linea(estado, tecla):
    """¿Es Shift+Enter, sin ninguna otra?"""
    solo_shift = estado & (_MODIFICADORES | primario()) == Gdk.ModifierType.SHIFT_MASK
    return solo_shift and tecla in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_ISO_Enter)


def escribe(estado, tecla):
    """¿Es una tecla que con Option escribe algo? Un signo (⌥2 es ™; en un teclado español, @) o un acento que espera su
    letra (⌥e). Las flechas, Enter o borrar no, y con Ctrl o Cmd tampoco."""
    if not estado & Gdk.ModifierType.MOD1_MASK or estado & (Gdk.ModifierType.CONTROL_MASK | primario()):
        return False
    letra = Gdk.keyval_to_unicode(tecla)
    return (letra >= 32 and letra != 127) or (Gdk.keyval_name(tecla) or "").startswith("dead_")


# Option con estas teclas va por palabras, como en Terminal.app: saltar a la anterior o a la siguiente, y borrar la que
# sigue. Son Esc b, Esc f y Esc d; lo que manda VTE (Esc [1;3D) es de Linux, y zsh en Mac lo escribe como una «D».
_POR_PALABRA = {Gdk.KEY_Left: Gdk.KEY_b, Gdk.KEY_Right: Gdk.KEY_f, Gdk.KEY_Delete: Gdk.KEY_d}
_MODIFICADORES = Gdk.ModifierType.SHIFT_MASK | Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK


def por_palabra(estado, tecla):
    """La letra que va con Esc en lugar de esa tecla, si solo está apretada Option; si no, None."""
    if estado & (_MODIFICADORES | primario()) != Gdk.ModifierType.MOD1_MASK:
        return None
    return _POR_PALABRA.get(tecla)


def con_option(ev, meta=False):
    """El evento que hay que darle a la terminal en lugar de este, o None si va tal cual.

    Para VTE, Option es siempre la tecla Meta: manda Esc y la tecla, y no deja componer. Así, ⌥e e daba «e» en vez de «é»,
    y ¿ llegaba con un Esc adelante. Sin la marca de Option, la escribe como cualquier campo de texto. Con `meta` va al
    revés: queda la marca, y la tecla pasa a ser la que tiene dibujada (⌥b es Esc b, y no Esc ∫)."""
    letra = por_palabra(ev.state, ev.keyval)
    if not letra and not escribe(ev.state, ev.keyval):
        return None
    nuevo = ev.copy()
    if letra:
        nuevo.key.keyval = letra
        return nuevo
    sin_option = ev.state & ~Gdk.ModifierType.MOD1_MASK
    if meta:
        mapa = Gdk.Keymap.get_for_display(Gdk.Display.get_default())
        nuevo.key.keyval = mapa.translate_keyboard_state(ev.hardware_keycode, sin_option, 0).keyval
    else:
        nuevo.key.state = sin_option
    return nuevo
