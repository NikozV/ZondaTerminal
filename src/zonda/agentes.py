"""Agentes de código (Claude Code, Codex, Gemini CLI, OpenCode): cómo se abren, retoman y avisan."""

import contextlib
import logging
import os
import re
import shlex
import shutil
import sys
from pathlib import Path

from zonda import BETA, config, cuentas, opencode
from zonda.config import GEMINI_SETTINGS, HOME, HOOKS, escribir_json, leer_json
from zonda.contexto import statusline_propia
from zonda.idioma import tr
from zonda.plataforma import archivos_abiertos, comando_de, entorno_de
from zonda.sistema import entorno_interactivo

log = logging.getLogger(__name__)

EVENTOS_CLAUDE = ["SessionStart", "UserPromptSubmit", "PostToolUse", "Notification", "Stop", "SessionEnd"]
EVENTOS_GEMINI = ["SessionStart", "BeforeAgent", "AfterAgent", "Notification", "SessionEnd"]
# Agentes de código: cómo se llama cada uno, su comando y cómo se instala.
AGENTES = {
    "claude": {
        "nombre": "Claude",
        "largo": "Claude Code",
        "glifo": "✳",
        "bin": "claude",
        "instalar": "curl -fsSL https://claude.ai/install.sh | bash",
        "web": "https://claude.com/claude-code",
    },
    "codex": {
        "nombre": "Codex",
        "largo": "Codex CLI",
        "glifo": "◎",
        "bin": "codex",
        "instalar": "npm install -g @openai/codex",
        "web": "https://developers.openai.com/codex/cli",
    },
    "gemini": {
        "nombre": "Gemini",
        "largo": "Gemini CLI",
        "glifo": "✦",
        "bin": "gemini",
        "instalar": "npm install -g @google/gemini-cli",
        "web": "https://geminicli.com",
    },
    "opencode": {
        "nombre": "OpenCode",
        "largo": "OpenCode",
        "glifo": "▣",
        "bin": "opencode",
        "instalar": "npm install -g @opencode/cli",
        "web": "https://opencode.ai",
    },
}
AGENTE = {"defecto": "claude"}  # el de los proyectos que no eligieron otro (☰ → Ajustes → Agentes)
GIRANDO = set("⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏⠁⠂⠄⡀⢀⠠⠐⠈")


def agente_de(cmd):
    """Qué agente corre este comando ("claude", "codex", "gemini", "opencode"), o None si es otra cosa."""
    partes = cmd.split()
    nombre = os.path.basename(partes[0]) if partes else ""
    return next((clave for clave, a in AGENTES.items() if a["bin"] == nombre), None)


INTERPRETES = ("node", "bun", "deno", "python")  # Codex y Gemini se instalan con npm: corren como `node …/codex.js`


def agente_corriendo(argumentos):
    """Qué agente es un proceso, por sus argumentos: el programa mismo (`claude --resume …`) o el script que corre un
    intérprete (`node --no-warnings …/node_modules/…/codex.js`). None si es otra cosa: `vim claude` no es Claude, y un
    `python gemini.py` o un `node codex.js` tuyos, tampoco."""
    if not argumentos:
        return None
    nombre = os.path.basename(argumentos[0])
    if nombre.lower().startswith(INTERPRETES):  # en Mac, el de Python se llama «Python»
        script = next((a for a in argumentos[1:] if not a.startswith("-")), "")
        nombre = os.path.basename(script)
        if "node_modules" in script.split("/"):
            nombre = os.path.splitext(nombre)[0]
    return next((clave for clave, a in AGENTES.items() if a["bin"] == nombre), None)


def tipo_de(cmd):
    if not cmd.strip():
        return "terminal"
    return "agente" if agente_de(cmd) else "comando"


def opciones_agente():
    """Lo que se puede elegir como agente de un proyecto, en orden: [(id, texto)]. Cada agente suma, debajo, una opción
    por cada cuenta suya de cuentas.json («claude@personal», «Claude - Personal»)."""
    opciones, todas = [], cuentas.cargar()
    for clave, a in AGENTES.items():
        opciones.append((clave, a["largo"]))
        opciones += [(cuentas.opcion(clave, c["id"]), c["nombre"]) for c in cuentas.de(clave, todas)]
    return opciones


def nombre_agente(clave):
    return AGENTES.get(clave or "claude", AGENTES["claude"])["nombre"]


_RUTAS_AGENTES = {}


def ruta_agente(clave, refrescar=False):
    """Dónde está instalado el agente (con el PATH de tus terminales), o None si no está."""
    guardada = _RUTAS_AGENTES.get(clave)
    if refrescar or clave not in _RUTAS_AGENTES or (guardada and not os.path.exists(guardada)):
        _RUTAS_AGENTES[clave] = shutil.which(AGENTES[clave]["bin"], path=entorno_interactivo().get("PATH"))
    return _RUTAS_AGENTES[clave]


