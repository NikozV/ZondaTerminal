"""Mejoras del QA: Cambios no te pierde el lugar al refrescarse ni corre git en la ventana, fusionar una tarea no la
traba, y «Abrir con su programa» pregunta antes de abrir algo que puede ejecutarse."""

import os
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402

from zonda.ui import revisor  # noqa: E402
from zonda.ui.gtk import Gdk, Gtk  # noqa: E402

REPO = sys.argv[1]


def sh(*args):
    return subprocess.run(["git", "-C", REPO, *args], capture_output=True, text=True, check=True).stdout.strip()


def pasos(e):
    app = e.app
    p = app.proyectos[0]
    app.lista.select_row(p.fila)
    e.esperar(lambda: p.abierto, "el proyecto abre")
    abiertos = []
    Gtk.show_uri_on_window = lambda _w, uri, _t: abiertos.append(uri)  # acá no se abre nada de verdad

    e.seccion("Cambios no te pierde el lugar cuando se refresca")
    p.mostrar_vista("cambios")
    e.esperar(lambda: p.revisor and len(p.revisor.lista.get_children()) == 62, "Cambios muestra los 62 archivos")
    rv = p.revisor
    fila = next(f for f in rv.lista.get_children() if f.archivo["ruta"] == "archivo40.txt")
    rv.lista.select_row(fila)
    e.bombear(0.5)
    lista, diff = rv.lista.get_parent().get_parent().get_vadjustment(), rv.desplazable_diff.get_vadjustment()
    lista.set_value(lista.get_upper() - lista.get_page_size())
    diff.set_value((diff.get_upper() - diff.get_page_size()) / 2)
    e.bombear(0.3)
    en_lista, en_diff = lista.get_value(), diff.get_value()
    e.verificar(en_lista > 0 and en_diff > 0, "bajas en la lista y en el diff", (en_lista, en_diff))

    en_la_ventana = []
    git = revisor.git

    def espia(ruta, *args):  # cada vez que se lee la lista de cambios: ¿desde la ventana?
        if "--numstat" in args:
            en_la_ventana.append(threading.current_thread() is threading.main_thread())
        return git(ruta, *args)

    revisor.git = espia
    with open(os.path.join(REPO, "archivo05.txt"), "a") as f:
        f.write("lo agrega el agente\n")
    firma = rv.firma
    rv.refresco_suave()
    e.esperar(lambda: rv.firma != firma, "el agente cambia un archivo: Cambios se refresca solo")
    e.bombear(0.5)
    e.verificar(en_la_ventana == [False], "git se leyó una vez, en un hilo (no en la ventana)", en_la_ventana)
    e.verificar(rv.archivo == "archivo40.txt", "sigue elegido el que mirabas", rv.archivo)
    e.verificar(abs(lista.get_value() - en_lista) < 2, "la lista sigue donde estabas", (en_lista, lista.get_value()))
    e.verificar(abs(diff.get_value() - en_diff) < 2, "y el diff también", (en_diff, diff.get_value()))
    pedidos = []
    revisor.git = lambda *a: pedidos.append(a) or git(*a)
    lista_de_antes = rv.lista.get_children()
    rv.refresco_suave()
    e.esperar(lambda: not rv._leyendo, "si no cambió nada, el refresco termina")
    e.verificar(not pedidos and rv.lista.get_children() == lista_de_antes, "sin pedir los diffs ni rearmar la lista", pedidos)
    rv.refresco_suave()
    sh("checkout", "--", "archivo05.txt")
    rv.actualizar()  # algo la actualizó mientras el hilo leía
    firma = rv.firma
    e.esperar(lambda: not rv._leyendo, "un refresco que quedó viejo")
    e.verificar(rv.firma == firma, "no pisa lo que ya se leyó después")
    revisor.git = git
    sh("checkout", "--", ".")
    p.mostrar_vista("terminales")

    e.seccion("Fusionar una tarea no traba la ventana")
    tarea = app.crear_tarea(p, "arreglo", "main")
    e.bombear(1)
    with open(os.path.join(tarea.worktree, "arreglo.txt"), "w") as f:
        f.write("arreglado\n")
    for args in (("add", "arreglo.txt"), ("commit", "-q", "-m", "fix: el arreglo")):
        subprocess.run(["git", "-C", tarea.worktree, *args], check=True, capture_output=True)
    n = len(e.dialogos)
    e.respuestas += [Gtk.ResponseType.OK, Gtk.ResponseType.CANCEL]  # ¿Fusionar? sí — ¿Borrar la tarea? no
    antes = time.monotonic()
    tarea.fusionar()  # el repo tiene un hook que tarda 2 segundos antes del commit del merge
    tardo = time.monotonic() - antes
    e.verificar(tardo < 1.5, "la ventana sigue andando mientras fusiona", f"{tardo:.1f} s")
    tarea.fusionar()
    e.bombear(0.3)
    e.verificar(len(e.dialogos_desde(n)) == 1, "un segundo «Fusionar» mientras tanto no hace nada", e.dialogos_desde(n))
    e.esperar_git()
    e.esperar(lambda: sh("log", "-1", "--format=%s") == "Fusionar tarea arreglo", "y fusiona")
    e.esperar(lambda: any("Listo:" in d for d in e.dialogos_desde(n)), "y avisa que terminó")

    e.seccion("«Abrir con su programa» pregunta antes de abrir algo que se puede ejecutar")
    app.lista.select_row(p.fila)
    e.bombear(0.5)
    app.boton_explorador.set_active(True)
    arbol, modelo = app.explorador.arbol, app.explorador.modelo
    e.esperar(
        lambda: arbol.get_mapped() and any(f[2].endswith("instalar.desktop") for f in modelo),
        "el explorador muestra los archivos",
    )
    e.bombear(0.5)

    def abrir_con_su_programa(nombre):
        camino = next(f.path for f in modelo if f[2].endswith(nombre))
        celda = arbol.get_cell_area(camino, None)
        x, y = arbol.convert_bin_window_to_widget_coords(celda.x + 20, celda.y + celda.height // 2)
        a = arbol.get_allocation()
        for tipo in (Gdk.EventType.BUTTON_PRESS, Gdk.EventType.BUTTON_RELEASE):
            e.mouse(tipo, arbol, 3, x - a.width / 2, y - a.height / 2)
        menu = app.explorador.menu
        item = next(i for i in menu.get_children() if i.get_label() == "Abrir con su programa")
        menu.popdown()
        item.activate()
        e.bombear(0.3)

    n = len(e.dialogos)
    e.respuestas.append(Gtk.ResponseType.CANCEL)
    abrir_con_su_programa("instalar.desktop")
    e.verificar(e.dialogos_desde(n) == ["¿Abrir este archivo?"], "un lanzador: pregunta", e.dialogos_desde(n))
    e.verificar(abiertos == [], "y si dices que no, no lo abre", abiertos)
    abrir_con_su_programa("manual.pdf")
    e.verificar(len(e.dialogos_desde(n)) == 1, "un PDF: lo abre sin preguntar", e.dialogos_desde(n))
    e.verificar(len(abiertos) == 1 and abiertos[0].endswith("/manual.pdf"), "con su programa", abiertos)

    rv.archivo = "instalar.desktop"  # el botón de abrir de Cambios
    e.respuestas.append(Gtk.ResponseType.CANCEL)
    rv._abrir_archivo()
    e.bombear(0.3)
    e.verificar(e.dialogos_desde(n)[-1:] == ["¿Abrir este archivo?"], "desde Cambios, también pregunta", e.dialogos_desde(n))
    e.verificar(len(abiertos) == 1, "y no lo abre", abiertos)
    app.boton_explorador.set_active(False)


sys.exit(Escenario().correr(pasos))
