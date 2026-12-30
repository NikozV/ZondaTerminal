"""El entorno de tus terminales, los procesos de cada panel y los avisos del escritorio."""

import functools
import os
import shutil
import subprocess
from pathlib import Path

from gi.repository import Gio, GLib

from zonda import ID_APP, NOMBRE, avisos_mac, config, fiestas
from zonda.idioma import para_programas, tr
from zonda.plataforma import BANDERA_SHELL, ES_MAC, comando_de, contenido_autoarranque, mover_icono_dock

SHELL = os.environ.get("SHELL") or "/bin/bash"
MARCA_PATH = "__ZONDA_PATH__"  # antes del PATH, para encontrarlo entre lo que imprima tu .bashrc


def valor_exec(ruta):
    """El programa para la línea Exec= de un .desktop, entre comillas: así anda aunque la ruta tenga espacios.
    Dentro de las comillas, \\, ", ` y $ van escapados, y la barra se duplica otra vez porque el archivo ya trata
    las barras como escape (lo pide así la especificación de los .desktop)."""
    texto = str(ruta).replace("\\", "\\\\\\\\")
    for c in '"`$':
        texto = texto.replace(c, "\\\\" + c)
    return f'"{texto}"'


def escribir_autoarranque():
    """El acceso que abre la app al iniciar sesión (☰ → Abrir … al iniciar sesión)."""
    config.AUTOSTART.parent.mkdir(parents=True, exist_ok=True)
    config.AUTOSTART.write_text(contenido_autoarranque(config.SCRIPT, NOMBRE, ID_APP, valor_exec), encoding="utf-8")


_ULTIMO_AVISO = {}  # grupo → id del último aviso de ese grupo en el escritorio (para reemplazarlo)
_PROYECTO_DEL_AVISO = {}  # id del aviso → la clave del proyecto al que lleva
_AL_TOCAR = {"ir": None}  # a quién llamar cuando tocas un aviso (ver escuchar_avisos)
_SERVICIO_AVISOS = ("org.freedesktop.Notifications", "/org/freedesktop/Notifications", "org.freedesktop.Notifications")


SONIDO_RECORDATORIO = Path(__file__).resolve().parent / "sonidos" / "recordatorio.wav"  # lo arma herramientas/sonido.py


def mensaje_aviso(titulo, texto, reemplaza=0, sonido=None, se_toca=False):
    """Los parámetros de Notify (la especificación de avisos de freedesktop: GNOME, KDE, XFCE…). Con desktop-entry,
    el escritorio sabe que el aviso es de Zonda: le pone su ícono y los junta bajo su nombre (sin eso, cada aviso
    queda suelto, con un engranaje). se_toca: Zonda quiere saber si lo tocas («default» es tocar el aviso, sin botón)."""
    pistas = {"desktop-entry": GLib.Variant("s", ID_APP)}
    if sonido:
        pistas["sound-file"] = GLib.Variant("s", str(sonido))
    acciones = ["default", tr("Abrir")] if se_toca else []
    return GLib.Variant("(susssasa{sv}i)", (NOMBRE, reemplaza, str(fiestas.icono()), titulo, texto, acciones, pistas, -1))


TOPE_AVISO = 200


def recortar(texto, tope=TOPE_AVISO):
    """Lo que entra en un aviso del escritorio: el mensaje de un agente puede tener miles de caracteres, y un aviso así
    no se puede leer (GNOME lo muestra entero y tapa media pantalla)."""
    texto = (texto or "").strip()
    return texto if len(texto) <= tope else texto[: tope - 1].rstrip() + "…"


