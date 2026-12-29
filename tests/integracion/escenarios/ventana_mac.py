"""Las ventanas en un Mac: los botones a la izquierda y en el orden de Mac, en todas, sin que ninguna lo pida; y la letra
nítida al pasar a una pantalla de otra resolución."""

import ctypes
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402
from teclado_mac import _nswindow, _texto, mandar  # noqa: E402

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

    e.seccion("De una pantalla común a una Retina, y de vuelta")
    pantallas = [barra.get_display().get_monitor(i) for i in range(barra.get_display().get_n_monitors())]
    comun, retina = (next((p for p in pantallas if p.get_scale_factor() == escala), None) for escala in (1, 2))
    if not (comun and retina):
        print("  (no se prueba: hacen falta una pantalla común y una Retina)")

    def pasar(ventana, pantalla):
        lugar = pantalla.get_geometry()
        ventana.move(lugar.x + 40, lugar.y + 40)
        e.esperar(lambda: ventana.get_scale_factor() == pantalla.get_scale_factor(), "cambia de pantalla", 5)
        e.bombear(0.5)

    def nitida(ventana):
        """¿La imagen tiene justo los píxeles del lugar donde se muestra? Si no, macOS la estira o la aprieta."""
        vista = mandar(_nswindow(ventana), "contentView")
        marco = mandar(mandar(vista, "valueForKey:", ctypes.c_void_p, _texto("frame")), "description")
        ancho = float(re.findall(r"[\d.]+", mandar(marco, "UTF8String", ctypes.c_char_p).decode())[-2])
        imagen = mandar(mandar(vista, "layer"), "contents")
        return bool(imagen) and mandar(imagen, "width", ctypes.c_long) == ancho * ventana.get_scale_factor()

    for cual, ventana in (("la principal", e.app.win), ("cualquier otra", nueva)) if comun and retina else ():
        tamano = ventana.get_size()
        pasar(ventana, comun)
        pasar(ventana, retina)
        e.esperar(lambda v=ventana: nitida(v), f"{cual} se ve nítida", 5)
        pasar(ventana, comun)
        e.esperar(lambda v=ventana: nitida(v), "y también al volver", 5)
        e.verificar(ventana.get_size() == tamano, "sin cambiar de tamaño", (tamano, ventana.get_size()))
    nueva.destroy()


sys.exit(Escenario().correr(pasos))
