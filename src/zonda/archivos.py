"""Leer y escribir texto sin cambiar los saltos de línea ni dejar archivos a medias."""

import contextlib
import errno
import os
import shutil
import stat
import tempfile


def leer_texto(ruta, tope=None):
    """El texto de un archivo tal cual (sin convertir los saltos de línea, para no cambiarlos al guardar).
    tope: cuántos caracteres leer como mucho."""
    # Sin esperar: una tubería (FIFO) con el nombre de un archivo dejaría la lectura esperando para siempre
    with os.fdopen(os.open(ruta, os.O_RDONLY | os.O_NONBLOCK), encoding="utf-8", errors="replace", newline="") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise OSError(errno.EINVAL, "no es un archivo común", str(ruta))
        return f.read(tope if tope is not None else -1)


def escribir_texto(ruta, texto):
    """Escribe sin dejar el archivo a medias si algo falla en el medio.

    El temporal se crea nuevo, con un nombre al azar y en exclusiva: si un repo o un vault trajera un enlace
    simbólico con el nombre del temporal, escribirlo pisaría el archivo al que apunta (tu ~/.bashrc, por ejemplo)."""
    _reemplazar(ruta, lambda fd: os.fdopen(fd, "w", encoding="utf-8", newline=""), texto)


def escribir_bytes(ruta, datos):
    """Como escribir_texto, para una imagen u otro archivo que no es texto."""
    _reemplazar(ruta, lambda fd: os.fdopen(fd, "wb"), datos)


def _reemplazar(ruta, abrir, contenido):
    carpeta, nombre = os.path.split(os.path.abspath(ruta))
    fd, tmp = tempfile.mkstemp(dir=carpeta, prefix=f".{nombre}.", suffix=".zonda-tmp")
    try:
        with abrir(fd) as f:
            f.write(contenido)
        try:
            shutil.copymode(ruta, tmp)
        except OSError:
            os.chmod(tmp, 0o666 & ~_umask())  # archivo nuevo: los permisos de siempre, no los 0600 de mkstemp
        os.replace(tmp, ruta)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def _umask():
    actual = os.umask(0o022)
    os.umask(actual)
    return actual
