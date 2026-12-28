"""El descanso: el ícono de «Acerca de» abre «Tómate un descanso», y cada juego se abre, se juega con el teclado,
se pausa y guarda su récord. La función perdida pregunta por las funciones del proyecto elegido."""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cairo  # noqa: E402
from apoyo import REPO, Escenario  # noqa: E402

from zonda.config import DIR  # noqa: E402
from zonda.juegos import cazabugs  # noqa: E402
from zonda.juegos.deploy import Cosa  # noqa: E402
from zonda.ui.gtk import Gdk, Gtk  # noqa: E402

FUNCIONES = set(sys.argv[1].split(","))


def foto(ventana, nombre):
    """Una captura en tests/salida, para mirarla."""
    sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, ventana.get_allocated_width(), ventana.get_allocated_height())
    ventana.draw(cairo.Context(sup))
    sup.write_to_png(str(REPO / "tests" / "salida" / nombre))


def tecla(ventana, valor, soltar=False, estado=0):
    ev = Gdk.Event.new(Gdk.EventType.KEY_RELEASE if soltar else Gdk.EventType.KEY_PRESS)
    ev.keyval, ev.state, ev.window = valor, estado, ventana.get_window()
    ventana.emit("key-release-event" if soltar else "key-press-event", ev)


def escribir(ventana, letras):
    for c in letras:
        tecla(ventana, Gdk.unicode_to_keyval(ord(c)))


