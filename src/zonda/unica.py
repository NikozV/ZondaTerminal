"""Una sola Zonda por carpeta de datos, en Mac.

En Linux lo hace GTK por D-Bus: si abres Zonda de nuevo, trae al frente la que ya estaba. En Mac no hay D-Bus, y quedaban
dos con los mismos proyectos y las mismas conversaciones, cada una guardando encima de la otra. Acá la primera se queda con
un candado en la carpeta de datos y anota ahí su número de proceso; la segunda la llama con una señal (SIGUSR1) y termina
antes de cargar GTK. Si la primera se está cerrando, la segunda espera a que termine y se abre. El candado lo suelta el
sistema cuando Zonda termina, también si se cerró de golpe.

Si la abriste tocando el aviso de un proyecto, la segunda antes deja anotado cuál (pedir) y la primera va a ese."""

import contextlib
import fcntl
import logging
import os
import signal
import time

from zonda.archivos import escribir_texto
from zonda.config import DIR

log = logging.getLogger(__name__)

CANDADO = DIR / "abierta.lock"
PEDIDO = DIR / "ir-a"  # a qué proyecto ir: lo deja la que se abre al tocar un aviso y lo lee la que ya estaba
VENCE = 120  # segundos: lo que puede tardar en leerlo una Zonda que recién se abre
ESPERA = 20  # segundos: lo que se espera a una que se está cerrando (le da unos segundos a lo que corre en sus terminales)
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


def entrar(tope=ESPERA):
    """¿Se abre esta? True si es la única; False si ya había otra, que viene al frente. None si hay otra pero no se la pudo
    llamar."""
    fin = time.monotonic() + tope
    while not tomar():
        if llamar():
            return False
        if time.monotonic() > fin:
            return None
        time.sleep(0.05)
    return True


def llamar():
    """Le pide a la que ya está abierta que venga al frente. False si no hay a quién: recién tomó el candado y todavía no se
    anotó, o se está cerrando."""
    try:
        pid = int(CANDADO.read_text(encoding="ascii"))
        # Si la anterior se cerró de golpe, su número sigue ahí hasta que la que recién toma el candado lo borra, y ya
        # puede ser de otro programa, al que esta señal lo cierra. Eso dura un instante: vale si un momento después sigue
        time.sleep(0.02)
        if int(CANDADO.read_text(encoding="ascii")) != pid:
            return False
        os.kill(pid, LLAMADA)
    except (OSError, ValueError):
        return False
    return True


def cerrando():
    """Esta Zonda se está cerrando: borra su número y ya nadie la llama. Hasta que termina tiene el candado, pero no
    atiende: a la que abrías en ese momento le contestaba que sí, y no quedaba ninguna."""
    if candado := _ESTADO["candado"]:
        with contextlib.suppress(OSError):
            candado.truncate(0)


def pedir(clave):
    """Anota a qué proyecto hay que ir, para la que ya está abierta o para esta misma si es la primera."""
    try:
        escribir_texto(PEDIDO, clave, privado=True)
    except OSError:
        log.warning("no pude anotar a qué proyecto ir", exc_info=True)


def pedido():
    """La clave del proyecto al que hay que ir, o None. Se lee una sola vez, y uno viejo no cuenta: quedó de una Zonda que
    no llegó a leerlo, y abrirla más tarde llevaría a un proyecto que no pediste."""
    try:
        vencido = time.time() - PEDIDO.stat().st_mtime > VENCE
        clave = PEDIDO.read_text(encoding="utf-8")
        PEDIDO.unlink()
    except (OSError, ValueError):
        return None
    return None if vencido else clave or None
