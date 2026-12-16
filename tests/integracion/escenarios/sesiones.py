"""Sesiones: tus proyectos de siempre quedan en «Principal»; crear, cambiar, mover, editar (nombre, color, imagen) y
borrar sesiones; lo de las otras sigue corriendo y avisa al pie de la lista; y todo se guarda."""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import REPO, Escenario  # noqa: E402

from zonda import sesiones  # noqa: E402
from zonda.config import PROYECTOS, escribir_json, leer_json  # noqa: E402
from zonda.ui.gtk import Gdk, GdkPixbuf, Gtk  # noqa: E402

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

    def nombrar(*nombres, antes=None):
        """Contesta el diálogo de la sesión con cada nombre, en orden (el que sigue, si el anterior no se aceptó).
        antes(d): algo más que hacer en el diálogo antes de aceptarlo (elegir color o imagen)."""
        for nombre in nombres:

            def llenar(d, n=nombre):
                e.widgets(d, Gtk.Entry)[0].set_text(n)
                if antes:
                    antes(d)
                d.response(Gtk.ResponseType.OK)

            e.manejadores.append(("", llenar))

    e.seccion("Tus proyectos de siempre quedan en «Principal»")
    e.verificar(app.sesiones == ["Principal"] and app.sesion_actual == "Principal", "una sola sesión", app.sesiones)
    e.verificar(barra.etiqueta.get_text() == "Principal" and barra.caja.get_mapped(), "al pie de la lista dice cuál")
    e.verificar(barra.cantidad.get_text() == "3 proyectos", "y cuántos proyectos tiene", barra.cantidad.get_text())
    x, y = barra.caja.translate_coordinates(app.win, 0, 0)
    lista_x, _ = app.lista.translate_coordinates(app.win, 0, 0)
    e.verificar(x <= lista_x + 10 and y > app.win.get_allocated_height() / 2, "abajo a la izquierda", (x, y))
    e.verificar(barra.avatar.letra == "P" and barra.avatar.color == sesiones.COLORES[0], "con su círculo: P en violeta")
    e.verificar(set(en_disco().values()) == {"Principal"}, "se anota en cada proyecto", en_disco())
    e.verificar(nombres_visibles() == ["web", "api", "docs"], "se ven los tres", nombres_visibles())

    e.seccion("Crear una sesión")
    nombrar("principal", "Trabajo")  # la primera choca con la que ya hay (sin importar mayúsculas)
    app.dialogo_sesion()
    e.bombear(0.3)
    e.verificar(app.sesiones == ["Principal", "Trabajo"] and app.sesion_actual == "Trabajo", "se crea y pasa a ella")
    e.verificar(app.estilos["Trabajo"] == {"color": sesiones.COLORES[1]}, "con un color que no usa otra", app.estilos)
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
    e.clic(api.fila, boton=3)
    e.verificar(api.menu_fila and api.menu_fila.get_visible(), "el clic derecho sobre el proyecto abre su menú")
    item = next(i for i in api.menu_fila.get_children() if i.get_label() == "Mover a la sesión")
    destinos = [i for i in item.get_submenu().get_children() if not isinstance(i, Gtk.SeparatorMenuItem)]
    opciones = [i.get_label() for i in destinos]
    e.verificar(opciones == ["Trabajo", "Nueva sesión…"], "con «Mover a la sesión» y adónde", opciones)
    destinos[0].activate()
    api.menu_fila.popdown()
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

    e.seccion("Arrastrar para cambiar el orden")
    docs = next(p for p in app.proyectos if p.nombre == "docs")
    orden = app.orden

    def altura(p, parte):
        a = p.fila.get_allocation()
        return a.y + a.height * parte

    # La pantalla invisible no sabe arrastrar hasta el final (GTK se queja con unos Gdk-CRITICAL): se prueba que el
    # arrastre empieza con el mouse y, aparte, dónde cae
    empezados = []
    app.lista.connect("drag-begin", lambda *_: empezados.append(orden.arrastrado))
    e.mouse(Gdk.EventType.BUTTON_PRESS, web.fila)
    e.verificar(orden.presionado is web, "el botón apretado sobre un proyecto llega a la lista", orden.presionado)
    for i in range(1, 6):
        e.mouse(Gdk.EventType.MOTION_NOTIFY, web.fila, dy=i * 8)
    e.verificar(empezados == [web], "y al mover el mouse empieza a arrastrarse", empezados)
    e.verificar(web.fila.get_style_context().has_class("arrastrando"), "su fila se atenúa")
    orden._marcar(altura(docs, 0.8))
    e.verificar(docs.fila.get_style_context().has_class("soltar-despues"), "una línea marca dónde va a caer")
    orden._al_terminar()
    e.mouse(Gdk.EventType.BUTTON_RELEASE, web.fila)
    clases = [c for p in (web, docs) for c in p.fila.get_style_context().list_classes()]
    e.verificar(not {"arrastrando", "soltar-antes", "soltar-despues"} & set(clases), "al terminar no queda nada marcado", clases)
    e.verificar(orden.soltar(web, altura(docs, 0.8)) and nombres_visibles() == ["docs", "web"], "soltar abajo: va después")
    e.bombear(0.2)
    e.verificar([d["nombre"] for d in leer_json(PROYECTOS, {})["proyectos"]].index("docs") == 1, "y el orden se guarda")
    e.verificar(not orden.soltar(web, altura(web, 0.8)), "soltarlo donde estaba no cambia nada")
    e.verificar(not orden.soltar(web, altura(docs, 0.8)), "ni soltarlo justo después del que ya tiene arriba")
    e.verificar(orden.soltar(docs, 5000) and nombres_visibles() == ["web", "docs"], "debajo de todo: va al final")
    app.proyectos.sort(key=lambda p: ["web", "api", "docs"].index(p.nombre))  # como estaban, para lo que sigue
    app.orden_cambiado()

    e.seccion("Lo de las otras sesiones avisa al pie de la lista")
    e.verificar(not barra.otras.get_children(), "sin nada pendiente, no hay avisos")
    panel = api.paneles[0]
    panel.tipo, panel.agente, panel.estado = "agente", "claude", "listo"  # como si su agente terminara
    api.cambio_estado_agente(panel, "trabajando", "")
    avisos = Path(os.environ["ZONDA_AVISOS"]).read_text()
    e.verificar("api · Trabajo | Claude terminó y te espera" in avisos, "el aviso del escritorio dice la sesión", avisos)
    botones = barra.otras.get_children()
    e.verificar(barra.otras.get_mapped(), "se ve la tarjeta")
    textos = [w.get_text() for w in e.widgets(botones[0], Gtk.Label)] if botones else []
    e.verificar(len(botones) == 1 and textos == ["Trabajo", "te espera"], "dice «Trabajo te espera»", textos)
    e.verificar("api te espera" in (botones[0].get_tooltip_text() or ""), "y qué te espera, al pasar el mouse")
    e.bombear(1)
    foto(app, "sesiones.png")
    botones[0].clicked()
    e.bombear(0.2)
    e.verificar(app.sesion_actual == "Trabajo" and app.seleccionado() is api, "un clic te lleva, con api elegido")
    e.verificar(not barra.otras.get_children() and not barra.otras.get_visible(), "la tarjeta se va")
    panel.tipo, panel.estado = "terminal", "inactivo"

    e.seccion("El globo de la sesión")
    globo = barra.abrir_menu()
    e.bombear(0.3)

    def textos_de(boton):
        return [w.get_text() for w in e.widgets(boton, Gtk.Label)]

    e.verificar(globo.get_visible(), "se abre el globo de la sesión")
    e.verificar(list(barra.filas) == ["Principal", "Trabajo"], "lista las sesiones")
    e.verificar(textos_de(barra.filas["Principal"]) == ["Principal", "2 proyectos"], "con cuántos proyectos tiene cada una")
    marcas = [e.widgets(b, Gtk.Image)[0].get_opacity() for b in barra.filas.values()]
    e.verificar(marcas == [0, 1], "marca la abierta", marcas)
    acciones = [b.get_property("text") for b in barra.acciones]
    e.verificar(acciones == ["Nueva sesión…", "Editar «Trabajo»…", "Borrar «Trabajo»…"], "y qué hacer", acciones)
    barra.filas["Principal"].clicked()
    e.bombear(0.2)
    e.verificar(app.sesion_actual == "Principal", "elegir otra la abre")
    e.verificar(not globo.get_visible(), "y el globo se cierra")

    e.seccion("Ctrl+Shift+S pasa a la siguiente")
    app.siguiente_sesion()
    e.verificar(app.sesion_actual == "Trabajo", "a Trabajo")
    app.siguiente_sesion()
    e.verificar(app.sesion_actual == "Principal", "y después de la última, la primera")

    e.seccion("Editar: nombre, color e imagen")
    imagen = Path(os.environ["ZONDA_DIR"]).parent / "foto.png"
    foto_ancha = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 300, 200)
    foto_ancha.fill(0x3366CCFF)
    foto_ancha.savev(str(imagen), "png", [], [])
    vistas = {}

    def elegir(d):
        vistas["vista"] = d.apariencia.vista.letra
        d.apariencia.elegir_color(sesiones.COLORES[3])
        d.apariencia.cargar(str(Path(os.environ["ZONDA_DIR"]) / "no-existe.png"))
        vistas["error"] = d.apariencia.error.get_text()
        d.apariencia.cargar(str(imagen))

    nombrar("Clientes", antes=elegir)
    app.cambiar_sesion("Trabajo")
    app.dialogo_sesion(editar="Trabajo")
    e.verificar(vistas.get("vista") == "C", "la vista previa sigue al nombre que escribes", vistas)
    e.verificar(vistas.get("error") == "No se pudo abrir esa imagen.", "una imagen que no se puede abrir lo dice", vistas)
    e.verificar(app.sesiones == ["Principal", "Clientes"] and app.sesion_actual == "Clientes", "cambia el nombre")
    e.verificar(api.sesion == "Clientes" and en_disco()["api"] == "Clientes", "y el de sus proyectos")
    e.verificar(barra.etiqueta.get_text() == "Clientes", "al pie de la lista también")
    estilo = app.estilos.get("Clientes", {})
    e.verificar(estilo.get("color") == sesiones.COLORES[3] and "Trabajo" not in app.estilos, "el color nuevo", app.estilos)
    copia = Path(os.environ["ZONDA_DIR"]) / "sesiones" / estilo.get("imagen", "-")
    e.verificar(copia.is_file(), "guarda una copia de la imagen en la carpeta de Zonda", estilo)
    pb = GdkPixbuf.Pixbuf.new_from_file(str(copia)) if copia.is_file() else None
    tam = (pb.get_width(), pb.get_height()) if pb else None
    e.verificar(tam == (128, 128), "recortada en cuadrado", tam)
    e.verificar(barra.avatar.imagen is not None, "y el círculo la muestra")
    e.bombear(0.5)
    foto(app, "sesiones-imagen.png")

    def sin_imagen(d):
        d.apariencia.poner_imagen(None)

    nombrar("Clientes", antes=sin_imagen)
    app.dialogo_sesion(editar="Clientes")
    e.verificar("imagen" not in app.estilos["Clientes"] and not copia.exists(), "quitar la imagen borra la copia")
    e.verificar(barra.avatar.imagen is None and barra.avatar.letra == "C", "y vuelve la inicial")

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
    e.verificar(guardado["estilos"] == {"Clientes": {"color": sesiones.COLORES[3]}}, "y sus colores", guardado)

    e.seccion("Borrar una sesión: primero pregunta")
    n = len(e.dialogos)
    e.respuestas.append(Gtk.ResponseType.CANCEL)
    app.borrar_sesion("Clientes")
    e.verificar(any("¿Borrar la sesión «Clientes»?" in (t or "") for t in e.dialogos_desde(n)), "pregunta antes")
    e.verificar(app.sesiones == ["Principal", "Clientes"] and api.sesion == "Clientes", "cancelar no borra nada")
    e.respuestas.append(Gtk.ResponseType.OK)  # Enter o una respuesta que no es ninguna de las dos: tampoco
    app.borrar_sesion("Clientes")
    e.verificar(app.sesiones == ["Principal", "Clientes"], "una respuesta cualquiera tampoco")

    e.seccion("Borrar una sesión y sus proyectos")
    nombrar("Prueba")
    app.dialogo_sesion()
    app.mover_a_sesion(nuevo, "Prueba")
    app.lista.select_row(nuevo.fila)
    e.esperar(lambda: nuevo.abierto and nuevo.paneles and nuevo.paneles[0].pid, "el proyecto de la sesión abre su terminal")
    terminal = nuevo.paneles[0]
    e.respuestas.append(app.QUITARLOS)
    app.borrar_sesion("Prueba")
    e.verificar(app.sesiones == ["Principal", "Clientes"] and app.sesion_actual == "Principal", "se borra la sesión")
    e.verificar(nuevo not in app.proyectos and "nuevo" not in en_disco(), "y sus proyectos salen de Zonda", en_disco())
    e.verificar(not nuevo.abierto and not terminal.pid, "con sus terminales cerradas")
    e.verificar(Path(EXTRA).is_dir(), "la carpeta no se toca")
    e.verificar(app.seleccionado() and app.seleccionado().sesion == "Principal", "queda elegido uno de la que sigue")

    e.seccion("Borrar una sesión y pasar sus proyectos a otra")
    e.respuestas.append(app.PASARLOS)
    app.borrar_sesion("Clientes")
    e.verificar(app.sesiones == ["Principal"] and app.sesion_actual == "Principal", "se borra y queda la otra")
    e.verificar(api.sesion == "Principal" and en_disco()["api"] == "Principal", "sus proyectos pasan a la otra")
    e.verificar(api.abierto and api.paneles[0].pid == pid, "sin cerrar nada")
    e.verificar(nombres_visibles() == ["web", "api", "docs"], "se ven todos", nombres_visibles())
    e.verificar("Clientes" not in app.estilos, "y su color se va")
    barra.abrir_menu()
    e.verificar(not barra.acciones[-1].get_sensitive(), "la última no se puede borrar")


sys.exit(Escenario().correr(pasos))
