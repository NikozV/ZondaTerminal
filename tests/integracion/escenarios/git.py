"""Git desde la interfaz: detalle de commit, acciones, ramas, conflictos, guardar aparte y «Explícame»."""

import os
import subprocess
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import REPO as REPO_ZONDA  # noqa: E402
from apoyo import Escenario  # noqa: E402

from zonda import git as g  # noqa: E402
from zonda.conflictos import partes_conflicto  # noqa: E402
from zonda.ui.gtk import Gtk  # noqa: E402

REPO = sys.argv[1]
MERGE_HEAD = os.path.join(REPO, ".git", "MERGE_HEAD")


def sh(*cmd):
    return subprocess.run(["git", "-C", REPO, *cmd], capture_output=True, text=True).stdout.strip()


def foto(app, nombre):
    """Una captura de la ventana en tests/salida, para mirarla."""
    import cairo

    while Gtk.events_pending():
        Gtk.main_iteration()
    sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, app.win.get_allocated_width(), app.win.get_allocated_height())
    app.win.draw(cairo.Context(sup))
    sup.write_to_png(str(REPO_ZONDA / "tests" / "salida" / nombre))


def leer(rel):
    with open(os.path.join(REPO, rel)) as f:
        return f.read()


def escribir(rel, texto):
    with open(os.path.join(REPO, rel), "w") as f:
        f.write(texto)


