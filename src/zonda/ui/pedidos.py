"""Pedidos guardados en la interfaz: el submenú «Pedidos al agente» (el ⋮ del panel o el clic derecho) y la ventana para
editarlos, que es la de los comandos."""

from zonda import pedidos
from zonda.idioma import tr
from zonda.ui.comandos import VentanaComandos, armar_menu
from zonda.ui.gtk import Gtk, Pango


def menu_pedidos(panel):
    return armar_menu(
        pedidos.cargar(),
        "texto",
        lambda pedido: pedir(panel.proyecto, pedido, panel),
        tr("Todavía no tienes pedidos"),
        (tr("Editar pedidos…"), panel.app.editar_pedidos),
    )


def pedir(proyecto, pedido, panel=None):
    """Le escribe el pedido al agente: el de ese panel si hay uno corriendo ahí; si no, el del proyecto."""
    return proyecto.enviar_al_agente(pedido["texto"], panel=panel, enviar=pedido["enviar"])


class VentanaPedidos(VentanaComandos):
    """Editar tus pedidos. Los cambios valen al pulsar «Aceptar»."""

    TITULO = tr("Pedidos guardados")
    AYUDA = tr(
        "Lo que les pides seguido a tus agentes. Aparecen con clic derecho en un panel, en «Pedidos al "
        "agente». Usa «/» en el nombre para agruparlos en submenús: pruebas/escribir."
    )
    COLUMNA = tr("Pedido")
    NUEVO, EDITAR = tr("Nuevo pedido"), tr("Editar pedido")
    EJEMPLO = "pruebas/escribir"
    OPCION = tr("Enviarlo al elegirlo (si no, queda escrito para que lo completes)")
    modulo = pedidos

    def _cargar(self):
        return [[p["activo"], p["nombre"], p["texto"], p["enviar"]] for p in pedidos.cargar()]

    def _campo(self, texto):
        """El texto de un pedido puede tener varias líneas: Enter agrega una."""
        vista = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=False)
        for lado in ("left", "right", "top", "bottom"):
            getattr(vista, f"set_{lado}_margin")(6)
        buffer = vista.get_buffer()
        buffer.set_text(texto)
        desliza = Gtk.ScrolledWindow(hexpand=True, vexpand=True, min_content_height=130, min_content_width=420)
        desliza.set_shadow_type(Gtk.ShadowType.IN)
        desliza.add(vista)
        return desliza, buffer, lambda: buffer.get_text(*buffer.get_bounds(), False)

    def _celda(self):
        # En una sola línea: con las del pedido, cada fila tendría su alto
        return Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END, single_paragraph_mode=True)
