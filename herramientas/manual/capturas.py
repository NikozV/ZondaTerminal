#!/usr/bin/env python3
"""Saca las capturas del manual (src/zonda/manual/img/) con una Zonda de demo, aislada e invisible.

- Corre en Broadway (GTK dibuja fuera de la pantalla): no aparece ninguna ventana ni te roba el foco.
- Usa una carpeta personal de mentira, con proyectos, un vault y un Claude de demo: nada tuyo sale en las fotos,
  y tu Zonda, tus proyectos y tu configuración no se tocan. Las notificaciones del escritorio quedan apagadas.

Uso (desde la raíz del repo):  .venv/bin/python herramientas/manual/capturas.py
Las del manual en inglés (img/en/, con el mundo de Ana en inglés):  ZONDA_IDIOMA=en .venv/bin/python …/capturas.py
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

from mundo_ingles import INGLES, demo, nota, traducir_vault

AQUI = Path(__file__).resolve().parent
REPO = AQUI.parent.parent
DESTINO = REPO / "src" / "zonda" / "manual" / "img"
if INGLES:
    DESTINO /= "en"
if os.environ.get("ZONDA_CAPTURAS"):  # a otra carpeta y sin rehacer el PDF: para mirar la app
    DESTINO = Path(os.environ["ZONDA_CAPTURAS"]).resolve()
ANA = {
    "GIT_AUTHOR_NAME": "Ana Prueba",
    "GIT_AUTHOR_EMAIL": "ana@ejemplo.test",
    "GIT_COMMITTER_NAME": "Ana Prueba",
    "GIT_COMMITTER_EMAIL": "ana@ejemplo.test",
}
ANA = {clave: demo(valor) for clave, valor in ANA.items()}
IDS = {
    "web-claude": "a1a1a1a1a1a1",
    "web-terminal": "a2a2a2a2a2a2",
    "api-claude": "b1b1b1b1b1b1",
    "api-terminal": "b2b2b2b2b2b2",
    "landing-claude": "c1c1c1c1c1c1",
    "movil-claude": "d1d1d1d1d1d1",
    "blog-claude": "e1e1e1e1e1e1",
}


# ------------------------------------------------------------------ el mundo de demo
class Repo:
    def __init__(self, ruta, casa):
        self.ruta, self.casa, self.dia = Path(demo(str(ruta))), casa, 0
        self.ruta.mkdir(parents=True)
        self.git("init", "-q", "-b", "main")

    def git(self, *args):
        entorno = dict(os.environ, HOME=str(self.casa), **ANA)
        fecha = f"2026-11-{10 + self.dia:02d}T10:{self.dia:02d}:00"
        entorno.update(GIT_AUTHOR_DATE=fecha, GIT_COMMITTER_DATE=fecha)
        return subprocess.run(
            ["git", *map(demo, args)], cwd=self.ruta, env=entorno, check=True, capture_output=True, text=True
        ).stdout

    def escribir(self, archivos):
        for rel, texto in archivos.items():
            p = self.ruta / demo(rel)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(demo(texto))

    def commit(self, mensaje, archivos):
        self.escribir(archivos)
        self.dia += 1
        self.git("add", "-A")
        self.git("commit", "-q", "-m", mensaje)


CARRITO = """import { Producto } from "./Producto";

