"""Una sola Zonda por carpeta de datos, en Mac.

En Linux lo hace GTK por D-Bus: si abres Zonda de nuevo, trae al frente la que ya estaba. En Mac no hay D-Bus, y quedaban
dos con los mismos proyectos y las mismas conversaciones, cada una guardando encima de la otra. Acá la primera se queda con
un candado en la carpeta de datos y anota ahí su número de proceso; la segunda la llama con una señal (SIGUSR1) y termina
antes de cargar GTK. El candado lo suelta el sistema cuando Zonda termina, también si se cerró de golpe."""

import fcntl
import logging
import os
import signal
import time

from zonda.config import DIR

log = logging.getLogger(__name__)

CANDADO = DIR / "abierta.lock"
LLAMADA = signal.SIGUSR1
_ESTADO = {"candado": None}  # el archivo queda abierto mientras Zonda viva: si se cierra, se suelta


def tomar():
    """¿Es la única con esta carpeta de datos? Si no se puede saber (un disco sin candados), se la deja abrir."""
    try:
        candado = open(CANDADO, "a+", encoding="ascii")  # noqa: SIM115  # no pasa a las terminales: Python lo cierra en los hijos
    except OSError:
        log.warning("no pude abrir %s", CANDADO, exc_info=True)
        return True
    try:
        fcntl.flock(candado, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        candado.close()
        return False
    except OSError:
        log.warning("no pude usar %s como candado", CANDADO, exc_info=True)
        candado.close()
        return True
    # Hasta que la ventana esté y atienda la señal (app.py), que no haga nada: sin esto, terminaría a Zonda
    signal.signal(LLAMADA, lambda *_: None)
    candado.truncate(0)
    candado.write(str(os.getpid()))
    candado.flush()
    _ESTADO["candado"] = candado
    return True


def llamar(tope=2):
    """Le pide a la que ya está abierta que venga al frente. False si no se pudo."""
    fin = time.monotonic() + tope
    while True:
        try:
            os.kill(int(CANDADO.read_text(encoding="ascii")), LLAMADA)
            return True
        except (OSError, ValueError):  # recién tomó el candado y todavía no se anotó, o justo se está cerrando
            if time.monotonic() > fin:
                return False
            time.sleep(0.05)
