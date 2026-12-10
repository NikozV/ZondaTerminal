"""El explorador: árbol de archivos con los colores de git, íconos, carpetas, y la pestaña Git."""

import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402

from zonda import config  # noqa: E402
from zonda.ui.gtk import WebKit2  # noqa: E402

REPO = sys.argv[1]


def filas(modelo, padre=None):
    it = modelo.iter_children(padre)
    out = {}
    while it:
        if modelo[it][6]:
            out[modelo[it][6]] = modelo[it]
        it = modelo.iter_next(it)
    return out


def pasos(e):
    app = e.app
    p, ex = app.proyectos[0], app.explorador
    app.lista.select_row(p.fila)
    app.boton_explorador.set_active(True)
    ex.paginas.set_visible_child_name("archivos")
    ex.actualizar()
    e.esperar(lambda: len(ex.modelo) > 0, "se llena el árbol")

    e.seccion("Archivos")
    raiz = filas(ex.modelo)
    e.verificar(list(raiz)[:2] == ["node_modules", "src"], "carpetas primero, en orden", list(raiz))
    e.verificar("alpha='45%'" in raiz["node_modules"][1], "lo ignorado se ve tenue")
    e.verificar("M" in raiz["a.txt"][5], "un archivo cambiado lleva M", raiz["a.txt"][5])
    e.verificar("U" in raiz["nuevo.txt"][5], "uno nuevo lleva U", raiz["nuevo.txt"][5])
    e.verificar(type(raiz["src"][0]).__name__ in ("Pixbuf", "ThemedIcon"), "cada fila tiene ícono")
    ex.arbol.expand_row(ex.modelo.get_path(raiz["src"].iter), False)
    e.bombear(0.3)
    e.verificar(list(filas(ex.modelo, raiz["src"].iter)) == ["main.py"], "abrir una carpeta muestra su contenido")

    e.seccion("Un archivo se abre en el visor, al costado de las terminales")
    ancho = app.win.get_allocated_width()
    main_py = filas(ex.modelo, raiz["src"].iter)["main.py"]
    ex.arbol.row_activated(ex.modelo.get_path(main_py.iter), ex.arbol.get_column(0))
    e.esperar(lambda: p.visor and p.visor.caja.get_visible(), "se abre el visor")
    v = p.visor
    buf = v.texto.get_buffer()
    e.esperar(lambda: "Python" in v.info.get_text(), "con su lenguaje", 5)
    e.verificar(buf.get_text(*buf.get_bounds(), False) == "print(1)\n", "muestra el archivo")
    e.verificar(v.info.get_text() == "1 línea · Python", "y cuántas líneas tiene", v.info.get_text())
    nombres = [t.props.name for t in buf.get_iter_at_offset(0).get_tags()]
    e.verificar("propio" in nombres, "con colores (print es una función propia de Python)", nombres)
    e.verificar(app.win.get_allocated_width() == ancho, "la ventana no se agranda", (ancho, app.win.get_allocated_width()))
    (Path(p.ruta) / "src" / "main.py").write_text("print(2)\n# lo cambió el agente\n")
    e.esperar(
        lambda: "lo cambió el agente" in buf.get_text(*buf.get_bounds(), False), "si el archivo cambia, se actualiza solo", 5
    )
    app.guardar()
    e.verificar(
        config.leer_json(config.SESION, {})["proyectos"][p.clave]["archivo"] == str(Path(p.ruta) / "src" / "main.py"),
        "queda en la sesión: al volver a abrir Zonda, sigue abierto",
    )
    p.abrir_archivo(str(Path(p.ruta) / "LEEME.md"))
    if WebKit2:
        e.esperar(lambda: v.pila.get_visible_child_name() == "web", "un Markdown se ve con formato")
        e.verificar(v.b_codigo.get_visible(), "y se puede ver el texto tal cual")
        v.b_codigo.set_active(True)
        e.verificar(v.pila.get_visible_child_name() == "codigo", "«Código» muestra el texto")
    p.abrir_archivo(str(Path(p.ruta) / "logo.svg"))
    e.verificar(
        v.pila.get_visible_child_name() == "imagen" and v.info.get_text() == "256 × 256",
        "una imagen, tal cual",
        v.info.get_text(),
    )
    p.abrir_archivo(str(Path(p.ruta) / "dato.bin"))
    e.verificar(v.pila.get_visible_child_name() == "aviso", "un binario no se muestra: se ofrece abrirlo con su programa")
    v.cerrar()
    e.verificar(not v.caja.get_visible(), "«×» cierra el visor")

    e.seccion("Refresco de los colores (en segundo plano)")
    with open(os.path.join(REPO, "b.txt"), "a") as f:
        f.write("cambio\n")
    ex.refrescar_estados()
    e.esperar(lambda: "M" in filas(ex.modelo)["b.txt"][5], "b.txt pasa a M sin recargar el árbol")

    e.seccion("Pestaña Git")
    ex.paginas.set_visible_child_name("git")
    ex.actualizar()
    e.esperar(lambda: ex.commits_por_linea, "se dibuja el historial")
    ramas = [f.rama for f in ex.lista_ramas.get_children() if hasattr(f, "rama")]
    e.verificar({"main", "feature/y"} <= set(ramas), "lista las ramas", ramas)
    e.verificar("cambios sin commitear" in ex.lbl_rama.get_text(), "cuenta lo que falta commitear", ex.lbl_rama.get_text())


sys.exit(Escenario().correr(pasos))
