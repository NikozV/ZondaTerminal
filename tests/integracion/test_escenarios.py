"""Escenarios de interfaz: abren Zonda de verdad, cada uno en su proceso.

Cada uno usa una carpeta de datos temporal, repos y un vault de ejemplo, y agentes falsos (tests/integracion/falsos)
en el PATH: nunca toca tu configuración, tus proyectos ni tus cuentas. Los avisos del escritorio también son falsos.

Si está broadwayd (viene con GTK 3), cada escenario corre en una pantalla invisible propia: no se te abren ventanas
mientras trabajas. Con ZONDA_PRUEBAS_VISIBLES=1 corren en tu pantalla, para mirarlos.
"""

import contextlib
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta

import pytest

from conftest import DATOS, REPO, RepoDePrueba
from zonda.plataforma import BANDERA_SHELL

AQUI = REPO / "tests" / "integracion"
INVISIBLES = bool(shutil.which("broadwayd")) and os.environ.get("ZONDA_PRUEBAS_VISIBLES") != "1"
EN_MAC = sys.platform == "darwin"  # ahí no hay pantalla invisible: corren solo si las pides con ZONDA_PRUEBAS_VISIBLES=1
HAY_PANTALLA = INVISIBLES or bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
HAY_PANTALLA = HAY_PANTALLA or (EN_MAC and os.environ.get("ZONDA_PRUEBAS_VISIBLES") == "1")
pytestmark = [
    pytest.mark.gui,
    pytest.mark.skipif(not HAY_PANTALLA, reason="hace falta una pantalla, o broadwayd (paquete libgtk-3-bin)"),
]


