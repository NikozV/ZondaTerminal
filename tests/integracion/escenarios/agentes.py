"""Agentes: el de cada proyecto, Gemini y OpenCode (falsos) con sus avisos, retomar, mensaje de commit, Claude y «no
instalado»."""

import json
import os
import shlex
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402

from zonda import config  # noqa: E402
from zonda.ui import panel as modulo_panel  # noqa: E402
from zonda.ui import proyecto as modulo_proyecto
from zonda.ui.gtk import Gdk, Gtk, Vte  # noqa: E402
from zonda.ui.tema import vestir_boton  # noqa: E402

REPO = sys.argv[1]
FALSOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "falsos")
# Como Claude en pantalla completa: pantalla alternativa y el mouse para él (SGR)
PANTALLA_CON_MOUSE = b"\x1b[?1049h\x1b[2J\x1b[H\x1b[?1002h\x1b[?1006hprimera linea de claude\r\nsegunda linea larga\r\n  tercera"
SIN_MOUSE = b"\x1b[?1002l\x1b[?1006l\x1b[?1049l"
transiciones = []
poner_estado = modulo_panel.Panel.poner_estado


def espia(self, nuevo, mensaje=None):
    cambio = poner_estado(self, nuevo, mensaje)
    if cambio:
        transiciones.append((self.agente, nuevo))
    return cambio


modulo_panel.Panel.poner_estado = espia


def registro():
    try:
        with open(os.environ["FAKE_OUT"]) as f:
            return f.read()
    except OSError:
        return ""


def entorno_de(pid):
    with open(f"/proc/{pid}/environ", "rb") as f:
        return f.read().decode("utf-8", "replace").split("\0")


def pantalla(panel):
    return panel.term.get_text_format(Vte.Format.TEXT) or ""


def mouse_en_celda(term, tipo, columna, fila, estado=0):
    """Un evento del mouse sobre una celda de la terminal, en la ventana de eventos de VTE (donde llegan los de verdad)."""
    a = term.get_allocation()
    ventana = next(v for v in term.get_window().get_children() if v.get_position() == (a.x, a.y) and v.get_width() == a.width)
    borde = term.get_style_context().get_padding(term.get_state_flags())
    ev = Gdk.Event.new(tipo)
    parte = ev.motion if tipo == Gdk.EventType.MOTION_NOTIFY else ev.button
    parte.window, parte.send_event, parte.time = ventana, False, Gtk.get_current_event_time()
    parte.x = borde.left + (columna + 0.3) * term.get_char_width()
    parte.y = borde.top + (fila + 0.5) * term.get_char_height()
    _, rx, ry = ventana.get_origin()
    parte.x_root, parte.y_root, parte.state = rx + parte.x, ry + parte.y, estado
    if tipo != Gdk.EventType.MOTION_NOTIFY:
        parte.button = 1
    ev.set_device(Gdk.Display.get_default().get_default_seat().get_pointer())
    Gtk.main_do_event(ev)


def arrastrar(e, term, desde, hasta):
    """Un arrastre con el botón izquierdo, de una celda (columna, fila) a otra, sin teclas: como lo hace una persona."""
    boton = Gdk.ModifierType.BUTTON1_MASK
    mouse_en_celda(term, Gdk.EventType.BUTTON_PRESS, *desde)
    mouse_en_celda(term, Gdk.EventType.MOTION_NOTIFY, *hasta, boton)
    mouse_en_celda(term, Gdk.EventType.BUTTON_RELEASE, *hasta, boton)
    e.bombear(0.3)


