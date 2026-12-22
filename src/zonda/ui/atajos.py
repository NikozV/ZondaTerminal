"""Los atajos de teclado en Mac: con Cmd y casi siempre sin Shift, como en iTerm.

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
