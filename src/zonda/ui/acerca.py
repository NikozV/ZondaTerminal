"""«Acerca de Zonda»: el nombre y la versión.

«Copiar información» deja en el portapapeles además con qué está hecha, qué agentes encontró y dónde están tus datos:
es lo que sirve pegar al reportar un problema.
"""

import os
import platform
import re
import subprocess
import threading

import zonda
from zonda import NOMBRE, fiestas
from zonda.agentes import AGENTES, ruta_agente
from zonda.config import DIR
from zonda.idioma import tr
from zonda.textos import bonita
from zonda.ui.gtk import Gdk, GdkPixbuf, GLib, Gtk, Vte, WebKit2

# Lo que un programa le manda a la terminal y no es texto: colores (ESC [ … m), el título de la ventana (ESC ] … BEL)
# y el resto de los controles. Un agente que cree estar en una terminal los escribe igual en su --version.
_ESCAPES = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)?|\x1b[@-_]?|[\x00-\x08\x0b-\x1f\x7f]")
_VERSIONES = {}  # (programa, su fecha) → lo que dijo: así «Acerca de» no corre cada agente cada vez que lo abres


def sin_escapes(texto):
    return _ESCAPES.sub("", texto)


def version_de(argv):
    """La primera línea de `programa --version`, sin secuencias de escape, o None si no está o no contesta."""
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=8, stdin=subprocess.DEVNULL, errors="replace")
    except (OSError, subprocess.TimeoutExpired):
        return None
    lineas = [linea.strip() for linea in sin_escapes(r.stdout or r.stderr).splitlines() if linea.strip()]
    return lineas[0] if r.returncode == 0 and lineas else None


def version_agente(ruta):
    """La versión de un agente, guardada mientras el programa no cambie (se actualiza solo: cambia su fecha)."""
    try:
        info = os.stat(ruta)
    except OSError:
        return None
    clave = (os.path.realpath(ruta), info.st_mtime_ns, info.st_size)
    if clave not in _VERSIONES:
        _VERSIONES[clave] = version_de([ruta, "--version"])
    return _VERSIONES[clave]


def componentes():
    """Lo que usa Zonda, con su versión (los agentes van aparte: tardan en contestar)."""

    def v(lib):
        return f"{lib.get_major_version()}.{lib.get_minor_version()}.{lib.get_micro_version()}"

    git = version_de(["git", "--version"])
    return [
        (NOMBRE, zonda.VERSION_VISIBLE),
        ("Python", platform.python_version()),
        ("GTK", v(Gtk)),
        ("VTE", v(Vte)),
        ("WebKitGTK", v(WebKit2) if WebKit2 else tr("no está (las notas se abren para editar)")),
        ("git", git.replace("git version ", "") if git else tr("no está")),
    ]


class VentanaAcerca:
    def __init__(self, app):
        self.app = app
        d = self.d = Gtk.Dialog(title=tr("Acerca de {nombre}", nombre=NOMBRE), transient_for=app.win, modal=True)
        d.set_default_size(460, -1)
        caja = d.get_content_area()
        caja.set_spacing(6)
        caja.set_border_width(18)
        icono = Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_size(str(fiestas.icono()), 96, 96))
        icono.set_pixel_size(72)
        # El ícono esconde algo: tocarlo abre «Tómate un descanso», con unos juegos cortos
        self.ojo = Gtk.EventBox(halign=Gtk.Align.CENTER)
        self.ojo.add(icono)
        self.ojo.connect("button-press-event", lambda *_: self._descanso())
        self.descanso = None
        nombre = Gtk.Label()
        nombre.set_markup(f"<span size='xx-large' weight='bold'>{NOMBRE}</span>")
        version = Gtk.Label(label=tr("Versión {version_visible}", version_visible=zonda.VERSION_VISIBLE))
        version.get_style_context().add_class("info-git")
        descripcion = Gtk.Label(
            label=tr(
                "Tus proyectos, cada uno con sus terminales y su agente de código\n(Claude Code, Codex, Gemini "
                "CLI u OpenCode), siempre como los dejaste."
            ),
            justify=Gtk.Justification.CENTER,
            wrap=True,
            margin_top=6,
        )
        self.cafecito = Gtk.Button(
            label=tr("☕ Invítame un cafecito"),
            relief=Gtk.ReliefStyle.NONE,
            halign=Gtk.Align.CENTER,
            tooltip_text=tr("Zonda es gratis: si te sirve, puedes apoyarla. Abre {cafecito}", cafecito=zonda.CAFECITO),
            margin_bottom=10,
        )
        self.cafecito.connect("clicked", lambda *_: self.app.abrir_enlace(zonda.CAFECITO))
        for w in (self.ojo, nombre, version, descripcion, self.cafecito):
            caja.pack_start(w, False, False, 0)

        # Los detalles no se muestran (son de más para el día a día): «Copiar información» los copia, por si reportas
        # un problema.
        self.datos = dict(componentes())
        for clave, a in AGENTES.items():
            self.datos[a["largo"]] = tr("buscando…") if ruta_agente(clave) else tr("no instalado")
        self.datos[tr("Tus datos")] = bonita(DIR)
        self.datos[tr("Registro")] = bonita(DIR / "zonda.log")

        copiar = d.add_button(tr("Copiar información"), 1)
        copiar.set_tooltip_text(
            tr("Copia la versión y la de lo que usa (Python, GTK, git, los agentes): para reportar un problema")
        )
        d.add_button(tr("Manual de uso"), 2)
        d.add_button(tr("Cerrar"), Gtk.ResponseType.CLOSE)
        d.connect("response", self._respuesta)
        d.show_all()
        threading.Thread(target=self._versiones_agentes, daemon=True).start()

    def _descanso(self):
        from zonda.ui.descanso import MenuDescanso

        self.descanso = MenuDescanso(self.app, self.d, al_jugar=self.d.destroy)
        return True

    def _versiones_agentes(self):
        for clave, a in AGENTES.items():
            ruta = ruta_agente(clave)
            if ruta:
                version = version_agente(ruta) or tr("instalado (no dijo su versión)")
                GLib.idle_add(self.datos.__setitem__, a["largo"], version)

    def texto(self):
        return "\n".join(f"{titulo}: {valor}" for titulo, valor in self.datos.items())

    def _respuesta(self, d, respuesta):
        if respuesta == 1:
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(self.texto(), -1)
            return
        d.destroy()
        if respuesta == 2:
            self.app.abrir_manual()
