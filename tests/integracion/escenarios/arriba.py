"""☰ → Ajustes → Apariencia → «Arriba, con barra de íconos»: la tira de proyectos y la barra de íconos. Arranca así
(así quedó en la sesión), vuelve a la lista y otra vez arriba al momento, sin perder la selección, los avisos ni el orden."""

import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402

from zonda import colores  # noqa: E402
from zonda.config import OPCIONES, SESION, leer_json  # noqa: E402
from zonda.ui.gtk import Gdk, Gtk  # noqa: E402


def pasos(e):
    app = e.app
    arriba, barra = app.arriba, app.arriba.barra
    costado = app.division.get_child1()
    proyectos = {p.clave: p for p in app.todos()}
    web, login, api, docs = (proyectos[c] for c in ("web", "web/login", "api", "docs"))

    def fichas():
        return [h.proyecto.clave for h in arriba.caja_fichas.get_children() if hasattr(h, "proyecto")]

    def textos(widget):
        return [w.get_text() for w in e.widgets(widget, Gtk.Label) if w.get_mapped()]

    def activo(boton):
        return boton.get_style_context().has_class("activo")

    def esperar_globo_suelto(pop, dueno):
        e.esperar(lambda: not pop.get_visible() and pop.get_relative_to() is dueno, "al cerrarse, el globo vuelve a su botón")

    e.seccion("Arranca con la opción que quedó en la sesión")
    e.verificar(OPCIONES["proyectos_arriba"], "la opción está prendida")
    ajustes = app.abrir_ajustes()
    e.verificar(ajustes.radios_lista[True].get_active(), "y elegida en ☰ → Ajustes → Apariencia")
    ajustes.cerrar()
    e.esperar(lambda: arriba.tira.get_mapped() and barra.caja.get_mapped(), "se ven la tira y la barra de íconos")
    e.verificar(not costado.get_mapped(), "y no la lista de la izquierda")
    e.verificar(not web.recorte_barra.get_mapped(), "ni la barra de botones del proyecto")
    e.verificar(fichas() == ["web", "web/login", "api"], "los de la sesión, en orden, con la tarea al lado", fichas())
    e.verificar(app.seleccionado() is web, "el que estaba elegido sigue elegido")
    # Verse no es estar en su lugar: hasta que GTK las acomoda, su posición es -1
    acomodados = (arriba.tira, barra.caja, app.paginas)
    e.esperar(lambda: all(w.get_allocated_width() > 1 for w in acomodados), "y se acomodan")
    _, cy = app.cabecera.translate_coordinates(app.win, 0, 0)
    tx, ty = arriba.tira.translate_coordinates(app.win, 0, 0)
    bx, by = barra.caja.translate_coordinates(app.win, 0, 0)
    px, _ = app.paginas.translate_coordinates(app.win, 0, 0)
    e.verificar(cy < ty < by and bx <= tx < px, "la tira bajo el título, y la barra a la izquierda, debajo", (cy, tx, ty, bx, by))

    e.seccion("Cada ficha, como una pestaña: avatar, nombre y aviso en una línea, sin la ruta")
    ficha_web = arriba.fichas[web]
    e.verificar(web.caja_fila.get_parent() is ficha_web, "lo de la fila pasó a la ficha")
    e.verificar("web" in textos(ficha_web) and not web.lbl_ruta.get_mapped(), "con el nombre y sin la ruta", textos(ficha_web))
    ayuda = ficha_web.get_tooltip_text()
    e.verificar(ayuda.split("\n")[0].endswith("web"), "la ruta va en el tooltip", ayuda)
    e.verificar("<b>" not in web.lbl_nombre.get_label(), "el nombre sin negrita (la pone el tema, solo a la elegida)")
    e.esperar(lambda: login.detalle_ficha.get_mapped(), "una tarea muestra lo que cambió")
    e.verificar(login.detalle_ficha.get_text() == login.resumen_git, "lo mismo que en la lista", login.detalle_ficha.get_text())
    e.verificar(not login.lbl_ruta.get_mapped(), "al lado del nombre, no debajo")
    e.verificar(ficha_web.get_style_context().has_class("elegido"), "la elegida, resaltada")
    e.verificar(arriba.fichas[login].get_style_context().has_class("cerrado"), "una cerrada, apagada como en la lista")

    e.seccion("Un clic en una ficha elige el proyecto")
    e.clic(arriba.fichas[api])
    e.esperar(lambda: app.seleccionado() is api, "elige api")
    e.verificar(arriba.fichas[api].get_style_context().has_class("elegido"), "y la resalta")
    e.verificar(not ficha_web.get_style_context().has_class("elegido"), "y no a la de antes")
    e.clic(web.punto)
    e.esperar(lambda: app.seleccionado() is web, "un clic en el avatar también elige (no abre los colores)")
    e.verificar(not getattr(web, "popover_color", None), "no se abrió el globo de colores")

    e.seccion("Los avisos se ven en la tira")
    panel = api.paneles[0]
    panel.tipo, panel.agente, panel.estado = "agente", "claude", "listo"  # como si su agente terminara
    api.cambio_estado_agente(panel, "trabajando", "")
    e.esperar(lambda: api.aviso_ficha.get_mapped(), "aparece el aviso en su ficha")
    e.verificar(api.aviso_ficha.get_text() == "● te espera", "en corto: «● te espera»", api.aviso_ficha.get_text())
    e.verificar(api.aviso_ficha.get_style_context().has_class("estado-listo"), "con el color de siempre")
    e.verificar(not api.lbl_estado.get_mapped(), "y no en una línea aparte")
    e.bombear(0.3)
    nx, ny = api.lbl_nombre.translate_coordinates(app.win, 0, 0)
    ax, ay = api.aviso_ficha.translate_coordinates(app.win, 0, 0)
    alto = api.lbl_nombre.get_allocated_height()
    medio = abs((ay + api.aviso_ficha.get_allocated_height() / 2) - (ny + alto / 2))
    e.verificar(ax > nx and medio <= 3, "al lado del nombre", (nx, ny, ax, ay))
    ayuda = arriba.fichas[api].get_tooltip_text()
    e.verificar("Claude te espera" in ayuda, "y entero, en el tooltip", ayuda)

    e.seccion("El clic derecho de la ficha: el menú de siempre")
    e.clic(ficha_web, boton=3)
    e.esperar(lambda: web.menu_fila and web.menu_fila.get_visible(), "se abre el menú")
    items = {i.get_label(): i for i in web.menu_fila.get_children() if isinstance(i, Gtk.MenuItem) and i.get_label()}
    derecha = next((i for t, i in items.items() if t.startswith("Mover a la derecha")), None)
    izquierda = any(t.startswith("Mover a la izquierda") for t in items)
    e.verificar(derecha and izquierda, "a la izquierda y a la derecha", list(items))
    derecha.activate()
    web.menu_fila.popdown()
    e.esperar(lambda: fichas() == ["api", "web", "web/login"], "web pasa a la derecha de api, con su tarea", 5)

    e.seccion("La barra de íconos, con un proyecto con git")
    e.verificar(barra.terminales.get_mapped() and barra.cambios.get_mapped(), "Terminales y Cambios")
    e.verificar(activo(barra.terminales) and not activo(barra.cambios), "marcada la que se ve")
    e.verificar(barra.rama.rotulo.get_text() == "main", "la rama, chiquita", barra.rama.rotulo.get_text())
    e.verificar(barra.agente.glifo.get_text() == "✳", "el agente con su glifo")
    e.verificar(barra.tarea.get_mapped() and not barra.fusionar.get_mapped(), "nueva tarea (y no fusionar)")
    sin_ayuda = [b for b in barra.proyectos if isinstance(b, Gtk.Button) and b.get_mapped() and not b.get_tooltip_text()]
    e.verificar(not sin_ayuda, "todos los íconos con su tooltip")
    e.clic(barra.cambios)
    e.esperar(lambda: web.vistas.get_visible_child_name() == "cambios", "Cambios muestra los cambios")
    e.verificar(activo(barra.cambios) and not activo(barra.terminales), "y pasa la marca")
    web.mostrar_vista("terminales")  # como con Ctrl+Shift+D
    e.esperar(lambda: activo(barra.terminales), "la marca sigue a la vista también con el teclado")

    selector = web.selector_rama
    e.clic(barra.rama)
    e.esperar(lambda: selector.pop.get_visible(), "la rama abre el globo de las ramas")
    e.verificar(selector.pop.get_relative_to() is barra.rama, "al costado de su ícono")
    e.verificar("main" in [f.rama for f in selector.lista.get_children() if getattr(f, "rama", None)], "con las ramas")
    selector.pop.popdown()
    esperar_globo_suelto(selector.pop, selector.boton)

    e.clic(barra.comando)
    e.esperar(lambda: web.pop_comando.get_visible(), "▶ abre el globo del comando")
    web.pop_comando.popdown()
    dueno = next(b for b in e.widgets(web.barra, Gtk.MenuButton) if b.get_popover() is web.pop_comando)
    esperar_globo_suelto(web.pop_comando, dueno)

    antes = len(web.paneles)
    e.clic(barra.terminal)
    e.esperar(lambda: len(web.paneles) == antes + 1, "nueva terminal")
    e.clic(barra.terminal, boton=3)
    e.esperar(lambda: barra.menu.get_visible(), "con clic derecho: al lado o abajo")
    barra.menu.popdown()
    e.clic(barra.agente, boton=3)
    e.esperar(lambda: web.menu_agente.get_visible(), "el agente, con clic derecho: dónde sale y qué agente")
    web.menu_agente.popdown()
    antes = len(web.paneles)
    e.clic(barra.agente)
    e.esperar(lambda: len(web.paneles) == antes + 1 and web.paneles[-1].tipo == "agente", "un clic abre un panel con Claude")

    e.seccion("Con una tarea y con un proyecto sin git")
    e.clic(arriba.fichas[login])
    e.esperar(lambda: app.seleccionado() is login, "elige la tarea")
    e.esperar(lambda: barra.fusionar.get_mapped(), "fusionar a la vista")
    e.verificar(not barra.tarea.get_mapped(), "sin «nueva tarea»")
    e.verificar("Borrar la tarea" in barra.quitar.get_tooltip_text(), "el tacho borra la tarea", barra.quitar.get_tooltip_text())
    e.verificar(barra.rama.rotulo.get_text() == "login", "su rama", barra.rama.rotulo.get_text())
    e.clic(arriba.fichas[api])
    e.esperar(lambda: app.seleccionado() is api, "elige api, que no tiene git")
    e.verificar(not barra.terminales.get_mapped() and not barra.rama.get_mapped(), "sin pestañas ni rama")
    e.verificar(not barra.tarea.get_mapped() and barra.agente.get_mapped(), "sin nueva tarea, con el agente")

    e.seccion("La sesión, con un ícono al pie")

    def iconos():
        return app.barra_sesiones.iconos.get_children()

    def punto():
        hijos = e.widgets(iconos()[0], Gtk.Overlay)[0].get_children()[1:]
        return hijos[0] if hijos else None

    e.verificar([b.nombre for b in iconos()] == ["Principal"], "solo la abierta, aunque haya otras", [b.nombre for b in iconos()])
    e.verificar(iconos()[0].get_style_context().has_class("actual"), "con su aro")
    e.verificar(punto() is None, "sin punto: nada te espera en otra sesión")
    docs.no_visto = True  # su agente terminó mientras estabas en otra sesión
    app.barra_sesiones.actualizar()
    e.bombear(0.3)
    e.verificar(punto() and punto().get_style_context().has_class("insignia"), "con un punto si algo te espera en otra")
    e.verificar(not punto().get_style_context().has_class("permiso"), "verde: un agente terminó")
    ayuda = iconos()[0].get_tooltip_text()
    e.verificar("Otra: docs te espera" in ayuda, "y el tooltip dice dónde", ayuda)
    _, by = iconos()[0].translate_coordinates(app.win, 0, 0)
    e.verificar(by > app.win.get_allocated_height() * 0.75, "abajo de todo", by)
    e.clic(iconos()[0])
    e.esperar(lambda: app.barra_sesiones.globo and app.barra_sesiones.filas["Otra"].get_mapped(), "un clic abre el globo")
    e.verificar(app.barra_sesiones.globo.get_relative_to() is iconos()[0], "junto a su círculo")
    e.verificar(list(app.barra_sesiones.filas) == ["Principal", "Otra"], "con todas las sesiones para elegir")
    e.clic(app.barra_sesiones.filas["Otra"])
    e.esperar(lambda: app.sesion_actual == "Otra" and fichas() == ["docs"], "elegir otra cambia de sesión, y la tira con ella")
    e.verificar(app.seleccionado() is docs, "con su proyecto elegido")
    e.esperar(lambda: [b.nombre for b in iconos()] == ["Otra"], "el círculo pasa a ser el de la nueva")
    e.verificar(punto() is None, "y ya no hay punto: lo que te esperaba era de esta")
    api.estado = lambda: ("atencion", "● necesita tu permiso")  # su agente pide permiso (sin un agente de verdad)
    app.barra_sesiones.actualizar()
    e.bombear(0.3)
    e.verificar(punto() and punto().get_style_context().has_class("permiso"), "naranja si en otra alguno pide permiso")
    e.verificar("Principal: api necesita tu permiso" in iconos()[0].get_tooltip_text(), "y lo dice")
    del api.estado
    app.barra_sesiones.actualizar()  # que el círculo se rehaga ahora y no a mitad del clic
    e.bombear(0.3)
    e.clic(iconos()[0])
    e.esperar(lambda: app.barra_sesiones.globo and app.barra_sesiones.filas["Principal"].get_mapped(), "el globo, otra vez")
    e.clic(app.barra_sesiones.filas["Principal"])
    e.esperar(lambda: app.sesion_actual == "Principal" and app.seleccionado() is api, "desde ahí se vuelve, al que tenías")

    e.seccion("Los que llegan con la app abierta (como con zt agregar), y si no entran, la rueda")
    carpeta = str(Path(os.environ["ZONDA_DIR"]).parent / "api")
    nuevos = [
        app._cargar_proyecto({"nombre": f"otro-proyecto-largo-{i}", "ruta": carpeta, "paneles": [""], "sesion": "Principal"})
        for i in range(6)
    ]
    e.esperar(lambda: fichas()[-6:] == [p.clave for p in nuevos], "aparecen al final de la tira")
    e.verificar(not any(p.recorte_barra.get_visible() for p in nuevos), "sin la barra de botones del proyecto")
    e.verificar(arriba.caja_fichas.get_children()[-1] is arriba.agregar, "el «+» sigue al final")
    ajuste = arriba.desplazable.get_hadjustment()
    e.esperar(lambda: ajuste.get_upper() > ajuste.get_page_size() + 5, "ya no entran")
    ajuste.set_value(0)
    ev = Gdk.Event.new(Gdk.EventType.SCROLL)
    ev.scroll.window, ev.scroll.direction, ev.scroll.send_event = arriba.caja_fichas.get_window(), Gdk.ScrollDirection.DOWN, False
    ev.set_device(Gdk.Display.get_default().get_default_seat().get_pointer())
    Gtk.main_do_event(ev)
    e.bombear(0.2)
    e.verificar(ajuste.get_value() > 0, "la rueda la corre", ajuste.get_value())
    ajuste.set_value(0)
    app.lista.select_row(nuevos[-1].fila)  # la última, fuera de la vista
    e.esperar(lambda: ajuste.get_value() > 0, "elegir una que no se ve la trae a la vista")

    e.seccion("Cómo se ve, en varios temas")
    web.poner_color("#e5534b")  # la raya de la pestaña elegida (login, su tarea) toma el color del proyecto
    temas = (("brisa", "oscuro"), ("brisa", "claro"), ("rustico", "claro"), ("rustico", "oscuro"), ("solaris", "claro"))
    for tema, modo in temas:
        if colores.MODO["actual"] != modo:
            app.alternar_modo()
        app.aplicar_tema(tema)
        e.bombear(0.8)
        dist_ficha, dist_icono, raya = distancias(e, arriba, barra, login)
        rojo = tuple(int(colores.tono("#e5534b")[i : i + 2], 16) for i in (1, 3, 5))
        cerca = sum((x - y) ** 2 for x, y in zip(raya, rojo, strict=True)) ** 0.5
        e.verificar(cerca < 40, f"{tema} {modo}: con una raya arriba, del color del proyecto", (raya, rojo))
        e.verificar(dist_ficha > 30, f"{tema} {modo}: la ficha elegida se distingue de las otras", dist_ficha)
        e.verificar(dist_icono > 30, f"{tema} {modo}: y la vista que se ve, en la barra", dist_icono)
    if colores.MODO["actual"] != "oscuro":
        app.alternar_modo()
    app.aplicar_tema("brisa")

    e.seccion("Volver a la lista de siempre")
    panel.estado = "listo"  # el agente de api termina mientras miras otro
    api.cambio_estado_agente(panel, "trabajando", "")
    e.esperar(lambda: api.aviso_ficha.get_mapped(), "con un aviso en la tira")
    orden, elegido, division = fichas(), app.seleccionado(), app.division.get_position()
    ajustes = app.abrir_ajustes()
    e.clic(ajustes.radios_lista[False])
    ajustes.cerrar()
    e.esperar(lambda: costado.get_mapped(), "vuelve la lista de la izquierda")
    e.verificar(not arriba.tira.get_mapped() and not barra.caja.get_mapped(), "sin la tira ni la barra de íconos")
    e.verificar(app.barra_sesiones.caja.get_mapped(), "con las sesiones al pie, como siempre")
    e.verificar(web.recorte_barra.get_child_visible() and web.recorte_barra.get_visible(), "vuelve la barra del proyecto")
    e.verificar(all(p.caja_fila.get_parent() is p.fila for p in app.todos()), "cada fila recupera lo suyo")
    e.verificar(not arriba.fichas and all(p.ficha is None for p in app.todos()), "sin fichas")
    e.verificar(app.seleccionado() is elegido, "el mismo elegido", app.seleccionado())
    e.verificar([p.clave for p in app.visibles()] == orden, "el mismo orden", [p.clave for p in app.visibles()])
    e.verificar(app.division.get_position() == division, "la lista con el ancho de antes")
    e.verificar(api.lbl_estado.get_mapped() and "te espera" in api.lbl_estado.get_text(), "el aviso, en su fila")
    e.verificar(web.lbl_ruta.get_mapped(), "las rutas otra vez a la vista")
    e.verificar(not api.aviso_ficha.get_mapped() and not login.detalle_ficha.get_mapped(), "sin lo de al lado del nombre")
    e.verificar("<b>" in web.lbl_nombre.get_label(), "y el nombre en negrita, como siempre")
    e.clic(web.punto)
    colores_web = lambda: getattr(web, "popover_color", None) and web.popover_color.get_visible()  # noqa: E731
    e.esperar(colores_web, "el avatar vuelve a abrir los colores")
    web.popover_color.popdown()
    app.guardar()
    e.verificar(leer_json(SESION, {})["ventana"]["opciones"]["proyectos_arriba"] is False, "se guarda apagada")
    e.clic(web.fila, boton=3)
    e.esperar(lambda: web.menu_fila and web.menu_fila.get_visible(), "el clic derecho de la fila")
    labels = [i.get_label() for i in web.menu_fila.get_children() if isinstance(i, Gtk.MenuItem)]
    e.verificar(any((t or "").startswith("Subir") for t in labels), "dice Subir y Bajar otra vez", labels)
    web.menu_fila.popdown()

    e.seccion("Y otra vez arriba")
    ajustes = app.abrir_ajustes()
    e.clic(ajustes.radios_lista[True])
    ajustes.cerrar()
    e.esperar(lambda: arriba.tira.get_mapped() and not costado.get_mapped(), "al momento")
    e.verificar(fichas() == orden and app.seleccionado() is elegido, "con el mismo orden y el mismo elegido")
    app.guardar()
    e.verificar(leer_json(SESION, {})["ventana"]["opciones"]["proyectos_arriba"] is True, "se guarda prendida")


