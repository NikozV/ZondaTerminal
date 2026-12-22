"""La cifra de arriba: lo que llevas hoy en Claude Code, a precio de la API (costo.py). Un clic muestra el detalle
por modelo. Se actualiza cada minuto, leyendo en un hilo; se oculta en ☰ → Ajustes → Agentes.

Es para quien usa Claude con una clave de API: si una cuenta tiene un plan (Pro, Max…), en su lugar se ve cuánto
llevas del plan (ui/uso.py), y esta cifra queda tapada."""

import threading

from zonda.config import OPCIONES
from zonda.contexto import cantidad
from zonda.costo import PRECIOS_DE, UsoDelDia, dinero, habilitado
from zonda.ui.gtk import GLib, Gtk


class CostoDeHoy:
    def __init__(self, app, uso=None):
        self.app = app
        self.uso = uso or UsoDelDia()
        self.leyendo = False
        self.tapado = False  # con un plan de Claude se ve su uso en lugar de esta cifra
        self.etiqueta = Gtk.Label()
        self.boton = Gtk.MenuButton(relief=Gtk.ReliefStyle.NONE)
        self.boton.add(self.etiqueta)
        self.boton.set_tooltip_text("Lo que llevas hoy en Claude Code, a precio de la API. Clic: el detalle")
        self.boton.set_no_show_all(True)
        self.detalle = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=12)
        pop = Gtk.Popover(relative_to=self.boton)
        pop.add(self.detalle)
        self.boton.set_popover(pop)

    def empezar(self):
        if not habilitado():
            return
        self.actualizar()
        GLib.timeout_add_seconds(60, lambda: self.actualizar() or True)

    def tapar(self, tapado):
        self.tapado = tapado
        self.actualizar()

    def actualizar(self):
        """Lee lo nuevo en un hilo (la primera vez del día recorre las conversaciones de hoy). También la llama
        tapar(): sin habilitado() (las pruebas) no se lee nada, ni siquiera entonces."""
        if not habilitado() or not OPCIONES["costo_hoy"] or self.tapado:
            self.boton.hide()
            return
        if self.leyendo:
            return
        self.leyendo = True

        def trabajo():
            try:
                self.uso.actualizar()
            finally:
                GLib.idle_add(self._mostrar)

        threading.Thread(target=trabajo, daemon=True).start()

    def _mostrar(self):
        self.leyendo = False
        if not OPCIONES["costo_hoy"] or self.tapado or not self.uso.modelos:
            self.boton.hide()
            return False
        self.etiqueta.set_text(f"Hoy {dinero(self.uso.total())}")
        self.etiqueta.show()
        self._armar_detalle()
        self.boton.show()
        return False

    def _armar_detalle(self):
        for hijo in self.detalle.get_children():
            self.detalle.remove(hijo)
        titulo = Gtk.Label(xalign=0)
        titulo.set_markup("<b>Hoy en Claude Code</b>  <small>(todas tus conversaciones, en Zonda y fuera)</small>")
        self.detalle.pack_start(titulo, False, False, 0)
        grilla = Gtk.Grid(column_spacing=14, row_spacing=4)
        for fila, (nombre, valor, m) in enumerate(self.uso.resumen()):
            grilla.attach(Gtk.Label(label=nombre, xalign=0), 0, fila, 1, 1)
            grilla.attach(Gtk.Label(label=dinero(valor) if valor is not None else "sin precio", xalign=1), 1, fila, 1, 1)
            escritos = m["cache_5m"] + m["cache_1h"]
            linea = Gtk.Label(
                label=f"{m['respuestas']} respuestas · {cantidad(m['entrada'] + escritos)} de entrada · "
                f"{cantidad(m['leida'])} leídos de caché · {cantidad(m['salida'])} de salida",
                xalign=0,
            )
            linea.get_style_context().add_class("info-git")
            grilla.attach(linea, 2, fila, 1, 1)
        self.detalle.pack_start(grilla, False, False, 0)
        nota = Gtk.Label(
            label=f"Estimado a precio de la API (precios de {PRECIOS_DE}), con lo que Claude Code guarda en tu PC. "
            "Se oculta en ☰ → Ajustes → Agentes.",
            xalign=0,
            wrap=True,
            max_width_chars=60,
        )
        nota.get_style_context().add_class("info-git")
        self.detalle.pack_start(nota, False, False, 0)
        self.detalle.show_all()