def avisar(titulo, texto, grupo=None, sonido=None, proyecto=None):
    """Un aviso del escritorio. Los del mismo `grupo` (un proyecto) se reemplazan: si te vas un rato, al volver
    encuentras uno por proyecto, no una pila.

    Lo manda Zonda por su propia conexión de D-Bus, no con notify-send: GNOME borra los avisos de una app cuando se
    va el programa que los mandó, y notify-send se va enseguida (el aviso desaparecía apenas salía). Así duran
    mientras Zonda esté abierta.

    Con `sonido` (un archivo), además suena. Lo toca Zonda y no el escritorio: con «No molestar», GNOME guarda el aviso
    en la lista y calla su sonido, y un recordatorio es como una alarma, la pusiste tú. El escritorio lo toca solo si no
    hay con qué.

    Con `proyecto` (su clave), al tocarlo Zonda viene al frente en ese proyecto.

    Con ZONDA_DIR puesto (las pruebas, las capturas del manual) nunca llega a tu escritorio: se anota en el archivo
    de ZONDA_AVISOS, si lo hay."""
    titulo, texto = recortar(titulo, 80), recortar(texto)
    if os.environ.get("ZONDA_DIR"):
        destino = os.environ.get("ZONDA_AVISOS")
        if destino:
            with open(destino, "a", encoding="utf-8") as f:
                f.write(f"{titulo} | {texto}" + (f" | {sonido.name}" if sonido else "") + "\n")
        return
    if ES_MAC:  # sin D-Bus: los manda una app aparte
        if sonido:
            tocar(sonido)
        avisos_mac.mandar(titulo, texto, grupo, proyecto)
        return
    try:
        bus = _bus_de_sesion()
    except GLib.Error:  # sin sesión de escritorio
        return
    if sonido and tocar(sonido):
        sonido = None
    bus.call(
        *_SERVICIO_AVISOS,
        "Notify",
        mensaje_aviso(titulo, texto, _ULTIMO_AVISO.get(grupo, 0), sonido, bool(proyecto and _AL_TOCAR["ir"])),
        GLib.VariantType("(u)"),
        Gio.DBusCallFlags.NONE,
        10_000,
        None,
        _anotar_aviso,
        (grupo, proyecto),
    )


def escuchar_avisos(ir):
    """Llama a ir(proyecto, ficha) cuando tocas un aviso que mandó avisar(proyecto=…). ficha: el permiso que da el
    escritorio para que la ventana venga al frente (sin él, Wayland no deja que una app se ponga adelante sola); None si
    no dio ninguno. En Mac no hace falta: el aviso abre Zonda con el proyecto (unica.py)."""
    if ES_MAC or os.environ.get("ZONDA_DIR"):
        return
    servicio, ruta, interfaz = _SERVICIO_AVISOS
    fichas = {}

    def llego(_bus, _de, _ruta, _interfaz, senal, parametros):
        id_aviso, dato = parametros.unpack()
        if id_aviso not in _PROYECTO_DEL_AVISO:  # le llegan a todas las apps los de todas
            return
        if senal == "ActivationToken":  # llega justo antes que ActionInvoked
            fichas[id_aviso] = dato
        elif senal == "ActionInvoked" and dato == "default":
            ir(_PROYECTO_DEL_AVISO[id_aviso], fichas.pop(id_aviso, None))

    try:
        bus = _bus_de_sesion()
    except GLib.Error:  # sin sesión de escritorio
        return
    for senal in ("ActivationToken", "ActionInvoked"):
        bus.signal_subscribe(servicio, interfaz, senal, ruta, None, Gio.DBusSignalFlags.NONE, llego)
    _AL_TOCAR["ir"] = ir


@functools.cache
def _bus_de_sesion():
    """La conexión al bus de sesión, guardada mientras Zonda esté abierta. Si nadie la guarda, se cierra apenas llega
    la respuesta, y para GNOME es lo mismo que con notify-send: se fue quien mandó el aviso, y lo borra."""
    return Gio.bus_get_sync(Gio.BusType.SESSION, None)


# Con qué tocar un sonido. Los dos primeros lo tocan como sonido del sistema, con el volumen que tú les pusiste. pw-play
# no sabe leerlo: pone el suyo y lo deja guardado para todos los que usen su mismo papel, así que lleva uno propio.
_REPRODUCTORES = (
    ("canberra-gtk-play", "--description=Recordatorio", "--file"),
    ("paplay", "--property=media.role=event"),
    ("pw-play", "--media-role=Zonda"),
    ("aplay", "-q"),
    ("afplay",),  # el de Mac
)


def tocar(sonido):
    """Toca un archivo de sonido, sin esperar a que termine. Devuelve False si no hay con qué."""
    for programa, *opciones in _REPRODUCTORES:
        if ruta := shutil.which(programa):
            callado = Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE
            Gio.Subprocess.new([ruta, *opciones, str(sonido)], callado)
            return True
    return False


def pedir_atencion(pide):
    """Que el ícono de Zonda se mueva en el dock (o que deje de moverse). Es el pedido que inventó Unity y que entienden
    el dock de Ubuntu, Dash to Dock y KDE; los demás no le hacen caso. Va por D-Bus porque en Wayland GTK no tiene cómo."""
    if os.environ.get("ZONDA_DIR"):
        return
    if ES_MAC:
        mover_icono_dock(pide)
        return
    datos = GLib.Variant("(sa{sv})", (f"application://{ID_APP}.desktop", {"urgent": GLib.Variant("b", pide)}))
    try:
        _bus_de_sesion().emit_signal(None, "/ar/zonda/Terminal", "com.canonical.Unity.LauncherEntry", "Update", datos)
    except GLib.Error:  # sin sesión de escritorio
        pass


