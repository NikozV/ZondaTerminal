"""Las notas adhesivas: la columna, escribir, el color, pegarlas en un proyecto o en General, borrar y deshacer, y los
recordatorios. La prueba deja cuatro notas: una que venció con Zonda cerrada, una de otro proyecto, una general y una de
un proyecto que ya no está.
"""

import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import REPO, Escenario  # noqa: E402

from zonda.adhesivas import ARCHIVO  # noqa: E402
from zonda.colores import MODO, luminancia  # noqa: E402
from zonda.config import SESION, leer_json  # noqa: E402
from zonda.ui.adhesivas import TINTA  # noqa: E402
from zonda.ui.gtk import Gdk, Gtk  # noqa: E402


def foto(win, nombre):
    import cairo

    a = win.get_allocation()
    sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, a.width, a.height)
    win.draw(cairo.Context(sup))
    sup.write_to_png(str(REPO / "tests" / "salida" / nombre))


def pasos(e):
    app, columna = e.app, e.app.adhesivas
    web, api = app.proyectos
    tablero = columna.tablero

    def avisos():
        anotados = Path(os.environ["ZONDA_AVISOS"])
        return (
            [a for a in anotados.read_text(encoding="utf-8").splitlines() if a[:12] == "Recordatorio"]
            if anotados.exists()
            else []
        )

    def nota(texto):
        return next(n for n in tablero.notas if n.texto.startswith(texto))

    def textos():
        return [p.nota.texto for p in columna.papeles.values()]

    def en_disco():
        e.bombear(0.7)  # se guarda medio segundo después
        return json.loads(ARCHIVO.read_text(encoding="utf-8"))["notas"]

    def pulsar(b):
        e.verificar(b.get_mapped() and b.is_sensitive(), f"se puede pulsar «{b.get_tooltip_text() or b.get_label()}»")
        b.clicked()
        e.bombear(0.2)

    def boton(ayuda):
        return next(b for b in e.widgets(columna.contenido, Gtk.Button) if (b.get_tooltip_text() or "").startswith(ayuda))

    def opcion(menu, texto):
        item = next(i for i in menu.get_children() if (i.get_label() or "") == texto)
        item.activate()
        menu.popdown()
        e.bombear(0.2)

    app.lista.select_row(web.fila)
    e.seccion("Al abrir, con la columna cerrada")
    e.esperar(avisos, "avisa lo que venció con Zonda cerrada", 5)
    e.verificar(
        avisos() == ["Recordatorio · web | Avisar a Marta | recordatorio.wav"], "una vez, con su texto y su sonido", avisos()
    )
    e.verificar(not columna.caja.get_visible(), "la columna no se abre sola")
    e.verificar(columna.cuenta.get_visible() and columna.cuenta.get_text() == "1", "el botón dice cuántos llegaron")
    marcas = [(p.nombre, p.marca_notas.get_visible(), p.lbl_notas.get_text()) for p in app.proyectos]
    e.verificar(marcas == [("web", True, "1"), ("api", True, "1")], "los proyectos con notas llevan su papelito", marcas)

    e.seccion("La columna")
    angosta = app.win.get_preferred_width()[0]
    pulsar(columna.boton)
    e.bombear(0.4)
    e.verificar(columna.caja.get_mapped(), "el botón la abre")
    e.verificar(
        textos() == ["Avisar a Marta", "Renovar el dominio", "De uno que ya no está"], "del proyecto y generales", textos()
    )
    ctx = columna.papeles[nota("Avisar").id].caja.get_style_context()
    e.verificar(ctx.has_class("vencida") and ctx.has_class("amarillo"), "la vencida está marcada")
    e.verificar(app.win.get_preferred_width()[0] <= angosta + 260, "y la ventana se puede seguir achicando")
    foto(app.win, "adhesivas.png")
    app.lista.select_row(api.fila)
    e.bombear(0.4)
    e.verificar(textos()[:2] == ["Avisar a Marta", "Revisar permisos"], "en otro proyecto, lo vencido sigue a la vista", textos())
    pulsar(boton("Ir a «web»"))
    e.bombear(0.4)
    e.verificar(app.seleccionado() is web, "y su nombre te lleva al proyecto")

    e.seccion("Escribir una")
    pulsar(boton("Nueva nota en «web»"))
    nueva = tablero.notas[0]
    papel = columna.papeles[nueva.id]
    e.verificar(nueva.proyecto == "web" and papel.vista.is_focus(), "el «+» crea una en el proyecto, lista para escribir")
    papel.buf.insert_at_cursor("Probar <b>cupones</b>\ny el envío")
    e.verificar(en_disco()[0]["texto"] == "Probar <b>cupones</b>\ny el envío", "se guarda sola")
    e.verificar(web.lbl_notas.get_text() == "2", "y el proyecto suma una")
    papel.abrir_colores()
    e.widgets(papel.globo, Gtk.Button)[1].clicked()
    e.verificar(en_disco()[0]["color"] == "rosa", "cambia de color")
    pulsar(papel.mover)
    e.verificar(en_disco()[0]["proyecto"] is None and nueva in tablero.generales({"web", "api"}), "el chinche la pasa a General")
    pulsar(columna.papeles[nueva.id].mover)
    e.verificar(en_disco()[0]["proyecto"] == "web", "y de vuelta al proyecto")
    huerfana = nota("De uno")
    pulsar(columna.papeles[huerfana.id].mover)
    e.verificar(huerfana.proyecto == "web", "la de un proyecto que ya no está se puede pegar en este")

    e.seccion("Los recordatorios")
    papel = columna.papeles[nueva.id]
    papel.abrir_recordatorio()
    e.bombear(0.2)
    opciones = [i.get_label() for i in papel.menu.get_children()]
    e.verificar(opciones[:2] == ["En 30 minutos", "En 1 hora"] and opciones[-1] == "Otro día y hora…", "la campanita", opciones)
    opcion(papel.menu, "En 1 hora")
    e.verificar(nueva.cuando > datetime.now() + timedelta(minutes=58), "queda para dentro de una hora", nueva.cuando)
    e.verificar(columna.papeles[nueva.id].hora.get_text(), "y el papel dice cuándo", columna.papeles[nueva.id].hora.get_text())
    columna.recordar(nueva, datetime.now() + timedelta(seconds=1))
    dominio = nota("Renovar").id
    columna.enfocar(dominio, 7)  # escribiendo en otra cuando llega
    e.esperar(lambda: len(avisos()) == 2, "a su hora, avisa", 6)
    e.verificar(columna.cuenta.get_text() == "2", "y el botón suma", columna.cuenta.get_text())
    e.bombear(2.2)
    e.verificar(len(avisos()) == 2, "una sola vez", avisos())
    escribiendo = columna.papeles[dominio]
    e.verificar(escribiendo.vista.is_focus() and escribiendo.buf.props.cursor_position == 7, "y no te saca de donde escribías")
    papel = columna.papeles[nueva.id]
    papel.abrir_recordatorio()
    opcion(papel.menu, "Listo, ya está")
    e.verificar(nueva.cuando is None and columna.cuenta.get_text() == "1", "«Listo» la deja como una nota común")

    def otro_dia(d):
        calendario = e.widgets(d, Gtk.Calendar)[0]
        hora, minuto = e.widgets(d, Gtk.SpinButton)
        calendario.select_month(0, 2099)
        calendario.select_day(5)
        hora.set_value(7)
        minuto.set_value(5)
        d.response(Gtk.ResponseType.OK)

    e.manejadores.append(("Recordármelo", otro_dia))
    columna.elegir_hora(nueva)
    e.verificar(nueva.cuando == datetime(2099, 1, 5, 7, 5), "«Otro día y hora»", nueva.cuando)

    e.seccion("El clic derecho y los emojis, con los colores del tema")

    def letra(w):
        ctx = w.get_style_context()
        c = ctx.get_color(ctx.get_state())
        return f"#{round(c.red * 255):02x}{round(c.green * 255):02x}{round(c.blue * 255):02x}"

    def fondo(w):
        for x in (w, w.get_toplevel()):
            c = x.get_style_context().get_property("background-color", Gtk.StateFlags.NORMAL)
            if c.alpha > 0.5:
                return f"#{round(c.red * 255):02x}{round(c.green * 255):02x}{round(c.blue * 255):02x}"
        return "#000000"

    def contraste(a, b):
        claro, oscuro = sorted((luminancia(a), luminancia(b)), reverse=True)
        return (claro + 0.05) / (oscuro + 0.05)

    def nuevas(antes, tipo):
        return [w.get_child() for w in Gtk.Window.list_toplevels() if w not in antes and isinstance(w.get_child(), tipo)]

    def piezas(w):
        todas = [w]
        if isinstance(w, Gtk.Container):
            w.forall(lambda h: todas.extend(piezas(h)))
        return todas

    for modo in ("oscuro", "claro"):
        if MODO["actual"] != modo:
            app.alternar_modo()
            e.bombear(0.3)
        papel = columna.papeles[nueva.id]
        papel.abrir_recordatorio()
        comun = letra(next(i for i in papel.menu.get_children() if i.get_child()).get_child())
        papel.menu.popdown()
        antes = set(Gtk.Window.list_toplevels())
        papel.vista.emit("popup-menu")
        e.bombear(0.4)
        menu = nuevas(antes, Gtk.Menu)[0]
        letras = {letra(i.get_child()) for i in menu.get_children() if isinstance(i, Gtk.MenuItem) and i.get_child()}
        e.verificar(
            letras == {comun} and contraste(comun, fondo(menu)) > 4.5,
            f"en {modo}, el menú del clic derecho se lee como los demás (no hereda la tinta del papel)",
            (letras, comun, fondo(menu)),
        )
        menu.popdown()
        papel.vista.emit("insert-emoji")
        e.bombear(0.5)
        globo = next(w for w in piezas(app.win) if isinstance(w, Gtk.Popover) and w.get_visible())
        iconos = [w for w in piezas(globo) if isinstance(w, Gtk.Image) and w.get_mapped()]
        e.verificar(
            iconos and all(contraste(letra(i), fondo(globo)) > 4.5 for i in iconos),
            f"en {modo}, los íconos del selector de emojis se ven",
            [(letra(i), fondo(globo)) for i in iconos[:3]],
        )
        globo.popdown()
        e.bombear(0.3)
        e.verificar(letra(papel.hora) == TINTA, f"en {modo}, el papel sigue con su tinta", letra(papel.hora))
    app.alternar_modo()
    e.bombear(0.3)

    e.seccion("Borrar y deshacer")
    lugar = tablero.notas.index(nueva)
    pulsar(columna.papeles[nueva.id].borrar)
    e.verificar(nueva not in tablero.notas and columna.barra.get_visible(), "se va, y ofrece deshacer")
    pulsar(columna.boton_deshacer)
    e.verificar(tablero.notas.index(nueva) == lugar and not columna.barra.get_visible(), "vuelve a su lugar")
    vacia = columna.nueva(None)
    e.bombear(0.2)
    pulsar(columna.papeles[vacia.id].borrar)
    e.verificar(vacia not in tablero.notas, "una vacía también se borra")
    e.verificar(not columna.barra.get_visible() and vacia.id not in columna.papeles, "sin ofrecer deshacer")

    e.seccion("Cerrar la columna")
    columna.papeles[nueva.id].vista.grab_focus()
    ev = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
    ev.keyval = Gdk.KEY_Escape
    columna.papeles[nueva.id].vista.emit("key-press-event", ev)
    e.verificar(web.paneles[0].term.is_focus(), "Esc vuelve a la terminal")
    app.guardar()
    e.verificar(leer_json(SESION, {})["ventana"]["adhesivas"] == {"visible": True}, "recuerda que estaba abierta")
    columna.alternar()
    e.verificar(not columna.caja.get_visible(), "y se cierra")


sys.exit(Escenario().correr(pasos))