def estado_por_titulo(titulo):
    """Codex y Gemini muestran en el título de la terminal en qué están: algo girando (o ✦) = trabajando,
    "Action Required" (o ✋) = te pide permiso, cualquier otra cosa = quieto."""
    t = (titulo or "").strip()
    if not t:
        return None
    if "Action Required" in t or t.startswith("✋"):
        return "atencion"
    if t[0] in GIRANDO or t.startswith("✦"):
        return "trabajando"
    return "quieto"


def hogar_codex(cuenta=None):
    """La carpeta de Codex: la de esa cuenta (cuentas.py) o, si es la de siempre, CODEX_HOME o ~/.codex."""
    return Path(cuenta) if cuenta else Path(os.environ.get("CODEX_HOME") or HOME / ".codex")


def conversacion_codex(sid, cuenta=None):
    """¿Codex tiene guardada esa conversación? (se retoma con `codex resume <id>`)"""
    if not sid or not re.fullmatch(r"[0-9a-fA-F-]{8,64}", sid):
        return False
    return any((hogar_codex(cuenta) / "sessions").glob(f"*/*/*/rollout-*-{sid}.jsonl"))


# Con qué opciones contesta una vez y termina (o ni eso), y sus subcomandos: nada de eso es una conversación para retomar.
# En Codex, -p elige un perfil.
_INFORMAN = {"-v", "-V", "--version", "-h", "--help"}
_DE_UNA_VEZ = {
    "claude": {"-p", "--print", "--bg", "--background"},
    "codex": set(),
    "gemini": {"-p", "--prompt"},
    "opencode": set(),
}
_SUBCOMANDOS = {
    "claude": set(
        "accept-program agents attach auth auto-mode config doctor gateway import install logs mcp migrate-installer plugin "
        "plugins purge rc remote-control respawn rm setup-token stop kill ultrareview update upgrade".split()
    ),
    "codex": set(
        "exec e review login logout mcp mcp-server app-server completion sandbox debug apply a cloud features help "
        "update plugin".split()
    ),
    "gemini": set("mcp extensions extension skills skill hooks hook".split()),
    "opencode": set(  # los de sus dos versiones
        "acp agent api attach auth completion db debug export github import machine mcp mini models pair plug plugin pr "
        "providers reload run serve service session stats uninstall update upgrade web".split()
    ),
}


def _es_charla(argumentos, agente):
    """¿El agente se abrió para conversar? También con un primer pedido (`claude "arregla el test"`). No si es un pedido
    de una vez (`claude -p …`) o un subcomando, que puede venir después de las opciones (`codex -m modelo exec …`)."""
    if os.path.basename(argumentos[0]).lower().startswith(INTERPRETES):
        script = next((i for i, a in enumerate(argumentos) if i and not a.startswith("-")), 0)
        argumentos = argumentos[script:]
    return not (_INFORMAN | _DE_UNA_VEZ[agente] | _SUBCOMANDOS[agente]) & set(argumentos[1:])


# Las opciones con que abriste el agente que se conservan al retomarlo: el modelo y las que lo limitan. Sin ellas, uno
# abierto en modo plan volvía con más permisos de los que le diste. Las que le dan más permisos no vuelven solas
# (`--dangerously-skip-permissions`, `--permission-mode bypassPermissions`, `-s danger-full-access`, `--yolo`…).
# opción → los valores que valen; None: cualquiera; VARIOS: una lista, hasta la próxima opción; SOLA: no lleva valor.
VARIOS, SOLA = "varios", "sola"
_CONSERVAR = {
    "claude": {
        "--model": None,
        "--permission-mode": {"plan", "default", "manual", "acceptEdits", "dontAsk", "auto"},
        "--disallowedTools": VARIOS,
        "--disallowed-tools": VARIOS,
        "--tools": VARIOS,
    },
    "codex": {
        "-m": None,
        "--model": None,
        "-p": None,
        "--profile": None,
        "-s": {"read-only", "workspace-write"},
        "--sandbox": {"read-only", "workspace-write"},
        "-a": {"untrusted", "on-request", "on-failure"},
        "--ask-for-approval": {"untrusted", "on-request", "on-failure"},
    },
    "gemini": {
        "-m": None,
        "--model": None,
        "--approval-mode": {"default", "auto_edit", "plan"},
        "-s": SOLA,
        "--sandbox": SOLA,
    },
    "opencode": {"-m": None, "--model": None, "--agent": None},
}


