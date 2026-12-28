"""El uso del plan de Claude y de Codex: arriba, la sesión de 5 horas de la cuenta del proyecto elegido; en el globo,
cada período de cada cuenta. Anthropic es un servidor de mentira en esta misma PC: nunca se consulta tu cuenta. Lo de
Codex sale de una conversación de mentira, en una carpeta temporal."""

import json
import os
import sys
import threading
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import REPO, Escenario  # noqa: E402

from zonda import cuentas  # noqa: E402
from zonda.config import DIR, OPCIONES  # noqa: E402
from zonda.ui.ajustes import VentanaAjustes  # noqa: E402
from zonda.ui.gtk import Gtk  # noqa: E402

AHORA = datetime.now(UTC)


def ventana(usado, horas):
    return {"utilization": usado, "resets_at": (AHORA + timedelta(hours=horas)).isoformat()}


RESPUESTAS = {
    "token-trabajo": {
        "five_hour": ventana(57.0, 4.4),
        "seven_day": ventana(23.0, 72),
        "seven_day_opus": ventana(9.0, 72),
        "seven_day_oauth_apps": None,
    },
    "token-personal": {"five_hour": ventana(12.0, 1), "seven_day": ventana(40.0, 100)},
}
PEDIDOS = []
VENCIDOS = set()


class Anthropic(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        token = (self.headers.get("authorization") or "").removeprefix("Bearer ")
        PEDIDOS.append((self.path, token, self.headers.get("anthropic-beta")))
        if token in VENCIDOS or token not in RESPUESTAS:
            self.send_response(401)
            self.end_headers()
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(RESPUESTAS[token]).encode())

    def log_message(self, *_):
        pass


servidor = HTTPServer(("127.0.0.1", 0), Anthropic)
threading.Thread(target=servidor.serve_forever, daemon=True).start()
os.environ["ZONDA_URL_USO"] = f"http://127.0.0.1:{servidor.server_port}/api/oauth/usage"


def foto(app, nombre):
    import cairo

    while Gtk.events_pending():
        Gtk.main_iteration()
    sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, app.win.get_allocated_width(), app.win.get_allocated_height())
    app.win.draw(cairo.Context(sup))
    sup.write_to_png(str(REPO / "tests" / "salida" / nombre))


