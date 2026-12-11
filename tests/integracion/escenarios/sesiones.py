"""Sesiones: tus proyectos de siempre quedan en «Principal»; crear, cambiar, mover, renombrar y borrar sesiones; lo de
las otras sigue corriendo y avisa abajo a la derecha; y todo se guarda."""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import REPO, Escenario  # noqa: E402

from zonda.config import PROYECTOS, escribir_json, leer_json  # noqa: E402
from zonda.ui.gtk import Gtk  # noqa: E402

EXTRA = sys.argv[1]  # una carpeta para el proyecto que «agrega zt» con la app abierta


def foto(app, nombre):
    import cairo

    while Gtk.events_pending():
        Gtk.main_iteration()
    sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, app.win.get_allocated_width(), app.win.get_allocated_height())
    app.win.draw(cairo.Context(sup))
    sup.write_to_png(str(REPO / "tests" / "salida" / nombre))


def pasos(e):
    app = e.app
    barra = app.barra_sesiones

    def nombres_visibles():
        return [p.clave for p in app.visibles() if p.fila.get_child_visible() and p.fila.get_mapped()]

    def en_disco():
        return {d["nombre"]: d.get("sesion") for d in leer_json(PROYECTOS, {})["proyectos"]}

    def nombrar(*nombres):
        """Contesta el diálogo de la sesión con cada nombre, en orden (el que sigue, si el anterior no se aceptó)."""
        for nombre in nombres:

            def llenar(d, n=nombre):
                e.widgets(d, Gtk.Entry)[0].set_text(n)
                d.response(Gtk.ResponseType.OK)

            e.manejadores.append(("", llenar))

    e.seccion("Tus proyectos de siempre quedan en «Principal»")
    e.verificar(app.sesiones == ["Principal"] and app.sesion_actual == "Principal", "una sola sesión", app.sesiones)
    e.verificar(barra.etiqueta.get_text() == "Principal" and barra.caja.get_mapped(), "abajo a la derecha dice cuál")
    e.verificar(set(en_disco().values()) == {"Principal"}, "se anota en cada proyecto", en_disco())
    e.verificar(nombres_visibles() == ["web", "api", "docs"], "se ven los tres", nombres_visibles())

    e.seccion("Crear una sesión")
    nombrar("principal", "Trabajo")  # la primera choca con la que ya hay (sin importar mayúsculas)
    app.dialogo_sesion()
    e.bombear(0.3)
    e.verificar(app.sesiones == ["Principal", "Trabajo"] and app.sesion_actual == "Trabajo", "se crea y pasa a ella")
    e.verificar(not e.manejadores, "el nombre repetido no se aceptó: lo volvió a pedir")
    e.verificar(nombres_visibles() == [], "empieza vacía")
    e.verificar(app.paginas.get_visible_child_name() == "__bienvenida__", "muestra cómo agregar o traer proyectos")
    e.verificar("no tiene proyectos" in app.texto_bienvenida.get_text(), "y lo explica", app.texto_bienvenida.get_text())

    e.seccion("Mover un proyecto")
    app.cambiar_sesion("Principal")
    e.verificar(app.seleccionado() and app.seleccionado().clave == "web", "al volver, está el que tenías")
    api = next(p for p in app.proyectos if p.nombre == "api")
    app.lista.select_row(api.fila)
    e.esperar(lambda: api.abierto and api.paneles and api.paneles[0].pid, "api abre su terminal")
    pid = api.paneles[0].pid
    item = api._menu_sesiones()  # que viva mientras se mira: al destruirse el item, se va su submenú
    menu = item.get_submenu()
    opciones = [i.get_label() for i in menu.get_children() if not isinstance(i, Gtk.SeparatorMenuItem)]
    e.verificar(
        opciones == ["Trabajo", "Nueva sesión…"],
        "clic derecho → Mover a la sesión",
        opciones,
    )
    app.mover_a_sesion(api, "Trabajo")
    e.bombear(0.2)
    e.verificar(nombres_visibles() == ["web", "docs"], "sale de la lista", nombres_visibles())
    e.verificar(app.seleccionado() and app.seleccionado().sesion == "Principal", "queda elegido uno de esta sesión")
    e.verificar(en_disco()["api"] == "Trabajo", "se guarda")
    e.verificar(api.abierto and api.paneles[0].pid == pid, "su terminal sigue corriendo")

    e.seccion("Subir y bajar entre los de la sesión")
    web = next(p for p in app.proyectos if p.nombre == "web")
    e.verificar([p.nombre for p in app.proyectos] == ["web", "api", "docs"], "api quedó en el medio de la lista general")
    app.mover(web, 1)
    e.verificar(nombres_visibles() == ["docs", "web"], "baja saltando al de otra sesión", nombres_visibles())
    app.mover(web, -1)

    e.seccion("Lo de las otras sesiones avisa abajo")
    e.verificar(not barra.otras.get_children(), "sin nada pendiente, no hay avisos")
    panel = api.paneles[0]
    panel.tipo, panel.agente, panel.estado = "agente", "claude", "listo"  # como si su agente terminara
    api.cambio_estado_agente(panel, "trabajando", "")
    avisos = Path(os.environ["ZONDA_AVISOS"]).read_text()
    e.verificar("api · Trabajo | Claude terminó y te espera" in avisos, "el aviso del escritorio dice la sesión", avisos)
    botones = barra.otras.get_children()
    e.verificar(len(botones) == 1 and botones[0].get_label() == "Trabajo ● 1", "aparece «Trabajo ● 1»")
    e.verificar("api te espera" in (botones[0].get_tooltip_text() or ""), "y dice qué te espera")
    e.bombear(1)
    foto(app, "sesiones.png")
    botones[0].clicked()
    e.bombear(0.2)
    e.verificar(app.sesion_actual == "Trabajo" and app.seleccionado() is api, "un clic te lleva, con api elegido")
    e.verificar(not barra.otras.get_children(), "el aviso se va")
    panel.tipo, panel.estado = "terminal", "inactivo"

    e.seccion("El menú de la sesión")
    globo = barra.abrir_menu()
    e.bombear(0.3)
    botones = e.widgets(globo, Gtk.ModelButton)
    textos = [b.get_property("text") for b in botones]
    e.verificar(globo.get_visible(), "se abre el globo de la sesión")
    e.verificar(textos[:2] == ["Principal   ·   2 proyectos", "Trabajo   ·   1 proyecto"], "lista las sesiones", textos)
    e.verificar(textos[2:] == ["Nueva sesión…", "Renombrar «Trabajo»…", "Borrar «Trabajo»…"], "y qué hacer", textos)
    e.verificar([b.get_property("active") for b in botones[:2]] == [False, True], "marca la abierta")
    botones[0].clicked()
    e.bombear(0.2)
    e.verificar(app.sesion_actual == "Principal", "elegir otra la abre")
    e.verificar(not globo.get_visible(), "y el globo se cierra")

    e.seccion("Ctrl+Shift+S pasa a la siguiente")
    app.siguiente_sesion()
    e.verificar(app.sesion_actual == "Trabajo", "a Trabajo")
    app.siguiente_sesion()
    e.verificar(app.sesion_actual == "Principal", "y después de la última, la primera")

    e.seccion("Renombrar")
    nombrar("Clientes")
    app.cambiar_sesion("Trabajo")
    app.dialogo_sesion(renombrar="Trabajo")
    e.verificar(app.sesiones == ["Principal", "Clientes"] and app.sesion_actual == "Clientes", "cambia el nombre")
    e.verificar(api.sesion == "Clientes" and en_disco()["api"] == "Clientes", "y el de sus proyectos")
    e.verificar(barra.etiqueta.get_text() == "Clientes", "abajo también")

    e.seccion("Un proyecto agregado con zt va a la sesión abierta")
    datos = leer_json(PROYECTOS, {})
    datos["proyectos"].append({"nombre": "nuevo", "ruta": EXTRA, "paneles": [""]})
    escribir_json(PROYECTOS, datos)
    app.mtime_proyectos = 0
    app._sincronizar_proyectos()
    nuevo = next((p for p in app.proyectos if p.nombre == "nuevo"), None)
    e.verificar(nuevo and nuevo.sesion == "Clientes", "queda en «Clientes»")

    e.seccion("Se guarda")
    app.guardar()
    guardado = json.loads(Path(os.environ["ZONDA_DIR"], "sesion.json").read_text())["sesiones"]
    e.verificar(guardado["orden"] == ["Principal", "Clientes"] and guardado["actual"] == "Clientes", "las sesiones", guardado)
    e.verificar(guardado["elegidos"].get("Principal") == "web", "y qué tenías elegido en cada una", guardado)

    e.seccion("Borrar una sesión")
    n = len(e.dialogos)
    app.borrar_sesion("Clientes")  # tiene proyectos: pregunta (la prueba dice que sí)
    e.verificar(any("¿Borrar la sesión «Clientes»?" in (t or "") for t in e.dialogos_desde(n)), "pregunta antes")
    e.verificar(app.sesiones == ["Principal"] and app.sesion_actual == "Principal", "se borra y vuelve a la que queda")
    e.verificar(api.sesion == "Principal" and nuevo.sesion == "Principal", "sus proyectos pasan a la otra")
    e.verificar(api.abierto and api.paneles[0].pid == pid, "sin cerrar nada")
    e.verificar(set(nombres_visibles()) == {"web", "api", "docs", "nuevo"}, "se ven todos", nombres_visibles())
    e.verificar(not e.widgets(barra.abrir_menu(), Gtk.ModelButton)[-1].get_sensitive(), "la última no se puede borrar")


sys.exit(Escenario().correr(pasos))
