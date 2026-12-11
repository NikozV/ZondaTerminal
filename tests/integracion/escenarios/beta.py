"""La Zonda Beta: se presenta como Beta, la primera vez trae tus proyectos de la estable (sin tareas, y su agente sin
retomar la conversación de la estable) y se actualiza desde develop.

Corre una copia del paquete con la marca de la Beta (ZONDA_SRC). La «estable» es una carpeta de mentira
(ZONDA_ESTABLE_DIR) y «GitHub», un repo local con develop: nada sale a internet ni se instala en tu máquina.
"""

import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import REPO, Escenario  # noqa: E402

import zonda  # noqa: E402
from zonda import actualizar  # noqa: E402
from zonda.config import PROYECTOS, leer_json  # noqa: E402
from zonda.novedades import VISTAS  # noqa: E402
from zonda.ui import actualizacion  # noqa: E402

MARCA, DEVELOP = sys.argv[1], sys.argv[2]
actualizar.instalada = lambda: True  # la prueba corre desde una copia: se hace como si fuera la Beta instalada
lanzados = []  # lo que reiniciar abriría (no se abre de verdad)
actualizacion.subprocess = SimpleNamespace(Popen=lambda argv, **_: lanzados.append(argv), DEVNULL=subprocess.DEVNULL)


def foto(app, nombre):
    """Una captura de la ventana en tests/salida, para mirarla."""
    import cairo

    from zonda.ui.gtk import Gtk

    while Gtk.events_pending():
        Gtk.main_iteration()
    ancho, alto = app.win.get_allocated_width(), app.win.get_allocated_height()
    sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, ancho, alto)
    app.win.draw(cairo.Context(sup))
    sup.write_to_png(str(REPO / "tests" / "salida" / nombre))


def pasos(e):
    app = e.app

    e.seccion("Se presenta como Beta")
    e.verificar(zonda.BETA and Path(zonda.__file__).is_relative_to(os.environ["ZONDA_SRC"]), "corre la copia con la marca")
    e.verificar(app.get_application_id() == "ar.zonda.Terminal.Beta", "su id no es el de la estable", app.get_application_id())
    e.verificar(app.cabecera.get_title() == "Zonda Terminal Beta", "el título dice Beta", app.cabecera.get_title())
    e.verificar(zonda.VERSION_VISIBLE.endswith("· Beta 0000000"), "su versión dice de qué commit salió", zonda.VERSION_VISIBLE)

    e.seccion("Trae tus proyectos de la estable")
    e.verificar(any("¿Traer tus proyectos a Zonda Terminal Beta?" in (t or "") for t in e.dialogos), "la primera vez pregunta")
    e.verificar([p.nombre for p in app.proyectos] == ["web", "api"], "trajo los dos", [p.nombre for p in app.proyectos])
    e.verificar(not any(p.tareas for p in app.proyectos), "sin sus tareas: esos worktrees son de la estable")
    e.verificar([p["nombre"] for p in leer_json(PROYECTOS, {}).get("proyectos", [])] == ["web", "api"], "los guardó")

    e.seccion("Recién instalada: sin cartel de novedades")
    e.esperar(lambda: VISTAS.exists(), "anota lo que trae")
    e.verificar(app.ventana_novedades is None, "la primera vez no cuenta nada")
    e.verificar(leer_json(VISTAS, {}).get("commit") == "0" * 40, "anota de qué commit salió", leer_json(VISTAS, {}))

    e.seccion("El agente empieza una conversación nueva")
    web = app.proyectos[0]
    e.esperar(lambda: web.abierto and web.paneles and web.paneles[0].pid, "se abre el proyecto elegido con su agente")
    e.verificar(not web.paneles[0].continuar, "no retoma la última conversación de la carpeta")
    log = Path(os.environ["FAKE_OUT"])
    e.esperar(lambda: log.exists() and "CLAUDE" in log.read_text(), "arranca Claude")
    e.verificar("--continue" not in log.read_text(), "sin --continue", log.read_text())

    e.seccion("Se actualiza desde develop")
    a = app.actualizaciones
    e.esperar(lambda: a.barra.get_visible(), "avisa al rato de abrir", 20)
    texto = a.texto.get_text()
    e.verificar("cambios nuevos en develop" in texto and DEVELOP[:7] in texto, "dice que hay cambios en develop", texto)
    e.verificar(a.enlace_cambios().endswith(f"/compare/{'0' * 40}...{DEVELOP}"), "«Ver qué cambió» compara los commits")
    foto(app, "beta.png")
    a.barra.response(2)
    e.esperar(lambda: a.instalada_lista, "termina de instalar", 60)
    with open(MARCA) as f:
        e.verificar(f.read().strip() == "instalada --beta", "corrió el instalador de develop con --beta")
    e.verificar(DEVELOP[:7] in a.texto.get_text() and "quedó instalada" in a.texto.get_text(), "ofrece reiniciar")
    a.barra.response(3)
    e.verificar(lanzados and lanzados[0][-1].endswith("zonda-beta"), "vuelve a abrir la Beta, no la estable", lanzados)


sys.exit(Escenario().correr(pasos))
