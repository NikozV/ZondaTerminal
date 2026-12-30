"""Leer y escribir texto sin cambiar los saltos de línea ni dejar archivos a medias."""

import contextlib
import errno
import os
import shutil
import stat
import tempfile

from zonda.idioma import tr


class NoEsUtf8(OSError):
    """El archivo no es texto UTF-8 (Latin-1, por ejemplo): reescribirlo cambiaría sus caracteres raros por �."""

    def __init__(self, ruta):
        super().__init__(errno.EILSEQ, tr("no está en UTF-8"), str(ruta))

    def __str__(self):
        return tr(
            "«{filename}» no está en UTF-8: Zonda no lo reescribe, para no cambiarle los caracteres que no "
            "entiende. Ábrelo con tu editor.",
            filename=nombre_visible(os.path.basename(self.filename)),
        )


def leer_texto(ruta, tope=None, estricto=False):
    """El texto de un archivo tal cual (sin convertir los saltos de línea, para no cambiarlos al guardar).
    tope: cuántos caracteres leer como mucho. estricto: NoEsUtf8 si no es UTF-8, en vez de mostrar � donde no
    entiende; lo que se lee para volver a escribirlo se lee así."""
    # Sin esperar: una tubería (FIFO) con el nombre de un archivo dejaría la lectura esperando para siempre
    errores = "strict" if estricto else "replace"
    with os.fdopen(os.open(ruta, os.O_RDONLY | os.O_NONBLOCK), encoding="utf-8", errors=errores, newline="") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise OSError(errno.EINVAL, tr("no es un archivo común"), str(ruta))
        try:
            return f.read(tope if tope is not None else -1)
        except UnicodeDecodeError:
            raise NoEsUtf8(ruta) from None


def leer_para_mostrar(ruta):
    """(texto, codificación) de un archivo que solo se muestra: UTF-8 o, si no lo es, Windows-1252 (Latin-1 con € y
    comillas), que es lo que suele ser un archivo viejo de Windows. Antes se veía con � en cada tilde. Nunca para algo
    que se vuelve a escribir: eso se lee con leer_texto(estricto=True)."""
    try:
        return leer_texto(ruta, estricto=True), "UTF-8"
    except NoEsUtf8:
        pass
    with os.fdopen(os.open(ruta, os.O_RDONLY | os.O_NONBLOCK), "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise OSError(errno.EINVAL, tr("no es un archivo común"), str(ruta))
        return f.read().decode("cp1252", errors="replace"), "Latin-1"


def es_utf8(ruta):
    """Si el archivo se puede leer como UTF-8 (False si no se puede leer)."""
    try:
        leer_texto(ruta, estricto=True)
        return True
    except OSError:
        return False


def nombre_visible(nombre):
    """Un nombre de archivo que GTK puede mostrar: los que no son UTF-8 llegan con «surrogates» y GTK falla al verlos."""
    return os.fsencode(nombre).decode("utf-8", "replace")


def enlace_afuera(ruta, raiz):
    """Si ese archivo es un enlace simbólico a algo que no está en la carpeta `raiz`. Un vault ajeno podría traer una
    «nota» que apunta a ~/.ssh/id_rsa: ni se lista ni se lee."""
    return os.path.islink(ruta) and not os.path.realpath(ruta).startswith(os.path.join(os.path.realpath(raiz), ""))


def escribir_texto(ruta, texto, privado=False):
    """Escribe sin dejar el archivo a medias si algo falla en el medio.

    El temporal se crea nuevo, con un nombre al azar y en exclusiva: si un repo o un vault trajera un enlace
    simbólico con el nombre del temporal, escribirlo pisaría el archivo al que apunta (tu ~/.bashrc, por ejemplo).
    Con `privado`, queda 0600: solo tú lo lees (los datos de Zonda, que nombran tus carpetas y tus cuentas)."""
    _reemplazar(ruta, lambda fd: os.fdopen(fd, "w", encoding="utf-8", newline=""), texto, privado)


def escribir_bytes(ruta, datos):
    """Como escribir_texto, para una imagen u otro archivo que no es texto."""
    _reemplazar(ruta, lambda fd: os.fdopen(fd, "wb"), datos)


def _reemplazar(ruta, abrir, contenido, privado=False):
    carpeta, nombre = os.path.split(os.path.abspath(ruta))
    fd, tmp = tempfile.mkstemp(dir=carpeta, prefix=f".{nombre}.", suffix=".zonda-tmp")
    try:
        with abrir(fd) as f:
            f.write(contenido)
        # Con privado se queda con los 0600 de mkstemp, también si el que había era 0664
        if not privado:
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
