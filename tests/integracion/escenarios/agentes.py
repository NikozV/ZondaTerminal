"""Agentes: el de cada proyecto, Gemini (falso) con hooks y título, retomar, mensaje de commit, Claude y «no instalado»."""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402

from zonda import config  # noqa: E402
from zonda.ui import panel as modulo_panel  # noqa: E402
from zonda.ui import proyecto as modulo_proyecto
from zonda.ui.gtk import Gtk, Vte  # noqa: E402
from zonda.ui.tema import vestir_boton  # noqa: E402

REPO = sys.argv[1]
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
        {"Claude Code", "Codex CLI", "Gemini CLI"} <= {x.split("   ")[0] for x in items}, "el menú ofrece los tres", items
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
    gm.term.feed_child(b"PERMISO para tocar\r")
    e.esperar(lambda: gm.estado == "atencion", "pide permiso")
    e.verificar("necesita tu permiso" in p.lbl_estado.get_text(), "la fila del proyecto lo avisa", p.lbl_estado.get_text())
    avisos = open(os.environ["ZONDA_AVISOS"], encoding="utf-8").read() if os.path.exists(os.environ["ZONDA_AVISOS"]) else ""
    e.verificar(
        "demo | Gemini necesita tu permiso" in avisos, "el aviso del escritorio queda en las pruebas, no en el tuyo", avisos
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