def pasos(e):
    app = e.app
    app.win.resize(1300, 820)

    e.seccion("El ícono de «Acerca de» esconde los juegos")
    acerca = app.acerca_de()
    e.bombear(0.3)
    e.clic(acerca.ojo)
    e.esperar(lambda: acerca.descanso and acerca.descanso.d.get_visible(), "tocar el ícono abre «Tómate un descanso»")
    menu = acerca.descanso
    filas = menu.lista.get_children()
    nombres = [w.get_text() for w in e.widgets(menu.lista, Gtk.Label)]
    e.verificar([f.clave for f in filas] == ["cazabugs", "deploy", "funcion"], "con los tres juegos")
    e.verificar({"Cazabugs", "Deploy del viernes", "La función perdida"} <= set(nombres), "con sus nombres", nombres)
    e.bombear(0.3)
    foto(menu.d, "descanso-menu.png")

    e.seccion("Cazabugs")
    e.clic(filas[0])
    e.esperar(lambda: menu.juego is not None, "elegir uno abre su ventana")
    juego = menu.juego
    e.verificar(isinstance(juego.juego, cazabugs.Cazabugs) and juego.win.get_visible(), "la de Cazabugs")
    e.verificar(not acerca.d.get_visible() and not menu.d.get_visible(), "y se cierran el menú y «Acerca de»")
    juego.pausar(False)
    x = juego.juego.x
    tecla(juego.win, Gdk.KEY_Left)
    tecla(juego.win, Gdk.KEY_space)
    juego.avanzar(0.05)
    e.verificar(juego.juego.x < x and juego.juego.balas, "con ← se mueve y con Espacio dispara")
    tecla(juego.win, Gdk.KEY_Left, soltar=True)
    tecla(juego.win, Gdk.KEY_space, soltar=True)
    juego.juego.espera_disparo = 0.0
    for _ in range(40):  # unos cuadros, para que la foto tenga disparos en el aire
        juego.avanzar(1 / 60)
        if _ % 12 == 0:
            juego.juego.recarga = 0
            juego.juego.paso(0.001, disparar=True)
    e.bombear(0.3)
    foto(juego.win, "descanso-cazabugs.png")
    tecla(juego.win, Gdk.KEY_p)
    e.verificar(juego.pausa, "P lo pausa")
    tecla(juego.win, Gdk.KEY_p)
    e.verificar(not juego.pausa, "y P lo sigue")
    juego.juego.puntos = 1240
    juego.juego.vidas = 0
    juego.juego.terminado, juego.juego.motivo = True, "produccion"
    juego._fin()
    e.verificar(juego.record_nuevo, "al terminar, guarda el récord")
    e.bombear(0.3)
    foto(juego.win, "descanso-cazabugs-fin.png")
    tecla(juego.win, Gdk.KEY_Return)
    e.verificar(not juego.juego.terminado and juego.juego.puntos == 0, "Enter juega de nuevo")
    tecla(juego.win, Gdk.KEY_Escape)
    e.bombear(0.2)
    e.verificar(not juego.win.get_visible(), "Esc lo cierra")
    guardado = json.loads((DIR / "descanso.json").read_text())
    e.verificar(guardado == {"cazabugs": 1240}, "el récord queda en tus datos de Zonda", guardado)

    e.seccion("Deploy del viernes")
    acerca = app.acerca_de()
    acerca._descanso()
    menu = acerca.descanso
    e.verificar("Récord 1.240" in [w.get_text() for w in e.widgets(menu.lista, Gtk.Label)], "el menú muestra el récord")
    juego = menu.elegir("deploy")
    juego.pausar(False)
    tecla(juego.win, Gdk.KEY_space)
    juego.avanzar(0.05)
    e.verificar(juego.juego.y > 0, "con Espacio salta")
    tecla(juego.win, Gdk.KEY_space, soltar=True)
    for _ in range(60):
        juego.avanzar(1 / 60)
    e.bombear(0.3)
    j = juego.juego
    j.distancia, j.tiempo = 9000, 20  # más adelante, con de todo en el camino
    j.cosas = [Cosa("monitor", 230), Cosa("servidor", 330), Cosa("compu", 420), Cosa("bug", 510), Cosa("bug_alto", 590)]
    j.proxima = 10_000
    j.y, j.vy, j.terminado = 60, 100, False
    foto(juego.win, "descanso-deploy.png")  # ya, antes de que el reloj de la ventana lo mueva
    e.verificar(juego.hora() > "viernes 18:00", "el reloj se hace tarde con los puntos", juego.hora())
    juego.win.destroy()

    e.seccion("La función perdida, con las funciones del proyecto")
    acerca = app.acerca_de()
    acerca._descanso()
    juego = acerca.descanso.elegir("funcion")
    e.esperar(lambda: juego.ronda is not None, "busca las preguntas sin trabar la ventana")
    e.verificar(juego.propias and {p.nombre for p in juego.lista} == FUNCIONES, "salen de las funciones del proyecto")
    raro = next(i for i, p in enumerate(juego.lista) if p.nombre == "marcado_raro")
    juego.indice = raro
    juego._otra()
    e.bombear(0.3)
    foto(juego.win, "descanso-funcion-marcado.png")  # el «<b>» de la pista se ve como texto, no rompe nada
    juego._otra()
    nombre = juego.ronda.nombre
    letra = nombre.replace("_", "")[0]
    escribir(juego.win, letra)
    e.verificar(letra in juego.ronda.probadas and juego.ronda.errores == 0, f"escribir «{letra}» la destapa")
    falla = next(c for c in "zqxjkwy" if c not in nombre)
    escribir(juego.win, falla)
    e.verificar(juego.ronda.errores == 1, "una letra que no está es un error")
    tecla(juego.win, Gdk.unicode_to_keyval(ord(next(c for c in "wvkjxqz" if c not in nombre and c != falla))), estado=4)
    e.verificar(juego.ronda.errores == 1, "Ctrl+letra no cuenta como letra")
    tecla(juego.win, Gdk.KEY_Return)
    escribir(juego.win, "$a")
    e.verificar(juego.arriesgando == "$a", "al arriesgar se puede escribir un $", juego.arriesgando)
    tecla(juego.win, Gdk.KEY_Escape)
    e.bombear(0.3)
    foto(juego.win, "descanso-funcion.png")
    tecla(juego.win, Gdk.KEY_Return)
    escribir(juego.win, nombre)
    e.verificar(juego.arriesgando == nombre, "Enter deja arriesgar la palabra entera", juego.arriesgando)
    tecla(juego.win, Gdk.KEY_Return)
    e.verificar(juego.ronda.ganada and juego.racha == 1, "y si acierta, suma a la racha")
    e.verificar(json.loads((DIR / "descanso.json").read_text()).get("funcion") == 1, "con su récord")
    e.bombear(0.3)
    foto(juego.win, "descanso-funcion-acierto.png")
    tecla(juego.win, Gdk.KEY_Return)
    e.verificar(not juego.ronda.terminado and juego.ronda.nombre != nombre, "Enter pasa a otra")
    tecla(juego.win, Gdk.KEY_Tab)
    e.verificar(juego.racha == 0, "saltearla con Tab corta la racha")
    for c in "zqxjkwyv":
        if not juego.ronda.terminado and c not in juego.ronda.nombre:
            escribir(juego.win, c)
    if not juego.ronda.terminado:
        juego.ronda.errores = 6
    e.bombear(0.3)
    foto(juego.win, "descanso-funcion-perdida.png")
    tecla(juego.win, Gdk.KEY_Escape)
    e.bombear(0.2)
    e.verificar(not juego.win.get_visible(), "Esc la cierra")


sys.exit(Escenario().correr(pasos))
