"""Los botones de las ventanas en un Mac: a la izquierda y en el orden de Mac, en todas, sin que ninguna lo pida."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402

from zonda.ui.gtk import Gtk  # noqa: E402


def pasos(e):
    def lugares(barra):
        """Los botones de esa barra con su lugar, de izquierda a derecha. Para GTK son internos: no salen con get_children."""
        vistos = []

        def mirar(w):
            clases = w.get_style_context().list_classes()
            if isinstance(w, Gtk.Button) and "titlebutton" in clases and w.get_mapped():
                cual = next(c for c in clases if c in ("close", "minimize", "maximize"))
                vistos.append((w.translate_coordinates(barra, 0, 0)[0], cual))
            elif isinstance(w, Gtk.Container):
                w.forall(mirar)

        barra.forall(mirar)
        return sorted(vistos)

    def botones(barra):
        """Cuáles son, en orden, y si están todos en la mitad izquierda."""
        vistos = lugares(barra)
        return [c for _x, c in vistos], all(x < barra.get_allocated_width() / 2 for x, _c in vistos)

    def acomodada(barra):
        """Ya tiene cada botón en su lugar (recién abierta, están todos en el mismo)."""
        xs = [x for x, _c in lugares(barra)]
        return xs and min(xs) >= 0 and len(set(xs)) == len(xs)

    de_mac = ["close", "minimize", "maximize"]
    e.seccion("La ventana principal")
    barra = e.app.cabecera
    e.esperar(lambda: acomodada(barra), "se dibuja la barra")
    e.verificar(botones(barra) == (de_mac, True), "cerrar, minimizar y maximizar, a la izquierda", botones(barra))
    explorador = e.app.boton_explorador.translate_coordinates(barra, 0, 0)[0]
    ultimo = max((x for x, _c in lugares(barra)), default=0)
    e.verificar(explorador > ultimo, "y después, los de Zonda", (ultimo, explorador))

    e.seccion("Ajustes")
    e.app.abrir_ajustes()
    e.esperar(lambda: e.app.ajustes and e.app.ajustes.win.get_mapped(), "se abre")
    barra = e.app.ajustes.win.get_titlebar()
    e.esperar(lambda: acomodada(barra), "se dibuja su barra")
    nombres, izquierda = botones(barra)
    e.verificar(nombres[:1] == ["close"] and izquierda, "también a la izquierda", (nombres, izquierda))
    e.app.ajustes.win.close()

    e.seccion("Una ventana nueva, sin nada especial")
    nueva = Gtk.Window(title="Nueva", default_width=600)
    nueva.set_titlebar(Gtk.HeaderBar(title="Nueva", show_close_button=True))
    nueva.show_all()
    e.esperar(lambda: acomodada(nueva.get_titlebar()), "se dibuja la suya")
    e.verificar(botones(nueva.get_titlebar()) == (de_mac, True), "sale igual que las demás", botones(nueva.get_titlebar()))
    nueva.destroy()


sys.exit(Escenario().correr(pasos))