def pasos(e):
    app = e.app
    p, ex = app.proyectos[0], app.explorador
    acc = p.acciones
    app.lista.select_row(p.fila)
    e.bombear(1)
    e.verificar(not app.costo.boton.get_visible() and not app.costo.uso.modelos, "no lee tus conversaciones de Claude de verdad")

    e.seccion("Las ramas y el historial, a la derecha de Cambios")
    e.verificar(not hasattr(ex, "paginas"), "el explorador ya no tiene pestaña Git: solo los archivos")
    icono = Gtk.IconTheme.get_default().lookup_icon("zonda-git-symbolic", 16, 0)
    e.verificar(icono and icono.is_symbolic(), "el botón de Cambios tiene el ícono de ramas (del color de la letra)")
    p.mostrar_vista("cambios")
    e.esperar(lambda: p.revisor and p.revisor.panel_git.renglones, "se dibuja el historial")
    rv, pg = p.revisor, p.revisor.panel_git
    e.bombear(0.5)
    e.verificar(pg.caja.get_visible() and rv.btn_historial.get_active(), "la columna se ve, con su botón «Historial»")
    ancho = pg.caja.get_allocated_width()
    e.verificar(abs(ancho - 340) <= 12 and app.git_cambios["ancho"] == 340, "con su ancho", (ancho, app.git_cambios))
    app.boton_explorador.set_active(True)  # sin lugar para los 340: la columna se achica, pero no se olvida su ancho
    e.bombear(0.5)
    e.verificar(app.git_cambios["ancho"] == 340, "achicarse por falta de lugar no cambia el ancho guardado")
    app.boton_explorador.set_active(False)
    e.bombear(0.5)
    ramas = [f.rama for f in pg.lista_ramas.get_children() if hasattr(f, "rama")]
    e.verificar({"main", "feature/x", "solita", "choque"} <= set(ramas), "lista las ramas", ramas)
    titulo = pg.expansor_ramas.get_label()
    e.verificar(titulo == "Ramas (5 locales, 1 remota)", "cuenta las ramas en singular y en plural", titulo)
    e.verificar(max(r.ancho() for r in pg.renglones) >= 2, "el grafo tiene varios carriles")
    e.verificar(any("HEAD -> main" in r.refs for r in pg.renglones), "marca dónde estás")
    texto = pg.modelo[0][1]
    e.verificar("background=" in texto, "las ramas van como etiquetas de color", texto)
    foto(app, "git-en-cambios.png")
    i = next(n for n, r in enumerate(pg.renglones) if r.asunto == "feat: x dos")
    pg.vista.row_activated(Gtk.TreePath(i), pg.vista.get_column(0))
    e.bombear(0.3)
    e.verificar(p.vistas.get_visible_child_name() == "commit", "clic en un commit: su detalle")
    p.mostrar_vista("cambios")
    e.bombear(0.2)
    rv.btn_historial.set_active(False)
    e.bombear(0.2)
    e.verificar(not pg.caja.get_visible() and not app.git_cambios["visible"], "«Historial» la oculta")
    rv.btn_historial.set_active(True)
    e.bombear(0.2)
    e.verificar(pg.caja.get_visible() and app.git_cambios["visible"], "y la vuelve a mostrar")

    e.seccion("Detalle de un commit")
    p.mostrar_commit(sh("rev-parse", "--short", "feature/x"))
    e.bombear(0.5)
    e.verificar(p.vistas.get_visible_child_name() == "commit", "se abre la vista del commit")
    e.verificar([f.archivo["ruta"] for f in p.vista_commit.lista.get_children()] == ["x.txt"], "muestra sus archivos")
    p.mostrar_vista("terminales")

    e.seccion("Acciones sobre commits")

    def llenar_rama(d):
        e.widgets(d, Gtk.Entry)[0].set_text("desde-b")
        e.widgets(d, Gtk.CheckButton)[0].set_active(False)
        d.response(Gtk.ResponseType.OK)

    e.manejadores.append(("Crear una rama", llenar_rama))
    acc.crear_rama(acc.info(sh("log", "--format=%h", "--grep", "archivo b", "-n", "1", "main")))
    e.esperar_git()
    e.verificar(
        bool(sh("rev-parse", "--verify", "--quiet", "desde-b")) and sh("branch", "--show-current") == "main",
        "rama desde un commit, sin cambiarse",
    )
    acc.cherry_pick(acc.info("solita"))
    e.esperar_git()
    e.verificar(sh("log", "-1", "--format=%s") == "feat: solita", "cherry-pick")
    acc.revertir(acc.info(sh("log", "--format=%h", "--grep", "archivo c", "-n", "1", "main")))
    e.esperar_git()
    e.verificar(not os.path.exists(os.path.join(REPO, "c.txt")), "revert")

    def llenar_tag(d):
        entradas = e.widgets(d, Gtk.Entry)
        entradas[0].set_text("v1.0")
        entradas[1].set_text("Primera versión")
        d.response(Gtk.ResponseType.OK)

    e.manejadores.append(("Poner un tag", llenar_tag))
    acc.poner_tag(acc.info("HEAD"))
    e.esperar_git()
    e.verificar(sh("cat-file", "-t", "v1.0") == "tag", "tag con mensaje")

    e.seccion("Ramas y conflictos")
    acc.fusionar_rama("feature/x")
    e.esperar_git()
    e.verificar(len(sh("log", "-1", "--format=%p").split()) == 2, "fusionar crea un commit de merge")
    antes = sh("rev-parse", "HEAD")
    e.respuestas += [Gtk.ResponseType.OK, Gtk.ResponseType.CANCEL]  # ¿fusionar? sí — conflicto: cancelar
    acc.fusionar_rama("choque")
    e.esperar_git()
    e.verificar(sh("rev-parse", "HEAD") == antes and not os.path.exists(MERGE_HEAD), "«Cancelar» deja todo como estaba")
    e.respuestas += [Gtk.ResponseType.OK, 1]  # … y ahora «Resolverlos»
    acc.fusionar_rama("choque")
    e.esperar_git()
    e.esperar(lambda: p.revisor and p.revisor.aviso_conflicto.get_visible(), "aparece el aviso de conflicto")
    rv = p.revisor
    e.verificar(os.path.exists(MERGE_HEAD) and p.vistas.get_visible_child_name() == "cambios", "queda a medias y se abre Cambios")
    e.verificar(
        "Fusión a medias" in rv.lbl_conflicto.get_text() and not rv.btn_terminar.get_sensitive(),
        "el aviso explica y no deja terminar todavía",
        rv.lbl_conflicto.get_text(),
    )

    e.seccion("Las casillas, a mitad de la fusión")
    escribir("nuevo.txt", "n\n")
    rv.actualizar()
    e.esperar(lambda: any(f.archivo["ruta"] == "nuevo.txt" for f in rv.lista.get_children()), "aparece un archivo nuevo")
    # Lo que se leía en un hilo antes de que apareciera otro archivo no pisa la lista nueva: el clic caía en la vieja
    e.esperar(lambda: not rv._leyendo, "termina de leer lo de antes")
    leido, seguir, leer_git = threading.Event(), threading.Event(), rv.leer

    def leer_lento(raiz, conocida=None):
        viejo = leer_git(raiz, conocida)
        leido.set()
        seguir.wait(10)
        return viejo

    escribir("nuevo.txt", "otra cosa\n")
    rv.leer = leer_lento
    rv.firma = rv.huella = None  # como si hubiera algo por mostrar
    rv.refresco_suave()
    e.esperar(leido.is_set, "el hilo leyó")
    rv.leer = leer_git
    escribir("despues.txt", "d\n")
    rv.actualizar()
    seguir.set()
    e.esperar(lambda: not rv._leyendo, "y contesta tarde")
    rutas = [f.archivo["ruta"] for f in rv.lista.get_children()]
    e.verificar("despues.txt" in rutas, "una lectura vieja no pisa la lista", rutas)
    os.unlink(os.path.join(REPO, "despues.txt"))
    rv.actualizar()
    fila_a = next(f for f in rv.lista.get_children() if f.archivo["ruta"] == "a.txt")
    n = len(e.dialogos)
    e.respuestas.append(Gtk.ResponseType.CANCEL)
    fila_a.marca.clicked()
    e.bombear(0.5)
    preguntas = e.dialogos_desde(n)
    e.verificar("Todavía tiene marcas de conflicto" in preguntas, "marcar uno que choca pregunta antes", preguntas)
    e.verificar(g.en_conflicto(REPO) == ["a.txt"], "y si dices que no, sigue en conflicto", sh("status", "--short"))
    rv.chk_todos.clicked()  # marcar todos
    e.esperar(lambda: sh("status", "--short", "--", "nuevo.txt") == "A  nuevo.txt", "«todos» marca los que no chocan")
    e.bombear(0.5)
    e.verificar(g.en_conflicto(REPO) == ["a.txt"], "pero no el que choca (con sus <<<<<<<)", sh("status", "--short"))
    rv.chk_todos.clicked()  # y desmarcarlos
    e.esperar(lambda: sh("status", "--short", "--", "nuevo.txt") == "?? nuevo.txt", "desmarcar todos los saca del commit")
    e.bombear(0.5)
    e.verificar(
        os.path.exists(MERGE_HEAD) and g.en_conflicto(REPO) == ["a.txt"],
        "sin deshacer la fusión ni el conflicto",
        sh("status", "--short"),
    )
    os.remove(os.path.join(REPO, "nuevo.txt"))
    rv.actualizar()
    e.esperar_git()

    rv.lista.select_row(next(f for f in rv.lista.get_children() if f.archivo["ruta"] == "a.txt"))
    e.bombear(0.4)
    botones = [b.get_label() for b in e.widgets(rv.vista, Gtk.Button)]
    e.verificar(botones == ["◀ Lo de acá", "Lo que llega ▶", "Ambos"], "cada parte en conflicto tiene sus botones", botones)
    i = next(i for i, x in enumerate(partes_conflicto(leer("a.txt"))) if isinstance(x, dict))
    rv._elegir_bloque("a.txt", i, "llega")
    e.bombear(0.5)
    e.verificar(leer("a.txt") == "linea de choque\n" and not g.en_conflicto(REPO), "«Lo que llega» resuelve y lo marca")
    e.verificar(rv.btn_terminar.get_sensitive(), "ahora se puede terminar")
    rv._terminar()
    e.esperar_git()
    e.verificar(
        not os.path.exists(MERGE_HEAD) and sh("log", "-1", "--format=%s").startswith("Merge branch 'choque'"),
        "«Terminar la fusión» crea el commit",
    )

    e.seccion("Guardar aparte")
    p.mostrar_vista("terminales")
    escribir("a.txt", "sin commitear\n")
    escribir("nuevo.txt", "nuevo\n")

    def nombrar(d):
        e.widgets(d, Gtk.Entry)[0].set_text("a medias")
        d.response(Gtk.ResponseType.OK)

    e.manejadores.append(("Guardar aparte", nombrar))
    acc.guardar_aparte()
    e.esperar_git()
    e.verificar(
        "On main: a medias" in sh("stash", "list") and sh("status", "--porcelain") == "", "guarda y deja la carpeta limpia"
    )
    pg.actualizar()
    e.esperar(lambda: pg.expansor_guardados.get_label() == "Guardados aparte (1)", "Cambios lo lista")
    acc.recuperar(g.guardados_git(REPO)[0], quitar=True)
    e.esperar_git()
    e.verificar(
        leer("a.txt") == "sin commitear\n" and os.path.exists(os.path.join(REPO, "nuevo.txt")) and sh("stash", "list") == "",
        "«Recuperar» lo devuelve y lo saca de la lista",
    )
    sh("add", "-A")
    sh("commit", "-qm", "wip")

    e.seccion("Explícame")
    v = acc.explicar(ref="feature/x")
    e.esperar(lambda: v.salida, "el agente responde")
    with open(os.environ["FAKE_OUT"] + ".prompt") as f:
        prompt = f.read()
    e.verificar("Explícame este commit" in prompt and "+x2" in prompt, "le pasa el commit con su diff")
    v.d.destroy()

    e.seccion("Renombrar, borrar y reset")

    def renombrar(d):
        e.widgets(d, Gtk.Entry)[0].set_text("vieja-2")
        d.response(Gtk.ResponseType.OK)

    e.manejadores.append(("Renombrar «vieja»", renombrar))
    acc.renombrar_rama("vieja")
    e.esperar_git()
    e.verificar(sh("branch", "--list", "vieja-2") != "", "renombrar")
    acc.borrar_rama("vieja-2")
    e.esperar_git()
    e.verificar(sh("branch", "--list", "vieja-2") == "", "borrar una rama ya fusionada")
    n = len(e.dialogos)
    acc.borrar_rama("main")
    e.verificar(any("Es la rama en la que estás" in t for t in e.dialogos_desde(n)), "no deja borrar la rama actual")
    destino = sh("rev-parse", "--short", "HEAD~1")
    e.manejadores.append(("Llevar la rama", lambda d: d.response(Gtk.ResponseType.OK)))
    acc.reset(acc.info(destino))
    e.esperar_git()
    e.verificar(
        sh("rev-parse", "--short", "HEAD") == destino and sh("status", "--porcelain") != "",
        "reset (mixto): la rama vuelve atrás y los cambios quedan en la carpeta",
    )

    e.seccion("Ramas con nombres que parecen opciones")
    # git acepta refs así (update-ref, o un remoto ajeno): antes, cambiar a «--detach» corría git switch --detach
    sh("stash", "push", "-u", "-q", "-m", "prueba")
    rama = sh("branch", "--show-current")
    for ref in ("refs/heads/--detach", "refs/remotes/origin/--orphan=x", "refs/heads/-malo"):
        sh("update-ref", ref, "HEAD")
    n = len(e.dialogos)
    p.cambiar_rama("--detach")
    p.cambiar_rama("origin/--orphan=x", remota=True)
    e.esperar_git()
    avisos = e.dialogos_desde(n)
    e.verificar(sum("no sirve como nombre de rama" in t for t in avisos) == 2, "no cambia a esas ramas: avisa", avisos)
    e.verificar(sh("branch", "--show-current") == rama, "y la carpeta sigue en su rama, sin HEAD separado ni huérfana")
    acc.borrar_rama("-malo")
    e.esperar_git()
    e.verificar(sh("rev-parse", "-q", "--verify", "refs/heads/-malo") == "", "borrar una rama «-malo» la borra a ella")
    for ref in ("refs/heads/--detach", "refs/remotes/origin/--orphan=x"):
        sh("update-ref", "-d", ref)
    sh("stash", "pop", "-q")


sys.exit(Escenario().correr(pasos))