def distancias(e, arriba, barra, elegida):
    """Cuánto difiere (0 a 441) el color de arriba de la ficha elegida (su raya) del de otra ficha, y el borde izquierdo
    del ícono marcado del de uno que no lo está: lo que tiene que saltar a la vista en cada tema. Y el color de la raya."""
    import cairo

    app = e.app
    app.lista.select_row(elegida.fila)  # y la tira se corre hasta ella
    elegida.mostrar_vista("terminales")
    e.bombear(0.5)
    a = app.win.get_allocation()
    sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, a.width, a.height)
    app.win.draw(cairo.Context(sup))
    datos, paso = sup.get_data(), sup.get_stride()

    def color(widget, dx, dy):
        x, y = widget.translate_coordinates(app.win, 0, 0)
        w, h = widget.get_allocated_width(), widget.get_allocated_height()
        px, py = int(x + (dx if dx >= 0 else w + dx)), int(y + (dy if dy >= 0 else h + dy))
        b, g, r = datos[py * paso + px * 4 : py * paso + px * 4 + 3]
        return r, g, b

    def distancia(c1, c2):
        return sum((x - y) ** 2 for x, y in zip(c1, c2, strict=True)) ** 0.5

    hijos = arriba.caja_fichas.get_children()
    ficha = arriba.fichas[elegida]
    otra = hijos[hijos.index(ficha) + 1]  # la de al lado, que también se ve
    raya = color(ficha, ficha.get_allocated_width() // 2, 1)
    ficha = distancia(raya, color(otra, otra.get_allocated_width() // 2, 1))
    icono = distancia(color(barra.terminales, 1, 6), color(barra.terminal, 1, 6))
    return ficha, icono, raya


Escenario().correr(pasos)