@contextlib.contextmanager
def pantalla_invisible():
    """Un broadwayd para un solo escenario: la app corre de verdad pero no aparece en tu pantalla.
    broadwayd se cae (SIGABRT, y Ubuntu muestra «error interno») cuando una app se desconecta: por eso hay uno por
    escenario, y el escenario lo cierra con SIGKILL antes de irse (ZONDA_BROADWAYD_PID, ver apoyo.py)."""
    for n in range(70, 99):
        proceso = subprocess.Popen(["broadwayd", f":{n}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.4)
        if proceso.poll() is None:  # si salió enseguida, ese número estaba ocupado
            break
    else:
        pytest.fail("no se pudo abrir una pantalla invisible (broadwayd)")
    try:
        yield {
            "GDK_BACKEND": "broadway",
            "BROADWAY_DISPLAY": f":{n}",
            "NO_AT_BRIDGE": "1",
            "ZONDA_BROADWAYD_PID": str(proceso.pid),
        }
    finally:
        proceso.terminate()
        with contextlib.suppress(subprocess.TimeoutExpired):
            proceso.wait(5)


def configurar(tmp_path, proyectos, **ventana):
    cfg = tmp_path / "cfg"
    cfg.mkdir()
    (cfg / "proyectos.json").write_text(json.dumps({"proyectos": proyectos}))
    (cfg / "sesion.json").write_text(
        json.dumps(
            {
                "version": 1,
                "ventana": {"ancho": 1300, "alto": 820, **ventana},
                "seleccionado": proyectos[0]["nombre"] if proyectos else None,
            }
        )
    )


def exigir_agentes_falsos(entorno):
    """Que en las terminales de la prueba cada agente sea el falso. Uno de verdad trabajaría con tu cuenta y tus archivos."""
    nombres = [f.name for f in (AQUI / "falsos").iterdir()]
    guion = "; ".join(f'printf "\\n@%s\\n" "$(command -v {n})"' for n in nombres)
    shell = entorno.get("SHELL") or "/bin/bash"
    r = subprocess.run([shell, BANDERA_SHELL, guion], env=entorno, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    hallados = [linea[1:] for linea in r.stdout.splitlines() if linea.startswith("@")]
    assert hallados == [str(AQUI / "falsos" / n) for n in nombres], f"en la terminal no son los falsos: {hallados}"


def correr(escenario, tmp_path, *args):
    salida_dir = REPO / "tests" / "salida"
    salida_dir.mkdir(exist_ok=True)
    entorno = dict(
        {k: v for k, v in os.environ.items() if k != "GTK_USE_PORTAL"},  # con el portal, el diálogo saldría en tu pantalla
        GSETTINGS_BACKEND="memory",  # lo que GTK guarda (el diálogo de archivos) queda en memoria, no en tu dconf
        ZONDA_DIR=str(tmp_path / "cfg"),
        ZONDA_TAREAS=str(tmp_path / "tareas"),
        XDG_CACHE_HOME=str(tmp_path / "cache"),
        FAKE_OUT=str(tmp_path / "falso.log"),
        ZONDA_AVISOS=str(tmp_path / "avisos.log"),  # los avisos del escritorio quedan acá, no en el tuyo
        GEMINI_FAKE_HOME=str(tmp_path / "gemini"),
        OPENCODE_FAKE_HOME=str(tmp_path / "opencode"),
        ZONDA_TERMINATOR=str(DATOS / "terminator.conf"),  # unos comandos de Terminator de ejemplo, nunca los tuyos
        PATH=f"{AQUI / 'falsos'}{os.pathsep}{os.environ['PATH']}",
    )
    if not EN_MAC:
        # Una carpeta personal de mentira: con tu ~/.bashrc, nvm ponía sus programas delante de los agentes falsos
        casa = tmp_path / "casa"
        casa.mkdir(exist_ok=True)
        (casa / ".bashrc").write_text('PS1="\\u@\\h:\\w\\$ "\n')
        (casa / ".gitconfig").write_text("[user]\n\tname = Ana\n\temail = ana@ejemplo.test\n")
        entorno.update(HOME=str(casa), SHELL="/bin/bash")
    exigir_agentes_falsos(entorno)
    with pantalla_invisible() if INVISIBLES else contextlib.nullcontext() as pantalla:
        if pantalla:
            entorno = {k: v for k, v in entorno.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")} | pantalla
        r = subprocess.run(
            [sys.executable, str(AQUI / "escenarios" / escenario), *map(str, args)],
            env=entorno,
            capture_output=True,
            text=True,
            timeout=420,
        )
    ruido = ("Gtk-WARNING", "Gtk-CRITICAL", "Gdk-WARNING", "DeprecationWarning", "get_window_title")
    errores = "\n".join(linea for linea in r.stderr.splitlines() if not any(x in linea for x in ruido))
    (salida_dir / f"{escenario[:-3]}.txt").write_text(r.stdout + "\n" + errores)
    assert r.returncode == 0, (r.stdout + "\n" + errores)[-8000:]


def repo_con_ramas(ruta):
    """main con historia, un remoto, una rama que choca, una con un commit único y otra ya fusionada."""
    r = RepoDePrueba(ruta)
    r.commit("feat: archivo a", **{"a.txt": "linea uno\n"})
    r.commit("feat: archivo b", **{"b.txt": "b\n"})
    subprocess.run(["git", "init", "-q", "--bare", str(ruta) + "-remoto.git"], check=True)
    r.git("remote", "add", "origin", str(ruta) + "-remoto.git")
    r.git("push", "-q", "-u", "origin", "main")
    r.git("switch", "-q", "-c", "feature/x")
    r.commit("feat: x", **{"x.txt": "x\n"})
    r.commit("feat: x dos", **{"x.txt": "x\nx2\n"})
    r.git("switch", "-q", "main")
    r.commit("feat: archivo c", **{"c.txt": "c\n"})
    r.git("branch", "vieja", "main~1")
    r.git("switch", "-q", "-c", "solita")
    r.commit("feat: solita", **{"s.txt": "s\n"})
    r.git("switch", "-q", "-c", "choque", "main")
    r.commit("fix: a distinto", **{"a.txt": "linea de choque\n"})
    r.git("switch", "-q", "main")
    r.commit("fix: a en main", **{"a.txt": "linea de main\n"})
    return r


def test_git(tmp_path):
    r = repo_con_ramas(tmp_path / "repo")
    configurar(
        tmp_path,
        [{"nombre": "repo", "ruta": str(r.ruta), "paneles": [""]}],
        explorador={"visible": False, "ancho": 320},  # el escenario lo abre cuando le toca
    )
    correr("git.py", tmp_path, r.ruta)


def test_barra_angosta(tmp_path):
    r = RepoDePrueba(tmp_path / "repo")
    r.commit("inicio", **{"a.txt": "a\n"})
    configurar(tmp_path, [{"nombre": "tienda", "ruta": str(r.ruta), "paneles": [""]}])
    correr("barra_angosta.py", tmp_path)


def test_leves(tmp_path):
    uno, otros = tmp_path / "uno", tmp_path / "otros"
    uno.mkdir()
    otros.mkdir()
    proyectos = [{"nombre": "uno", "ruta": str(uno), "paneles": ["", ""]}]
    proyectos += [{"nombre": f"p{i:02}", "ruta": str(otros), "paneles": [""]} for i in range(1, 41)]
    configurar(tmp_path, proyectos, ancho=1000, alto=600)
    correr("leves.py", tmp_path, "1")
    (REPO / "tests" / "salida" / "leves.txt").replace(REPO / "tests" / "salida" / "leves-1.txt")  # la segunda vuelta la pisa
    correr("leves.py", tmp_path, "2")


def test_proyectos_a_mano(tmp_path):
    carpetas = [tmp_path / n for n in "abcd"]
    for c in carpetas:
        c.mkdir()
    a, b, c, _ = carpetas
    configurar(tmp_path, [{"nombre": n, "ruta": str(r), "paneles": [""]} for n, r in (("uno", a), ("dos", b), ("tres", c))])
    correr("proyectos_a_mano.py", tmp_path, *carpetas)


@pytest.mark.parametrize("modo", ["entrada", "roto"])
def test_proyectos_rotos(tmp_path, modo):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    buenos = [{"nombre": "uno", "ruta": str(a), "paneles": [""]}, {"nombre": "dos", "ruta": str(b), "paneles": [""]}]
    configurar(tmp_path, buenos)
    cfg = tmp_path / "cfg"
    sesion = json.loads((cfg / "sesion.json").read_text())
    sesion["proyectos"] = {"dos": {"abierto": False, "paneles": [{"cmd": "", "cwd": str(b)}, {"cmd": "", "cwd": str(b)}]}}
    (cfg / "sesion.json").write_text(json.dumps(sesion))
    if modo == "entrada":
        (cfg / "proyectos.json").write_text(json.dumps({"proyectos": [buenos[0], {"nombre": "sin-ruta"}, buenos[1]]}))
    else:
        (cfg / "proyectos.json").write_text('{"proyectos": [{"nombre": "uno", "ruta": ')
    correr("proyectos_rotos.py", tmp_path, modo, a, b)


def test_repo_nuevo(tmp_path):
    r = RepoDePrueba(tmp_path / "repo")  # sin commits
    r.escribir("LEEME.md", "# Hola\n")
    r.escribir("src/app.py", "print('hola')\n")
    configurar(tmp_path, [{"nombre": "nuevo", "ruta": str(r.ruta), "paneles": [""]}])
    correr("repo_nuevo.py", tmp_path, r.ruta)


def test_mejoras(tmp_path):
    r = RepoDePrueba(tmp_path / "repo")
    largo = "".join(f"línea {i}\n" for i in range(80))
    r.commit("inicio", **{f"archivo{i:02}.txt": largo for i in range(1, 61)})
    for i in range(1, 61):  # 60 archivos cambiados: la lista de Cambios no entra en la pantalla
        r.escribir(f"archivo{i:02}.txt", largo.replace("línea", "renglón") if i == 40 else largo + "otra\n")
    r.escribir("instalar.desktop", "[Desktop Entry]\nType=Application\nExec=true\n")
    r.escribir("manual.pdf", "%PDF-1.4\n")
    hook = r.ruta / ".git" / "hooks" / "pre-merge-commit"
    hook.write_text("#!/bin/sh\nsleep 2\n")  # un hook lento: fusionar antes trababa la ventana todo ese rato
    hook.chmod(0o755)
    configurar(tmp_path, [{"nombre": "demo", "ruta": str(r.ruta), "paneles": [""]}], explorador={"visible": False, "ancho": 320})
    correr("mejoras.py", tmp_path, r.ruta)


def test_agentes(tmp_path):
    r = RepoDePrueba(tmp_path / "repo")
    r.commit("inicio", **{"a.txt": "a\n"})
    configurar(tmp_path, [{"nombre": "demo", "ruta": str(r.ruta), "paneles": [""]}])
    correr("agentes.py", tmp_path, r.ruta)


def test_apariencia(tmp_path):
    carpeta = tmp_path / "proyecto"
    carpeta.mkdir()
    configurar(
        tmp_path,
        [{"nombre": "uno", "ruta": str(carpeta), "paneles": [""]}, {"nombre": "dos", "ruta": str(carpeta), "paneles": [""]}],
        tema="rustico",
    )
    correr("apariencia.py", tmp_path)


def test_comandos(tmp_path):
    carpeta = tmp_path / "proyecto"
    carpeta.mkdir()
    configurar(tmp_path, [{"nombre": "uno", "ruta": str(carpeta), "paneles": [""]}])
    correr("comandos.py", tmp_path)


@pytest.mark.skipif(not EN_MAC, reason="en Linux lo hace GTK, por D-Bus")
def test_una_sola_mac(tmp_path):
    configurar(tmp_path, [{"nombre": "uno", "ruta": str(tmp_path), "paneles": [""]}])
    correr("una_sola_mac.py", tmp_path)


def test_avisos_mac(tmp_path):
    otra = {"nombre": "dos", "ruta": str(tmp_path), "paneles": [""], "sesion": "Otra"}
    configurar(tmp_path, [{"nombre": "uno", "ruta": str(tmp_path), "paneles": [""]}, otra])
    correr("avisos_mac.py", tmp_path)


def test_actualizaciones(tmp_path, monkeypatch):
    remoto = RepoDePrueba(tmp_path / "zonda-remoto")  # el «GitHub» de la prueba
    remoto.escribir("instalar.sh", 'echo "instalada $(cat src/zonda/__init__.py)" > "$MARCA"\n')
    remoto.escribir("src/zonda/__init__.py", '__version__ = "99.0.0"\n')
    remoto.commit("chore: versión 99.0.0")
    remoto.git("tag", "-a", "v99.0.0", "-m", "versión 99.0.0")
    marca = tmp_path / "instalada.txt"
    monkeypatch.setenv("ZONDA_REPO_ACTUALIZACIONES", str(remoto.ruta))
    monkeypatch.setenv("ZONDA_ACTUALIZACIONES_SEG", "1")
    monkeypatch.setenv("MARCA", str(marca))
    carpeta = tmp_path / "proyecto"
    carpeta.mkdir()
    configurar(tmp_path, [{"nombre": "uno", "ruta": str(carpeta), "paneles": [""]}])
    correr("actualizaciones.py", tmp_path, marca)


@pytest.mark.skipif(EN_MAC, reason="los paquetes son de Linux")
def test_actualizaciones_con_un_gestor(tmp_path, monkeypatch):
    lista = tmp_path / "apt/dists/estable/main/binary-amd64/Packages"
    lista.parent.mkdir(parents=True)
    lista.write_text("Package: zonda\nVersion: 99.0.0\n")
    monkeypatch.setenv("ZONDA_REPO_APT", (tmp_path / "apt").as_uri())
    monkeypatch.setenv("ZONDA_ACTUALIZACIONES_SEG", "1")
    carpeta = tmp_path / "proyecto"
    carpeta.mkdir()
    configurar(tmp_path, [{"nombre": "uno", "ruta": str(carpeta), "paneles": [""]}])
    correr("actualizaciones_gestor.py", tmp_path)


def test_beta(tmp_path, monkeypatch):
    # La Beta: una copia del paquete con la marca, como la deja instalar.sh --beta
    src = tmp_path / "src"
    shutil.copytree(REPO / "src" / "zonda", src / "zonda", ignore=shutil.ignore_patterns("__pycache__"))
    (src / "zonda" / "CANAL").write_text(f"beta\n{'0' * 40}\n")
    # La estable de mentira, con dos proyectos: uno con una tarea
    web = RepoDePrueba(tmp_path / "web")
    web.commit("inicio", **{"a.txt": "a\n"})
    api = tmp_path / "api"
    api.mkdir()
    estable = tmp_path / "estable"
    estable.mkdir()
    tarea = {"nombre": "login", "ruta": str(tmp_path / "t"), "rama": "login", "base": "main", "worktree": str(tmp_path / "t")}
    proyectos = [
        {"nombre": "web", "ruta": str(web.ruta), "paneles": ["claude"], "tareas": [tarea]},
        {"nombre": "api", "ruta": str(api), "paneles": [""]},
    ]
    (estable / "proyectos.json").write_text(json.dumps({"proyectos": proyectos}))
    # El «GitHub» de la prueba, con develop
    remoto = RepoDePrueba(tmp_path / "zonda-remoto")
    remoto.escribir("src/zonda/__init__.py", '__version__ = "0.1.0"\n')
    remoto.escribir("instalar.sh", 'echo "instalada $*" > "$MARCA"\n')
    remoto.commit("inicio")
    remoto.git("switch", "-q", "-c", "develop")
    remoto.commit("feat: lo nuevo", **{"nuevo.txt": "x\n"})
    marca = tmp_path / "instalada.txt"
    (tmp_path / "cfg").mkdir()  # sin proyectos.json: es la primera vez que abres la Beta
    (tmp_path / "cfg" / "sesion.json").write_text(json.dumps({"version": 1, "ventana": {"ancho": 1300, "alto": 820}}))
    for clave, valor in {
        "ZONDA_SRC": src,
        "ZONDA_ESTABLE_DIR": estable,
        "ZONDA_REPO_ACTUALIZACIONES": remoto.ruta,
        "ZONDA_ACTUALIZACIONES_SEG": 1,
        "MARCA": marca,
    }.items():
        monkeypatch.setenv(clave, str(valor))
    correr("beta.py", tmp_path, marca, remoto.git("rev-parse", "develop"))


def test_sesiones(tmp_path):
    carpetas = []
    for nombre in ("web", "api", "docs", "nuevo"):
        (tmp_path / nombre).mkdir()
        carpetas.append(str(tmp_path / nombre))
    configurar(
        tmp_path, [{"nombre": n, "ruta": c, "paneles": [""]} for n, c in zip(("web", "api", "docs"), carpetas, strict=False)]
    )
    correr("sesiones.py", tmp_path, carpetas[3])


@pytest.mark.skipif(EN_MAC or not shutil.which("dbus-daemon"), reason="los avisos por D-Bus son de Linux")
def test_avisos_linux(tmp_path):
    for nombre in ("web", "docs"):
        (tmp_path / nombre).mkdir()
    configurar(tmp_path, [{"nombre": n, "ruta": str(tmp_path / n), "paneles": [""]} for n in ("web", "docs")])
    correr("avisos_linux.py", tmp_path)


def test_proyectos_arriba(tmp_path):
    r = RepoDePrueba(tmp_path / "web")
    r.commit("inicio", **{"a.txt": "hola\n"})
    tarea = tmp_path / "tareas" / "web" / "login"
    r.git("worktree", "add", "-q", "-b", "login", str(tarea))
    for nombre in ("api", "docs"):
        (tmp_path / nombre).mkdir()
    datos_tarea = {"nombre": "login", "ruta": str(tarea), "rama": "login", "base": "main", "worktree": str(tarea)}
    datos_tarea["paneles"] = [""]
    configurar(
        tmp_path,
        [
            {"nombre": "web", "ruta": str(r.ruta), "paneles": [""], "tareas": [datos_tarea], "sesion": "Principal"},
            {"nombre": "api", "ruta": str(tmp_path / "api"), "paneles": [""], "sesion": "Principal"},
            {"nombre": "docs", "ruta": str(tmp_path / "docs"), "paneles": [""], "sesion": "Otra"},
        ],
        opciones={"proyectos_arriba": True},
    )
    correr("arriba.py", tmp_path)


def test_ajustes(tmp_path, monkeypatch):
    carpeta = tmp_path / "proyecto"
    carpeta.mkdir()
    # Una carpeta de Claude Code de prueba, con una respuesta de hoy (nunca se leen tus conversaciones)
    claude = tmp_path / "claude"
    (claude / "projects" / "demo").mkdir(parents=True)
    ahora = datetime.now(UTC).isoformat().replace("+00:00", "Z")
    uso = {"input_tokens": 0, "output_tokens": 100_000, "cache_read_input_tokens": 1_000_000}
    fila = {
        "type": "assistant",
        "requestId": "r1",
        "timestamp": ahora,
        "message": {"id": "m1", "model": "claude-opus-5-5", "usage": uso},
    }
    (claude / "projects" / "demo" / "s.jsonl").write_text(json.dumps(fila) + "\n" + json.dumps(fila) + "\n")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(claude))
    configurar(
        tmp_path,
        [{"nombre": "uno", "ruta": str(carpeta), "paneles": ["echo corrio-$((40+2))"]}],
        opciones={"correr_comandos": False},
    )
    correr("ajustes.py", tmp_path)


def test_idioma(tmp_path, monkeypatch):
    """La app en inglés, elegido en Ajustes (en las demás pruebas está forzado el español: ver conftest.py)."""
    r = RepoDePrueba(tmp_path / "web")
    r.commit("feat: start", **{"a.txt": "one\n"})
    (r.ruta / "a.txt").write_text("two\n")
    configurar(tmp_path, [{"nombre": "web", "ruta": str(r.ruta), "paneles": [""]}])
    (tmp_path / "cfg" / "idioma").write_text("en\n")
    monkeypatch.delenv("ZONDA_IDIOMA")
    correr("idioma.py", tmp_path)


def test_uso_del_plan(tmp_path, monkeypatch):
    """Dos cuentas de Claude de mentira, cada una con su login; Anthropic es un servidor en esta PC (ver uso.py)."""

    def login(carpeta, token, plan):
        carpeta.mkdir(parents=True)
        vence = int((time.time() + 3600) * 1000)
        oauth = {"accessToken": token, "refreshToken": "x", "expiresAt": vence, "subscriptionType": plan}
        (carpeta / ".credentials.json").write_text(json.dumps({"claudeAiOauth": oauth}))
        return carpeta

    trabajo = login(tmp_path / "claude", "token-trabajo", "max")
    personal = login(tmp_path / "claude-personal", "token-personal", "pro")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(trabajo))
    # Codex: lo que anotó en su última respuesta, en una carpeta de mentira (nunca tu ~/.codex)
    codex = tmp_path / "codex"
    dia = codex / "sessions" / datetime.now().strftime("%Y/%m/%d")
    dia.mkdir(parents=True)
    ahora = time.time()
    limites = {
        "limit_id": "codex",
        "primary": {"used_percent": 9.0, "window_minutes": 300, "resets_at": int(ahora + 2 * 3600)},
        "secondary": {"used_percent": 31.0, "window_minutes": 10080, "resets_at": int(ahora + 3 * 86400)},
        "plan_type": "plus",
    }
    cuando = datetime.fromtimestamp(ahora - 180, UTC).isoformat().replace("+00:00", "Z")
    linea = {"timestamp": cuando, "type": "event_msg", "payload": {"type": "token_count", "info": None, "rate_limits": limites}}
    (dia / "rollout-2026-12-23T10-00-00-abc.jsonl").write_text(json.dumps(linea) + "\n")
    monkeypatch.setenv("CODEX_HOME", str(codex))
    carpetas = []
    for nombre in ("trabajo", "personal", "con-codex"):
        (tmp_path / nombre).mkdir()
        carpetas.append(str(tmp_path / nombre))
    configurar(
        tmp_path,
        [
            {"nombre": "trabajo", "ruta": carpetas[0], "paneles": [""]},
            {"nombre": "personal", "ruta": carpetas[1], "paneles": [""], "agente": "claude", "cuenta": "personal"},
            {"nombre": "con-codex", "ruta": carpetas[2], "paneles": [""], "agente": "codex"},
        ],
    )
    cuenta = {"id": "personal", "nombre": "Claude - Personal", "dir": str(personal)}
    (tmp_path / "cfg" / "cuentas.json").write_text(json.dumps({"version": 1, "cuentas": [cuenta]}))
    correr("uso.py", tmp_path)


def test_explorador(tmp_path):
    r = RepoDePrueba(tmp_path / "repo")
    r.commit(
        "inicio",
        **{
            ".gitignore": "node_modules/\n",
            "a.txt": "a\n",
            "b.txt": "b\n",
            "src__main.py": "print(1)\n",
            "LEEME.md": "# Hola\n\nUn [enlace](a.txt) y `código`.\n",
        },
    )
    r.git("switch", "-q", "-c", "feature/y")
    r.commit("feat: y", **{"y.txt": "y\n"})
    r.git("switch", "-q", "main")
    r.escribir("a.txt", "cambiado\n")
    r.escribir("nuevo.txt", "nuevo\n")
    r.escribir("node_modules/paquete/index.js", "")
    (r.ruta / "logo.svg").write_bytes((REPO / "src" / "zonda" / "icono" / "zonda.svg").read_bytes())  # para el visor
    (r.ruta / "dato.bin").write_bytes(b"\x00\x01binario")
    (r.ruta / "secreto.txt").write_text("no lo puedes leer\n")
    (r.ruta / "secreto.txt").chmod(0)
    (r.ruta / "viejo.txt").write_bytes("año, café y 5 €\n".encode("cp1252"))
    (r.ruta / os.fsdecode(b"caf\xe9.txt")).write_text("un nombre en Latin-1\n")  # GTK no lo puede mostrar tal cual
    configurar(
        tmp_path,
        [{"nombre": "repo", "ruta": str(r.ruta), "paneles": [""]}],
        explorador={"visible": True, "ancho": 320},
    )
    correr("explorador.py", tmp_path, r.ruta)


@pytest.mark.parametrize(("abierto", "git"), [(False, True), (True, False)])
def test_explorador_al_inicio(tmp_path, abierto, git):
    carpeta = tmp_path / "proyecto"
    carpeta.mkdir()
    configurar(
        tmp_path,
        [{"nombre": "uno", "ruta": str(carpeta), "paneles": [""]}],
        explorador={"visible": abierto, "ancho": 320},
        git={"visible": git, "ancho": 340},
    )
    correr("explorador_al_inicio.py", tmp_path, abierto, git)


def test_notas(tmp_path):
    vault = tmp_path / "vault"
    shutil.copytree(DATOS / "vault", vault)
    carpeta = tmp_path / "proyecto"
    carpeta.mkdir()
    configurar(tmp_path, [{"nombre": "uno", "ruta": str(carpeta), "paneles": [""]}], notas={"vault": str(vault)})
    correr("notas.py", tmp_path, vault)


def test_enlaces_editor(tmp_path):
    vault = tmp_path / "vault"
    shutil.copytree(DATOS / "vault", vault)
    configurar(tmp_path, [{"nombre": "uno", "ruta": str(tmp_path), "paneles": [""]}], notas={"vault": str(vault)})
    correr("enlaces_editor.py", tmp_path, vault)


@pytest.mark.skipif(not EN_MAC, reason="es el teclado de Mac")
def test_cmd_mac(tmp_path):
    carpeta = tmp_path / "proyecto"
    carpeta.mkdir()
    configurar(tmp_path, [{"nombre": "uno", "ruta": str(carpeta), "paneles": [""]}])
    correr("cmd_mac.py", tmp_path, tmp_path / "llego.bin")


@pytest.mark.skipif(not EN_MAC, reason="son los botones de Mac")
def test_ventana_mac(tmp_path):
    configurar(tmp_path, [{"nombre": "uno", "ruta": str(tmp_path), "paneles": [""]}])
    correr("ventana_mac.py", tmp_path)


@pytest.mark.skipif(not EN_MAC, reason="es el trackpad de Mac")
def test_scroll_mac(tmp_path):
    proyectos = []
    for i in range(12):
        (carpeta := tmp_path / f"proyecto-largo-{i}").mkdir()
        proyectos.append({"nombre": carpeta.name, "ruta": str(carpeta), "paneles": [""]})
    configurar(tmp_path, proyectos, opciones={"proyectos_arriba": True})
    correr("scroll_mac.py", tmp_path, tmp_path / "llego.bin")


@pytest.mark.skipif(not EN_MAC, reason="es el diálogo del Finder")
def test_dialogos_mac(tmp_path):
    vault, otra = tmp_path / "vault", tmp_path / "otra"
    shutil.copytree(DATOS / "vault", vault)
    shutil.copytree(DATOS / "vault", otra)
    configurar(tmp_path, [{"nombre": "uno", "ruta": str(tmp_path), "paneles": [""]}], notas={"vault": str(vault)})
    correr("dialogos_mac.py", tmp_path, vault, otra)


@pytest.mark.skipif(not EN_MAC, reason="son los atajos de Mac")
def test_atajos_mac(tmp_path):
    vault = tmp_path / "vault"
    shutil.copytree(DATOS / "vault", vault)
    r = RepoDePrueba(tmp_path / "repo")
    r.commit("feat: a", **{"a.txt": "a\n"})
    otro = tmp_path / "otro"
    otro.mkdir()
    proyectos = [{"nombre": "repo", "ruta": str(r.ruta), "paneles": [""]}, {"nombre": "otro", "ruta": str(otro), "paneles": [""]}]
    configurar(tmp_path, proyectos, notas={"vault": str(vault)})
    correr("atajos_mac.py", tmp_path)


@pytest.mark.skipif(not EN_MAC, reason="es el teclado de Mac")
def test_acentos_mac(tmp_path):
    carpeta = tmp_path / "proyecto"
    carpeta.mkdir()
    configurar(tmp_path, [{"nombre": "uno", "ruta": str(carpeta), "paneles": [""]}])
    correr("acentos_mac.py", tmp_path, tmp_path / "llego.bin")


# Un programa que anota al lado suyo lo que recibe, byte por byte, sin que la terminal lo interprete
LECTOR = """#!{python}
import atexit, os, sys, termios, tty
atexit.register(termios.tcsetattr, 0, termios.TCSANOW, termios.tcgetattr(0))
tty.setraw(0)
with open(os.path.abspath(__file__) + ".recibe", "ab", 0) as f:
    f.write(b"listo")
    while (b := os.read(0, 64)) != b"q":
        f.write(b)
"""


def test_shift_enter(tmp_path):
    carpeta = tmp_path / "programas"
    carpeta.mkdir()
    for nombre in ("claude", "otro"):
        (carpeta / nombre).write_text(LECTOR.format(python=sys.executable))
        (carpeta / nombre).chmod(0o755)
    configurar(tmp_path, [{"nombre": "uno", "ruta": str(tmp_path), "paneles": [str(carpeta / "claude"), ""]}])
    correr("shift_enter.py", tmp_path, carpeta)


def test_agente_a_mano(tmp_path, monkeypatch):
    """`claude` escrito en una terminal: al reabrir, ese panel retoma la conversación en vez de quedar vacío."""
    claude = tmp_path / "claude"
    (claude / "sessions").mkdir(parents=True)
    proyecto = claude / "projects" / "-uno"
    proyecto.mkdir(parents=True)
    (proyecto / "11111111-2222-3333-4444-555555555555.jsonl").write_text("{}\n")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(claude))
    (tmp_path / "codex").mkdir()
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "codex"))
    configurar(tmp_path, [{"nombre": "uno", "ruta": str(tmp_path), "paneles": [""]}])
    correr("agente_a_mano.py", tmp_path)


