"""☰ → Opciones: un comando restaurado que espera un Enter, y dejar de guardar lo que muestra cada terminal."""

import os
import stat
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402

from zonda.config import OPCIONES, SCROLL, SESION, leer_json  # noqa: E402
from zonda.ui import adhesivas  # noqa: E402
from zonda.ui.gtk import Gdk, GLib, Gtk, Vte  # noqa: E402
from zonda.ui.panel import PENDIENTE  # noqa: E402
from zonda.ui.zumbido import zumbando  # noqa: E402


def texto(panel):
    return panel.term.get_text_format(Vte.Format.TEXT) or ""


def pasos(e):
    app = e.app
    p = app.proyectos[0]
    app.lista.select_row(p.fila)
    e.esperar(lambda: p.paneles and PENDIENTE in texto(p.paneles[0]), "abre el panel del comando")
    panel = p.paneles[0]

    e.seccion("Un comando restaurado espera un Enter")
    e.verificar(not OPCIONES["correr_comandos"], "la opción está apagada (así quedó en la sesión)")
    e.bombear(1.5)
    e.verificar(panel.pid is None and "corrio-42" not in texto(panel), "no corre solo al abrir", texto(panel)[-200:])
    e.verificar("echo corrio-$((40+2))" in texto(panel), "muestra qué va a correr")
    tecla = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
    tecla.keyval, tecla.state, tecla.window = Gdk.KEY_Return, 0, app.win.get_window()
    panel.term.emit("key-press-event", tecla)
    e.esperar(lambda: "corrio-42" in texto(panel), "con Enter corre", 10)

    e.seccion("Las pantallas guardadas son solo tuyas")
    panel.guardar_pantalla(forzar=True)
    archivo = SCROLL / f"{panel.id}.txt"
    e.verificar(archivo.is_file(), "se guardó lo que muestra la terminal")
    e.verificar(stat.S_IMODE(SCROLL.stat().st_mode) == 0o700, "su carpeta es 0700", oct(SCROLL.stat().st_mode))
    e.verificar(stat.S_IMODE(archivo.stat().st_mode) == 0o600, "y el archivo 0600", oct(archivo.stat().st_mode))
    e.verificar(PENDIENTE not in archivo.read_text(), "sin la línea de «Enter para correr»")

    e.seccion("Lo que llevas hoy en Claude Code")
    costo = app.costo
    e.esperar(lambda: costo.boton.get_visible(), "aparece arriba", 10)
    # 100 mil de salida a 20 y 1 millón leído de caché a 0,20 (Opus 5.5): 2,20; la línea repetida cuenta una vez
    e.verificar(costo.etiqueta.get_text() == "Hoy US$ 2,20", "con lo de hoy, cada respuesta una vez", costo.etiqueta.get_text())
    textos = [w.get_text() for w in e.widgets(costo.detalle, Gtk.Label)]
    e.verificar("Opus 5.5" in textos and any("1 millón leídos de caché" in t for t in textos), "el detalle por modelo", textos)
    e.verificar(any("precio de la API" in t for t in textos), "y aclara que es a precio de la API")

    e.seccion("Dejar de guardar lo que muestra cada terminal")
    menu = next(b for b in app.cabecera.get_children() if isinstance(b, Gtk.MenuButton)).get_popup()
    sub = next(i for i in menu.get_children() if i.get_label() == "Opciones").get_submenu()
    items = {i.get_label(): i for i in sub.get_children() if not isinstance(i, Gtk.SeparatorMenuItem)}
    e.verificar(
        set(items)
        == {
            "Lista de proyectos arriba, con una barra de íconos a la izquierda",
            "Guardar lo que muestra cada terminal",
            "Al abrir, volver a correr los comandos de los paneles",
            "Cargar las imágenes de internet en las notas",
            "Mostrar arriba el uso de tu plan de Claude (o lo de hoy, con una clave de API)",
            "Sonido en los recordatorios",
            "Zumbido en los recordatorios (tiembla la ventana, o su ícono si estás en otra cosa)",
            "Probar un recordatorio en 5 segundos",
        },
        "están las opciones en ☰ → Opciones",
        list(items),
    )
    antes = len(e.dialogos)
    items["Guardar lo que muestra cada terminal"].set_active(False)
    e.bombear(0.3)
    e.verificar(any("Dejar de guardar" in (t or "") for t in e.dialogos_desde(antes)), "primero pregunta")
    e.verificar(not OPCIONES["guardar_pantallas"] and not archivo.exists(), "y borra lo que estaba guardado")
    panel.guardar_pantalla(forzar=True)
    e.verificar(not archivo.exists(), "ya no se guarda")
    items["Mostrar arriba el uso de tu plan de Claude (o lo de hoy, con una clave de API)"].set_active(False)
    e.bombear(0.3)
    e.verificar(not costo.boton.get_visible(), "la cifra de hoy se oculta desde ☰ → Opciones")
    items["Mostrar arriba el uso de tu plan de Claude (o lo de hoy, con una clave de API)"].set_active(True)
    e.esperar(lambda: costo.boton.get_visible(), "y vuelve", 10)

    e.seccion("El sonido y el zumbido de los recordatorios")

    def avisos():
        if not os.path.exists(os.environ["ZONDA_AVISOS"]):
            return []
        with open(os.environ["ZONDA_AVISOS"], encoding="utf-8") as f:
            return f.read().splitlines()

    adhesivas.PRUEBA_SEG = 0  # sin los segundos para minimizar

    def probar():
        antes, temblo = len(avisos()), []
        vigia = GLib.timeout_add(20, lambda: temblo.append(zumbando(app.win)) or True)  # dura poco: se mira todo el tiempo
        items["Probar un recordatorio en 5 segundos"].activate()
        e.esperar(lambda: len(avisos()) > antes, "llega el de prueba", 5)
        e.bombear(0.1)
        e.esperar(lambda: not zumbando(app.win), "la ventana queda quieta", 5)
        GLib.source_remove(vigia)
        return avisos()[-1].endswith("| recordatorio.wav"), any(temblo)

    paneles = [(x.term.get_column_count(), x.term.get_row_count()) for x in p.paneles]
    e.verificar(probar() == (True, True), "de fábrica suena y zumba")
    e.verificar(paneles == [(x.term.get_column_count(), x.term.get_row_count()) for x in p.paneles], "sin tocar las terminales")
    items["Sonido en los recordatorios"].set_active(False)
    e.verificar(probar() == (False, True), "sin el sonido, solo zumba")
    items["Zumbido en los recordatorios (tiembla la ventana, o su ícono si estás en otra cosa)"].set_active(False)
    e.verificar(probar() == (False, False), "sin ninguno, solo el aviso")
    items["Sonido en los recordatorios"].set_active(True)
    e.verificar(probar() == (True, False), "y sin el zumbido, solo suena")

    app.guardar()
    guardadas = leer_json(SESION, {})["ventana"]["opciones"]
    e.verificar(
        guardadas
        == {
            "guardar_pantallas": False,
            "correr_comandos": False,
            "imagenes_remotas": True,
            "costo_hoy": True,
            "sonido_recordatorios": True,
            "zumbido_recordatorios": False,
            "proyectos_arriba": False,
        },
        "las opciones quedan en la sesión",
        guardadas,
    )


sys.exit(Escenario().correr(pasos))
