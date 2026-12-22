"""Los atajos en un Mac de verdad, con teclas de AppKit: con Cmd, como en iTerm."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402
from teclado_mac import al_frente, apretar  # noqa: E402

from zonda.ui.gtk import Gtk, Vte  # noqa: E402


def pasos(e):
    app = e.app
    app.win.present()
    al_frente()
    if not e.esperar(app.win.is_active, "la ventana está adelante", 5):
        return  # sin el foco, lo demás no se puede probar
    p = app.seleccionado()
    e.esperar(lambda: p.paneles and p.paneles[0].pid, "abre la terminal")
    p.enfocar()
    e.bombear(1)

    def adelante():
        """Si otra app se puso adelante, ninguna terminal tiene el foco: se vuelve a traer la ventana."""
        if not app.win.is_active():
            al_frente()
            e.bombear(0.6)
        return True

    def tecla(atajo):
        adelante()
        apretar(atajo)
        e.bombear(0.4)

    def texto(panel):
        return panel.term.get_text_format(Vte.Format.TEXT) or ""

    e.seccion("Paneles, como en iTerm")
    primero = p.paneles[0]
    tecla("⌘D")
    e.verificar(len(p.paneles) == 2, "⌘D abre una terminal al lado", len(p.paneles))
    segundo = p.paneles[-1]
    e.esperar(lambda: adelante() and segundo.pid and segundo.term.has_focus(), "la nueva tiene el teclado", 5)
    tecla("⇧⌘D")
    e.verificar(len(p.paneles) == 3, "⇧⌘D abre una abajo", len(p.paneles))
    e.esperar(lambda: adelante() and any(x.term.has_focus() for x in p.paneles[1:]), "y tiene el teclado", 5)
    e.bombear(0.5)
    tecla("⌥⌘←")
    e.verificar(primero.term.has_focus(), "⌥⌘← pasa al panel de la izquierda")
    tecla("⇧⌘Enter")
    e.verificar(p.zoom is primero, "⇧⌘Enter lo maximiza")
    tecla("⇧⌘Enter")
    e.verificar(p.zoom is None, "y lo restaura")
    tecla("⌘T")
    e.verificar(len(p.paneles) == 4, "⌘T abre una terminal", len(p.paneles))
    e.bombear(1)
    for quedan in (3, 2, 1):
        e.esperar(lambda: adelante() and any(x.term.has_focus() for x in p.paneles), "un panel tiene el teclado", 5)
        tecla("⌘W")
        e.verificar(len(p.paneles) == quedan, f"⌘W cierra uno: quedan {quedan}", len(p.paneles))
        e.bombear(0.5)
    tecla("⇧⌘T")
    e.verificar(len(p.paneles) == 1, "⇧⌘T, el de Linux con Cmd, no hace nada", len(p.paneles))

    e.seccion("Copiar, pegar y cortar un programa")
    panel = p.paneles[0]
    p.enfocar()
    e.bombear(0.5)
    pedidos = []  # el portapapeles es el tuyo: se mira que lo pida, sin tocarlo
    panel.term.copy_clipboard_format = lambda *_: pedidos.append("copiar")
    panel.term.paste_clipboard = lambda: pedidos.append("pegar")
    tecla("⌘C")
    tecla("⌘V")
    e.verificar(pedidos == ["copiar", "pegar"], "⌘C copia y ⌘V pega", pedidos)
    panel.term.feed_child(b"sleep 60\n")
    e.bombear(1)
    tecla("⌃c")
    panel.term.feed_child(b"echo sigo-$((1+1))\n")
    e.esperar(lambda: "sigo-2" in texto(panel), "Ctrl+C corta el programa", 5)

    e.seccion("Las vistas")
    tecla("⌘F")
    e.verificar(panel.buscador.get_reveal_child(), "⌘F busca en la terminal")
    tecla("Esc")
    e.verificar(not panel.buscador.get_reveal_child(), "Esc cierra el buscador")
    antes_visible = app.boton_explorador.get_active()
    tecla("⌘L")
    e.verificar(app.boton_explorador.get_active() != antes_visible, "⌘L muestra u oculta el explorador")
    tecla("⇧⌘G")
    e.verificar(p.vistas.get_visible_child_name() == "cambios", "⇧⌘G pasa a Cambios", p.vistas.get_visible_child_name())
    tecla("⇧⌘G")
    e.verificar(p.vistas.get_visible_child_name() == "terminales", "y vuelve a las terminales")
    escala = app.escala
    tecla("⌘=")
    e.verificar(app.escala > escala, "⌘+ agranda la letra")
    tecla("⌘0")
    e.verificar(app.escala == 1, "⌘0 la deja como estaba")

    e.seccion("Los proyectos")
    otro = [x for x in app.visibles() if x is not p][0]
    tecla("⇧⌘]")
    e.verificar(app.seleccionado() is otro, "⇧⌘] pasa al siguiente", app.seleccionado().nombre)
    tecla("⇧⌘[")
    e.verificar(app.seleccionado() is p, "⇧⌘[ vuelve al anterior", app.seleccionado().nombre)
    tecla("⌘2")
    e.verificar(app.seleccionado() is otro, "⌘2 va al segundo", app.seleccionado().nombre)
    tecla("⌘1")
    e.verificar(app.seleccionado() is p, "⌘1 va al primero", app.seleccionado().nombre)

    e.seccion("El Vault")
    cantidad = len(p.paneles)
    tecla("⇧⌘M")
    e.verificar(app.notas.modo != "oculto", "⇧⌘M abre el Vault", app.notas.modo)
    e.bombear(1)
    e.verificar(app.notas.tiene_foco(), "y tiene el teclado")
    tecla("⌘W")
    e.verificar(app.notas.modo == "oculto", "⌘W cierra el Vault", app.notas.modo)
    e.verificar(len(p.paneles) == cantidad, "y no la terminal que quedó detrás", len(p.paneles))

    e.seccion("Ajustes y la ventana")
    tecla("⌘,")
    e.bombear(0.6)
    ajustes = [w for w in Gtk.Window.list_toplevels() if w is not app.win and w.get_visible() and w.get_title()]
    e.verificar(bool(ajustes), "⌘, abre Ajustes", [w.get_title() for w in ajustes])
    for w in ajustes:
        w.destroy()
    e.bombear(0.5)
    cerrada = []
    app.win.connect("delete-event", lambda *_: cerrada.append(True) or True)
    app.win.handler_block_by_func(app._al_cerrar_ventana)  # que ⌘Q no corte el escenario: se ve que lo pide
    app.win.present()
    e.bombear(0.6)
    tecla("⌘Q")
    e.verificar(cerrada == [True], "⌘Q pide cerrar la ventana", cerrada)


sys.exit(Escenario().correr(pasos))
