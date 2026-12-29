"""☰ → Ajustes: el menú corto, cada sección con lo suyo (temas, agentes y cuentas, terminales, recordatorios), el
buscador, un comando restaurado que espera un Enter y dejar de guardar lo que muestra cada terminal."""

import json
import os
import stat
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402

from zonda import comandos, cuentas  # noqa: E402
from zonda.agentes import AGENTE  # noqa: E402
from zonda.colores import MODO, TEMA  # noqa: E402
from zonda.config import OPCIONES, SCROLL, SESION, leer_json  # noqa: E402
from zonda.plataforma import ES_MAC, teclas  # noqa: E402
from zonda.ui import adhesivas  # noqa: E402
from zonda.ui.gtk import Gdk, Gio, GLib, Gtk, Vte, primario  # noqa: E402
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

    e.seccion("El menú ☰, corto: lo que se configura está en Ajustes")
    boton_menu = app.boton_menu
    menu = boton_menu.get_popup()
    items = {i.get_label(): i for i in menu.get_children() if not isinstance(i, Gtk.SeparatorMenuItem)}
    esperados = ["Buscar…", "Buscar en el proyecto…", "Ajustes", "Atajos de teclado", "Manual de uso", "Novedades"]
    esperados += ["Buscar actualizaciones", "Acerca de Zonda"]
    e.verificar(list(items) == esperados, "los buscadores, Ajustes, los atajos, la ayuda y la versión", list(items))
    items["Atajos de teclado"].activate()
    e.esperar(lambda: app.ajustes and app.ajustes.win.get_mapped(), "Atajos de teclado abre Ajustes")
    a = app.ajustes
    e.verificar(a.seccion() == "atajos", "en sus atajos", a.seccion())
    filas = [w.get_text() for w in e.widgets(a.pila.get_child_by_name("atajos"), Gtk.Label)]
    de_siempre = teclas("Ctrl+Shift+N"), teclas("Ctrl+,")  # en Mac, ⌘N y ⌘,
    e.verificar(all(t in filas for t in de_siempre), "con las teclas de siempre y la de Ajustes", filas[:12])
    tecla = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
    tecla.keyval, tecla.state, tecla.window = Gdk.KEY_Escape, 0, a.win.get_window()
    a.win.emit("key-press-event", tecla)
    e.esperar(lambda: app.ajustes is None, "Esc la cierra")
    tecla = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
    tecla.keyval, tecla.state, tecla.window = Gdk.KEY_comma, primario(), app.win.get_window()
    app.win.emit("key-press-event", tecla)
    e.esperar(lambda: app.ajustes and app.ajustes.win.get_mapped(), f"{de_siempre[1]} la abre")
    a = app.ajustes
    e.verificar(a.seccion() == "apariencia", "en Apariencia", a.seccion())
    e.verificar(a.win.get_transient_for() is app.win and a.win.get_modal(), "sobre la ventana, y modal")

    e.seccion("Apariencia: el tema, el modo y la forma de la lista, al momento")
    e.verificar(all(i.get_pixbuf() for i in a.imagenes_tema.values()), "cada tema con su foto", list(a.imagenes_tema))
    e.verificar(TEMA["actual"] == "rustico", "arranca en Rústico (así quedó en la sesión)", TEMA["actual"])
    e.verificar(a.radios_tema["rustico"].get_active() and a.radios_tema["rustico"].marca.get_visible(), "el de ahora, marcado")
    e.verificar(not a.radios_tema["brisa"].marca.get_visible(), "y solo ese")
    e.clic(a.radios_tema["brisa"])
    e.esperar(lambda: TEMA["actual"] == "brisa", "un clic en Brisa lo aplica")
    e.verificar(app.win.get_style_context().has_class("brisa"), "en la ventana de atrás")
    e.verificar(a.win.get_style_context().has_class("brisa"), "y en Ajustes")
    e.verificar(a.radios_tema["brisa"].marca.get_visible() and not a.radios_tema["rustico"].marca.get_visible(), "pasa la marca")
    oscura = a.imagenes_tema["brisa"].get_pixbuf().get_pixels()
    e.clic(a.radios_modo["claro"])
    e.esperar(lambda: MODO["actual"] == "claro", "Claro pasa a modo claro")
    e.verificar(a.imagenes_tema["brisa"].get_pixbuf().get_pixels() != oscura, "y las fotos de los temas, a las claras")
    app.alternar_modo()  # como el botón de arriba
    e.verificar(a.radios_modo["oscuro"].get_active(), "lo que cambia afuera se ve en Ajustes")
    e.clic(a.radios_tema["rustico"])
    e.esperar(lambda: TEMA["actual"] == "rustico" and not a.win.get_style_context().has_class("brisa"), "y de vuelta")
    e.clic(a.radios_lista[True])
    e.esperar(lambda: OPCIONES["proyectos_arriba"] and app.arriba.tira.get_visible(), "los proyectos arriba, al momento")
    e.clic(a.radios_lista[False])
    e.esperar(lambda: not OPCIONES["proyectos_arriba"] and not app.arriba.tira.get_visible(), "y a la izquierda otra vez")

    e.seccion("Agentes: el de por defecto y las cuentas")
    a.ir("agentes")
    e.verificar(
        set(a.radios_agente) == {"claude", "codex", "gemini", "opencode"},
        "los cuatro instalados (los falsos)",
        list(a.radios_agente),
    )
    e.verificar(a.radios_agente["claude"].get_active(), "Claude, el de por defecto")
    a.radios_agente["codex"].set_active(True)
    e.esperar(lambda: AGENTE["defecto"] == "codex", "elegir Codex lo pone por defecto")
    tip = p.boton_agente.get_tooltip_text() or ""
    e.verificar("Codex" in tip, "en el botón del proyecto", tip)
    a.radios_agente["claude"].set_active(True)
    e.esperar(lambda: AGENTE["defecto"] == "claude", "y vuelve a Claude")
    # Una cuenta mal escrita a mano: se conserva al guardar desde Ajustes
    mala = {"id": "con espacios", "nombre": "Mal escrita", "dir": "~/.claude-mala"}
    cuentas.ARCHIVO.write_text(json.dumps({"version": 1, "cuentas": [mala]}))
    a.llenar_cuentas()
    filas = lambda: [f for f in a.grupo_cuentas.lista.get_children()]  # noqa: E731
    e.verificar(len(filas()) == 1, "sin cuentas, solo «Agregar una cuenta»", len(filas()))
    d = a.editar_cuenta()
    e.verificar(d.carpeta.get_text() == "~/.claude-otra", "propone una carpeta", d.carpeta.get_text())
    ofrecidos = [fila[1] for fila in d.agente.get_model()]
    e.verificar(ofrecidos == ["claude", "codex", "gemini"], "OpenCode no: no tiene cómo separar cuentas", ofrecidos)
    d.nombre.set_text("Claude - Personal")
    e.verificar(d.carpeta.get_text() == "~/.claude-personal", "que sigue al nombre", d.carpeta.get_text())
    if not ES_MAC:  # en Mac se abre el del Finder, y se quedaría esperando: lo prueba dialogos_mac.py
        visto = {}
        fondo = Gio.SettingsBackend.get_default().__gtype__.name
        e.verificar(fondo == "GMemorySettingsBackend", "lo que guarda el diálogo queda en memoria, no en tu dconf", fondo)
        guardado = Gio.Settings.new("org.gtk.Settings.FileChooser")
        ocultas = guardado.get_boolean("show-hidden")

        def en_el_dialogo(w):
            e.esperar(w.get_current_folder, "abre el diálogo")
            visto.update(ocultas=w.get_show_hidden(), donde=w.get_current_folder())
            w.response(Gtk.ResponseType.CANCEL)

        e.manejadores.append(("Elegir la carpeta de la cuenta", en_el_dialogo))
        d._elegir_carpeta()
        e.verificar(visto == {"ocultas": True, "donde": str(Path.home())}, "«Elegir…» muestra las ocultas de tu casa", visto)
        e.verificar(guardado.get_boolean("show-hidden") == ocultas, "sin cambiarlo para las demás apps")
        e.verificar(d.carpeta.get_text() == "~/.claude-personal", "si cancelas, queda la que estaba", d.carpeta.get_text())
    d.carpeta.set_text("relativa/sin-casa")
    d.d.response(Gtk.ResponseType.OK)
    error = d.error.get_text()
    e.verificar(d.error.get_visible() and "ruta completa" in error, "una carpeta relativa no vale", error)
    d.carpeta.set_text("~/.claude-personal")
    d.d.response(Gtk.ResponseType.OK)
    e.bombear(0.3)
    guardadas = leer_json(cuentas.ARCHIVO, {})["cuentas"]
    e.verificar(
        guardadas[0] == {"id": "claude-personal", "nombre": "Claude - Personal", "agente": "claude", "dir": "~/.claude-personal"},
        "se guarda en cuentas.json",
        guardadas,
    )
    e.verificar(guardadas[1:] == [mala], "sin perder la mal escrita", guardadas)
    e.verificar(len(filas()) == 2, "y aparece en la lista", len(filas()))
    p.elegir_agente("claude", "claude-personal")
    e.verificar(p.cuenta == "claude-personal", "un proyecto la usa")
    d = a.editar_cuenta(cuentas.buscar("claude-personal"))
    e.verificar(not d.agente.get_sensitive(), "al editarla, el agente no cambia")
    d.nombre.set_text("Claude - Casa")
    d.d.response(Gtk.ResponseType.OK)
    e.bombear(0.3)
    e.verificar(cuentas.nombre("claude-personal") == "Claude - Casa", "cambia el nombre, con el mismo id")
    e.verificar("Claude - Casa" in (p.boton_agente.get_tooltip_text() or ""), "y el botón del proyecto lo dice")
    antes = len(e.dialogos)
    a.quitar_cuenta(cuentas.buscar("claude-personal"))
    e.verificar(any("Quitar la cuenta" in (t or "") for t in e.dialogos_desde(antes)), "quitarla pregunta")
    e.verificar(not cuentas.cargar() and p.cuenta is None, "y el proyecto vuelve a la de siempre")
    e.verificar(leer_json(cuentas.ARCHIVO, {})["cuentas"] == [mala], "la mal escrita sigue ahí")

    e.seccion("Terminales: tus comandos, con su interruptor")
    comandos.guardar([comandos.nuevo("Servidor", "npm run dev"), comandos.nuevo("Pruebas", "pytest -q", activo=False)])
    a.ir("terminales")
    a.llenar_comandos()
    interruptores = [w for w in e.widgets(a.grupo_comandos.lista, Gtk.Switch)]
    e.verificar([s.get_active() for s in interruptores] == [True, False], "cada uno con su estado", len(interruptores))
    interruptores[1].set_active(True)
    e.verificar([c["activo"] for c in comandos.cargar()] == [True, True], "prenderlo lo guarda")

    e.seccion("Dejar de guardar lo que muestra cada terminal")
    a.ir("terminales")
    antes = len(e.dialogos)
    e.respuestas.append(Gtk.ResponseType.CANCEL)
    a.interruptores["guardar_pantallas"].set_active(False)
    e.bombear(0.5)
    e.verificar(any("Dejar de guardar" in (t or "") for t in e.dialogos_desde(antes)), "primero pregunta")
    e.verificar(OPCIONES["guardar_pantallas"] and archivo.exists(), "si dices que no, sigue guardando")
    e.verificar(a.interruptores["guardar_pantallas"].get_active(), "y el interruptor vuelve")
    a.interruptores["guardar_pantallas"].set_active(False)
    e.bombear(0.3)
    e.verificar(not OPCIONES["guardar_pantallas"] and not archivo.exists(), "si dices que sí, borra lo que estaba guardado")
    panel.guardar_pantalla(forzar=True)
    e.verificar(not archivo.exists(), "ya no se guarda")
    a.interruptores["costo_hoy"].set_active(False)
    e.bombear(0.3)
    e.verificar(not costo.boton.get_visible(), "la cifra de hoy se oculta desde Ajustes → Agentes")
    a.interruptores["costo_hoy"].set_active(True)
    e.esperar(lambda: costo.boton.get_visible(), "y vuelve", 10)

    e.seccion("El buscador")
    e.verificar(a.buscar("zumb") == ["notas"], "«zumb» encuentra el zumbido, en Notas y recordatorios")
    e.verificar(a.seccion() == "notas" and a.interruptores["zumbido_recordatorios"].get_mapped(), "y lo muestra")
    e.verificar(not a.interruptores["imagenes_remotas"].get_mapped(), "sin lo que no tiene que ver")
    e.verificar(a.buscar("rustico") == ["apariencia"], "sin tildes también encuentra")
    e.verificar(a.buscar("xyzzy") == [] and a.pila.get_visible_child_name() == "nada", "si no hay nada, lo dice")
    a.buscador.set_text("zumb")
    e.bombear(0.5)
    e.verificar(a.seccion() == "notas", "escribiendo en el buscador, igual")
    a.buscador.set_text("")
    e.bombear(0.5)
    e.verificar(all(f.get_visible() for f in a.lista.get_children()), "vacío, vuelven todas las secciones")
    e.verificar(a.interruptores["imagenes_remotas"].get_mapped() or a.seccion() != "notas", "y todos los ajustes")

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
        a.ir("notas")
        e.bombear(0.2)
        botones = e.widgets(a.pila.get_child_by_name("notas"), Gtk.Button)
        next(b for b in botones if (b.get_label() or "").startswith("Probar")).clicked()
        e.esperar(lambda: len(avisos()) > antes, "llega el de prueba", 5)
        e.bombear(0.1)
        e.esperar(lambda: not zumbando(app.win), "la ventana queda quieta", 5)
        GLib.source_remove(vigia)
        return avisos()[-1].endswith("| recordatorio.wav"), any(temblo)

    paneles = [(x.term.get_column_count(), x.term.get_row_count()) for x in p.paneles]
    e.verificar(probar() == (True, True), "de fábrica suena y zumba")
    e.verificar(paneles == [(x.term.get_column_count(), x.term.get_row_count()) for x in p.paneles], "sin tocar las terminales")
    a.interruptores["sonido_recordatorios"].set_active(False)
    e.verificar(probar() == (False, True), "sin el sonido, solo zumba")
    a.interruptores["zumbido_recordatorios"].set_active(False)
    e.verificar(probar() == (False, False), "sin ninguno, solo el aviso")
    a.interruptores["sonido_recordatorios"].set_active(True)
    e.verificar(probar() == (True, False), "y sin el zumbido, solo suena")
    a.cerrar()
    e.esperar(lambda: app.ajustes is None, "se cierra")

    app.guardar()
    guardadas = leer_json(SESION, {})["ventana"]["opciones"]
    e.verificar(
        guardadas
        == {
            "guardar_pantallas": False,
            "correr_comandos": False,
            "imagenes_remotas": True,
            "costo_hoy": True,
            "avisar_plan": True,
            "sonido_recordatorios": True,
            "zumbido_recordatorios": False,
            "proyectos_arriba": False,
            **({"option_meta": False} if ES_MAC else {}),
        },
        "las opciones quedan en la sesión",
        guardadas,
    )


sys.exit(Escenario().correr(pasos))
