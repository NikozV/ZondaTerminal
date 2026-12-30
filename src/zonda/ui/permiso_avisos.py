"""En Mac, el permiso para los avisos: una barra arriba de la ventana que explica qué va a pasar antes de que macOS
pregunte. El pedido de macOS sale una sola vez, arriba a la derecha, y se va en unos segundos: sin esto es fácil perderlo.

No aparece en Linux, ni si ya se pidió (después se cambia en ☰ → Ajustes → General), ni si falta la app que los manda.
"""

import threading

from zonda import NOMBRE, avisos_mac
from zonda.idioma import tr
from zonda.ui.gtk import GLib, Gtk

AL_ABRIR = 4  # segundos: que primero se arme la ventana
CADA, TOPE = 2, 300  # segundos: cada cuánto se le pregunta a macOS si lo diste, y hasta cuándo
DESPUES = 60  # segundos: pasado el tope, cada cuánto
PEDIR, ABRIR_AJUSTES = 1, 2


class PermisoAvisos:
    def __init__(self, app):
        self.app = app
        self.pedido = None  # el proceso que le pregunta a macOS
        self.esperando = False
        b = self.barra = Gtk.InfoBar(message_type=Gtk.MessageType.INFO, show_close_button=True)
        b.get_style_context().add_class("aviso-actualizacion")
        b.set_no_show_all(True)
        self.texto = Gtk.Label(xalign=0, wrap=True)
        self.texto.get_style_context().add_class("texto-aviso")
        self.texto.show()
        b.get_content_area().add(self.texto)
        self.b_pedir = b.add_button(tr("Pedir permiso"), PEDIR)
        self.b_pedir.get_style_context().add_class("suggested-action")
        self.b_ajustes = b.add_button(tr("Abrir los Ajustes de macOS"), ABRIR_AJUSTES)
        for boton in (self.b_pedir, self.b_ajustes):
            boton.set_no_show_all(True)
        b.connect("response", self._respuesta)

    def empezar(self):
        if avisos_mac.programa():
            GLib.timeout_add_seconds(AL_ABRIR, lambda: self.mirar(self._al_abrir) and False)

    def mirar(self, al_saber):
        """Averigua el estado en un hilo y llama a al_saber(estado)."""

        def trabajo():
            GLib.idle_add(lambda e=avisos_mac.estado(): al_saber(e) and False)

        threading.Thread(target=trabajo, daemon=True).start()

    def _al_abrir(self, estado):
        if estado == avisos_mac.SIN_PEDIR and not self.esperando:
            self._mostrar(
                tr(
                    "{nombre} te puede avisar cuando un agente termina o necesita tu permiso, y llevarte a su "
                    "proyecto al tocar el aviso. macOS te lo va a preguntar arriba a la derecha.",
                    nombre=NOMBRE,
                ),
                self.b_pedir,
            )

    def _mostrar(self, texto, boton=None):
        self.texto.set_text(texto)
        for b in (self.b_pedir, self.b_ajustes):
            b.set_visible(b is boton)
        self.barra.show()

    def _respuesta(self, _barra, respuesta):
        if respuesta == PEDIR:
            self.pedir()
        elif respuesta == ABRIR_AJUSTES:
            avisos_mac.abrir_ajustes()
        else:
            self.barra.hide()  # hasta la próxima vez que abras Zonda

    def pedir(self):
        if self.esperando:
            self.barra.show()  # por si la cerraste
            self.mirar(self._pedir_de_nuevo)
            return
        self.pedido = avisos_mac.pedir_permiso()
        self.esperando = True
        self._mostrar(
            tr(
                "Mira arriba a la derecha: pasa el mouse por el pedido de «{nombre}» y elige Opciones → "
                "Permitir. Si ya se fue, permítelo en los Ajustes de macOS.",
                nombre=NOMBRE,
            ),
            self.b_ajustes,
        )
        self._esperar(TOPE // CADA, self.pedido)

    def _pedir_de_nuevo(self, estado):
        """Ya se estaba esperando una respuesta. Solo se vuelve a pedir si macOS se olvidó de ese pedido: si no, sigue ahí."""
        if self.esperando and estado == avisos_mac.SIN_PEDIR:
            self._terminar()
            self.pedir()

    def _esperar(self, quedan, pedido):
        """Se mira cada tanto, y no solo la respuesta al pedido: también lo puedes permitir desde los Ajustes de macOS. Pasado
        el tope se mira menos, hasta que contestes: puedes tardar lo que quieras."""

        def al_saber(estado):
            if not self.esperando or pedido is not self.pedido:
                return  # se volvió a pedir, y ese ya se está esperando
            if estado == avisos_mac.PERMITIDO:
                self._terminar()
                self._mostrar(tr("Listo: al tocar un aviso, vas al proyecto que te avisó."))
                GLib.timeout_add_seconds(6, lambda: self.barra.hide() and False)
            elif estado == avisos_mac.APAGADO:  # elegiste «No permitir»
                self._terminar()
                self._mostrar(tr("No te van a llegar avisos. Si cambias de idea: ☰ → Ajustes → General."))
                GLib.timeout_add_seconds(6, lambda: self.barra.hide() and False)
            elif (quedan or self._sin_contestar()) and not self.app.saliendo:
                GLib.timeout_add_seconds(CADA if quedan else DESPUES, lambda: self._esperar(max(quedan - 1, 0), pedido) and False)
            else:
                self._terminar()

        self.mirar(al_saber)

    def _sin_contestar(self):
        return bool(self.pedido) and self.pedido.poll() is None

    def _terminar(self):
        self.esperando = False
        if self._sin_contestar():
            self.pedido.terminate()
        self.pedido = None
