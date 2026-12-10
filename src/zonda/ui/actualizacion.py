"""El aviso de versión nueva: una barra arriba de la ventana que dice qué versión hay y pregunta si la instalas.

No interrumpe: no es un diálogo, y «×» la cierra hasta la próxima vez que abras Zonda. Si la ventana no está a la
vista, además llega un aviso del escritorio (una vez por versión).
"""

import logging
import os
import shutil
import subprocess
import threading

from zonda import NOMBRE, __version__, actualizar
from zonda.sistema import avisar
from zonda.ui.gtk import GLib, Gtk

log = logging.getLogger(__name__)


class Actualizaciones:
    def __init__(self, app):
        self.app = app
        self.version = None  # la versión nueva que se ofrece
        self.avisadas = set()
        self.buscando = False
        self.instalada_lista = False

        b = self.barra = Gtk.InfoBar(message_type=Gtk.MessageType.INFO, show_close_button=True)
        b.get_style_context().add_class("aviso-actualizacion")
        b.set_no_show_all(True)
        caja = Gtk.Box(spacing=8)
        self.spinner = Gtk.Spinner()
        self.spinner.set_no_show_all(True)
        self.texto = Gtk.Label(xalign=0, wrap=True)
        self.texto.get_style_context().add_class("texto-aviso")
        caja.pack_start(self.spinner, False, False, 0)
        caja.pack_start(self.texto, True, True, 0)
        b.get_content_area().add(caja)
        caja.show_all()
        self.b_cambios = b.add_button("Ver qué cambió", 1)
        self.b_instalar = b.add_button("Instalar", 2)
        self.b_instalar.get_style_context().add_class("suggested-action")
        self.b_reiniciar = b.add_button("Reiniciar ahora", 3)
        self.b_reiniciar.get_style_context().add_class("suggested-action")
        for boton in (self.b_cambios, self.b_instalar, self.b_reiniciar):
            boton.set_no_show_all(True)
        b.connect("response", self._respuesta)

    # --- buscar ---
    def empezar(self):
        """Primera consulta al rato de abrir (para no demorar el arranque) y después cada 6 horas."""
        if not actualizar.consultar_habilitado():
            return
        GLib.timeout_add_seconds(int(os.environ.get("ZONDA_ACTUALIZACIONES_SEG", "20")), lambda: self.buscar() and False)
        GLib.timeout_add_seconds(actualizar.CADA, lambda: self.buscar() or True)

    def buscar(self, a_mano=False):
        """Consulta en un hilo. a_mano: lo pediste desde el menú, así que también se dice si no hay nada nuevo."""
        if self.buscando:
            return
        self.buscando = True

        def trabajo():
            try:
                version, error = actualizar.buscar(), None
            except OSError as e:
                version, error = None, str(e)
            GLib.idle_add(self._resultado, version, error, a_mano)

        threading.Thread(target=trabajo, daemon=True).start()

    def _resultado(self, version, error, a_mano):
        self.buscando = False
        if error:
            log.info("no se pudo consultar si hay una versión nueva: %s", error)
            if a_mano:
                self.app.aviso("No se pudo consultar si hay una versión nueva", error)
            return False
        if version and actualizar.es_nueva(version):
            if not self.instalada_lista:
                self.ofrecer(version)
        elif a_mano:
            self.app.aviso("Tienes la última versión", f"{NOMBRE} {__version__} es la más nueva.")
        return False

    # --- la barra ---
    def ofrecer(self, version):
        self.version = version
        if actualizar.instalada():
            self._mostrar(
                f"Hay una versión nueva de {NOMBRE}: <b>{version}</b> (tienes la {__version__}). ¿La instalas?",
                (self.b_cambios, self.b_instalar),
            )
        else:  # corriendo desde el repo: no se instala nada encima de lo que estás desarrollando
            self._mostrar(
                f"Hay una versión nueva de {NOMBRE} en GitHub: <b>{version}</b>. "
                "Estás usando Zonda desde su repo: actualízala con git.",
                (self.b_cambios,),
            )
        if version not in self.avisadas and not self.app.win.is_active():
            self.avisadas.add(version)
            avisar(f"{NOMBRE} {version}", "Hay una versión nueva. Abre Zonda para instalarla.", grupo="actualizacion")

    def _mostrar(self, markup, botones, ocupado=False):
        self.texto.set_markup(markup)
        for boton in (self.b_cambios, self.b_instalar, self.b_reiniciar):
            boton.set_visible(boton in botones)
            boton.set_sensitive(not ocupado)
        self.spinner.set_visible(ocupado)
        (self.spinner.start if ocupado else self.spinner.stop)()
        self.barra.set_show_close_button(not ocupado)
        self.barra.show()

    def _respuesta(self, _barra, respuesta):
        if respuesta == 1:
            self.app.abrir_enlace(f"{actualizar.PAGINA}/compare/v{__version__}...v{self.version}")
        elif respuesta == 2:
            self.instalar()
        elif respuesta == 3:
            self.reiniciar()
        elif respuesta in (Gtk.ResponseType.CLOSE, Gtk.ResponseType.CANCEL):
            self.barra.hide()  # hasta la próxima vez que abras Zonda

    # --- instalar y reiniciar ---
    def instalar(self):
        version = self.version
        self._mostrar(f"Instalando {NOMBRE} {version}…", (self.b_cambios, self.b_instalar), ocupado=True)

        def trabajo():
            ok, mensaje = actualizar.instalar(version)
            GLib.idle_add(self._instalada, version, ok, mensaje)

        threading.Thread(target=trabajo, daemon=True).start()

    def _instalada(self, version, ok, mensaje):
        if not ok:
            self.ofrecer(version)
            self.app.aviso_salida(f"No se pudo instalar {NOMBRE} {version}", mensaje)
            return False
        self.instalada_lista = True
        self._mostrar(
            f"Listo: {NOMBRE} {version} quedó instalada. Se usa al reiniciar Zonda.",
            (self.b_reiniciar,),
        )
        return False

    def reiniciar(self):
        trabajando = [p.clave for p in self.app.todos() if any(x.estado == "trabajando" for x in p.paneles)]
        detalle = (
            "Se cierran las terminales y vuelven a abrirse como estaban; los agentes retoman su conversación. "
            "Lo que esté corriendo en una terminal se corta."
        )
        if trabajando:
            detalle = "Hay agentes trabajando en: " + ", ".join(trabajando) + ". " + detalle
        if not self.app.confirmar(f"¿Reiniciar {NOMBRE}?", detalle, "Reiniciar", destructivo=bool(trabajando)):
            return
        lanzador = shutil.which("zonda") or str(actualizar.HOME / ".local" / "bin" / "zonda")
        subprocess.Popen(
            actualizar.comando_reinicio(os.getpid(), lanzador),
            start_new_session=True,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.app.salir()