def _opciones_a_conservar(argumentos, agente):
    """Las opciones de `_CONSERVAR` con que se abrió ese agente, como lista de argumentos."""
    salida, i = [], 1
    while i < len(argumentos):
        if argumentos[i] == "--":
            break  # lo que sigue es el pedido
        opcion, igual, valor = argumentos[i].partition("=")
        i += 1
        valen = _CONSERVAR[agente].get(opcion, False)
        if valen is False:
            continue
        if valen == SOLA:
            valores = []
        elif igual:
            valores = [valor]
        else:
            valores = []
            while i < len(argumentos) and not argumentos[i].startswith("-") and (valen == VARIOS or not valores):
                valores.append(argumentos[i])
                i += 1
            if not valores:
                continue
        if isinstance(valen, set) and valores[0] not in valen:
            continue
        salida += [f"{opcion}={valor}"] if igual and valen != SOLA else [opcion, *valores]
    return salida


def _conversacion_claude(pid, carpeta, con_archivo=True):
    """(id, archivo) de la conversación que tiene abierta un Claude Code, según lo que él anota de cada proceso en
    sessions/<pid>.json (cambia con /resume y /clear). (None, None) si no lo dice; archivo None si aún está vacía."""
    datos = leer_json(carpeta / "sessions" / f"{pid}.json", None, tope=100_000)
    sid = datos.get("sessionId") if isinstance(datos, dict) else None
    if not isinstance(sid, str) or not re.fullmatch(r"[0-9a-fA-F-]{8,64}", sid):
        return None, None
    if not con_archivo:
        return sid, None
    return sid, next((str(a) for a in (carpeta / "projects").glob(f"*/{sid}.jsonl")), None)


def _conversacion_abierta_codex(pid):
    """El id de la conversación que tiene abierta un Codex: mantiene abierto su archivo. Después de /new o /resume tiene
    varios, y vale el último en que escribió. None si no se sabe: desde la 0.180, el que abres a mano deja sus conversaciones
    en un servicio que comparten todos (y las tiene abiertas aunque salgas), así que no hay cómo saber cuál es la de cada
    terminal."""
    halladas = []
    for ruta in archivos_abiertos(pid):
        m = re.search(
            r"/sessions/\d+/\d+/\d+/rollout-[^/]*?-([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})\.jsonl$", ruta
        )
        if m:
            with contextlib.suppress(OSError):
                halladas.append((os.stat(ruta).st_mtime_ns, m[1]))
    return max(halladas)[1] if halladas else None


def abierto_a_mano(pid, con_archivo=True):
    """El agente que abriste escribiendo `claude` (o codex, gemini, opencode) en una terminal, como datos de un panel de agente:
    así, al reabrir, ese panel lo retoma en vez de quedar en una terminal vacía. None si ese proceso es otra cosa.
    con_archivo=False: sin buscar el de la conversación, que es lo que más tarda (para comparar un panel con otro)."""
    argumentos = comando_de(pid) if pid else []
    agente = agente_corriendo(argumentos)
    if not agente or not _es_charla(argumentos, agente):
        return None
    variable = cuentas.VARIABLES.get(agente)  # OpenCode no tiene cuentas
    entorno = entorno_de(pid)
    if entorno is None:
        return None  # no se sabe con qué cuenta: lo abriría con la de siempre
    carpeta = entorno.get(variable) if variable else None
    cuenta = None
    if carpeta and carpeta != os.environ.get(variable):
        ruta = os.path.normpath(os.path.expanduser(carpeta))
        cuenta = next((c["id"] for c in cuentas.de(agente) if c["dir"] == ruta), None)
        de_siempre = not os.environ.get(variable) and ruta == str(HOME / f".{agente}") and agente != "gemini"
        if not cuenta and not de_siempre:
            return None  # una carpeta que Zonda no conoce: lo abriría con otra cuenta, sin esa conversación
    if os.path.basename(argumentos[0]).lower().startswith(INTERPRETES):
        argumentos = argumentos[next(i for i, a in enumerate(argumentos) if i and not a.startswith("-")) :]
    datos = {
        "cmd": shlex.join([AGENTES[agente]["bin"], *_opciones_a_conservar(argumentos, agente)]),
        "cuenta": cuenta,
        "sesion": None,
        "transcript": None,
        # La Beta no retoma «la última de la carpeta»: puede ser una que tienes abierta en la estable
        "continuar": not BETA and agente != "opencode",  # OpenCode: ver opencode.py
        "a_mano": True,
    }
    # Con una carpeta de datos elegida a mano (las pruebas) no se mira tu ~/.claude
    if agente == "claude" and (carpeta or not os.environ.get("ZONDA_DIR")):
        sid, archivo = _conversacion_claude(pid, Path(carpeta or HOME / ".claude"), con_archivo)
        if sid:
            datos.update(sesion=sid, transcript=archivo, continuar=False)
    elif agente == "codex" and (sid := _conversacion_abierta_codex(pid)):
        datos.update(sesion=sid, continuar=False)
    return datos


