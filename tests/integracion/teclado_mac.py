"""Un teclado para las pruebas en Mac: arma eventos de AppKit y los pone en la cola de la app, así recorren el mismo
camino que una tecla de verdad (el menú de macOS, GDK, GTK y la terminal). No hace falta ningún permiso: solo le
llegan a esta app. Las teclas son las de un teclado ABC (el de Estados Unidos)."""

import ctypes

_objc = ctypes.CDLL("/usr/lib/libobjc.A.dylib")
_objc.objc_getClass.restype = _objc.sel_registerName.restype = ctypes.c_void_p
_objc.objc_getClass.argtypes = _objc.sel_registerName.argtypes = [ctypes.c_char_p]

BAJA, SUBE = 10, 11  # NSEventTypeKeyDown, NSEventTypeKeyUp
MODIFICADORES = {"⇧": 1 << 17, "⌃": 1 << 18, "⌥": 1 << 19, "⌘": 1 << 20}
CODIGOS = dict(zip("asdfhgzxcv", range(10), strict=True)) | {
    **{"b": 11, "q": 12, "w": 13, "e": 14, "r": 15, "y": 16, "t": 17, "1": 18, "2": 19, "3": 20, "=": 24, "-": 27, "0": 29},
    **{"]": 30, "o": 31, "u": 32, "[": 33, "i": 34, "p": 35, "l": 37, "j": 38, "k": 40, ",": 43, "/": 44, "n": 45, "m": 46},
    **{"Enter": 36, "Espacio": 49, "Borrar": 51, "Suprimir": 117, "Esc": 53, "←": 123, "→": 124, "↓": 125, "↑": 126},
}
_TEXTOS = {
    "Enter": "\r",
    "Espacio": " ",
    "Borrar": "\x7f",
    "Suprimir": "\uf728",
    "Esc": "\x1b",
    "←": "\uf702",
    "→": "\uf703",
    "↓": "\uf701",
    "↑": "\uf700",
}


class _Punto(ctypes.Structure):
    _fields_ = (("x", ctypes.c_double), ("y", ctypes.c_double))


def mandar(objeto, mensaje, devuelve=ctypes.c_void_p, *argumentos):
    """[objeto mensaje: …], con los argumentos como valores de ctypes."""
    enviar = _objc["objc_msgSend"]
    enviar.restype = devuelve
    enviar.argtypes = [ctypes.c_void_p, ctypes.c_void_p] + [type(a) for a in argumentos]
    return enviar(objeto, _objc.sel_registerName(mensaje.encode()), *argumentos)


def clase(nombre):
    return _objc.objc_getClass(nombre.encode())


def app():
    return mandar(clase("NSApplication"), "sharedApplication")


def al_frente():
    """Trae la app adelante: desde una terminal, macOS la abre detrás y ninguna de sus terminales tiene el foco."""
    mandar(app(), "setActivationPolicy:", ctypes.c_bool, ctypes.c_long(0))
    mandar(app(), "activateIgnoringOtherApps:", None, ctypes.c_bool(True))


def _texto(s):
    return ctypes.c_void_p(mandar(clase("NSString"), "stringWithUTF8String:", ctypes.c_void_p, ctypes.c_char_p(s.encode())))


