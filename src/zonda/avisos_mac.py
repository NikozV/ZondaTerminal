"""Los avisos del escritorio en Mac, con el nombre y el ícono de Zonda.

macOS se los pone según la app que manda el aviso. Zonda corre dentro de Python, y con osascript salían como del Editor de
Scripts, que era lo que se abría al tocarlos. Por eso los manda una app chica que va adentro de la de Zonda: la compila
instalar.sh desde mac/avisos.m. Al tocar uno, esa app abre Zonda con «--ir-a» y el proyecto que avisó (unica.py).

Si no está (faltan las herramientas de Apple para compilarla) o todavía no contestaste si le das permiso, van por osascript,
como antes. Si dijiste que no, o se lo sacaste después, no se manda nada: los apagaste tú.
"""

import contextlib
import logging
import os
import subprocess
import threading

from zonda import ID_APP, NOMBRE
from zonda.config import HOME
from zonda.plataforma import ES_MAC, comando_aviso

log = logging.getLogger(__name__)

SIN_PEDIR, SIN_PERMISO, PERMITIDO, APAGADO = "sin-pedir", "sin-permiso", "permitido", "apagado"
_MANDADO, _APAGADO = 0, 4  # con qué sale el programa (mac/avisos.m)
_TOPE = 15  # segundos
# La pantalla de macOS donde se permiten, en los avisos de Zonda
AJUSTES = f"x-apple.systempreferences:com.apple.Notifications-Settings.extension?id={ID_APP}.Avisos"


def programa():
    """El programa que los manda, o None si no está. Con ZONDA_DIR (las pruebas), nunca: no es la Zonda instalada."""
    if not ES_MAC or os.environ.get("ZONDA_DIR"):
        return None
    ruta = HOME / "Applications" / f"{NOMBRE}.app" / "Contents" / "Helpers" / f"{NOMBRE}.app" / "Contents" / "MacOS" / "avisos"
    return str(ruta) if os.access(ruta, os.X_OK) else None


def estado():
    """Si macOS los deja pasar: SIN_PEDIR, SIN_PERMISO, PERMITIDO o APAGADO. None si no se pudo saber. Tarda un momento:
    correrla fuera del hilo de GTK."""
    if not (con := programa()):
        return None
    try:
        r = subprocess.run([con, "estado"], capture_output=True, text=True, timeout=_TOPE)
    except (OSError, subprocess.TimeoutExpired):
        log.warning("no pude saber si los avisos tienen permiso", exc_info=True)
        return None
    dicho = r.stdout.strip()
    return dicho if dicho in (SIN_PEDIR, SIN_PERMISO, PERMITIDO, APAGADO) else None


def pedir_permiso():
    """Hace que macOS pregunte. Devuelve el proceso, que termina cuando contestas, o None si no se pudo. Sigue esperando
    aunque cierres Zonda: un «No permitir» solo se sabe por él."""
    if not (con := programa()):
        return None
    try:
        nada = subprocess.DEVNULL
        return subprocess.Popen([con, "permiso"], stdin=nada, stdout=nada, stderr=nada, start_new_session=True)
    except OSError:
        log.warning("no pude pedir permiso para los avisos", exc_info=True)
        return None


def abrir_ajustes():
    """La pantalla de macOS donde se permiten o se apagan."""
    with contextlib.suppress(OSError):
        subprocess.Popen(["open", AJUSTES], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def mandar(titulo, texto, grupo=None, proyecto=None):
    """Un aviso. Al tocarlo se abre Zonda, y si es de un proyecto (su clave), en ese."""
    con = programa()
    if not con:
        return _como_antes(titulo, texto)
    threading.Thread(target=_mandar, args=(con, titulo, texto, grupo or "", proyecto or ""), daemon=True).start()


def _mandar(con, titulo, texto, grupo, proyecto):
    try:
        r = subprocess.run([con, "avisar", titulo, texto, grupo, proyecto], capture_output=True, text=True, timeout=_TOPE)
    except (OSError, subprocess.TimeoutExpired):
        log.warning("no pude mandar un aviso como Zonda", exc_info=True)
    else:
        if r.returncode in (_MANDADO, _APAGADO):
            return
        if r.stderr.strip():
            log.warning("no pude mandar un aviso como Zonda: %s", r.stderr.strip())
    _como_antes(titulo, texto)


def _como_antes(titulo, texto):
    with contextlib.suppress(OSError):
        subprocess.Popen(comando_aviso(titulo, texto), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
