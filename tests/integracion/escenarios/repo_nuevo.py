"""Un repo recién creado (sin commits) y uno con HEAD separado.

Sin commits, Cambios mostraba «No se pudo leer git: … HEAD» y no había forma de hacer el primer commit desde Zonda; ahora
lista los archivos nuevos y el commit anda. «Nueva tarea» explica que hace falta ese primer commit. Con HEAD separado,
la tarea sale de una rama (antes guardaba «HEAD» como base, y al fusionar el trabajo quedaba fuera de toda rama).
"""

import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402

from zonda.ui.gtk import Gtk  # noqa: E402

REPO = sys.argv[1]


def sh(*cmd):
    return subprocess.run(["git", "-C", REPO, *cmd], capture_output=True, text=True).stdout.strip()


def pasos(e):
    app = e.app
    p = app.proyectos[0]
    app.lista.select_row(p.fila)
    e.bombear(0.5)

    e.seccion("Un repo sin commits")
    n = len(e.dialogos)
    app.dialogo_nueva_tarea(p)
    e.bombear(0.3)
    e.verificar(
        "Todavía no hay una rama de la cual partir" in e.dialogos_desde(n),
        "«Nueva tarea» explica que falta el primer commit",
        e.dialogos_desde(n),
    )
    p.mostrar_vista("cambios")
    e.esperar(lambda: p.revisor is not None, "se arma Cambios")
    rv = p.revisor

    def rutas():
        return sorted(f.archivo["ruta"] for f in rv.lista.get_children() if hasattr(f, "archivo"))

    e.esperar(lambda: rutas() == ["LEEME.md", "src/app.py"], "Cambios muestra los archivos nuevos")
    buf = rv.vista.get_buffer()
    texto = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
    e.verificar("No se pudo leer git" not in texto, "sin error de git", texto[:200])
    rv.chk_todos.clicked()
    e.bombear(0.4)
    e.verificar(sh("status", "--short") == "A  LEEME.md\nA  src/app.py", "se pueden marcar", sh("status", "--short"))
    rv.mensaje.get_buffer().set_text("feat: primer commit")
    rv.commit()
    e.esperar_git()
    e.verificar(sh("log", "--format=%s") == "feat: primer commit", "y hacer el primer commit", sh("log", "--format=%s"))

    e.seccion("HEAD separado")
    sh("switch", "-q", "--detach")
    elegidas = {}

    def llenar(d):
        entrada = e.widgets(d, Gtk.Entry)[0]
        combo = e.widgets(d, Gtk.ComboBoxText)[0]
        elegidas["base"] = combo.get_active_id()
        elegidas["opciones"] = [fila[1] for fila in combo.get_model()]
        entrada.set_text("arreglo")
        d.response(Gtk.ResponseType.OK)

    e.manejadores.append(("Nueva tarea en", llenar))
    app.dialogo_nueva_tarea(p)
    e.bombear(0.5)
    e.verificar(elegidas.get("base") == "main", "la base es una rama, no «HEAD»", elegidas)
    e.verificar("HEAD" not in elegidas.get("opciones", []), "y «HEAD» no está entre las opciones", elegidas)
    tarea = next((t for t in p.tareas if t.nombre == "arreglo"), None)
    e.verificar(tarea is not None and tarea.base == "main", "la tarea se crea desde main", tarea and tarea.base)

    e.seccion("Una tarea vieja con base «HEAD»")
    if tarea:
        tarea.base = "HEAD"
        n = len(e.dialogos)
        tarea.fusionar()
        e.bombear(0.3)
        e.verificar("«HEAD» no es una rama" in e.dialogos_desde(n), "no la fusiona en un commit suelto", e.dialogos_desde(n))
        e.verificar(sh("log", "-1", "--format=%s") == "feat: primer commit", "y no hace ningún merge")

    e.seccion("Borrar una tarea cuya base ya no existe")
    if tarea:
        sh("branch", "efimera")
        tarea.base = "efimera"
        with open(os.path.join(tarea.worktree, "nuevo.txt"), "w") as f:
            f.write("trabajo\n")
        for args in (("add", "nuevo.txt"), ("commit", "-q", "-m", "trabajo sin fusionar")):
            subprocess.run(["git", "-C", tarea.worktree, *args], check=True, capture_output=True)
        sh("branch", "-D", "efimera")
        visto = {}

        def mirar(d):
            casilla = e.widgets(d, Gtk.CheckButton)[0]
            visto["marcada"], visto["texto"] = casilla.get_active(), d.get_property("secondary-text")
            return Gtk.ResponseType.CANCEL

        e.respuestas.append(mirar)
        app.borrar_tarea(tarea)
        e.bombear(0.3)
        e.verificar(visto.get("marcada") is False, "«Borrar también la rama» no viene marcada", visto)
        e.verificar("1 commit que no está en ninguna otra" in visto.get("texto", ""), "y avisa que se perdería", visto)
        e.verificar(tarea in p.tareas, "Cancelar no borra nada")


sys.exit(Escenario().correr(pasos))