def pasos(e):
    app = e.app
    p = app.proyectos[0]
    app.lista.select_row(p.fila)
    e.bombear(0.8)

    e.seccion("El agente de cada proyecto")
    e.verificar(p.boton_agente.get_label() == "Claude", "por defecto, Claude")
    p._menu_agente(p.boton_agente)
    e.bombear(0.2)
    items = [i.get_label() for i in p.menu_agente.get_children() if isinstance(i, Gtk.MenuItem) and i.get_label()]
    p.menu_agente.popdown()
    e.verificar(
        {"Claude Code", "Codex CLI", "Gemini CLI", "OpenCode"} <= {x.split("   ")[0] for x in items},
        "el menú ofrece los cuatro",
        items,
    )
    p.elegir_agente("gemini")
    e.bombear(0.2)
    guardado = config.leer_json(config.PROYECTOS, {})["proyectos"][0].get("agente")
    e.verificar(p.boton_agente.get_label() == "Gemini" and guardado == "gemini", "elegir Gemini se ve y se guarda")

    e.seccion("Gemini (falso): estado por hooks y por el título")
    gm = p.agregar_panel("gemini", "h")
    e.esperar(lambda: gm.sesion_agente, "el hook SessionStart le da la sesión")
    gm.term.feed_child(b"hola\r")
    e.esperar(lambda: ("gemini", "listo") in transiciones, "termina el turno")
    e.verificar(transiciones[:2] == [("gemini", "trabajando"), ("gemini", "listo")], "trabajando → listo", transiciones)
    transiciones.clear()

    def avisos():
        ruta = os.environ["ZONDA_AVISOS"]
        return open(ruta, encoding="utf-8").read().splitlines() if os.path.exists(ruta) else []

    antes = len(avisos())
    gm.term.feed_child(b"PERMISO para tocar\r")
    e.esperar(lambda: gm.estado == "atencion", "pide permiso")
    e.verificar("necesita tu permiso" in p.lbl_estado.get_text(), "la fila del proyecto lo avisa", p.lbl_estado.get_text())
    e.bombear(1.5)  # que lleguen las dos señales: el hook (en el reloj de cada segundo) y el título (al instante)
    # El aviso lo arma la que llega primero: el hook trae su texto, el título no. La otra ya no avisa (el estado es el
    # mismo). Las dos están bien; lo que importa es que sea uno solo, y que quede en las pruebas, no en tu escritorio.
    nuevos = [a.split(" | ")[:2] for a in avisos()[antes:]]
    e.verificar(
        len(nuevos) == 1
        and nuevos[0][0] == "demo"
        and nuevos[0][1] in ("Gemini necesita tu permiso", "Gemini quiere ejecutar: touch x"),
        "un solo aviso del escritorio, y queda en las pruebas, no en el tuyo",
        nuevos,
    )
    gm.term.feed_child(b"s\r")
    e.esperar(lambda: gm.estado == "listo", "sigue después del permiso")

    e.seccion("Si no se pueden ver los procesos (un sistema sin /proc), el agente se da por vivo y nada se corta")
    original = modulo_panel.procesos_de_sesion

    def sin_proc(_sid):
        raise FileNotFoundError(2, "No such file or directory", "/proc")

    modulo_panel.procesos_de_sesion = sin_proc
    try:
        e.verificar(gm.agente_vivo(), "agente_vivo() no falla: dice que sigue")
        e.verificar(p.panel_agente() is gm, "panel_agente() lo encuentra (para mandarle cosas desde el explorador o el Vault)")
        e.bombear(5.5)  # pasa un control de cada 5 segundos
        e.verificar(gm.estado == "listo", "el control de cada 5 segundos no lo marca inactivo", gm.estado)
    finally:
        modulo_panel.procesos_de_sesion = original

    e.seccion("Retomar la conversación")
    sid = gm.sesion_agente
    p.cerrar()
    p.abrir()
    e.esperar(lambda: f"--resume {sid}" in registro(), "al reabrir, Gemini retoma con --resume")

    e.seccion("Mensaje de commit con el agente")
    with open(os.path.join(REPO, "a.txt"), "a") as f:
        f.write("un cambio\n")
    p.mostrar_vista("cambios")
    e.esperar(lambda: p.revisor, "se abre Cambios")
    rv = p.revisor
    e.verificar(rv.btn_claude.get_label() == "✨ Mensaje con Gemini", "el botón dice el agente del proyecto")
    rv.generar_mensaje()
    e.esperar(lambda: rv._texto_mensaje(), "Gemini escribe el mensaje")
    e.verificar(
        rv._texto_mensaje() == "feat: mensaje de gemini falso",
        "el mensaje es solo lo que imprimió (sin avisos)",
        rv._texto_mensaje(),
    )

    e.seccion("OpenCode (falso): sus avisos llegan por el plugin de Zonda")
    p.mostrar_vista("terminales")
    p.elegir_agente("opencode")
    e.bombear(0.2)
    e.verificar(p.boton_agente.get_label() == "OpenCode", "elegir OpenCode se ve")
    transiciones.clear()
    oc = p.agregar_panel("opencode", "h")
    e.esperar(lambda: "PLUGIN si" in registro(), "arranca con el plugin, para sus dos versiones")
    oc.term.feed_child(b"hola\r")
    e.esperar(lambda: ("opencode", "listo") in transiciones, "termina el turno")
    e.verificar(
        transiciones == [("opencode", "trabajando"), ("opencode", "listo")],
        "trabajando → listo, aunque el título cambie mientras trabaja",
        transiciones,
    )
    oc.term.feed_child(b"PERMISO para tocar\r")
    e.esperar(lambda: oc.estado == "atencion", "pide permiso")
    e.verificar(oc.mensaje == "OpenCode quiere usar shell: touch x", "dice para qué", oc.mensaje)
    oc.term.feed_child(b"s\r")
    e.esperar(lambda: oc.estado == "listo", "sigue después del permiso")
    sid = oc.sesion_agente
    p.cerrar()
    p.abrir()
    e.esperar(lambda: f"--session {sid}" in registro(), "al reabrir, retoma con --session")
    oc = next(x for x in p.paneles if x.agente == "opencode")
    e.esperar(oc.agente_vivo, "ya corre")
    p.cerrar_panel(oc)
    oc = p.agregar_panel("opencode", "h", inicial="sigue con esto", sesion=sid)
    e.esperar(lambda: "RECIBE sigue con esto" in registro(), "un mensaje al retomar se le pega cuando muestra la conversación")
    e.esperar(lambda: oc.estado == "listo" and oc.sesion_agente == sid, "y lo contesta en la misma")
    p.cerrar_panel(oc)
    oc = p.agregar_panel("opencode", "h", inicial="-empieza con esto")
    e.verificar(oc.a_dict()["inicial"] == "-empieza con esto", "mientras espera, se guarda con el panel")
    e.esperar(lambda: "RECIBE -empieza con esto" in registro(), "y el primero de una conversación nueva, cuando cargó")
    e.verificar(oc.a_dict()["inicial"] is None, "una vez enviado, no se repite al reabrir")
    p.cerrar_panel(oc)
    oc = p.agregar_panel("opencode", "h", sesion="ses_borrada1")
    e.esperar(lambda: "OpenCode falso. Nueva" in pantalla(oc), "si la conversación ya no está, abre una nueva")
    p.cerrar_panel(oc)
    a_mano = p.agregar_panel("", "h")
    e.esperar(lambda: pantalla(a_mano).strip(), "una terminal")
    e.bombear(1.5)  # bash puede tirar lo que escribes mientras arranca
    a_mano.term.feed_child(b"opencode\r")
    e.esperar(lambda: "OpenCode falso. Nueva" in pantalla(a_mano), "abierto a mano en una terminal")
    a_mano.term.feed_child(b"desde la terminal\r")
    e.esperar(lambda: (a_mano.a_dict()["sesion"] or "").startswith("ses_"), "Zonda sabe qué conversación es")
    guardado = a_mano.a_dict()
    e.verificar(guardado["cmd"] == "opencode" and guardado["a_mano"], "y la guarda para retomarla", guardado)
    p.cerrar_panel(a_mano)
    p.mostrar_vista("cambios")
    e.verificar(rv.btn_claude.get_label() == "✨ Mensaje con OpenCode", "el botón dice OpenCode")
    rv.mensaje.get_buffer().set_text("")
    rv.generar_mensaje()
    e.esperar(lambda: rv._texto_mensaje(), "OpenCode escribe el mensaje")
    with open(os.environ["FAKE_OUT"] + ".opencode-pedido") as f:
        pedido = json.load(f)
    e.verificar(
        rv._texto_mensaje() == "feat: mensaje de opencode falso" and "un cambio" in pedido["entrada"],
        "con los cambios por stdin y sin sus avisos",
        rv._texto_mensaje(),
    )
    p.elegir_agente("claude")
    rv.mensaje.get_buffer().set_text("")
    rv.generar_mensaje()
    e.esperar(lambda: rv._texto_mensaje(), "Claude escribe el mensaje")
    e.verificar(rv._texto_mensaje().startswith("feat(login): agrega botón de Google"), "sin las comillas de bloque de código")

    e.seccion("Claude (falso): sus hooks")
    p.mostrar_vista("terminales")
    c = p.agregar_panel("claude", "h")
    e.esperar(lambda: "CLAUDE" in registro().split("RECIBE")[-1] or registro().count("CLAUDE") >= 3, "se lanza Claude")
    archivo = config.EVENTOS / f"{c.id}.json"
    config.EVENTOS.mkdir(parents=True, exist_ok=True)
    for evento, esperado in (("UserPromptSubmit", "trabajando"), ("Stop", "listo")):
        archivo.write_text(json.dumps({"agente": "claude", "evento": evento, "session_id": "s-1", "transcript": "/t"}))
        e.esperar(lambda esperado=esperado: c.estado == esperado, f"evento {evento} → {esperado}")
    e.verificar(c.sesion_agente == "s-1", "guarda la sesión para retomarla")

    e.seccion("Copiar lo que marcas en el agente, aunque el agente se quede con el mouse")
    c.term.feed(PANTALLA_CON_MOUSE)
    e.bombear(0.3)
    arrastrar(e, c.term, (2, 0), (8, 1))
    marcado = c.term.get_text_selected(Vte.Format.TEXT) if c.term.get_has_selection() else None
    e.verificar(marcado == "imera linea de claude\nsegunda ", "la terminal marca el mismo tramo que el agente", marcado)
    menu = c.menu_contextual()  # que no se libere antes de elegir
    copiar = menu.get_children()[0]
    e.verificar(copiar.get_sensitive(), "«Copiar» del clic derecho se puede elegir")
    copiar.activate()
    portapapeles = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
    e.esperar(lambda: portapapeles.wait_for_text() == marcado, "y copia eso", tope=5)
    mouse_en_celda(c.term, Gdk.EventType.BUTTON_PRESS, 4, 2)
    mouse_en_celda(c.term, Gdk.EventType.BUTTON_RELEASE, 4, 2, Gdk.ModifierType.BUTTON1_MASK)
    e.bombear(0.3)
    e.verificar(not c.term.get_has_selection(), "un clic lo desmarca, como hace el agente con lo suyo")
    c.term.feed_child(b"\n")
    e.esperar(
        lambda: "\x1b[<0;3;1M" in registro() and "\x1b[<0;5;3M" in registro(),
        "el arrastre y el clic le llegan igual al agente (sus clics siguen andando)",
    )
    c.term.feed(SIN_MOUSE)

    e.seccion("Lo mismo con Claude abierto desde una terminal, y nada con otros programas que usan el mouse")
    tr = p.agregar_panel("", "v")
    e.esperar(lambda: tr.pid, "abre una terminal")
    e.bombear(1.5)
    antes = registro().count("CLAUDE ")
    # Con la ruta completa: tu .bashrc podría poner antes en el PATH el Claude de verdad
    tr.term.feed_child(f"{shlex.quote(os.path.join(FALSOS, 'claude'))}\n".encode())
    e.esperar(lambda: registro().count("CLAUDE ") > antes and tr._agente_al_frente(), "escribes claude en la terminal y corre")
    tr.term.feed(PANTALLA_CON_MOUSE)
    e.bombear(0.3)
    arrastrar(e, tr.term, (2, 0), (8, 1))
    marcado = tr.term.get_text_selected(Vte.Format.TEXT) if tr.term.get_has_selection() else None
    e.verificar(marcado == "imera linea de claude\nsegunda ", "también marca lo mismo que Claude, y se puede copiar", marcado)
    tr.term.feed_child(b"\n\x04")  # suelta lo que recibió y termina el Claude falso
    e.esperar(lambda: not tr._agente_al_frente(), "sales de Claude y vuelve el shell")
    tr.term.feed(SIN_MOUSE)
    tr.term.unselect_all()
    tr.term.feed(PANTALLA_CON_MOUSE)  # otro programa de pantalla completa que usa el mouse (como vim o mc)
    e.bombear(0.3)
    arrastrar(e, tr.term, (2, 0), (8, 1))
    e.bombear(0.3)
    e.verificar(not tr.term.get_has_selection(), "con otros programas que usan el mouse, la terminal no se mete")
    tr.term.feed(SIN_MOUSE)
    p.cerrar_panel(tr)

    e.seccion("El anillo del contexto, junto a la lupa")
    e.verificar(not c.anillo.get_visible(), "sin datos, no hay anillo")
    contexto = config.EVENTOS / f"{c.id}.contexto.json"  # lo escribe la barra de estado de Claude (zonda --hook estado)
    contexto.write_text(json.dumps({"porcentaje": 42.0, "usados": 420000, "ventana": 1000000, "costo": 3.2, "modelo": "Opus"}))
    e.esperar(lambda: c.anillo.get_visible(), "aparece el anillo")
    detalle = c.anillo.get_tooltip_text() or ""
    e.verificar("42 %" in detalle and "420 mil de 1 millón" in detalle and "US$ 3,20" in detalle, "y su detalle", detalle)
    e.verificar(c.anillo.get_allocated_width() > 0, "se dibuja en la cabecera")
    hijos = c.cabecera.get_children()
    e.verificar(hijos.index(c.anillo) + 1 == hijos.index(c.lupa), "justo antes de la lupa")
    contexto.write_text(json.dumps({"porcentaje": 93.0, "usados": 930000, "ventana": 1000000}))
    e.esperar(lambda: "Casi lleno" in (c.anillo.get_tooltip_text() or ""), "casi lleno: lo avisa")
    contexto.write_text("[roto")
    e.esperar(lambda: not c.anillo.get_visible(), "un archivo roto lo oculta, sin errores")

    e.seccion("Cuentas de Claude: cada proyecto con la suya")
    carpeta_personal = os.path.join(os.environ["ZONDA_DIR"], "claude-personal")
    config.escribir_json(
        config.DIR / "cuentas.json",
        {"version": 1, "cuentas": [{"id": "personal", "nombre": "Claude - Personal", "dir": carpeta_personal}]},
    )
    p._menu_agente(p.boton_agente)
    e.bombear(0.2)
    items = [i.get_label() for i in p.menu_agente.get_children() if isinstance(i, Gtk.MenuItem) and i.get_label()]
    p.menu_agente.popdown()
    e.verificar("Claude - Personal" in {x.split("   ")[0] for x in items}, "el menú ofrece la cuenta", items)
    p.elegir_agente("claude", "personal")
    e.bombear(0.2)
    guardado = config.leer_json(config.PROYECTOS, {})["proyectos"][0]
    e.verificar(
        p.boton_agente.get_label() == "Claude - Personal" and guardado.get("cuenta") == "personal",
        "elegir la cuenta se ve y se guarda",
        guardado,
    )
    # Con la barra angosta (o en el tema Brisa) el botón va solo con su símbolo: igual dice qué cuenta usa
    p.boton_agente._compacto = True
    vestir_boton(p.boton_agente)
    visible = p.boton_agente.get_child().get_text()
    e.verificar(visible == "✳ Personal", "con el botón compacto también se ve la cuenta", visible)
    cp = p.agregar_panel("claude", "h")
    e.esperar(lambda: cp.pid, "arranca el panel nuevo")
    # Su entorno, leído del proceso (no del Claude falso: un ~/.bashrc que antepone otra carpeta al PATH lo saltea)
    e.verificar(
        f"CLAUDE_CONFIG_DIR={carpeta_personal}" in entorno_de(cp.pid), "el panel nuevo arranca con la carpeta de la cuenta"
    )
    e.verificar(cp.a_dict().get("cuenta") == "personal", "y la recuerda para retomar", cp.a_dict())
    e.verificar("Claude - Personal" in cp.titulo.get_text(), "su cabecera dice la cuenta", cp.titulo.get_text())
    e.verificar(c.cuenta is None and c.a_dict().get("cuenta") is None, "el panel de antes sigue con la de siempre")
    antes = registro().count(f"CUENTA {carpeta_personal}")
    p.mostrar_vista("cambios")
    rv.mensaje.get_buffer().set_text("")
    rv.generar_mensaje()
    e.esperar(lambda: rv._texto_mensaje(), "Claude escribe el mensaje")
    e.verificar(registro().count(f"CUENTA {carpeta_personal}") > antes, "el mensaje de commit también usa la cuenta")
    p.mostrar_vista("terminales")
    p.elegir_agente("claude")
    e.bombear(0.2)
    guardado = config.leer_json(config.PROYECTOS, {})["proyectos"][0]
    # El texto del botón cuando hay lugar: con la barra angosta solo se ve ✳ y get_label() se queda con el anterior
    e.verificar(p.boton_agente._tema[0] == "Claude" and "cuenta" not in guardado, "volver a la de siempre", guardado)
    visible = p.boton_agente.get_child().get_text()
    e.verificar(visible == "✳", "y el botón compacto vuelve a ser solo ✳", visible)
    p.boton_agente._compacto = False
    vestir_boton(p.boton_agente)

    e.seccion("Cuentas de Codex y de Gemini")
    carpeta_codex = os.path.join(os.environ["ZONDA_DIR"], "codex-trabajo")  # todavía no existe
    carpeta_gemini = os.path.join(os.environ["ZONDA_DIR"], "gemini-casa")
    config.escribir_json(
        config.DIR / "cuentas.json",
        {
            "version": 1,
            "cuentas": [
                {"id": "personal", "nombre": "Claude - Personal", "dir": carpeta_personal},
                {"id": "trabajo", "nombre": "Codex - Trabajo", "agente": "codex", "dir": carpeta_codex},
                {"id": "casa", "nombre": "Gemini - Casa", "agente": "gemini", "dir": carpeta_gemini},
            ],
        },
    )
    p._menu_agente(p.boton_agente)
    e.bombear(0.2)
    radios = [i.get_label() for i in p.menu_agente.get_children() if isinstance(i, Gtk.RadioMenuItem)]
    p.menu_agente.popdown()
    esperado = ["Claude Code", "Claude - Personal", "Codex CLI", "Codex - Trabajo", "Gemini CLI", "Gemini - Casa", "OpenCode"]
    e.verificar(radios == esperado, "el menú ofrece cada cuenta debajo de su agente", radios)
    p.elegir_agente("codex", "trabajo")
    e.bombear(0.2)
    guardado = config.leer_json(config.PROYECTOS, {})["proyectos"][0]
    e.verificar(
        p.boton_agente.get_label() == "Codex - Trabajo"
        and (guardado.get("agente"), guardado.get("cuenta")) == ("codex", "trabajo"),
        "elegir una cuenta de Codex se ve y se guarda",
        guardado,
    )
    p.boton_agente._compacto = True
    vestir_boton(p.boton_agente)
    visible = p.boton_agente.get_child().get_text()
    e.verificar(visible == "◎ Trabajo", "con el botón compacto también", visible)
    p.boton_agente._compacto = False
    vestir_boton(p.boton_agente)
    cx = p.agregar_panel("codex", "h")
    e.esperar(lambda: f"CUENTA-CODEX {carpeta_codex}" in registro(), "Codex arranca con la carpeta de la cuenta")
    e.verificar(
        f"CODEX_HOME={carpeta_codex}" in entorno_de(cx.pid) and os.stat(carpeta_codex).st_mode & 0o777 == 0o700,
        "la carpeta se crea antes (Codex no arranca con una que no existe), solo para ti",
    )
    e.verificar(
        cx.a_dict().get("cuenta") == "trabajo" and "Codex - Trabajo" in cx.titulo.get_text(),
        "la recuerda para retomar, y su cabecera la dice",
        (cx.a_dict(), cx.titulo.get_text()),
    )
    antes = registro().count(f"CUENTA-CODEX {carpeta_codex}")
    p.mostrar_vista("cambios")
    rv.mensaje.get_buffer().set_text("")
    rv.generar_mensaje()
    e.esperar(lambda: "codex falso" in rv._texto_mensaje(), "Codex escribe el mensaje de commit")
    e.verificar(registro().count(f"CUENTA-CODEX {carpeta_codex}") > antes, "con la misma cuenta")
    p.mostrar_vista("terminales")
    p._menu_agente(p.boton_agente)  # ahora el proyecto es de Codex: ofrece abrir Claude una vez
    e.bombear(0.2)
    otro = next(i for i in p.menu_agente.get_children() if (i.get_label() or "").startswith("Abrir Claude al lado"))
    p.menu_agente.popdown()
    n = len(p.paneles)
    otro.activate()
    e.esperar(lambda: len(p.paneles) > n and p.paneles[-1].pid, "«Abrir Claude al lado, solo esta vez»")
    claude_al_lado = p.paneles[-1]
    e.verificar(
        claude_al_lado.cuenta is None
        and not any(v.startswith("CLAUDE_CONFIG_DIR=" + carpeta_personal) for v in entorno_de(claude_al_lado.pid)),
        "ese usa la cuenta de siempre de Claude, no la de Codex del proyecto",
    )
    p.elegir_agente("gemini", "casa")
    gm = p.agregar_panel("gemini", "h")
    e.esperar(lambda: gm.pid, "arranca Gemini")
    e.verificar(f"GEMINI_CLI_HOME={carpeta_gemini}" in entorno_de(gm.pid), "Gemini arranca con la carpeta de la suya")
    for x in (cx, claude_al_lado, gm):
        p.cerrar_panel(x)
    p.elegir_agente("claude")
    e.bombear(0.3)

    e.seccion("Un agente que no está instalado")
    original = modulo_proyecto.ruta_agente
    modulo_proyecto.ruta_agente = lambda clave, refrescar=False: None if clave == "codex" else original(clave, refrescar)
    e.respuestas.append(1)  # «Escribirlo en una terminal»
    n = len(e.dialogos)
    antes = len(p.paneles)
    resultado = p.agregar_panel("codex", "h")
    e.esperar(lambda: len(p.paneles) > antes, "abre una terminal")
    e.verificar(resultado is None and any("Codex CLI no está instalado" in t for t in e.dialogos_desde(n)), "ofrece instalarlo")
    terminal = [x for x in p.paneles if x.tipo == "terminal"][-1]
    e.esperar(lambda: "npm install -g @openai/codex" in pantalla(terminal), "deja el comando escrito (sin correrlo)")
    modulo_proyecto.ruta_agente = original


sys.exit(Escenario().correr(pasos))
