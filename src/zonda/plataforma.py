"""Lo que cambia entre Linux y Mac: ver los procesos de una terminal, los avisos del escritorio, abrir al iniciar
sesión, la fuente de la terminal, los botones de las ventanas y cómo se escriben los atajos.

En Linux todo sale de /proc y de las convenciones del escritorio (XDG). En Mac:
- la carpeta de un proceso sale de libproc (lo mismo que usa psutil) y, si falla, de lsof;
- su comando y sus variables, de sysctl (lo que lee ps, sin abrir otro programa); los procesos de una terminal, de ps;
- los avisos, de osascript; el ícono que se mueve en el Dock, de AppKit; y abrir al iniciar sesión, de un LaunchAgent;
- los atajos van con Cmd y casi siempre sin Shift, como en iTerm (las terminales siguen recibiendo Ctrl+C y compañía).
"""

import contextlib
import ctypes
import getpass
import logging
import os
import plistlib
import re
import struct
import subprocess
import sys
from pathlib import Path

from zonda.idioma import tr

log = logging.getLogger(__name__)

ES_MAC = sys.platform == "darwin"
# Cómo se abre tu shell. En Mac, como un shell de login (lo que hace Terminal.app): Homebrew deja su PATH en
# ~/.zprofile, que solo se lee así; sin eso no estarían ni git de Homebrew ni los agentes instalados con npm.
BANDERA_SHELL = "-ilc" if ES_MAC else "-ic"  # para correr un comando con tu entorno
SHELL_ABIERTA = ["-l"] if ES_MAC else []  # para dejar una terminal abierta
# De qué lado van los botones de las ventanas (antes de los dos puntos, a la izquierda) y en qué orden. En Linux, None:
# lo decide el escritorio de cada uno.
BOTONES_VENTANA = "close,minimize,maximize:" if ES_MAC else None


# --- procesos ---
def carpeta_de(pid):
    """La carpeta en la que está parado un proceso, o None."""
    if not ES_MAC:
        try:
            return os.readlink(f"/proc/{pid}/cwd")
        except OSError:
            return None
    return _carpeta_libproc(pid) or _carpeta_lsof(pid)


_PROC_PIDVNODEPATHINFO = 9  # struct proc_vnodepathinfo: dos vnode_info_path (carpeta actual y raíz)
_VNODE_INFO = 152  # sizeof(struct vnode_info): vinfo_stat (136) + tipo, relleno y fsid
_MAXPATHLEN = 1024


def _carpeta_libproc(pid):
    try:
        libproc = ctypes.CDLL("/usr/lib/libproc.dylib")
        tam = 2 * (_VNODE_INFO + _MAXPATHLEN)
        buf = ctypes.create_string_buffer(tam)
        if libproc.proc_pidinfo(int(pid), _PROC_PIDVNODEPATHINFO, 0, buf, tam) <= 0:
            return None
    except (OSError, AttributeError, ValueError):
        return None
    ruta = buf.raw[_VNODE_INFO : _VNODE_INFO + _MAXPATHLEN].split(b"\0", 1)[0].decode("utf-8", "replace")
    return ruta if ruta.startswith("/") else None


def leer_lsof(salida):
    """La carpeta en la salida de `lsof -a -d cwd -p PID -Fn` (la línea que empieza con n)."""
    for linea in salida.splitlines():
        if linea.startswith("n/"):
            return linea[1:]
    return None


