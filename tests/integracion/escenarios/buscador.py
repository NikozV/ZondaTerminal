"""El buscador rápido: Ctrl+Shift+P, escribir, Enter."""

import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import REPO as REPO_ZONDA  # noqa: E402
from apoyo import Escenario  # noqa: E402

from zonda.ui.gtk import Gdk, Gtk, primario  # noqa: E402


def foto(ventana, nombre):
    import cairo

    while Gtk.events_pending():
        Gtk.main_iteration()
    sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, ventana.get_allocated_width(), ventana.get_allocated_height())
    ventana.draw(cairo.Context(sup))
    sup.write_to_png(str(REPO_ZONDA / "tests" / "salida" / nombre))


def pasos(e):
    app = e.app
    uno, dos, lejos = app.proyectos

    def abrir(texto=""):
        ev = SimpleNamespace(state=primario() | Gdk.ModifierType.SHIFT_MASK, keyval=Gdk.KEY_P)
        e.verificar(app._atajos(app.win, ev), "Ctrl+Shift+P")
        v = app.buscador
        e.esperar(lambda: not v.leyendo, "leyó los archivos")
        v.entrada.set_text(texto)
        e.bombear(0.2)
        return v

    def tecla(v, k):
        v._tecla(v.win, SimpleNamespace(keyval=k, state=0))
        e.bombear(0.1)

    def lista(v):
        return [(f.hallable.tipo, f.hallable.nombre) for f in v.lista.get_children()]

    e.esperar(lambda: uno.paneles and uno.paneles[0].pid, "abre una terminal")

    e.seccion("Sin escribir nada: los proyectos y las acciones")
    v = abrir()
    salen = lista(v)
    e.verificar(salen[0] == ("proyecto", "dos") and ("proyecto", "lejos") in salen, "los proyectos, primero los otros", salen)
    e.verificar(("accion", "Ajustes") in salen and ("sesion", "Trabajo") in salen, "las acciones y las otras sesiones", salen)
    e.verificar(("accion", "Reabrir el último panel cerrado") not in salen, "solo las que se pueden hacer")
    foto(v.win, "buscador-vacio.png")
    e.verificar(app.abrir_buscador() is v, "no se abre dos veces")
    tecla(v, Gdk.KEY_Up)
    e.verificar(v.lista.get_selected_row().get_index() == len(salen) - 1, "↑ desde la primera va a la última")
    e.bombear(0.2)
    ajuste = v.scroll.get_vadjustment()
    e.verificar(ajuste.get_value() > 0, "y la deja a la vista")
    tecla(v, Gdk.KEY_Down)
    e.verificar(v.lista.get_selected_row().get_index() == 0, "↓ vuelve a la primera")
    tecla(v, Gdk.KEY_Escape)
    e.verificar(app.buscador is None, "Esc lo cierra")

    e.seccion("Un archivo, y en una línea")
    v = abrir("largo")
    e.verificar(lista(v)[0] == ("archivo", "largo.py"), "encuentra el archivo", lista(v))
    e.verificar(not any(n == "ignorado_largo.txt" for _, n in lista(v)), "los que git ignora no están")
    foto(v.win, "buscador.png")
    v.entrada.set_text("largo:300")
    v.entrada.emit("activate")
    e.esperar(lambda: uno.visor and uno.visor.ruta and uno.visor.ruta.endswith("sub/largo.py"), "Enter lo abre en el visor")
    e.verificar(app.buscador is None, "y cierra el buscador")
    visor = uno.visor

    def se_ve(linea):
        y, alto = visor.texto.get_line_yrange(visor.texto.get_buffer().get_iter_at_line(linea - 1))
        a = visor.desliza.get_vadjustment()
        return a.get_value() <= y and y + alto <= a.get_value() + a.get_page_size()

    e.esperar(lambda: se_ve(300), "en la línea 300")
    e.bombear(0.5)
    buf = visor.texto.get_buffer()
    marcada = buf.get_iter_at_line(299).has_tag(buf.get_tag_table().lookup("buscada"))
    e.verificar(se_ve(300) and marcada, "que queda marcada, también con los colores puestos")
    foto(app.win, "buscador-linea.png")

    e.seccion("Una nota, con el Vault sin abrir")
    v = abrir("inicio")
    e.verificar(("nota", "Inicio.md") in lista(v), "encuentra la nota", lista(v))
    fila = next(f for f in v.lista.get_children() if f.hallable.nombre == "Inicio.md")
    v.lista.emit("row-activated", fila)
    e.esperar(lambda: app.notas.rel and app.notas.rel.endswith("Inicio.md"), "un clic la abre")
    e.verificar(app.notas.modo == "completo", "en el Vault")

    e.seccion("Una nota que es un enlace a un archivo de afuera del vault")
    vault = app.notas.boveda.raiz
    afuera = os.path.join(os.path.dirname(vault), "clave-de-afuera")
    with open(afuera, "w") as f:
        f.write("SECRETO")
    os.symlink(afuera, os.path.join(vault, "Colada.md"))
    os.symlink(os.path.join(vault, "Inicio.md"), os.path.join(vault, "Colega.md"))
    v = abrir("cola")
    e.verificar(("nota", "Colada.md") not in lista(v), "no sale en la lista", lista(v))
    v.cerrar()
    v = abrir("colega")
    e.verificar(("nota", "Colega.md") in lista(v), "un enlace a otra nota del vault, sí", lista(v))
    v.cerrar()
    app.notas.ir_a("Colada.md")
    e.bombear(0.5)
    e.verificar("SECRETO" not in str(app.notas.disco), "y si se llega igual, no se lee", app.notas.disco)
    e.verificar("afuera del vault" in app.notas.lbl_vacio.get_text(), "dice por qué", app.notas.lbl_vacio.get_text())
    os.unlink(os.path.join(vault, "Colada.md"))
    os.unlink(os.path.join(vault, "Colega.md"))
    app.notas.ir_a("Inicio.md")
    e.esperar(lambda: app.notas.disco and app.notas.rel == "Inicio.md", "las demás se abren como siempre")
    # La nota abierta se cambia por un enlace (un git pull en el vault)
    inicio = os.path.join(vault, "Inicio.md")
    os.rename(inicio, inicio + ".bak")
    os.symlink(afuera, inicio)
    e.bombear(3)
    e.verificar("SECRETO" not in str(app.notas.disco), "tampoco se lee si aparece con la nota abierta", app.notas.disco)
    os.unlink(inicio)
    os.rename(inicio + ".bak", inicio)

    e.seccion("Un proyecto de otra sesión")
    v = abrir("lejos")
    v.entrada.emit("activate")
    e.bombear(0.3)
    e.verificar(app.seleccionado() is lejos and app.sesion_actual == "Trabajo", "va a él y a su sesión")
    e.verificar(app.notas.modo == "oculto", "y el Vault no lo tapa")

    e.seccion("Una acción")
    n = len(lejos.paneles)
    v = abrir("nueva termin")
    e.verificar(lista(v)[0] == ("accion", "Nueva terminal"), "la encuentra", lista(v)[:3])
    v.entrada.emit("activate")
    e.esperar(lambda: len(lejos.paneles) == n + 1, "y la hace")
    v = abrir("xyzxyz")
    e.verificar(
        [n for _, n in lista(v)] == ["Buscar «xyzxyz» en los archivos de lejos"], "si no hay nada, ofrece buscar el texto"
    )
    v.cerrar()

    e.seccion("Buscar un texto en los archivos (Ctrl+Shift+G)")
    app.ir_a(uno)
    uno.visor.cerrar()
    v = abrir("return 25")
    v.entrada.emit("activate")
    b = app.busqueda
    e.verificar(b.win.get_visible() and b.entrada.get_text() == "return 25", "se llega desde el buscador, con lo escrito")
    e.esperar(lambda: b.total == 11 and not b.en_curso, "encuentra «return 25» y «return 250» a «return 259»")
    e.verificar(b.pie.get_text().startswith("11 coincidencias en 1 archivo"), "los cuenta", b.pie.get_text())
    b.entrada.set_text("funcion_1")
    e.esperar(lambda: b.total == 111 and not b.en_curso, "busca de nuevo al escribir otra cosa")
    e.bombear(0.3)
    e.verificar(b.arbol.get_visible_range()[0].get_indices() == [0], "se ve el nombre del archivo, no solo sus renglones")
    foto(b.win, "busqueda.png")
    foco = b.win.get_focus()
    b._tecla(b.win, SimpleNamespace(keyval=Gdk.KEY_Down, state=0))
    e.verificar(b.win.get_focus() is foco, "↓ baja sin sacarte de donde escribes")
    b.entrada.emit("activate")
    e.esperar(lambda: uno.visor.ruta and uno.visor.ruta.endswith("sub/largo.py"), "Enter lo abre en el visor")
    e.esperar(lambda: uno.visor.linea == 19 and se_ve(19), "en la línea de ese resultado")
    e.verificar(not b.win.get_visible(), "y se cierra")
    ev = SimpleNamespace(state=primario() | Gdk.ModifierType.SHIFT_MASK, keyval=Gdk.KEY_G)
    e.verificar(app._atajos(app.win, ev) and app.busqueda is b and b.total == 111, "al volver está como la dejaste")
    e.verificar(b._elegido().get_indices() == [0, 1], "en el mismo resultado")
    b._mover(-1)
    b._mover(-1)
    e.verificar(b._elegido().get_indices() == [0, 0], "↑ en el primero se queda")
    b.b_expresion.set_active(True)
    b.entrada.set_text("funcion_(")
    e.esperar(lambda: b.pie.get_text() == "Esa expresión regular no es válida.", "avisa si la expresión está mal")
    b.entrada.set_text("funcion_[0-9]+")
    e.bombear(0.27)
    b.cerrar()
    e.bombear(0.3)
    e.verificar(not b.en_curso and not b.girando.get_property("active"), "cerrarla cancela lo que estaba buscando")


sys.exit(Escenario().correr(pasos))