def notify_codex_original(cuenta=None):
    """El `notify` que tengas en el config.toml de Codex (el de esa cuenta): Zonda pone el suyo y le reenvía el aviso
    al tuyo."""
    try:
        import tomllib

        with open(hogar_codex(cuenta) / "config.toml", "rb") as f:
            valor = tomllib.load(f).get("notify")
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:  # ValueError incluye un config.toml mal escrito
        log.warning("no pude leer el config.toml de Codex: %s", e)
        return None
    return valor if isinstance(valor, list) and valor and all(isinstance(x, str) for x in valor) else None


def carpeta_pedidos():
    """La carpeta vacía donde corren los pedidos de una sola vez («Explícame este commit», «Mensaje con el agente»).

    No corren en el repo: un agente en modo no interactivo no pide que confíes en la carpeta, y cargaría su
    configuración (.claude/settings.json, .gemini/…), cuyos hooks ejecutan comandos. En un repo ajeno, un clic
    bastaría para correrlos. Todo lo que el agente necesita le llega por stdin."""
    carpeta = Path(os.environ.get("XDG_CACHE_HOME") or HOME / ".cache") / "zonda" / "pedidos"
    carpeta.mkdir(parents=True, exist_ok=True)
    return carpeta


def pedido_agente(agente, prompt):
    """Un pedido de una sola vez, sin herramientas y sin guardar la conversación: (argv, texto que va por stdin).
    Se corre en carpeta_pedidos()."""
    if agente == "codex":
        return [
            "codex",
            "exec",
            "--skip-git-repo-check",
            "--ephemeral",
            "-s",
            "read-only",
            "--color",
            "never",
            "-c",
            'model_reasoning_effort="low"',
        ], prompt
    if agente == "gemini":
        return ["gemini", "-m", "flash", "-o", "text", "-p", tr("Responde a lo de arriba.")], prompt
    if agente == "opencode":
        return opencode.pedido(), prompt
    return [
        "claude",
        "-p",
        "--model",
        "haiku",
        "--no-session-persistence",
        "--tools",
        "",
        "--strict-mcp-config",
        "--setting-sources",
        "user",  # solo tu configuración: nada de la carpeta donde esté
    ], prompt


def escribir_hooks():
    """Settings que se le pasan a cada Claude con --settings: avisan a Zonda de lo que pasa."""
    comando = f"{shlex.quote(sys.executable)} {shlex.quote(str(config.SCRIPT))} --hook"
    hooks = {}
    for evento in EVENTOS_CLAUDE:
        entrada = {"hooks": [{"type": "command", "command": comando, "timeout": 10}]}
        if evento == "PostToolUse":
            entrada["matcher"] = "*"
        hooks[evento] = [entrada]
    # La barra de estado le pasa a Zonda el contexto que usa Claude (el anillo del panel); si tenías la tuya, el
    # hook la sigue mostrando, con su mismo margen.
    propia = statusline_propia() or {}
    linea = {"type": "command", "command": f"{comando} estado", "padding": propia.get("padding", 0)}
    escribir_json(HOOKS, {"hooks": hooks, "statusLine": linea})


def escribir_hooks_gemini():
    """Settings de sistema para Gemini CLI (solo en los paneles de Zonda, vía GEMINI_CLI_SYSTEM_SETTINGS_PATH):
    los de /etc/gemini-cli si los tienes, más unos hooks que le avisan a Zonda en qué está."""
    original = Path(os.environ.get("GEMINI_CLI_SYSTEM_SETTINGS_PATH") or "/etc/gemini-cli/settings.json")
    datos = leer_json(original, {}) if original != GEMINI_SETTINGS else {}
    datos = datos if isinstance(datos, dict) else {}
    hooks = datos.get("hooks") if isinstance(datos.get("hooks"), dict) else {}
    comando = f"{shlex.quote(sys.executable)} {shlex.quote(str(config.SCRIPT))} --hook gemini"
    for evento in EVENTOS_GEMINI:
        lista = [h for h in hooks.get(evento) or [] if isinstance(h, dict)]
        lista.append({"matcher": "*", "hooks": [{"type": "command", "name": "zonda", "command": comando, "timeout": 10000}]})
        hooks[evento] = lista
    datos["hooks"] = hooks
    escribir_json(GEMINI_SETTINGS, datos)