def pasos(e):
    app = e.app
    plan = app.uso_plan

    def textos():
        return [w.get_text() for w in e.widgets(plan.detalle, Gtk.Label)]

    def proyecto(nombre):
        return next(p for p in app.proyectos if p.nombre == nombre)

    e.seccion("Arriba, la sesión de 5 horas")
    e.esperar(lambda: plan.datos.get(None, {}).get("ventanas"), "llega el uso de la cuenta de siempre")
    e.verificar(plan.boton.get_visible(), "se ve arriba")
    e.verificar(not app.costo.boton.get_visible() and app.costo.tapado, "en lugar de «Hoy US$»")
    e.verificar(plan.etiqueta.get_text() == "57 %" and plan.titulo.get_text().endswith("Sesión"), "dice «Sesión 57 %»")
    e.verificar(0.1 < (plan.medidor.pasado or 0) < 0.2, "la rayita: pasó poco más de media hora de 5 h", plan.medidor.pasado)
    ayuda = plan.boton.get_tooltip_text() or ""
    e.verificar("Sesión actual: 57 % usado." in ayuda and "Se reinicia" in ayuda, "al pasar el mouse, cuándo se reinicia", ayuda)
    pedidos = [(ruta, token, beta) for ruta, token, beta in PEDIDOS]
    e.verificar(
        {t for _r, t, _b in pedidos} == {"token-trabajo", "token-personal"}, "pregunta por cada cuenta con su login", pedidos
    )
    e.verificar(all(r == "/api/oauth/usage" and b == "oauth-2025-04-20" for r, _t, b in pedidos), "como lo hace /usage")

    e.seccion("Cada proyecto, su cuenta")
    app.lista.select_row(proyecto("personal").fila)
    e.bombear(0.2)
    e.verificar(plan.etiqueta.get_text() == "12 %", "el proyecto de la cuenta personal muestra la suya")
    e.verificar((plan.boton.get_tooltip_text() or "").startswith("Claude - Personal:"), "y dice de cuál es")
    app.lista.select_row(proyecto("trabajo").fila)
    e.bombear(0.2)
    e.verificar(plan.etiqueta.get_text() == "57 %", "y el otro, la de siempre")

    e.seccion("Codex: lo que anotó en su última respuesta")
    e.esperar(lambda: plan.datos.get(("codex", None)), "lee el uso de Codex de sus conversaciones")
    e.verificar(plan.titulo.get_text() == "✳ Sesión", "con los dos agentes, arriba dice de cuál es", plan.titulo.get_text())
    app.lista.select_row(proyecto("con-codex").fila)
    e.bombear(0.2)
    e.verificar(plan.etiqueta.get_text() == "9 %", "el proyecto de Codex muestra el de Codex", plan.etiqueta.get_text())
    e.verificar(plan.titulo.get_text() == "◎ Sesión", "con el símbolo de Codex", plan.titulo.get_text())
    e.verificar((plan.boton.get_tooltip_text() or "").startswith("Codex:"), "y lo dice al pasar el mouse")
    proyecto("con-codex").elegir_agente("claude")
    e.bombear(0.2)
    e.verificar(plan.etiqueta.get_text() == "57 %", "si le cambias el agente, pasa al de Claude", plan.etiqueta.get_text())
    proyecto("con-codex").elegir_agente("codex")
    e.bombear(0.2)
    e.verificar(plan.etiqueta.get_text() == "9 %", "y vuelve")
    app.lista.select_row(proyecto("trabajo").fila)
    e.bombear(0.2)

    e.seccion("El detalle")
    plan.boton.set_active(True)
    e.bombear(0.8)
    t = textos()
    e.verificar("Claude Code · Max" in t and "Claude - Personal · Pro" in t, "las dos cuentas de Claude, con su plan", t)
    e.verificar("Codex · ChatGPT Plus" in t, "y la de Codex, con el suyo", t)
    e.verificar("De tu último uso de Codex, hace 3 min" in t, "que dice de cuándo es el dato", t)
    e.verificar(t.count("Sesión actual") == 3 and "Esta semana · Opus" in t, "cada período", t)
    e.verificar({"57 % usado", "23 % usado", "9 % usado", "12 % usado", "40 % usado", "31 % usado"} <= set(t), "con lo usado", t)
    e.verificar(any("/status" in x for x in t), "y de dónde sale el de Codex", t)
    e.verificar(any(x.startswith("Se reinicia el ") and "faltan 3 días" in x for x in t), "y cuándo se reinicia", t)
    e.verificar(any("rayita" in x for x in t), "explica la rayita")
    foto(app, "uso.png")

    e.seccion("Si el login venció")
    VENCIDOS.add("token-personal")
    plan.ultima = 0
    plan.consultar()
    e.esperar(lambda: plan.datos["personal"].get("error") == "vencido", "Anthropic dice que el login venció")
    e.bombear(0.3)
    e.verificar(any("venció" in x for x in textos()), "el globo lo cuenta", textos())
    e.verificar("12 % usado" in textos(), "y deja el último dato")
    plan.boton.set_active(False)

    e.seccion("Al cambiar el agente por defecto")
    app.poner_agente_defecto("codex")
    e.verificar(plan.etiqueta.get_text() == "9 %", "pasa al de Codex", plan.etiqueta.get_text())
    app.poner_agente_defecto("claude")
    e.verificar(plan.etiqueta.get_text() == "57 %", "y vuelve al de Claude", plan.etiqueta.get_text())

    e.seccion("Quitar y agregar una cuenta con Zonda abierta")
    VENCIDOS.clear()
    ajustes = VentanaAjustes(app)
    lista = cuentas.cargar()
    ajustes.guardar_cuentas([])
    e.verificar([i for i, _n, _c in plan.con_plan] == [None], "la quitada deja de consultarse en el momento", plan.con_plan)
    e.esperar(lambda: not plan.buscando and not plan.leyendo, "vuelve a mirar las cuentas")
    PEDIDOS.clear()
    plan.consultar()
    e.esperar(lambda: PEDIDOS and not plan.leyendo, "consulta")
    e.verificar({t for _r, t, _b in PEDIDOS} == {"token-trabajo"}, "y su login ya no se usa", PEDIDOS)
    e.verificar("personal" not in plan.datos, "ni se muestra")
    ajustes.guardar_cuentas(lista)
    e.esperar(lambda: plan.datos.get("personal", {}).get("ventanas"), "al agregarla aparece sin reiniciar")
    ajustes.cerrar()

    e.seccion("Un solo plan, que no es el del agente del proyecto")
    de_claude, datos, plan.con_plan = plan.con_plan, plan.datos, []
    plan._olvidar_quitadas()
    plan._poner_arriba()
    e.verificar(plan.titulo.get_text() == "◎ Sesión", "dice que es de Codex", plan.titulo.get_text())
    e.verificar((plan.boton.get_tooltip_text() or "").startswith("Codex:"), "también al pasar el mouse")
    plan.con_plan, plan.datos = de_claude, datos
    plan._poner_arriba()

    e.seccion("Avisa cuando queda poco")
    registro = Path(os.environ["ZONDA_AVISOS"])

    def avisos_del_plan():
        return [x for x in (registro.read_text().splitlines() if registro.exists() else []) if "usado" in x]

    def consultar():
        antes = len(PEDIDOS)
        plan.consultar()
        e.esperar(lambda: len(PEDIDOS) > antes and not plan.leyendo, "consulta")

    e.verificar(avisos_del_plan() == [], "hasta acá no avisó nada", avisos_del_plan())
    de_antes = RESPUESTAS["token-trabajo"]
    RESPUESTAS["token-trabajo"] = {**de_antes, "five_hour": ventana(82.0, 4.4)}
    consultar()
    consultar()
    e.verificar(len(avisos_del_plan()) == 1, "al pasar el 80 %, una sola vez", avisos_del_plan())
    e.verificar("Claude Code | Sesión actual: 82 % usado. Se reinicia" in avisos_del_plan()[0], "dice qué cuenta y cuándo vuelve")
    app.poner_opcion("avisar_plan", False)
    RESPUESTAS["token-trabajo"] = {**de_antes, "five_hour": ventana(96.0, 4.4)}
    consultar()
    e.verificar(len(avisos_del_plan()) == 1, "apagado en Ajustes, no avisa")
    app.poner_opcion("avisar_plan", True)
    consultar()
    e.verificar(len(avisos_del_plan()) == 2 and "96 %" in avisos_del_plan()[1], "y al pasar el 95 %, otra", avisos_del_plan())
    RESPUESTAS["token-trabajo"] = de_antes
    consultar()

    e.seccion("Se oculta desde ☰ → Ajustes")
    app.poner_opcion("costo_hoy", False)
    e.verificar(not plan.boton.get_visible() and not app.costo.boton.get_visible(), "no se ve nada arriba")
    app.poner_opcion("costo_hoy", True)
    e.verificar(plan.boton.get_visible(), "y vuelve")
    e.verificar(OPCIONES["costo_hoy"], "la opción queda prendida")

    e.seccion("El token no queda en ningún lado")
    registro = (DIR / "zonda.log").read_text() if (DIR / "zonda.log").exists() else ""
    guardado = "".join(p.read_text(errors="replace") for p in Path(DIR).glob("*.json"))
    e.verificar("token-" not in registro and "token-" not in guardado, "ni en el registro ni en lo guardado")


sys.exit(Escenario().correr(pasos))