def test_pedidos(tmp_path):
    configurar(tmp_path, [{"nombre": "uno", "ruta": str(tmp_path), "paneles": [""]}])
    correr("pedidos.py", tmp_path)


def test_pull_request(tmp_path):
    r = RepoDePrueba(tmp_path / "repo")
    r.commit("inicio", **{"a.txt": "a\n"})
    r.git("branch", "-M", "main")
    remoto = tmp_path / "remoto.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remoto)], check=True)
    r.git("remote", "add", "origin", str(remoto))  # una carpeta: ninguna prueba sale a internet
    r.git("push", "-q", "origin", "main")
    configurar(tmp_path, [{"nombre": "web", "ruta": str(r.ruta), "paneles": [""]}])
    correr("pull_request.py", tmp_path, r.ruta, remoto)


def test_reabrir(tmp_path):
    (tmp_path / "uno" / "sub").mkdir(parents=True)
    (tmp_path / "dos").mkdir()
    configurar(tmp_path, [{"nombre": n, "ruta": str(tmp_path / n), "paneles": [""]} for n in ("uno", "dos")])
    correr("reabrir.py", tmp_path)


def test_bandeja(tmp_path):
    (tmp_path / "web").mkdir()
    (tmp_path / "api").mkdir()
    configurar(
        tmp_path,
        [
            {"nombre": "web", "ruta": str(tmp_path / "web"), "paneles": ["", "claude"], "sesion": "Casa"},
            {"nombre": "api", "ruta": str(tmp_path / "api"), "paneles": ["", "claude"], "sesion": "Trabajo"},
        ],
    )
    correr("bandeja.py", tmp_path)


