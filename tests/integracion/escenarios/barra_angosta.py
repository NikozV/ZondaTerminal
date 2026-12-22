"""En una ventana angosta, lo que no entra en la barra del proyecto va a «⋯» (antes se cortaba y no se podía usar)."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402


def escondidos(p):
    return [w for ws, *_ in p.ocultables[: len(p.ocultos)] for w in ws]


def items(p):
    return {i.get_label(): i for i in p.btn_mas.get_popup().get_children()}


def a_la_vista(e, p):
    """La barra entra en su lugar y «⋯» se ve entero dentro de la ventana."""
    ancho = p.barra.get_parent().get_allocated_width()  # el viewport del recorte
    e.verificar(p.barra.get_preferred_width()[1] <= ancho, "la barra entra entera", (p.barra.get_preferred_width(), ancho))
    etiqueta = p.selector_rama.etiqueta
    e.verificar(not etiqueta.get_layout().is_ellipsized(), "y la rama no se recorta", etiqueta.get_allocated_width())
    x, _y = p.btn_mas.translate_coordinates(e.app.win, 0, 0)
    e.verificar(x + p.btn_mas.get_allocated_width() <= e.app.win.get_allocated_width(), "y «⋯» se ve entero", x)


def pasos(e):
    app = e.app
    p = app.proyectos[0]
    app.lista.select_row(p.fila)
    p.abrir()
    app.boton_explorador.set_active(True)
    e.esperar(lambda: p.abierto, "el proyecto está abierto")
    e.bombear(0.5)
    e.verificar(not p.btn_mas.get_visible(), "con lugar, no hay «⋯»")

    e.seccion("ventana de 900, con el explorador abierto")
    app.win.resize(900, 600)
    e.esperar(lambda: p.btn_mas.get_visible(), "aparece «⋯»")
    e.bombear(0.5)
    a_la_vista(e, p)
    e.verificar(escondidos(p) and all(not w.get_visible() for w in escondidos(p)), "lo que no entra se esconde", len(p.ocultos))
    e.verificar("Abrir la carpeta" in items(p) and "Cerrar" in items(p), "y está en el menú", list(items(p)))
    p.pagina.show_all()
    e.bombear(0.3)
    e.verificar(all(not w.get_visible() for w in escondidos(p)), "un show_all() no lo vuelve a mostrar")
    items(p)["Cerrar"].activate()
    e.esperar(lambda: not p.abierto, "«Cerrar» desde el menú cierra el proyecto")
    p.abrir()
    e.esperar(lambda: p.abierto, "se vuelve a abrir")

    e.seccion("la ventana más angosta")
    app.win.resize(600, 600)
    e.esperar(lambda: len(p.ocultos) == len(p.ocultables), "todo menos el agente va a «⋯»")
    e.bombear(0.5)
    # Con 600 de ancho y el explorador abierto quedan ~60 px: el agente se ve entero (se corta su flechita) y «⋯» también
    visible = p.barra.get_parent().get_allocated_width()
    x, _y = p.boton_agente.translate_coordinates(p.barra.get_parent(), 0, 0)
    e.verificar(x + p.boton_agente.get_allocated_width() <= visible, "el botón del agente se ve entero", (x, visible))
    x, _y = p.btn_mas.translate_coordinates(app.win, 0, 0)
    e.verificar(x + p.btn_mas.get_allocated_width() <= app.win.get_allocated_width(), "y «⋯» también", x)
    nombres = list(items(p))
    for nombre in ("Nueva terminal", "Comando…", "Nueva tarea…", "Cambiar de rama…", "Terminales / Cambios (Ctrl+Shift+D)"):
        e.verificar(nombre in nombres, f"«{nombre}» está en el menú", nombres)
    p.selector_rama.actualizar()  # lo llama el reloj cada tanto: no tiene que volver a mostrar la rama
    e.bombear(0.3)
    e.verificar(all(not w.get_visible() for w in escondidos(p)), "actualizar la rama no la vuelve a mostrar")
    items(p)["Cambiar de rama…"].activate()
    e.esperar(lambda: p.selector_rama.pop.get_visible(), "«Cambiar de rama…» abre el globo de las ramas")
    e.verificar(p.selector_rama.pop.get_relative_to() is p.btn_mas, "debajo de «⋯»")
    p.selector_rama.pop.popdown()
    e.esperar(lambda: p.selector_rama.pop.get_relative_to() is p.selector_rama.boton, "y al cerrarse vuelve a su botón")
    items(p)["Terminales / Cambios (Ctrl+Shift+D)"].activate()
    e.esperar(lambda: p.vistas.get_visible_child_name() == "cambios", "«Terminales / Cambios» pasa a los cambios")

    e.seccion("ventana ancha otra vez")
    app.win.resize(1400, 900)
    e.esperar(lambda: not p.btn_mas.get_visible(), "«⋯» se va")
    e.verificar(all(w.get_visible() for ws, *_ in p.ocultables for w in ws), "y vuelve todo")


sys.exit(Escenario().correr(pasos))