def _anotar_aviso(bus, resultado, de_quien):
    """Guarda el id que le dio el escritorio al aviso: para que el próximo del grupo lo reemplace, y para saber a qué
    proyecto ir si lo tocas."""
    grupo, proyecto = de_quien
    try:
        (id_aviso,) = bus.call_finish(resultado).unpack()
    except GLib.Error:  # el escritorio no tiene servicio de avisos
        return
    if grupo is not None:
        _ULTIMO_AVISO[grupo] = id_aviso
    if proyecto:
        _PROYECTO_DEL_AVISO[id_aviso] = proyecto


def limpiar_entorno():
    """Si Zonda se abrió desde dentro de otro Claude Code, no hay que pasarles sus variables a los paneles."""
    if "CLAUDECODE" not in os.environ:
        return
    for clave in list(os.environ):
        if clave == "CLAUDE_CONFIG_DIR":
            continue  # es tu configuración (dónde guarda Claude sus datos), no de la sesión de afuera
        if clave == "CLAUDECODE" or clave.startswith(("CLAUDE_", "MCP_")) or clave == "ANTHROPIC_BASE_URL":
            del os.environ[clave]


def programa_al_frente(fd):
    """Los argumentos del programa que está al frente en una terminal (el que recibe el teclado y el mouse), según su
    pty: el líder de su grupo de procesos. [] si no se puede saber."""
    pid = proceso_al_frente(fd)
    return comando_de(pid) if pid else []


def proceso_al_frente(fd):
    """El pid de ese programa, o None."""
    try:
        return os.tcgetpgrp(fd)
    except (OSError, ValueError):
        return None


def guarda_claves(pid):
    """¿Es un proceso que guarda tus claves para todas las terminales (la caché de credenciales de git, ssh-agent,
    gpg-agent)? Nace en la terminal donde escribiste la clave, pero sigue cuando esa terminal se cierra, como en
    cualquier terminal: si Zonda lo cerrara con el panel, git te pediría la clave otra vez en cada proyecto."""
    return es_guardian_de_claves([a.encode() for a in comando_de(pid)])


def es_guardian_de_claves(argumentos):
    """Lo mismo, mirando los argumentos con los que corre: `git credential-cache--daemon …`, `ssh-agent`, `gpg-agent`."""
    programa = os.path.basename(argumentos[0]) if argumentos else b""
    if programa in (b"ssh-agent", b"gpg-agent", b"git-credential-cache--daemon"):
        return True
    return programa == b"git" and argumentos[1:2] == [b"credential-cache--daemon"]


_ENTORNO = None


def entorno_interactivo():
    """El entorno de tus terminales (PATH con nvm, ~/.local/bin, etc.) para git y claude lanzados desde la app.
    Así funcionan los hooks de git (husky, npx) igual que en una terminal."""
    global _ENTORNO
    if _ENTORNO is None:
        entorno = dict(os.environ)
        try:
            r = subprocess.run(
                [SHELL, BANDERA_SHELL, f'printf "\\n{MARCA_PATH}%s\\n" "$PATH"'],
                capture_output=True,
                text=True,
                timeout=20,
                stdin=subprocess.DEVNULL,
            )
            for linea in r.stdout.splitlines():
                if linea.startswith(MARCA_PATH) and len(linea) > len(MARCA_PATH):
                    entorno["PATH"] = linea[len(MARCA_PATH) :]
        except (OSError, subprocess.TimeoutExpired):
            pass
        _ENTORNO = entorno
    return _ENTORNO


def entorno_sin_preguntas(extra=None):
    """El entorno de lo que Zonda corre aparte (git, un pedido al agente): el de tus terminales, pero nada puede
    quedarse esperando una clave donde no lo ves. git falla con un mensaje (GIT_TERMINAL_PROMPT=0), y ssh no pregunta
    por la terminal desde la que abriste Zonda (si la abriste desde una, se colgaba ahí): usa tu programa de claves
    (ssh-askpass) si tienes uno, o falla enseguida. Si ya elegiste otra cosa en SSH_ASKPASS_REQUIRE, manda lo tuyo."""
    entorno = dict(entorno_interactivo())
    entorno["GIT_TERMINAL_PROMPT"] = "0"
    entorno.setdefault("SSH_ASKPASS_REQUIRE", "force")
    entorno.update(para_programas())
    entorno.update(extra or {})
    return entorno