def apretar(atajo):
    """Aprieta y suelta una tecla, escrita como en la app: «⌘T», «⇧⌘[», «⌥e», «a»."""
    banderas = 0
    while atajo[0] in MODIFICADORES:
        banderas |= MODIFICADORES[atajo[0]]
        atajo = atajo[1:]
    codigo = CODIGOS[atajo.lower() if len(atajo) == 1 else atajo]
    texto = _TEXTOS.get(atajo, atajo.lower() if len(atajo) == 1 else atajo)
    ventana = mandar(mandar(app(), "keyWindow"), "windowNumber", ctypes.c_long)
    for tipo in (BAJA, SUBE):
        evento = mandar(
            clase("NSEvent"),
            "keyEventWithType:location:modifierFlags:timestamp:windowNumber:context:characters:"
            "charactersIgnoringModifiers:isARepeat:keyCode:",
            ctypes.c_void_p,
            ctypes.c_ulong(tipo),
            _Punto(0, 0),
            ctypes.c_ulong(banderas),
            ctypes.c_double(0),
            ctypes.c_long(ventana),
            ctypes.c_void_p(None),
            _texto(texto),
            _texto(texto),
            ctypes.c_bool(False),
            ctypes.c_ushort(codigo),
        )
        mandar(app(), "postEvent:atStart:", None, ctypes.c_void_p(evento), ctypes.c_bool(False))


_cg = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
_cg.CGEventCreateScrollWheelEvent2.restype = ctypes.c_void_p
_cg.CGEventCreateScrollWheelEvent2.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32] + [ctypes.c_int32] * 3
_cg.CGEventSetIntegerValueField.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int64]
_cg.CGEventSetWindowLocation.argtypes = [ctypes.c_void_p, _Punto]
_VENTANA = 51  # el campo de un evento que dice de qué ventana es
ENTRA = 8  # NSEventTypeMouseEntered


def _nswindow(ventana):
    """La ventana de AppKit de una de GTK. La rueda le llega aunque otra app esté adelante."""
    dar = ctypes.CDLL(None).gdk_quartz_window_get_nswindow
    dar.restype, dar.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
    return dar(hash(ventana.get_window()))


def _lugar(widget):
    """La ventana de AppKit del widget, y dónde está su medio: desde abajo a la izquierda, como cuenta AppKit."""
    ventana = widget.get_toplevel()
    x, y = widget.translate_coordinates(ventana, widget.get_allocated_width() // 2, widget.get_allocated_height() // 2)
    return _nswindow(ventana), _Punto(x, ventana.get_window().get_height() - y)


def entrar(widget):
    """Lleva el puntero al medio del widget, sin mover el de verdad: GDK solo reparte la rueda si lo vio entrar."""
    ventana, punto = _lugar(widget)
    evento = mandar(
        clase("NSEvent"),
        "enterExitEventWithType:location:modifierFlags:timestamp:windowNumber:context:eventNumber:trackingNumber:userData:",
        ctypes.c_void_p,
        ctypes.c_ulong(ENTRA),
        punto,
        ctypes.c_ulong(0),
        ctypes.c_double(0),
        ctypes.c_long(mandar(ventana, "windowNumber", ctypes.c_long)),
        ctypes.c_void_p(None),
        ctypes.c_long(0),
        ctypes.c_long(0),
        ctypes.c_void_p(None),
    )
    mandar(app(), "postEvent:atStart:", None, ctypes.c_void_p(evento), ctypes.c_bool(False))


def desplazar(widget, pixeles, de_costado=0):
    """Un paso de dos dedos en el trackpad sobre el widget, en píxeles: positivo es hacia lo de arriba (o la izquierda).
    Antes hay que `entrar` en él."""
    ventana, punto = _lugar(widget)
    evento = _cg.CGEventCreateScrollWheelEvent2(None, 0, 2, pixeles, de_costado, 0)
    _cg.CGEventSetIntegerValueField(evento, _VENTANA, mandar(ventana, "windowNumber", ctypes.c_long))
    lugar = _Punto(punto.x, 0)
    for _ in range(2):  # acá se cuenta desde arriba de la barra de título: se prueba, y se corrige lo que faltó
        _cg.CGEventSetWindowLocation(evento, lugar)
        ns = mandar(clase("NSEvent"), "eventWithCGEvent:", ctypes.c_void_p, ctypes.c_void_p(evento))
        lugar.y += mandar(ns, "locationInWindow", _Punto).y - punto.y
    mandar(app(), "postEvent:atStart:", None, ctypes.c_void_p(ns), ctypes.c_bool(False))
