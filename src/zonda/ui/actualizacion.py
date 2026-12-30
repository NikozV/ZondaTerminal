"""El aviso de versión nueva: una barra arriba de la ventana que dice qué versión hay y pregunta si la instalas.

No interrumpe: no es un diálogo, y «×» la cierra hasta la próxima vez que abras Zonda. Si la ventana no está a la
vista, además llega un aviso del escritorio (una vez por versión).

Si Zonda se instaló con un gestor de paquetes (gestor.py), la barra no la instala: da el comando para copiar, y cuando lo
corres ofrece reiniciar.

En la Zonda Beta lo nuevo no es una versión sino un commit de develop: la barra dice «hay cambios nuevos».
"""

import logging
import os
import subprocess
import threading

from zonda import BETA, COMMIT, NOMBRE, VERSION_VISIBLE, __version__, actualizar, gestor
from zonda.idioma import tr
from zonda.sistema import avisar
from zonda.ui.gtk import Gdk, GLib, Gtk

log = logging.getLogger(__name__)


class Actualizaciones:
    def __init__(self, app):
        self.app = app
        self.version = None  # la versión nueva que se ofrece
        self.avisadas = set()
        self.buscando = False
        self.instalada_lista = False
        self.esperando = False  # a que el gestor de paquetes termine de actualizarla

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
        self.b_cambios = b.add_button(tr("Ver qué cambió"), 1)
        self.b_instalar = b.add_button(tr("Instalar"), 2)
        self.b_instalar.get_style_context().add_class("suggested-action")
        self.b_copiar = b.add_button(tr("Copiar el comando"), 4)
        self.b_copiar.get_style_context().add_class("suggested-action")
        self.b_reiniciar = b.add_button(tr("Reiniciar ahora"), 3)
        self.b_reiniciar.get_style_context().add_class("suggested-action")
        self.botones = (self.b_cambios, self.b_instalar, self.b_copiar, self.b_reiniciar)
        for boton in self.botones:
            boton.set_no_show_all(True)
        b.connect("response", self._respuesta)

    # --- buscar ---
    def empezar(self):
        """Primera consulta al rato de abrir (para no demorar el arranque) y después cada 6 horas."""
        if not actualizar.consultar_habilitado() or not self._se_consulta():
            return
        GLib.timeout_add_seconds(int(os.environ.get("ZONDA_ACTUALIZACIONES_SEG", "20")), lambda: self.buscar() and False)
        GLib.timeout_add_seconds(actualizar.CADA, lambda: self.buscar() or True)

    @staticmethod
    def _se_consulta():
        """Con Snap no hay nada que consultar: se actualiza solo."""
        return not gestor.INSTALADO or gestor.INSTALADO.buscar is not None

    @staticmethod
    def _consultar():
        if BETA:
            return actualizar.buscar_beta()
        return gestor.INSTALADO.buscar() if gestor.INSTALADO else actualizar.buscar()

    def buscar(self, a_mano=False):
        """Consulta en un hilo. a_mano: lo pediste desde el menú, así que también se dice si no hay nada nuevo."""
        if self.buscando:
            return
        if not self._se_consulta():
            if a_mano:
                nombre = gestor.INSTALADO.nombre
                self.app.aviso(
                    tr("De actualizarla se encarga {nombre}", nombre=nombre),
                    tr("La instalaste con {nombre}, que la actualiza solo.", nombre=nombre),
                )
            return
        self.buscando = True

        def trabajo():
            try:
                version, error = self._consultar(), None
            except OSError as e:
                version, error = None, str(e)
            GLib.idle_add(self._resultado, version, error, a_mano)

        threading.Thread(target=trabajo, daemon=True).start()

    def _resultado(self, version, error, a_mano):
        self.buscando = False
        if error:
            log.info("no se pudo consultar si hay una versión nueva: %s", error)
            if a_mano:
                self.app.aviso(tr("No se pudo consultar si hay una versión nueva"), error)
            return False
        if version and (actualizar.commit_nuevo(version) if BETA else actualizar.es_nueva(version)):
            if not self.instalada_lista:
                self.ofrecer(version)
        elif a_mano and BETA:
            self.app.aviso(
                tr("Tienes lo último de develop"),
                tr("{nombre} {version_visible} es lo más nuevo.", nombre=NOMBRE, version_visible=VERSION_VISIBLE),
            )
        elif a_mano:
            self.app.aviso(
                tr("Tienes la última versión"), tr("{nombre} {version} es la más nueva.", nombre=NOMBRE, version=__version__)
            )
        return False

    # --- la barra ---
    def ofrecer(self, version):
        self.version = version
        if BETA:
            self._ofrecer_beta(version)
            return
        como = tr("Abre Zonda para instalarla.")
        if gestor.INSTALADO:
            como = tr("Abre Zonda para ver cómo actualizarla.")
            self._ofrecer_con_gestor(version)
        elif actualizar.instalada():
            self._mostrar(
                tr(
                    "Hay una versión nueva de {nombre}: <b>{version}</b> (tienes la {version2}). ¿La instalas?",
                    nombre=NOMBRE,
                    version=version,
                    version2=__version__,
                ),
                (self.b_cambios, self.b_instalar),
            )
        else:  # corriendo desde el repo: no se instala nada encima de lo que estás desarrollando
            self._mostrar(
                tr(
                    "Hay una versión nueva de {nombre} en GitHub: <b>{version}</b>. Estás usando Zonda desde su "
                    "repo: actualízala con git.",
                    nombre=NOMBRE,
                    version=version,
                ),
                (self.b_cambios,),
            )
        if version not in self.avisadas and not self.app.win.is_active():
            self.avisadas.add(version)
            avisar(f"{NOMBRE} {version}", tr("Hay una versión nueva. {como}", como=como), grupo="actualizacion")

    def _ofrecer_con_gestor(self, version):
        nueva = gestor.en_disco()
        if actualizar.es_nueva(nueva):  # la actualizaste con Zonda abierta: solo falta reiniciar
            self._instalada(nueva, True, "")
            return
        g = gestor.INSTALADO
        self._mostrar(
            tr(
                "Hay una versión nueva de {nombre}: <b>{version}</b> (tienes la {version2}). La instalaste con "
                "{nombre2}; para actualizarla, en una terminal: <tt>{comando}</tt>",
                nombre=NOMBRE,
                version=version,
                version2=__version__,
                nombre2=g.nombre,
                comando=GLib.markup_escape_text(g.comando),
            ),
            (self.b_cambios, self.b_copiar),
        )
        if not self.esperando:
            self.esperando = True
            GLib.timeout_add_seconds(3, self._mirar_si_ya_esta)

    def _mirar_si_ya_esta(self):
        """¿Ya corriste el comando? La instalada cambió, y la abierta sigue siendo la de antes hasta reiniciar."""
        nueva = gestor.en_disco()
        if not actualizar.es_nueva(nueva):
            return True
        self.esperando = False
        return self._instalada(nueva, True, "")

    def _ofrecer_beta(self, commit):
        tienes = tr(" (tienes {commit})", commit=COMMIT[:7]) if COMMIT else ""
        if actualizar.instalada():
            self._mostrar(
                tr(
                    "Hay cambios nuevos en develop: <b>{commit}</b>{tienes}. ¿Los instalas en {nombre}?",
                    commit=commit[:7],
                    tienes=tienes,
                    nombre=NOMBRE,
                ),
                (self.b_cambios, self.b_instalar),
            )
        else:
            self._mostrar(
                tr("Hay cambios nuevos en develop: <b>{commit}</b>. Actualiza con git.", commit=commit[:7]), (self.b_cambios,)
            )
        if commit not in self.avisadas and not self.app.win.is_active():
            self.avisadas.add(commit)
            avisar(NOMBRE, tr("Hay cambios nuevos en develop. Abre la Beta para instalarlos."), grupo="actualizacion")

    def _mostrar(self, markup, botones, ocupado=False):
        self.texto.set_markup(markup)
        for boton in self.botones:
            boton.set_visible(boton in botones)
            boton.set_sensitive(not ocupado)
        self.spinner.set_visible(ocupado)
        (self.spinner.start if ocupado else self.spinner.stop)()
        self.barra.set_show_close_button(not ocupado)
        self.barra.show()

    def _respuesta(self, _barra, respuesta):
        if respuesta == 1:
            self.app.abrir_enlace(self.enlace_cambios())
        elif respuesta == 2:
            self.instalar()
        elif respuesta == 3:
            self.reiniciar()
        elif respuesta == 4:
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(gestor.INSTALADO.comando, -1)
            self.b_copiar.set_label(tr("Copiado"))
            GLib.timeout_add(1800, lambda: self.b_copiar.set_label(tr("Copiar el comando")))
        elif respuesta in (Gtk.ResponseType.CLOSE, Gtk.ResponseType.CANCEL):
            self.barra.hide()  # hasta la próxima vez que abras Zonda

    def enlace_cambios(self):
        """La página de GitHub con lo que cambió entre lo que tienes y lo que se ofrece."""
        if BETA:
            if COMMIT:
                return f"{actualizar.PAGINA}/compare/{COMMIT}...{self.version}"
            return f"{actualizar.PAGINA}/commits/{actualizar.RAMA_BETA}"
        return f"{actualizar.PAGINA}/compare/v{__version__}...v{self.version}"

    # --- instalar y reiniciar ---
    def instalar(self):
        version = self.version
        que = tr("lo último de develop ({version})", version=version[:7]) if BETA else version
        self._mostrar(tr("Instalando {nombre} {que}…", nombre=NOMBRE, que=que), (self.b_cambios, self.b_instalar), ocupado=True)

        def trabajo():
            if BETA:
                ok, mensaje, commit = actualizar.instalar_beta()
                GLib.idle_add(self._instalada, (commit or version)[:7], ok, mensaje)
            else:
                ok, mensaje = actualizar.instalar(version)
                GLib.idle_add(self._instalada, version, ok, mensaje)

        threading.Thread(target=trabajo, daemon=True).start()

    def _instalada(self, version, ok, mensaje):
        if not ok:
            self.ofrecer(self.version)
            self.app.aviso_salida(tr("No se pudo instalar {nombre} {version}", nombre=NOMBRE, version=version), mensaje)
            return False
        self.instalada_lista = True
        self._mostrar(
            tr("Listo: {nombre} {version} quedó instalada. Se usa al reiniciar Zonda.", nombre=NOMBRE, version=version),
            (self.b_reiniciar,),
        )
        return False

    def reiniciar(self):
        trabajando = [p.clave for p in self.app.todos() if any(x.estado == "trabajando" for x in p.paneles)]
        detalle = tr(
            "Se cierran las terminales y vuelven a abrirse como estaban; los agentes retoman su "
            "conversación. Lo que esté corriendo en una terminal se corta."
        )
        if trabajando:
            detalle = tr("Hay agentes trabajando en: ") + ", ".join(trabajando) + ". " + detalle
        if not self.app.confirmar(
            tr("¿Reiniciar {nombre}?", nombre=NOMBRE), detalle, tr("Reiniciar"), destructivo=bool(trabajando)
        ):
            return
        subprocess.Popen(
            actualizar.comando_reinicio(os.getpid(), actualizar.como_abrir()),
            start_new_session=True,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.app.salir()