def _carpeta_lsof(pid):
    try:
        r = subprocess.run(["lsof", "-a", "-d", "cwd", "-p", str(int(pid)), "-Fn"], capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None
    return leer_lsof(r.stdout)


def archivos_abiertos(pid):
    """Las rutas de los archivos que tiene abiertos un proceso y los que lanzó él mismo (el codex de npm es un node que lanza
    al de verdad). [] si no se puede saber; en Mac, siempre: haría falta un lsof por terminal cada pocos segundos."""
    if ES_MAC:
        return []
    pids = [str(int(pid))]
    with contextlib.suppress(OSError), open(f"/proc/{pid}/task/{pid}/children") as f:
        pids += f.read().split()
    rutas = []
    for p in pids:
        try:
            abiertos = os.listdir(f"/proc/{p}/fd")
        except OSError:
            continue
        for n in abiertos:
            with contextlib.suppress(OSError):  # se cerró mientras tanto
                rutas.append(os.readlink(f"/proc/{p}/fd/{n}"))
    return rutas


def comando_de(pid):
    """Los argumentos con los que corre un proceso ([] si no se puede saber). En Mac, los de otro usuario salen de ps,
    partidos por espacios: alcanza para reconocer un programa por su nombre."""
    if not ES_MAC:
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                return [a.decode("utf-8", "replace") for a in f.read().split(b"\0") if a]
        except OSError:
            return []
    if datos := _procargs(pid):
        return datos[0]
    try:
        r = subprocess.run(["ps", "-ww", "-o", "command=", "-p", str(int(pid))], capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return []
    return r.stdout.split()


def entorno_de(pid):
    """Las variables con las que arrancó un proceso, o None si no se pueden ver."""
    if ES_MAC:
        datos = _procargs(pid)
        variables = datos[1] if datos else []  # de los programas del sistema, macOS da los argumentos sin las variables
    else:
        try:
            with open(f"/proc/{pid}/environ", "rb") as f:
                variables = [v.decode("utf-8", "replace") for v in f.read().split(b"\0") if v]
        except OSError:
            return None
    pares = [v.partition("=") for v in variables]
    return {nombre: valor for nombre, _, valor in pares} or None


_KERN_PROCARGS2 = (1, 49)  # CTL_KERN, KERN_PROCARGS2


def _procargs(pid):
    """(argumentos, variables) de un proceso en Mac, o None si ya terminó o es de otro usuario. Se mira cada pocos segundos
    en cada terminal: con un ps por cada una, la ventana se trababa.

    El sistema da la cantidad de argumentos, la ruta del programa, ceros de relleno y después los argumentos y las variables,
    cada uno terminado en cero."""
    try:
        sysctl = ctypes.CDLL(None).sysctl
        nombre = (ctypes.c_int * 3)(*_KERN_PROCARGS2, int(pid))
        tam = ctypes.c_size_t(0)
        if sysctl(nombre, 3, None, ctypes.byref(tam), None, ctypes.c_size_t(0)) != 0:
            return None
        tam.value += 4096
        buf = ctypes.create_string_buffer(tam.value)
        if sysctl(nombre, 3, buf, ctypes.byref(tam), None, ctypes.c_size_t(0)) != 0:
            return None
    except (OSError, AttributeError, ValueError):
        return None
    return leer_procargs(buf.raw[: tam.value])


def leer_procargs(crudo):
    """(argumentos, variables) de lo que da KERN_PROCARGS2, o None si no tiene esa forma."""
    if len(crudo) < 4:
        return None
    cuantos = struct.unpack("i", crudo[:4])[0]
    partes = crudo[4:].partition(b"\0")[2].lstrip(b"\0").split(b"\0")
    textos = [[x.decode("utf-8", "replace") for x in grupo if x] for grupo in (partes[:cuantos], partes[cuantos:])]
    return tuple(textos) if textos[0] else None


def procesos_de_sesion(sid):
    """Todos los procesos que arrancaron en la terminal de un panel (VTE le da su propia sesión). OSError si no se
    pueden ver."""
    pids = []
    if not ES_MAC:
        for entrada in os.listdir("/proc"):
            if not entrada.isdigit():
                continue
            try:
                with open(f"/proc/{entrada}/stat") as f:
                    stat = f.read()
                if int(stat[stat.rfind(")") + 2 :].split()[3]) == sid:
                    pids.append(int(entrada))
            except (OSError, ValueError, IndexError):
                pass
        return pids
    try:
        r = subprocess.run(["ps", "-A", "-o", "pid="], capture_output=True, text=True, timeout=5)
    except subprocess.TimeoutExpired as e:
        raise OSError(tr("ps no contestó")) from e
    for campo in r.stdout.split():
        with contextlib.suppress(ValueError, OSError):
            if os.getsid(int(campo)) == sid:
                pids.append(int(campo))
    return pids


def todos_los_procesos():
    """(pid, argumentos) de los procesos de este usuario que se pueden leer. Solo Linux (para la mudanza)."""
    if ES_MAC or not os.path.isdir("/proc"):
        return []
    lista = []
    for entrada in os.listdir("/proc"):
        if entrada.isdigit():
            lista.append((int(entrada), comando_de(entrada)))
    return lista


# --- el Llavero ---
def clave_del_llavero(servicio):
    """Lo guardado con ese nombre y tu usuario en el Llavero de Mac, o None (en Linux, siempre). macOS puede preguntarte si
    la dejas leer, y espera a que contestes: llamarla fuera del hilo de GTK."""
    if not ES_MAC:
        return None
    try:
        r = subprocess.run(
            ["/usr/bin/security", "find-generic-password", "-a", getpass.getuser(), "-s", servicio, "-w"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() or None if r.returncode == 0 else None


# --- avisos del escritorio ---
def comando_aviso(titulo, texto):
    """El comando que muestra un aviso en Mac (en Linux los manda Zonda por D-Bus: zonda/sistema.py). Los textos van
    como argumentos, no dentro del AppleScript: así ninguna comilla los rompe."""
    return [
        "osascript",
        "-e",
        "on run argv",
        "-e",
        "display notification (item 2 of argv) with title (item 1 of argv)",
        "-e",
        "end run",
        titulo,
        texto,
    ]


# --- el ícono en el Dock ---
_NS_CRITICO = 0  # NSCriticalRequest: el ícono salta hasta que vuelves a la app (macOS lo ignora si ya estás en ella)
_pedido_dock = None


def _appkit():
    """(mandar, clase, app): cómo hablarle a AppKit por el runtime de Objective-C, que ya está cargado, cómo encontrar una
    de sus clases, y la app de este proceso."""
    objc = ctypes.CDLL("/usr/lib/libobjc.A.dylib")
    clase, selector = objc.objc_getClass, objc.sel_registerName
    clase.restype = selector.restype = ctypes.c_void_p
    clase.argtypes = selector.argtypes = [ctypes.c_char_p]

    def mandar(a, mensaje, devuelve, *argumentos):
        enviar = objc["objc_msgSend"]  # una función nueva cada vez: cada mensaje tiene sus propios tipos
        enviar.restype = devuelve
        tipos = [type(x) if isinstance(x, ctypes.Structure) else ctypes.c_long for x in argumentos]
        enviar.argtypes = [ctypes.c_void_p, ctypes.c_void_p, *tipos]
        return enviar(a, selector(mensaje), *argumentos)

    return mandar, clase, mandar(clase(b"NSApplication"), b"sharedApplication", ctypes.c_void_p)


def traer_al_frente():
    """En Mac, Zonda delante de las demás apps. GTK solo ordena sus propias ventanas."""
    try:
        mandar, _clase, app = _appkit()
        mandar(app, b"activateIgnoringOtherApps:", None, 1)
    except (OSError, AttributeError):
        log.warning("no pude traer Zonda al frente", exc_info=True)


def mover_icono_dock(pide):
    """En Mac, que el ícono de Zonda salte en el Dock hasta que vuelvas (o que deje de saltar): GTK no tiene cómo."""
    global _pedido_dock
    try:
        mandar, _clase, app = _appkit()
        if _pedido_dock is not None:
            mandar(app, b"cancelUserAttentionRequest:", None, _pedido_dock)
            _pedido_dock = None
        if pide:
            _pedido_dock = mandar(app, b"requestUserAttention:", ctypes.c_long, _NS_CRITICO)
    except (OSError, AttributeError):
        log.warning("no pude mover el ícono en el Dock", exc_info=True)


def poner_icono_dock(png):
    """En Mac, el ícono de Zonda en el Dock mientras está abierta: el de esos bytes PNG, o el de la app (None). GTK no lo
    cambia con el de la ventana. La app instalada no se toca: al cerrar Zonda, el Dock vuelve solo al de siempre."""
    try:
        mandar, clase, app = _appkit()
        if png is None:
            mandar(app, b"setApplicationIconImage:", None, 0)
            return
        memoria = ctypes.create_string_buffer(png, len(png))
        datos = mandar(clase(b"NSData"), b"alloc", ctypes.c_void_p)
        datos = mandar(datos, b"initWithBytes:length:", ctypes.c_void_p, ctypes.addressof(memoria), len(png))  # los copia
        imagen = mandar(clase(b"NSImage"), b"alloc", ctypes.c_void_p)
        imagen = mandar(imagen, b"initWithData:", ctypes.c_void_p, datos)  # None si no es una imagen
        mandar(datos, b"release", None)
        if imagen is None:
            log.warning("macOS no pudo leer el ícono para el Dock")
            return
        mandar(app, b"setApplicationIconImage:", None, imagen)
        mandar(imagen, b"release", None)
    except (OSError, AttributeError):
        log.warning("no pude cambiar el ícono en el Dock", exc_info=True)


# --- pantallas de distinta resolución ---
class _Rect(ctypes.Structure):  # NSRect
    _fields_ = tuple((nombre, ctypes.c_double) for nombre in ("x", "y", "ancho", "alto"))


def redibujar_a_escala(ventana):
    """En Mac, que esa ventana de GDK se dibuje con la resolución de la pantalla en la que está. Al pasarla de una común a una
    Retina, GTK 3 sigue con la imagen de la otra y macOS la estira al doble: la letra queda borrosa hasta que le cambias el
    tamaño. Alcanza con volver a darle el mismo, con el ancho redondeado como lo hace GTK: la imagen es de un múltiplo de 16
    píxeles y, si la vista no mide igual, macOS la aprieta."""
    try:
        ancho, paso = ventana.get_width(), 16 // ventana.get_scale_factor()
        mandar, _clase, _app = _appkit()
        nswindow = ctypes.CDLL(None).gdk_quartz_window_get_nswindow
        nswindow.restype, nswindow.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
        vista = mandar(nswindow(hash(ventana)), b"contentView", ctypes.c_void_p)
        mandar(vista, b"setFrame:", None, _Rect(0, 0, ancho + -ancho % paso, ventana.get_height()))
    except (OSError, AttributeError):
        log.warning("no pude redibujar la ventana al cambiar de pantalla", exc_info=True)


# --- abrir al iniciar sesión ---
def archivo_autoarranque(home, xdg_config, id_app, sufijo=""):
    if ES_MAC:
        return Path(home) / "Library" / "LaunchAgents" / f"{id_app}.plist"
    return Path(xdg_config) / "autostart" / f"zonda{sufijo}.desktop"


def contenido_autoarranque(programa, nombre, id_app, valor_exec):
    """Lo que va en ese archivo: un LaunchAgent en Mac, un .desktop en Linux."""
    if ES_MAC:
        return plistlib.dumps({"Label": id_app, "ProgramArguments": [str(programa)], "RunAtLoad": True}).decode()
    return (
        f"[Desktop Entry]\nType=Application\nName={nombre}\nExec={valor_exec(programa)}\nIcon={id_app}\n"
        "X-GNOME-Autostart-enabled=true\n"
    )


# --- fuente y atajos ---
FUENTE_MAC = "Menlo 13"


# Cada atajo como es en Linux → como es en Mac. Los de paneles son los de iTerm. Llevan Shift los que con Cmd solo ya
# son otra cosa en cualquier app de Mac (⌘M minimiza, ⌘A elige todo, ⌘S guarda, ⌘G busca el que sigue).
ATAJOS_MAC = {
    "Ctrl+Shift+T": "⌘T",
    "Ctrl+Shift+E": "⌘D",
    "Ctrl+Shift+O": "⇧⌘D",
    "Ctrl+Shift+X": "⇧⌘Enter",
    "Ctrl+Shift+W": "⌘W",
    "Ctrl+Shift+R": "⇧⌘T",  # como en los navegadores
    "Ctrl+Shift+F": "⌘F",
    "Ctrl+Shift+C": "⌘C",
    "Ctrl+Shift+V": "⌘V",
    "Alt+←": "⌥⌘←",
    "Alt+→": "⌥⌘→",
    "Alt+↑": "⌥⌘↑",
    "Alt+↓": "⌥⌘↓",
    "Ctrl+RePág": "⇧⌘[",
    "Ctrl+AvPág": "⇧⌘]",
    "Ctrl+Shift+RePág": "⌥⇧⌘↑",
    "Ctrl+Shift+AvPág": "⌥⇧⌘↓",
    **{f"Alt+{n}": f"⌘{n}" for n in range(1, 10)},
    "Ctrl+Shift+N": "⌘N",
    "Ctrl+Shift+P": "⌘P",  # como en los editores de código
    "Ctrl+Shift+G": "⇧⌘F",
    "Ctrl+Shift+B": "⌘B",
    "Ctrl+Shift+L": "⌘L",
    "Ctrl+Shift+D": "⇧⌘G",
    "Ctrl+Shift+S": "⇧⌘S",
    "Ctrl+Shift+M": "⇧⌘M",
    "Ctrl+Shift+A": "⇧⌘A",
    "Ctrl+Shift+J": "⇧⌘J",
}
# Los que se escriben de otra manera: varios juntos, y los del Vault (ahí atrás y adelante son ⌘[ y ⌘], como en Safari)
_TEXTOS_MAC = ATAJOS_MAC | {
    "Ctrl+RePág / AvPág": "⇧⌘[ / ⇧⌘]",
    "Ctrl+Shift+RePág / AvPág": "⌥⇧⌘↑ / ⌥⇧⌘↓",
    "Ctrl+Shift+C / V": "⌘C / ⌘V",
    "Alt+flechas": "⌥⌘ + flechas",
    "Alt+←": "⌘[",
    "Alt+→": "⌘]",
    "Ctrl+clic": "⌘ + clic",
    "Alt+Enter": "⌥Enter",
    # Los mismos en inglés
    "Ctrl+Shift+PgUp / PgDn": "⌥⇧⌘↑ / ⌥⇧⌘↓",
    "Ctrl+PgUp / PgDn": "⇧⌘[ / ⇧⌘]",
    "Ctrl+Shift+PgUp": "⌥⇧⌘↑",
    "Ctrl+Shift+PgDn": "⌥⇧⌘↓",
    "Alt+arrows": "⌥⌘ + arrows",
    "Ctrl+click": "⌘ + click",
}
_RE_TEXTOS = re.compile("|".join(re.escape(t) + r"(?!\w)" for t in sorted(_TEXTOS_MAC, key=len, reverse=True)))


def teclas(texto):
    """Un texto que nombra atajos, como se escriben en este sistema: «Ctrl+Shift+T» en Linux, «⌘T» en Mac."""
    if not ES_MAC:
        return texto
    texto = _RE_TEXTOS.sub(lambda m: _TEXTOS_MAC[m.group()], texto)
    return re.sub(r"\bCtrl\b\+?", "⌘", texto)


def rutas_obsidian(home, xdg_config):
    """(carpeta de configuración de Obsidian, dónde puede estar su obsidian.asar)."""
    if ES_MAC:
        home = Path(home)
        return home / "Library" / "Application Support" / "obsidian", [
            Path("/Applications/Obsidian.app/Contents/Resources/obsidian.asar"),
            home / "Applications" / "Obsidian.app" / "Contents" / "Resources" / "obsidian.asar",
        ]
    return Path(xdg_config) / "obsidian", [
        Path(p)
        for p in (
            "/opt/Obsidian/resources/obsidian.asar",
            "/usr/lib/obsidian/resources/obsidian.asar",
            "/usr/share/obsidian/resources/obsidian.asar",
            "/snap/obsidian/current/resources/obsidian.asar",
        )
    ]