def test_buscador(tmp_path):
    r = RepoDePrueba(tmp_path / "uno")
    largo = "".join(f"def funcion_{i}():\n    return {i}\n" for i in range(1, 400))
    r.commit("inicio", **{".gitignore": "ignorado*\n", "a.txt": "a\n", "sub/largo.py": largo})
    r.escribir("ignorado_largo.txt", "x")
    (tmp_path / "dos").mkdir()
    shutil.copytree(DATOS / "vault", tmp_path / "vault")
    proyectos = [
        {"nombre": n, "ruta": str(tmp_path / ruta), "paneles": [""], "sesion": sesion}
        for n, ruta, sesion in (("uno", "uno", "Casa"), ("dos", "dos", "Casa"), ("lejos", "dos", "Trabajo"))
    ]
    configurar(tmp_path, proyectos, notas={"vault": str(tmp_path / "vault")})
    correr("buscador.py", tmp_path)


def test_novedades(tmp_path):
    """La última vez se abrió la versión de antes de esta: al abrir, el cartel con lo que cambió."""
    from zonda import __version__, novedades

    actual = novedades.tupla(__version__)
    previas = [s.version for s in novedades.leer_fuente() if s.version and novedades.tupla(s.version) < actual]
    carpeta = tmp_path / "proyecto"
    carpeta.mkdir()
    configurar(tmp_path, [{"nombre": "uno", "ruta": str(carpeta), "paneles": [""]}])
    (tmp_path / "cfg" / "novedades.json").write_text(json.dumps({"version": previas[0]}))
    correr("novedades.py", tmp_path, previas[0])