export function Carrito({ items }: { items: Producto[] }) {
  const subtotal = items.reduce((suma, p) => suma + p.precio * p.cantidad, 0);
  const envio = subtotal > 50000 ? 0 : 2500;
  return (
    <section className="carrito">
      {items.map((p) => <Producto key={p.id} {...p} />)}
      <p>Subtotal: {subtotal}</p>
      <p>Envío: {envio}</p>
      <strong>Total: {subtotal + envio}</strong>
    </section>
  );
}
"""


def armar_mundo(base):
    casa = base / "ana"  # la usuaria de demo
    (casa / ".config" / "gtk-3.0").mkdir(parents=True)
    (casa / ".config" / "gtk-3.0" / "settings.ini").write_text(
        "[Settings]\ngtk-theme-name=Yaru-blue-dark\ngtk-icon-theme-name=Yaru\n"
        "gtk-font-name=Ubuntu Sans 11\ngtk-application-prefer-dark-theme=1\ngtk-xft-dpi=98304\n"
    )
    (casa / ".config" / "terminator").mkdir(parents=True)
    demo_comandos = [
        ("VPN", "nmcli connection up oficina"),
        ("deploy/pull", "ssh tienda 'cd app && git pull'"),
        ("deploy/build", "ssh tienda 'cd app && pnpm run build'"),
        ("deploy/reiniciar", "ssh tienda 'pm2 restart tienda'"),
        ("git/ramas borradas", "git fetch -p && git branch -vv | grep ': gone]'"),
        ("node/instalar", "pnpm install"),
        ("node/dev", "pnpm run dev"),
    ]
    demo_comandos = [(demo(n), demo(c)) for n, c in demo_comandos]
    (casa / ".config" / "terminator" / "config").write_text(
        "[plugins]\n  [[CustomCommandsMenu]]\n"
        + "".join(
            f'    [[[{n}]]]\n      command = "{c}"\n      enabled = True\n      name = {n}\n      name_parse = True\n      position = {i}\n'
            for i, (n, c) in enumerate(demo_comandos)
        )
    )
    (casa / ".bashrc").write_text(
        "PS1='\\[\\e[1;36m\\]\\W\\[\\e[0m\\] \\[\\e[2m\\]›\\[\\e[0m\\] '\nexport PAGER=cat GIT_PAGER=cat\n"
    )
    (casa / ".gitconfig").write_text(
        demo("[user]\n\tname = Ana Prueba\n\temail = ana@ejemplo.test\n[init]\n\tdefaultBranch = main\n")
    )
    proyectos = casa / ("projects" if INGLES else "proyectos")

    web = Repo(proyectos / "tienda-web", casa)
    web.commit(
        "chore: proyecto inicial",
        {
            ".gitignore": "node_modules/\ndist/\n.env\n",
            "package.json": '{\n  "name": "tienda-web",\n  "scripts": { "dev": "vite", "test": "vitest" }\n}\n',
            "README.md": "# Tienda web\n\nLa tienda online: catálogo, carrito y pagos.\n",
            "src/main.tsx": 'import { App } from "./App";\n',
            "src/App.tsx": "export function App() {\n  return <main>Tienda</main>;\n}\n",
            "public/index.html": "<!doctype html><title>Tienda</title>\n",
        },
    )
    web.commit(
        "feat(carrito): carrito con total y envío",
        {
            "src/components/Carrito.tsx": CARRITO,
            "src/components/Producto.tsx": "export type Producto = { id: string; precio: number; cantidad: number };\n",
        },
    )
    web.commit(
        "feat(api): cliente con reintentos",
        {"src/api/cliente.ts": "export async function pedir(url: string) {\n  return fetch(url);\n}\n"},
    )
    base_fix = web.git("rev-parse", "HEAD").strip()
    web.commit("fix(carrito): envío gratis desde $50.000", {"src/components/Carrito.tsx": CARRITO.replace("2500", "3000")})
    web.git("switch", "-q", "-c", "feature/login-google")
    web.commit(
        "feat(login): botón «Entrar con Google»",
        {
            "src/components/Login.tsx": "export function Login() {\n  return <button>Entrar con Google</button>;\n}\n",
            "src/App.tsx": 'import { Login } from "./components/Login";\n\nexport function App() {\n  return <main><Login /></main>;\n}\n',
        },
    )
    web.git("switch", "-q", "-c", "fix/precio-envio", base_fix)
    web.commit("fix(carrito): envío fijo de $2.900", {"src/components/Carrito.tsx": CARRITO.replace("2500", "2900")})
    web.git("switch", "-q", "main")
    web.commit(
        "docs: cómo correr la tienda",
        {"README.md": "# Tienda web\n\nLa tienda online: catálogo, carrito y pagos.\n\n```bash\nnpm install\nnpm run dev\n```\n"},
    )
    web.escribir(
        {
            "src/api/cliente.ts": "export async function pedir(url: string) {\n  return fetch(url, { signal: AbortSignal.timeout(30000) });\n}\n"
        }
    )
    web.git("stash", "push", "-q", "-m", "probar timeout de 30 s")
    web.escribir(
        {  # cambios sin commitear, para la vista Cambios
            "src/components/Carrito.tsx": CARRITO.replace("2500", "3000")
            .replace("  const envio", "  const descuento = cupon ? subtotal * 0.1 : 0;\n  const envio")
            .replace("subtotal + envio", "subtotal - descuento + envio")
            .replace("{ items }: { items: Producto[] }", "{ items, cupon }: { items: Producto[]; cupon?: string }"),
            "src/components/Cupon.tsx": 'export function Cupon() {\n  return <input placeholder="Código de descuento" />;\n}\n',
            "node_modules/react/index.js": "",
            ".env": "API_URL=http://localhost:8000\n",
        }
    )
    tareas = casa / "zonda-tareas"
    worktree = tareas / demo("tienda-web") / "login-google"
    worktree.parent.mkdir(parents=True)
    web.git("worktree", "add", "-q", str(worktree), "feature/login-google")

    api = Repo(proyectos / "tienda-api", casa)
    api.commit(
        "chore: proyecto inicial",
        {
            ".gitignore": ".venv/\n__pycache__/\n.env\n",
            "requirements.txt": "fastapi\nuvicorn\npytest\n",
            "Dockerfile": "FROM python:3.12-slim\nCOPY . /app\nCMD uvicorn app.main:app\n",
            "app/main.py": "from fastapi import FastAPI\n\napp = FastAPI()\n",
            "app/routers/productos.py": "def listar():\n    return []\n",
            "app/routers/pedidos.py": "def crear(pedido):\n    return pedido\n",
            "tests/test_productos.py": "def test_listar():\n    assert True\n",
        },
    )
    api.commit(
        "feat(pedidos): estado del pedido",
        {"app/routers/pedidos.py": "def crear(pedido):\n    pedido['estado'] = 'nuevo'\n    return pedido\n"},
    )
    for nombre in ("landing", "app-movil", "blog"):
        r = Repo(proyectos / nombre, casa)
        r.commit("chore: proyecto inicial", {"README.md": f"# {nombre}\n"})

    carpeta_notas = "notes" if INGLES else "notas"
    shutil.copytree(REPO / "tests" / "datos" / "vault", casa / carpeta_notas)
    traducir_vault(casa / carpeta_notas)

    cfg = casa / ".config" / "zonda"
    cfg.mkdir(parents=True)
    (cfg / "proyectos.json").write_text(
        demo(
            json.dumps(
                {
                    "proyectos": [
                        {
                            "nombre": "tienda-web",
                            "ruta": str(web.ruta),
                            "sesion": "Trabajo",
                            "paneles": ["claude", ""],
                            "color": "#986ee2",
                            "tareas": [
                                {
                                    "nombre": "login-google",
                                    "ruta": str(worktree),
                                    "paneles": ["claude", ""],
                                    "rama": "feature/login-google",
                                    "base": "main",
                                    "worktree": str(worktree),
                                }
                            ],
                        },
                        {
                            "nombre": "tienda-api",
                            "ruta": str(api.ruta),
                            "paneles": ["claude", ""],
                            "color": "#39c5cf",
                            "sesion": "Trabajo",
                        },
                        {
                            "nombre": "landing",
                            "ruta": str(proyectos / "landing"),
                            "paneles": ["claude"],
                            "color": "#f0883e",
                            "sesion": "Trabajo",
                        },
                        {
                            "nombre": "app-movil",
                            "ruta": str(proyectos / demo("app-movil")),
                            "paneles": ["claude"],
                            "color": "#e275ad",
                            "sesion": "Trabajo",
                        },
                        {
                            "nombre": "blog",
                            "ruta": str(proyectos / "blog"),
                            "paneles": ["claude"],
                            "color": "#57e389",
                            "sesion": "Personal",
                        },
                    ]
                },
                indent=2,
            )
        )
    )

    def panel(clave, cmd, inicial=None, cwd=None):
        datos = {"id": IDS[clave], "cmd": cmd}
        if inicial:
            datos["inicial"] = inicial
        if cwd:
            datos["cwd"] = cwd
        return datos

    lado = {"division": "h", "ratio": 0.56}
    (cfg / "sesion.json").write_text(
        demo(
            json.dumps(
                {
                    "version": 1,
                    "seleccionado": "tienda-web",
                    "sesiones": {"orden": ["Trabajo", "Personal"], "actual": "Trabajo", "elegidos": {"Personal": "blog"}},
                    "ventana": {
                        "tema": "brisa",
                        "modo": "oscuro",
                        "ancho": 1440,
                        "alto": 860,
                        "barra": 230,
                        "explorador": {"visible": True, "ancho": 290},
                        "notas": {"vault": str(casa / carpeta_notas)},
                    },
                    "proyectos": {
                        "tienda-web": {
                            "abierto": True,
                            "vista": "terminales",
                            "paneles": [panel("web-claude", "claude"), panel("web-terminal", "", "git log --oneline --graph -7")],
                            "disposicion": {**lado, "a": {"panel": IDS["web-claude"]}, "b": {"panel": IDS["web-terminal"]}},
                        },
                        "tienda-api": {
                            "abierto": True,
                            "vista": "terminales",
                            "paneles": [panel("api-claude", "claude"), panel("api-terminal", "", "ls")],
                            "disposicion": {**lado, "a": {"panel": IDS["api-claude"]}, "b": {"panel": IDS["api-terminal"]}},
                        },
                        "landing": {"abierto": True, "vista": "terminales", "paneles": [panel("landing-claude", "claude")]},
                        "app-movil": {"abierto": True, "vista": "terminales", "paneles": [panel("movil-claude", "claude")]},
                        "blog": {"abierto": True, "vista": "terminales", "paneles": [panel("blog-claude", "claude")]},
                    },
                },
                indent=2,
            )
        )
    )
    # Conversaciones de Claude Code de hoy (de mentira), para la cifra «Hoy US$ …» de arriba
    ahora = datetime.now(UTC).isoformat().replace("+00:00", "Z")
    conversacion = casa / ".claude" / "projects" / "-home-ana-proyectos-tienda-web"
    conversacion.mkdir(parents=True)
    filas = []
    for i, (modelo, salida, leida, escrita) in enumerate(
        [("claude-opus-5-5", 38_000, 2_400_000, 160_000)] * 6 + [("claude-sonnet-5-5", 12_000, 900_000, 40_000)] * 4
    ):
        uso = {
            "input_tokens": 40,
            "output_tokens": salida,
            "cache_read_input_tokens": leida,
            "cache_creation_input_tokens": escrita,
            "cache_creation": {"ephemeral_5m_input_tokens": 0, "ephemeral_1h_input_tokens": escrita},
        }
        filas.append(
            {
                "type": "assistant",
                "requestId": f"r{i}",
                "timestamp": ahora,
                "message": {"id": f"m{i}", "model": modelo, "usage": uso},
            }
        )
    (conversacion / "demo.jsonl").write_text("".join(json.dumps(f) + "\n" for f in filas))
    # Su login de Claude Code (de mentira: lo contesta el Anthropic de mentira de las escenas), para el uso del plan
    vence = int((time.time() + 6 * 3600) * 1000)
    oauth = {"accessToken": "token-de-ana", "refreshToken": "x", "expiresAt": vence, "subscriptionType": "max"}
    (casa / ".claude" / ".credentials.json").write_text(json.dumps({"claudeAiOauth": oauth}))
    return casa, cfg, tareas


def anthropic_de_mentira():
    """Contesta el pedido de /usage con el uso de Ana, en esta PC. Devuelve su dirección."""
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    ahora = datetime.now(UTC)

    def ventana(usado, horas):
        return {"utilization": usado, "resets_at": (ahora + timedelta(hours=horas)).isoformat()}

    respuesta = json.dumps(
        {"five_hour": ventana(34.0, 2.7), "seven_day": ventana(61.0, 50), "seven_day_opus": ventana(18.0, 50)}
    ).encode()

    class Manejador(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            self.send_response(200)
            self.end_headers()
            self.wfile.write(respuesta)

        def log_message(self, *_):
            pass

    servidor = HTTPServer(("127.0.0.1", 0), Manejador)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{servidor.server_port}/api/oauth/usage"


# ------------------------------------------------------------------ las escenas (corren dentro de Broadway)
def escenas():
    sys.path.insert(0, str(REPO / "src"))
    import cairo

    from zonda import config

    config.SCRIPT = REPO / "bin" / "zonda"
    import zonda.ui.proyecto as modulo_proyecto

    modulo_proyecto.avisar = lambda *a, **k: None  # sin notificaciones en tu escritorio
    from zonda import colores
    from zonda.app import Zonda
    from zonda.idioma import tr
    from zonda.ui.gtk import Gdk, GLib, Gtk

    Gdk.Screen.get_default().set_resolution(96.0)  # Broadway no informa la resolución: sin esto WebKit dibuja diminuto
    os.environ["ZONDA_URL_USO"] = anthropic_de_mentira()
    app = Zonda()
    respuestas, manejadores = [], []

    def bombear(segundos=0.3):
        fin = time.time() + segundos
        while time.time() < fin:
            while Gtk.events_pending():
                Gtk.main_iteration()
            time.sleep(0.01)

    def esperar(condicion, que, tope=20):
        fin = time.time() + tope
        while time.time() < fin:
            if condicion():
                return True
            bombear(0.05)
        print(f"  (no pasó a tiempo: {que})", flush=True)
        return False

    def responder():
        for w in Gtk.Window.list_toplevels():
            if w.get_visible() and isinstance(w, Gtk.MessageDialog):
                w.response(respuestas.pop(0) if respuestas else Gtk.ResponseType.OK)
            elif (
                w.get_visible()
                and isinstance(w, Gtk.Dialog)
                and manejadores
                and (w.get_title() or "").startswith(manejadores[0][0])
            ):
                manejadores.pop(0)[1](w)
        return True

    def superficie(ventana):
        # A veces GTK no dibuja nada (la ventana justo se está acomodando): se vuelve a intentar, para no guardar un hueco
        for _ in range(20):
            a = ventana.get_allocation()
            sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, a.width, a.height)
            ventana.draw(cairo.Context(sup))
            sup.flush()
            if any(sup.get_data()):
                return sup
            bombear(0.2)
        raise RuntimeError(f"la ventana «{ventana.get_title()}» no se dibuja")

    def origen(ventana):
        _, x, y = ventana.get_window().get_origin()
        return x, y

    def guardar(sup, nombre, recorte=None):
        if recorte:
            x, y, w, h = (int(v) for v in recorte)
            parte = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
            ctx = cairo.Context(parte)
            ctx.set_source_surface(sup, -x, -y)
            ctx.paint()
            sup = parte
        sup.write_to_png(str(DESTINO / nombre))
        print(f"  ✔ {nombre}", flush=True)

    def foto(nombre, recorte=None, con=()):
        """La ventana principal; `con` son menús (ventanas aparte) que se pintan encima en su lugar."""
        # La pantalla invisible no siempre deja activa la ventana, y lo que está a la vista quedaría como «no visto»
        if app.seleccionado():
            app.seleccionado().visto()
        bombear(0.8)
        sup = superficie(app.win)
        wx, wy = origen(app.win)
        for menu in con:
            arriba = menu.get_toplevel()
            mx, my = origen(arriba)
            ctx = cairo.Context(sup)
            ctx.set_source_surface(superficie(arriba), mx - wx, my - wy)
            ctx.paint()
        guardar(sup, nombre, recorte)

    def grilla(capturas, escala=0.5, borde=16):
        """Cuatro capturas de la ventana en una grilla de 2 × 2, a la mitad de su tamaño."""
        ancho, alto = capturas[0].get_width(), capturas[0].get_height()
        sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(ancho * escala * 2 + borde), int(alto * escala * 2 + borde))
        ctx = cairo.Context(sup)
        for i, captura in enumerate(capturas):
            ctx.save()
            ctx.translate((i % 2) * (ancho * escala + borde), (i // 2) * (alto * escala + borde))
            ctx.scale(escala, escala)
            ctx.set_source_surface(captura, 0, 0)
            ctx.paint()
            ctx.restore()
        return sup

    def foto_ventana(ventana, nombre):
        bombear(0.8)
        guardar(superficie(ventana), nombre)

    def rect(widget, margen=0):
        x, y = widget.translate_coordinates(app.win, 0, 0)
        a = widget.get_allocation()
        return x - margen, y - margen, a.width + 2 * margen, a.height + 2 * margen

    def abrir_carpetas(ex, *nombres):
        """Abre en el árbol del explorador esas carpetas, una dentro de la otra."""
        padre = None
        for nombre in nombres:
            it = ex.modelo.iter_children(padre)
            while it and ex.modelo[it][6] != nombre:
                it = ex.modelo.iter_next(it)
            if not it:
                return
            ex.arbol.expand_row(ex.modelo.get_path(it), False)
            bombear(0.3)
            padre = it

    def evento(clave, nombre, **extra):
        config.EVENTOS.mkdir(parents=True, exist_ok=True)
        datos = {"agente": "claude", "evento": nombre, "session_id": None, "transcript": None, **extra}
        (config.EVENTOS / f"{IDS[clave]}.json").write_text(json.dumps(datos))
        bombear(1.4)

    def proyecto(nombre):
        return next(p for p in app.todos() if p.clave == demo(nombre))

    def pasos():
        web = proyecto("tienda-web")
        esperar(lambda: all(x.pid for x in web.paneles), "arrancan los paneles")
        bombear(3)

        print("— la ventana y los avisos", flush=True)
        evento("api-claude", "UserPromptSubmit")
        evento("api-claude", "Stop")
        evento("landing-claude", "Notification", tipo="permission_prompt", mensaje=demo("Claude quiere correr: npm install"))
        evento("movil-claude", "UserPromptSubmit")
        evento("web-claude", "Stop")
        evento("blog-claude", "UserPromptSubmit")
        evento("blog-claude", "Stop")  # en la otra sesión: se ve abajo, «Personal ● 1»
        abrir_carpetas(app.explorador, "src", "components")
        foto("ventana.png")
        x, y, w, h = rect(app.lista)
        foto("avisos.png", (x, y, w, min(h, 520)))
        app.bandeja.alternar()
        bombear(0.8)
        desde = app.bandeja.boton.translate_coordinates(app.win, 0, 0)
        g = app.bandeja.pop.get_allocation()
        foto("bandeja.png", recorte=(0, 0, desde[0] + g.width, desde[1] + g.height + 40))
        app.bandeja.pop.popdown()
        bombear(0.4)

        print("— los buscadores", flush=True)
        buscador = app.abrir_buscador()
        esperar(lambda: not buscador.leyendo, "lee los archivos")
        buscador.entrada.set_text("car")
        bombear(0.6)
        foto_ventana(buscador.win, "buscador.png")
        buscador.cerrar()
        app.buscar_texto(demo("cupon"))
        esperar(lambda: app.busqueda.total and not app.busqueda.en_curso, "busca el texto")
        bombear(0.6)
        foto_ventana(app.busqueda.win, "busqueda.png")
        app.busqueda.cerrar()
        bombear(0.4)

        landing = proyecto("landing")
        app.lista.select_row(landing.fila)
        bombear(1)
        panel = landing.paneles[0]
        x, y, w, _h = rect(panel.caja)
        foto("aviso-panel.png", (x, y, min(w, 760), 250))
        app.lista.select_row(web.fila)
        bombear(1)

        print("— dialogos", flush=True)

        def agregar(d):
            foto_ventana(d, "agregar-proyecto.png")
            d.response(Gtk.ResponseType.CANCEL)

        manejadores.append((tr("Agregar proyecto"), agregar))
        app.dialogo_agregar()

        def tarea(d):
            nombre = next(w for w in _todos(d) if isinstance(w, Gtk.Entry) and w.get_placeholder_text() == tr("login-con-google"))
            nombre.set_text(demo("pago-con-qr"))
            vistas = [w for w in _todos(d) if isinstance(w, Gtk.TextView)]
            vistas[0].get_buffer().set_text(demo("Agrega el pago con QR en el checkout, con su prueba."))
            foto_ventana(d, "nueva-tarea.png")
            d.response(Gtk.ResponseType.CANCEL)

        manejadores.append((tr("Nueva tarea en {nombre}", nombre=""), tarea))
        app.dialogo_nueva_tarea(web)

        print("— tareas", flush=True)
        t = web.tareas[0]
        app.lista.select_row(t.fila)
        esperar(lambda: t.abierto and all(x.pid for x in t.paneles), "abre la tarea")
        bombear(2.5)
        foto("tarea.png")
        app.lista.select_row(web.fila)
        bombear(1)

        print("— cambios", flush=True)
        app.boton_explorador.set_active(False)  # Cambios con sus tres columnas: el explorador ocuparía su lugar
        web.mostrar_vista("cambios")
        esperar(lambda: web.revisor, "se abre Cambios")
        rv = web.revisor
        esperar(lambda: rv.firma is not None, "lee los cambios")
        fila = next(f for f in rv.lista.get_children() if f.archivo["ruta"].endswith(demo("Carrito.tsx")))
        rv.lista.select_row(fila)
        bombear(0.5)
        web.comentarios.append(
            {
                "archivo": demo("src/components/Carrito.tsx"),
                "nuevos": [5],
                "viejos": [],
                "codigo": [demo("  const descuento = cupon ? subtotal * 0.1 : 0;")],
                "texto": demo("El 10 % tendría que salir de la configuración, no estar fijo."),
            }
        )
        rv.refrescar_comentarios()
        rv.marcar_comentadas()
        rv.mensaje.get_buffer().set_text(demo("feat(carrito): cupones de descuento"))
        esperar(lambda: rv.panel_git.renglones, "se dibuja el historial")
        foto("cambios.png")
        x, y, w, h = rect(rv.panel_git.caja)
        vista = rv.panel_git.vista  # hasta el último commit, sin el espacio vacío de abajo
        area = vista.get_background_area(Gtk.TreePath(len(rv.panel_git.modelo) - 1), None)
        _, fondo = vista.convert_bin_window_to_widget_coords(area.x, area.y + area.height)
        _, abajo = vista.translate_coordinates(app.win, 0, fondo)
        foto("historial.png", (x, y, w, min(h, abajo - y + 14)))

        print("— conflicto", flush=True)
        web.comentarios.clear()
        rv.refrescar_comentarios()
        rv.mensaje.get_buffer().set_text("")

        def guardados():
            return subprocess.run(["git", "stash", "list"], cwd=web.ruta, capture_output=True, text=True).stdout.count("\n")

        antes = guardados()
        subprocess.run(["git", "stash", "push", "-q", "-u", "-m", demo("para la foto")], cwd=web.ruta)
        respuestas.extend([Gtk.ResponseType.OK, 1])
        web.acciones.fusionar_rama(demo("fix/precio-envio"))
        esperar(lambda: rv.aviso_conflicto.get_visible(), "aparece el aviso de conflicto")
        fila = next((f for f in rv.lista.get_children() if f.archivo["ruta"].endswith(demo("Carrito.tsx"))), None)
        if fila:
            rv.lista.select_row(fila)
        bombear(0.8)
        foto("conflicto.png")
        subprocess.run(["git", "merge", "--abort"], cwd=web.ruta)
        if guardados() > antes:
            subprocess.run(["git", "stash", "pop", "-q"], cwd=web.ruta)
        rv.actualizar()
        web.mostrar_vista("terminales")

        print("— explorador", flush=True)
        app.boton_explorador.set_active(True)
        ex = app.explorador
        ex.actualizar()
        bombear(1)
        abrir_carpetas(ex, "src", "components")
        foto("explorador-archivos.png", rect(ex.caja))
        web.abrir_archivo(os.path.join(web.ruta, "src", "components", demo("Carrito.tsx")))
        bombear(2)
        foto("visor.png")
        web.visor.cerrar()
        bombear(0.5)

        print("— un commit y «Explícame»", flush=True)
        web.mostrar_commit("feature/login-google")
        bombear(1)
        foto("commit.png")
        v = web.acciones.explicar(ref="feature/login-google")
        esperar(lambda: v.salida, "responde el agente")
        foto_ventana(v.d, "explicacion.png")
        v.d.destroy()
        web.mostrar_vista("terminales")

        print("— el vault", flush=True)
        n = app.notas
        n.poner_modo("completo")
        esperar(lambda: n.boveda and getattr(n.boveda, "i", None) and n.filas and not n.escaneando, "lee el vault")
        antes = getattr(n, "cargas", 0)
        n.abrir(nota("proyectos/alfa/alfa.md"))
        esperar(lambda: getattr(n, "cargas", 0) > antes, "dibuja la nota")
        bombear(1.5)
        foto("vault.png")
        app.explorador.poner_visible(False)
        n.poner_modo("costado")
        antes = getattr(n, "cargas", 0)
        n.abrir(nota("Inicio.md"))
        esperar(lambda: getattr(n, "cargas", 0) > antes, "dibuja la nota")
        bombear(1.5)
        foto("vault-costado.png")
        n.poner_modo("oculto")
        app.explorador.poner_visible(True)

        print("— notas adhesivas", flush=True)
        app.boton_explorador.set_active(False)
        tablero = app.adhesivas.tablero
        manana = (datetime.now() + timedelta(days=1)).replace(hour=9, minute=0)
        for texto, color, de, cuando in (
            ("Renovar el dominio\nPedir la VPN nueva", "verde", None, None),
            ("Cupones: probar con uno vencido antes de subir", "rosa", "tienda-web", manana),
            ("Avisarle a Marta que ya está el pago con QR", "amarillo", "tienda-web", datetime.now() - timedelta(minutes=5)),
        ):
            papel = tablero.crear(de and demo(de))
            papel.texto, papel.color, papel.cuando, papel.avisada = demo(texto), color, cuando, True
        app.adhesivas.alternar()
        bombear(1.5)
        foto("adhesivas.png")
        tablero.notas.clear()
        app.adhesivas.alternar()
        app.adhesivas.rehacer()
        app.boton_explorador.set_active(True)
        bombear(0.5)

        print("— temas y modo", flush=True)
        capturas = []
        for tema, modo in (("brisa", "oscuro"), ("rustico", "oscuro"), ("brisa", "claro"), ("rustico", "claro")):
            if colores.MODO["actual"] != modo:
                app.alternar_modo()
            app.aplicar_tema(tema)
            bombear(1.5)
            capturas.append(superficie(app.win))
        guardar(grilla(capturas), "temas.png")
        capturas = []
        for tema, modo in (("solaris", "claro"), ("fosforo", "oscuro"), ("ambar", "oscuro"), ("turbo", "oscuro")):
            if colores.MODO["actual"] != modo:
                app.alternar_modo()
            app.aplicar_tema(tema)
            bombear(1.5)
            capturas.append(superficie(app.win))
        if colores.MODO["actual"] != "oscuro":
            app.alternar_modo()
        app.aplicar_tema("brisa")
        guardar(grilla(capturas), "temas-retro.png")

        print("— los proyectos arriba", flush=True)
        app.lista.select_row(web.fila)
        app.poner_opcion("proyectos_arriba", True)
        bombear(1.5)
        foto("proyectos-arriba.png")
        app.poner_opcion("proyectos_arriba", False)
        bombear(0.5)

        print("— ajustes", flush=True)
        ajustes = app.abrir_ajustes()
        bombear(1.0)
        foto_ventana(ajustes.win, "ajustes.png")
        # Dos cuentas de Ana, para que se vea cómo quedan (y se borran: las demás fotos no las usan)
        from zonda import cuentas

        cuentas.guardar(
            [
                cuentas.armar(demo("Claude - Trabajo"), "claude", "~/.claude", "trabajo"),
                cuentas.armar("Claude - Personal", "claude", "~/.claude-personal", "personal"),
            ]
        )
        ajustes.ir("agentes")
        ajustes.llenar_cuentas()
        bombear(0.6)
        foto_ventana(ajustes.win, "ajustes-agentes.png")
        cuentas.ARCHIVO.unlink()
        ajustes.cerrar()
        bombear(0.5)

        print("— acerca de", flush=True)
        acerca = app.acerca_de()
        esperar(lambda: tr("buscando…") not in acerca.texto(), "las versiones de los agentes", 15)
        foto_ventana(acerca.d, "acerca.png")
        acerca.d.destroy()

        print("— sesiones", flush=True)
        globo = app.barra_sesiones.abrir_menu()
        bombear(0.8)
        x, y = globo.translate_coordinates(app.win, 0, 0)
        alto = app.win.get_allocated_height()
        derecha = max(x + globo.get_allocated_width(), app.division.get_position()) + 60
        arriba = max(0, y - 20)
        foto("sesiones.png", recorte=(0, arriba, derecha, alto - arriba))
        globo.popdown()
        bombear(0.5)

        print("— el uso del plan de Claude", flush=True)
        plan = app.uso_plan
        esperar(lambda: plan.boton.get_visible() and plan.datos.get(None, {}).get("ventanas"), "el uso del plan")
        plan.boton.set_active(True)
        bombear(0.8)
        pop = plan.boton.get_popover()
        x, y = pop.translate_coordinates(app.win, 0, 0)
        a = pop.get_allocation()
        bx, _ = plan.boton.translate_coordinates(app.win, 0, 0)
        izquierda = max(0, min(x, bx) - 20)
        foto("uso-plan.png", recorte=(izquierda, 0, max(x + a.width, bx + 200) - izquierda + 20, y + a.height + 20))
        plan.boton.set_active(False)

        print("— lo de hoy en Claude Code (con una clave de API)", flush=True)
        plan.con_plan = []  # como si Ana usara una clave de API: sin plan, vuelve «Hoy US$»
        plan.opcion_cambiada()
        app.costo.tapar(False)
        esperar(lambda: app.costo.boton.get_visible(), "la cifra de hoy")
        app.costo.boton.set_active(True)
        bombear(0.8)
        pop = app.costo.boton.get_popover()
        x, y = pop.translate_coordinates(app.win, 0, 0)
        a = pop.get_allocation()
        bx, _ = app.costo.boton.translate_coordinates(app.win, 0, 0)
        izquierda = max(0, min(x, bx) - 20)
        foto("costo-hoy.png", recorte=(izquierda, 0, max(x + a.width, bx + 200) - izquierda + 20, y + a.height + 20))
        app.costo.boton.set_active(False)

        print("— actualizaciones", flush=True)
        from zonda import __version__, actualizar

        actualizar.instalada = lambda: True  # la demo corre desde el repo: se muestra la barra de la Zonda instalada
        mayor, menor, _ = actualizar.tupla(__version__)
        app.actualizaciones.ofrecer(f"{mayor}.{menor + 1}.0")
        foto("actualizacion.png", recorte=(0, 0, app.win.get_allocated_width(), 150))
        app.actualizaciones.barra.hide()

        print("— novedades después de actualizar", flush=True)
        from zonda import novedades
        from zonda.config import escribir_json
        from zonda.ui import novedades as ui_novedades

        actual = novedades.tupla(__version__)
        previas = [s.version for s in novedades.leer_fuente() if s.version and novedades.tupla(s.version) < actual]
        escribir_json(novedades.VISTAS, {"version": previas[0]})  # como si la última vez Ana hubiera abierto la anterior
        v = ui_novedades.al_abrir(app, False)
        foto_ventana(v.d, "novedades.png")
        v.d.destroy()

        print("— comandos personalizados", flush=True)
        v = app.editar_comandos()
        v.vista.get_selection().select_path("1")
        bombear(0.5)
        foto_ventana(v.d, "comandos.png")
        v.d.destroy()

        print("— pedidos guardados", flush=True)
        v = app.editar_pedidos()
        v.vista.get_selection().select_path("0")
        foto_ventana(v.d, "pedidos.png")
        v.d.destroy()

        print("— pull request", flush=True)
        from zonda import pull_request
        from zonda.ui.pull_request import Dialogo

        datos = {  # armados: con un remoto en el repo de Ana, Zonda saldría a internet a consultarlo
            "remoto": "origin",
            "sitio": pull_request.Sitio("github", "GitHub", demo("https://github.com/ana/tienda")),
            "commits": [
                (demo("feat: entrar con Google"), ""),
                (demo("test: el login con una cuenta nueva"), ""),
                (demo("docs: cómo probarlo"), ""),
            ],
            "base_subida": True,
        }
        dialogo = Dialogo(app, t, datos, 0)
        dialogo.d.show_all()
        foto_ventana(dialogo.d, "pull-request.png")
        dialogo.d.destroy()

    def _todos(w):
        out = [w]
        if isinstance(w, Gtk.Container):
            for h in w.get_children():
                out += _todos(h)
        return out

    def empezar():
        try:
            pasos()
        except Exception:
            import traceback

            traceback.print_exc()
        finally:
            app.salir()
        return False

    app.connect("activate", lambda *_: (GLib.timeout_add(150, responder), GLib.timeout_add(1500, empezar)))
    app.run([sys.argv[0]])


# ------------------------------------------------------------------ armar, lanzar Broadway y sacar las fotos
def main():
    if sys.argv[1:2] == ["--escenas"]:
        from pantalla import correr_y_terminar

        return correr_y_terminar(escenas)
    if not shutil.which("broadwayd"):
        sys.exit("Hace falta broadwayd (viene con GTK 3: paquete libgtk-3-bin).")
    base = Path(tempfile.mkdtemp(prefix="zonda-manual-"))
    try:
        casa, cfg, tareas = armar_mundo(base)
        DESTINO.mkdir(parents=True, exist_ok=True)
        pantalla = f":{40 + os.getpid() % 50}"
        broadway = subprocess.Popen(["broadwayd", pantalla], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(1)
        entorno = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY", "GTK_USE_PORTAL")}
        entorno.update(
            GDK_BACKEND="broadway",
            GSETTINGS_BACKEND="memory",  # lo que GTK guarda queda en memoria, no en el dconf de quien saca las fotos
            BROADWAY_DISPLAY=pantalla,
            HOME=str(casa),
            NO_AT_BRIDGE="1",
            XDG_CONFIG_HOME=str(casa / ".config"),
            XDG_CACHE_HOME=str(casa / ".cache"),
            XDG_DATA_HOME=str(casa / ".local/share"),
            ZONDA_DIR=str(cfg),
            ZONDA_IDIOMA=os.environ.get("ZONDA_IDIOMA", "es"),
            CLAUDE_CONFIG_DIR=str(casa / ".claude"),
            ZONDA_TAREAS=str(tareas),
            ZONDA_BROADWAYD_PID=str(broadway.pid),  # la app lo cierra antes de irse: ver pantalla.py
            PATH=f"{AQUI / 'agentes'}:/usr/local/bin:/usr/bin:/bin",
        )
        try:
            subprocess.run([sys.executable, str(Path(__file__).resolve()), "--escenas"], env=entorno, timeout=600, check=False)
        finally:
            broadway.terminate()
    finally:
        shutil.rmtree(base, ignore_errors=True)
    if os.environ.get("ZONDA_CAPTURAS"):
        return
    print(f"\nCapturas en {DESTINO.relative_to(REPO)}. Ahora, el PDF del manual:", flush=True)
    subprocess.run([sys.executable, str(AQUI / "pdf.py"), "en" if INGLES else "es"], check=False)


if __name__ == "__main__":
    main()
