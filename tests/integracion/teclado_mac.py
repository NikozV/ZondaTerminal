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