def test_adhesivas(tmp_path):
    proyectos = []
    for nombre in ("web", "api"):
        (tmp_path / nombre).mkdir()
        proyectos.append({"nombre": nombre, "ruta": str(tmp_path / nombre), "paneles": [""]})
    configurar(tmp_path, proyectos, tema="brisa")
    ahora = datetime.now()
    notas = [
        {"texto": "Avisar a Marta", "proyecto": "web", "cuando": (ahora - timedelta(minutes=5)).isoformat()},
        {"texto": "Revisar permisos", "proyecto": "api", "color": "celeste", "cuando": (ahora + timedelta(days=2)).isoformat()},
        {"texto": "Renovar el dominio", "color": "verde"},
        {"texto": "De uno que ya no está", "proyecto": "viejo", "color": "lila"},
    ]
    (tmp_path / "cfg" / "adhesivas.json").write_text(json.dumps({"version": 1, "notas": notas}))
    correr("adhesivas.py", tmp_path)


def test_descanso(tmp_path):
    carpeta = tmp_path / "tienda"
    carpeta.mkdir()
    funciones = {
        "total_carrito": "Suma los precios de todo lo que hay en el carrito.",
        "aplicar_cupon": "Descuenta un porcentaje si el código sigue vigente.",
        "enviar_recibo": "Manda el comprobante por correo cuando se paga.",
        "stock_bajo": "Avisa qué productos quedan con menos de cinco unidades.",
        "cerrar_caja": "Cuenta lo cobrado del día y lo guarda en el libro.",
        "marcado_raro": "Devuelve <b>negrita</b> & <span>cosas</span> que parecen marcado de Pango.",
    }
    (carpeta / "tienda.py").write_text("".join(f'def {n}():\n    """{d}"""\n\n\n' for n, d in funciones.items()))
    configurar(tmp_path, [{"nombre": "tienda", "ruta": str(carpeta), "paneles": [""]}])
    correr("descanso.py", tmp_path, ",".join(funciones))
