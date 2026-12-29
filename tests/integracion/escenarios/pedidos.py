"""Pedidos guardados: elegirlos desde el panel, el buscador y Ajustes, y editarlos."""

import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402

from zonda import pedidos  # noqa: E402
from zonda.ui.gtk import Gtk, Vte  # noqa: E402
from zonda.ui.pedidos import menu_pedidos  # noqa: E402

REGISTRO = Path(os.environ["FAKE_OUT"])
REGISTRO.touch()


def recibido():
    return [x[7:] for x in REGISTRO.read_text().splitlines() if x.startswith("RECIBE ")]


def texto(panel):
    return panel.term.get_text_format(Vte.Format.TEXT) or ""


def item(menu, etiqueta):
    return next(i for i in menu.get_children() if i.get_label() == etiqueta)


def elegir(panel, etiqueta):
    menu = menu_pedidos(panel)  # en una variable: si se libera, sus ítems ya no responden
    item(menu, etiqueta).activate()


def pasos(e):
    app = e.app
    p = app.seleccionado()
    e.esperar(lambda: len(p.paneles) == 1 and p.paneles[0].pid, "abre una terminal")
    terminal = p.paneles[0]
    avisos = []
    app.aviso = lambda titulo, detalle="", *a, **k: avisos.append(titulo)
    e.bombear(1)

    e.seccion("Dónde están")
    menu = terminal.menu_contextual()
    etiquetas = [i.get_label() for i in item(menu, "Pedidos al agente").get_submenu().get_children()]
    e.verificar(etiquetas[:1] == ["Revisar mis cambios"] and etiquetas[-1] == "Editar pedidos…", "en el clic derecho", etiquetas)
    terminal.boton_mas.set_active(True)
    e.bombear(0.3)
    e.verificar(terminal.item_pedidos.get_submenu() is not None, "y en el menú ⋮")
    terminal.boton_mas.set_active(False)

    e.seccion("Editarlos")
    v = app.editar_pedidos()
    v.modelo.clear()
    v.modelo.append([True, "saludar", "hola agente", True])
    v.modelo.append([True, "varias/lineas", "uno\ndos", True])
    v.modelo.append([True, "completar", "arregla: ", False])
    v.vista.get_selection().select_path("2")
    v._mover("principio")
    v.d.response(Gtk.ResponseType.OK)
    guardados = [(x["nombre"], x["enviar"]) for x in pedidos.cargar()]
    e.verificar(guardados == [("completar", False), ("saludar", True), ("varias/lineas", True)], "se guardan", guardados)
    widget, buffer, leer = v._campo("a\nb")
    e.verificar(leer() == "a\nb" and isinstance(widget, Gtk.ScrolledWindow), "un pedido puede tener varias líneas")

    e.seccion("Sin un agente abierto")
    menu = menu_pedidos(terminal)
    item(menu, "completar").activate()
    e.verificar(len(avisos) == 1 and len(p.paneles) == 1, "el que se completa avisa que falta abrirlo", avisos)
    item(menu, "saludar").activate()
    e.esperar(lambda: len(p.paneles) == 2 and p.paneles[-1].pid, "los demás abren uno")
    e.esperar(lambda: "CLAUDE hola agente" in REGISTRO.read_text(), "con ese pedido")
    e.verificar("hola agente" not in texto(terminal), "a la terminal no se le escribe nada")
    agente = next(x for x in p.paneles if x.tipo == "agente")

    e.seccion("Con el agente abierto")
    e.esperar(agente.agente_vivo, "está corriendo")
    elegir(agente, "saludar")
    e.esperar(lambda: recibido() == ["hola agente"], "le llega, enviado")
    elegir(agente, "completar")
    e.esperar(lambda: "arregla:" in texto(agente), "el que se completa queda escrito")
    e.bombear(0.8)
    e.verificar(recibido() == ["hola agente"], "sin enviarse", recibido())
    agente.term.feed_child(b" el login\r")
    e.esperar(lambda: recibido()[-1:] == ["arregla: el login"], "lo completas y lo envías tú")
    agente.poner_estado("atencion")
    elegir(agente, "saludar")
    e.bombear(0.8)
    e.verificar(len(avisos) == 2 and len(recibido()) == 2, "si espera un permiso no se le escribe: sería contestarle", avisos)
    agente.poner_estado("inactivo")

    e.seccion("Un agente abierto a mano en la terminal")
    terminal.term.feed_child(b"claude\n")
    e.esperar(lambda: REGISTRO.read_text().count("CLAUDE") == 2, "arranca")
    elegir(terminal, "saludar")
    e.esperar(lambda: "hola agente" in texto(terminal), "va a ese, que es donde lo pediste")

    e.seccion("En el buscador y en Ajustes")
    app.abrir_buscador()
    nombres = [h.nombre for h in app.buscador.fijos if h.nombre.startswith("Pedir: ")]
    e.verificar(nombres == ["Pedir: completar", "Pedir: saludar", "Pedir: varias/lineas"], "el buscador los encuentra", nombres)
    app.abrir_ajustes("agentes")
    ajustes = app.ajustes
    e.verificar(len(ajustes.grupo_pedidos.filas) == 4, "Ajustes los muestra", len(ajustes.grupo_pedidos.filas))
    ajustes._activar_pedido(1, False)
    e.verificar(not pedidos.cargar()[1]["activo"], "y se apagan ahí")


sys.exit(Escenario().correr(pasos))
