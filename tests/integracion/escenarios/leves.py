"""Arreglos chicos del QA: la lista sigue al proyecto elegido con el teclado (L1), el explorador de una sesión vacía
(L3), buscar en una terminal (L4, L10), el cartel de cerrado (L9) y el panel maximizado al reabrir (L13).

Corre dos veces sobre los mismos datos: la segunda («2») mira lo que quedó guardado de la primera."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402

FASE = sys.argv[1]


def proyecto(app, nombre):
    return next(p for p in app.proyectos if p.nombre == nombre)


def anchos(p):
    return [x.caja.get_allocated_width() for x in p.paneles]


def se_ve(app, p):
    """Si la fila del proyecto está entera dentro de lo que muestra la lista."""
    y = p.fila.translate_coordinates(app.lista.get_parent(), 0, 0)[1]
    ajuste = app.lateral.get_vadjustment()
    return ajuste.get_value() <= y and y + p.fila.get_allocated_height() <= ajuste.get_value() + ajuste.get_page_size()


def pasos(e):
    app = e.app
    uno = proyecto(app, "uno")
    app.lista.select_row(uno.fila)
    e.esperar(lambda: uno.abierto and len(uno.paneles) == 2, "«uno» abre con sus dos terminales")
    e.bombear(1)
    if FASE == "2":
        return segunda(e, app, uno)

    e.seccion("Buscar en una terminal (L4)")
    panel = uno.paneles[0]
    antes = anchos(uno)
    panel.abrir_busqueda()
    panel.entrada_busqueda.set_text("no-esta-en-ningun-lado")
    panel._buscar_ahora()
    e.bombear(0.8)
    e.verificar(panel.lbl_coincidencias.get_text() == "sin resultados", "busca", panel.lbl_coincidencias.get_text())
    minimo = panel.caja.get_preferred_width()[0]
    e.verificar(minimo < 200, "abierta, la barra no le exige al panel 356 px", minimo)
    e.verificar(anchos(uno) == antes, "y los de al lado no se achican", (antes, anchos(uno)))
    panel.cerrar_busqueda()

    e.seccion("Buscar en una terminal que no está en pantalla (L10)")
    # Algo que encontrar: sin resultados no llega a marcarlo. Lo escribe bash: lo dibujado sin que él lo sepa lo borra al
    # redibujar su línea cuando cambia el ancho
    panel.term.feed_child(b"printf 'hola-%s\\n' mundo\n")
    e.bombear(0.3)
    uno.alternar_zoom(uno.paneles[1])
    e.bombear(0.5)
    e.verificar(uno.zoom is uno.paneles[1] and not panel.term.get_realized(), "con el otro maximizado, la primera no se ve")
    panel.entrada_busqueda.set_text("hola-mundo")

    def encuentra():  # se repite: con la PC cargada, el texto puede tardar en llegar a la terminal
        panel._buscar_ahora()  # antes: VTE abortaba todo Zonda al marcar lo encontrado
        e.bombear(0.3)
        return panel.lbl_coincidencias.get_text() == "1 resultado"

    e.esperar(encuentra, "buscar en ella no corta Zonda")
    panel.abrir_busqueda()
    e.bombear(0.5)
    e.verificar(uno.zoom is panel and panel.term.get_realized(), "abrir la búsqueda en ella la maximiza a ella")
    panel.cerrar_busqueda()
    uno.alternar_zoom(uno.paneles[1])  # queda maximizada la segunda, para la otra vuelta (L13)
    e.bombear(0.3)

    e.seccion("La lista sigue al proyecto que eliges con el teclado (L1)")
    for _ in range(36):
        app.mover_seleccion(1)
    e.bombear(0.5)
    elegido = app.seleccionado()
    e.verificar(elegido.nombre == "p36", "Ctrl+AvPág llega a p36", elegido.nombre)
    e.esperar(lambda: se_ve(app, elegido), "y la lista baja hasta él")
    app.lista.select_row(app.visibles()[0].fila)  # Alt+1
    e.bombear(0.3)
    e.esperar(lambda: se_ve(app, uno) and app.lateral.get_vadjustment().get_value() == 0, "Alt+1 vuelve arriba")

    e.seccion("Cerrar todas sus terminales (L9)")
    p40 = proyecto(app, "p40")
    app.lista.select_row(p40.fila)
    e.esperar(lambda: p40.abierto and p40.paneles, "p40 abierto")
    for x in list(p40.paneles):
        p40.cerrar_panel(x)
    e.bombear(0.3)
    texto = p40.msg_cerrado.get_text()
    e.verificar("como la primera vez" in texto and "como lo dejaste" not in texto, "no promete lo que no pasa", texto)
    p40.abrir()
    e.esperar(lambda: p40.abierto and p40.paneles, "lo abres: arranca de nuevo")
    p40.cerrar()
    e.verificar("como lo dejaste" in p40.msg_cerrado.get_text(), "con «Cerrar», sí vuelve como lo dejaste")
    p40.abrir()
    e.esperar(lambda: p40.abierto, "y se vuelve a abrir")

    e.seccion("El explorador en una sesión vacía (L3)")
    app.lista.select_row(uno.fila)
    app.boton_explorador.set_active(True)
    e.bombear(0.5)
    e.verificar(app.explorador.lbl_raiz.get_text() != "", "con un proyecto, su carpeta")
    app.sesiones.append("Vacía")
    app.cambiar_sesion("Vacía")
    e.bombear(0.5)
    e.verificar(app.explorador.lbl_raiz.get_text() == "", "en una sesión vacía, ninguna", app.explorador.lbl_raiz.get_text())
    e.verificar(app.explorador.modelo.get_iter_first() is None, "y ningún archivo")
    app.cambiar_sesion(app.sesiones[0])
    app.sesiones.remove("Vacía")
    app.boton_explorador.set_active(False)
    e.bombear(0.3)


def segunda(e, app, uno):
    e.seccion("Al reabrir, el panel maximizado vuelve maximizado (L13)")
    e.verificar(uno.zoom is uno.paneles[1], "la segunda terminal sigue maximizada", uno.zoom)
    e.verificar("maximizado" in uno.paneles[1].titulo.get_text(), "y su cabecera lo dice", uno.paneles[1].titulo.get_text())


sys.exit(Escenario().correr(pasos))
