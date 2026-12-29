"""El pull request de una tarea: se propone, se revisa, y solo si aceptas se sube la rama y se abre la página."""

import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402

from zonda import pull_request as pr  # noqa: E402
from zonda.ui.gtk import Gtk  # noqa: E402

REPO, REMOTO = sys.argv[1:3]


def git(donde, *args):
    return subprocess.run(["git", "-C", donde, *args], capture_output=True, text=True).stdout.strip()


def pasos(e):
    app = e.app
    padre = app.proyectos[0]
    abiertos, avisos = [], []
    pr.sitio = lambda _url: pr.Sitio("github", "GitHub", "https://github.com/ana/web")  # el remoto es una carpeta
    app.abrir_enlace = lambda url, *_: abiertos.append(url)
    app.aviso = lambda titulo, detalle="", *a, **k: avisos.append((titulo, detalle))
    app.crear_tarea(padre, "login-google", "main")
    e.esperar(lambda: any(p.padre for p in app.todos()), "se crea la tarea")
    t = next(p for p in app.todos() if p.padre)
    e.bombear(1)
    boton = next((b for b in t.botones_barra if b._tema[0] == "Pull request"), None)
    e.verificar(boton is not None, "la tarea tiene el botón «Pull request»")

    e.seccion("Sin commits")
    t.pull_request()
    e.verificar(avisos and avisos[-1][0] == "Todavía no hay nada para pedir", "lo dice", avisos)

    with open(os.path.join(t.worktree, "login.py"), "w") as f:
        f.write("x = 1\n")
    git(t.worktree, "add", "login.py")
    git(t.worktree, "commit", "-qm", "feat: login con Google")
    with open(os.path.join(t.worktree, "suelto.py"), "w") as f:
        f.write("y = 1\n")
    vistos = {}

    def leer(d):
        def hijos(w):
            yield w
            if isinstance(w, Gtk.Container):
                for h in w.get_children():
                    yield from hijos(h)

        todos = list(hijos(d))
        vistos["titulo"] = next(w for w in todos if isinstance(w, Gtk.Entry))
        vistos["texto"] = next(w for w in todos if isinstance(w, Gtk.TextView)).get_buffer()
        vistos["notas"] = " ".join(w.get_text() for w in todos if isinstance(w, Gtk.Label))

    e.seccion("Cancelar")

    def cancelar(d):
        leer(d)
        vistos["propuesto"] = vistos["titulo"].get_text()
        d.response(Gtk.ResponseType.CANCEL)

    e.manejadores.append(("Crear pull request", cancelar))
    boton.clicked()
    e.bombear(1)
    e.verificar(vistos.get("propuesto") == "feat: login con Google", "propone el título del commit", vistos)
    e.verificar("1 archivo sin commitear" in vistos["notas"], "avisa lo que no se va a incluir", vistos["notas"])
    e.verificar(not git(REMOTO, "branch", "--list", t.rama) and not abiertos, "no se subió ni se abrió nada")

    e.seccion("Aceptar")

    def aceptar(d):
        leer(d)
        vistos["titulo"].set_text("Entrar con Google")
        vistos["texto"].set_text("Agrega el botón.")
        d.response(Gtk.ResponseType.OK)

    e.manejadores.append(("Crear pull request", aceptar))
    t.pull_request()
    e.esperar(lambda: abiertos, "se abre la página")
    esperado = (
        f"https://github.com/ana/web/compare/main...{t.rama}?expand=1&title=Entrar%20con%20Google&body=Agrega%20el%20bot%C3%B3n."
    )
    e.verificar(abiertos == [esperado], "con lo que escribiste", abiertos)
    e.verificar(git(REMOTO, "rev-parse", t.rama) == git(t.worktree, "rev-parse", "HEAD"), "y la rama ya está subida")
    e.verificar(git(REMOTO, "branch", "--format=%(refname:short)").split() == sorted(["main", t.rama]), "solo esa")


sys.exit(Escenario().correr(pasos))
