"""OpenCode: cómo le avisa a Zonda en qué está y cómo se le hace un pedido de una sola vez.

Conviven dos versiones con el mismo comando: la 1 (`opencode-ai` en npm) y la 2 (`@opencode/cli`). Las dos cargan plugins
en su parte de terminal: el de Zonda (plugin_opencode/) anota en eventos/<panel>.json qué conversación está a la vista y
si trabaja, espera un permiso o terminó. Se carga por variables de entorno, solo en las terminales de Zonda: tu
configuración no se toca.

Nunca se abre con `--continue`: la versión 1 retoma la última del proyecto, no de la carpeta, y para ella todos los
repos sin commits son el mismo. Terminaba en la conversación de otra carpeta. Tampoco se usa `--prompt`: al retomar una
conversación no lo mira, y al abrir una nueva, la versión 2 podía enviarlo antes de cargar tus modelos y lo contestaba su
modelo gratis, en internet. El primer mensaje se pega cuando el plugin avisa que ya cargaron."""

import json
import os
import re
from pathlib import Path

from zonda.config import DIR, EVENTOS, HOME, escribir_json, leer_json
from zonda.idioma import tr

PLUGIN = Path(__file__).resolve().parent / "plugin_opencode"
TUI = DIR / "opencode-tui.json"  # la versión 1 lee sus plugins de un archivo como este

# Lo que un JSONC tiene de más. Los textos van primero: un «//» adentro de uno no es un comentario.
_TEXTO = r'("(?:\\.|[^"\\])*")'
_COMENTARIOS = re.compile(_TEXTO + r"|//[^\n]*|/\*.*?\*/", re.DOTALL)
_COMAS = re.compile(_TEXTO + r"|,(?=\s*[}\]])", re.DOTALL)


def _leer_jsonc(texto):
    """El objeto de un JSON con comentarios, o None si no se entiende."""
    texto = _COMENTARIOS.sub(lambda m: m[1] or " ", texto)
    try:
        datos = json.loads(_COMAS.sub(lambda m: m[1] or "", texto))
    except (ValueError, RecursionError):
        return None
    return datos if isinstance(datos, dict) else None


def escribir_tui():
    """El archivo que le dice a OpenCode 1 dónde está el plugin de Zonda. Se suma a tu tui.json, no lo reemplaza."""
    escribir_json(TUI, {"plugin": [str(PLUGIN)]})


def _es_de_zonda(plugin):
    return isinstance(plugin, str) and plugin.rstrip("/").endswith("/" + PLUGIN.name)


def _con_ruta(plugin, carpeta):
    """Un plugin de tu cli.json, con la ruta entera: «./plugins/uno» es relativa a ese archivo."""
    if isinstance(plugin, dict) and isinstance(plugin.get("package"), str):
        return {**plugin, "package": _con_ruta(plugin["package"], carpeta)}
    if isinstance(plugin, str) and plugin.startswith(("./", "../")):
        return os.path.normpath(carpeta / plugin)
    return plugin


def _tus_plugins():
    """Los plugins de tu cli.json (OpenCode 2): los del entorno reemplazan a los del archivo, así que hay que repetirlos.
    None si no se pueden leer."""
    if os.environ.get("ZONDA_DIR") and not os.environ.get("XDG_CONFIG_HOME"):
        return []  # una carpeta de datos elegida a mano (las pruebas): no se mira tu configuración
    archivo = Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config") / "opencode" / "cli.json"
    try:
        datos = _leer_jsonc(archivo.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        return None
    plugins = datos.get("plugins", []) if datos is not None else None
    return [_con_ruta(p, archivo.parent) for p in plugins] if isinstance(plugins, list) else None


def entorno():
    """Las variables que cargan el plugin de Zonda en las dos versiones; cada una mira solo la suya. Si ya usas alguna y
    no se puede sumar sin romper lo tuyo, queda como está: OpenCode anda igual, y Zonda no sabe en qué está."""
    variables = {}
    if not os.environ.get("OPENCODE_TUI_CONFIG"):
        variables["OPENCODE_TUI_CONFIG"] = str(TUI)
    tuya = os.environ.get("OPENCODE_CLI_CONFIG_CONTENT")
    ajustes = _leer_jsonc(tuya) if tuya else {}
    if ajustes is not None:
        plugins = ajustes["plugins"] if "plugins" in ajustes else _tus_plugins()
        if isinstance(plugins, list):
            # El de Zonda puede estar ya: una Zonda abierta desde una terminal de otra
            ajustes["plugins"] = [p for p in plugins if not _es_de_zonda(p)] + [str(PLUGIN)]
            variables["OPENCODE_CLI_CONFIG_CONTENT"] = json.dumps(ajustes)
    return variables


def sesion_valida(sid):
    return isinstance(sid, str) and bool(re.fullmatch(r"ses_[0-9A-Za-z]{4,64}", sid))


def sesion_de(panel, pid):
    """La conversación que tiene a la vista el OpenCode `pid`, si lo abriste a mano en la terminal de ese panel. None si no
    la anotó él: el archivo puede ser de uno que corrió antes ahí."""
    info = leer_json(EVENTOS / f"{panel}.json", None, tope=100_000)
    if not isinstance(info, dict) or info.get("agente") != "opencode" or info.get("pid") != pid:
        return None
    return info["session_id"] if sesion_valida(info.get("session_id")) else None


# Un agente propio, sin ninguna herramienta: el de siempre puede tener permisos que le diste tú, y mandan sobre los demás.
_CONSIGNA = tr("Responde solo con lo que te piden, sin usar herramientas.")
_AGENTE_1 = {"agent": {"zonda": {"mode": "primary", "prompt": _CONSIGNA, "permission": {"*": "deny"}}}}
_AGENTE_2 = {
    "agents": {
        "zonda": {
            "mode": "primary",
            "system": _CONSIGNA,
            "permissions": [{"action": "*", "resource": "*", "effect": "deny"}],
        }
    }
}
# La 1 corre con una base en memoria: no guarda la conversación. La 2 tiene ahí también tus claves, así que usa la de siempre
# y la guarda archivada (no sale en su lista). --standalone: el servicio que comparten los paneles no ve estas variables.
_PEDIDO = """case "$(opencode --version </dev/null)" in
[01].*) export OPENCODE_DB=:memory: OPENCODE_CONFIG_CONTENT="$1"; exec opencode run --agent zonda --title Zonda ;;
*) export OPENCODE_CONFIG_CONTENT="$2"; exec opencode run --standalone --archived --agent zonda --title Zonda ;;
esac"""


def _sumado(agente):
    """Ese agente sumado a lo que tengas en OPENCODE_CONFIG_CONTENT (puede estar ahí tu proveedor)."""
    tuya = _leer_jsonc(os.environ.get("OPENCODE_CONFIG_CONTENT") or "{}") or {}
    clave, valor = next(iter(agente.items()))
    tuyos = tuya.get(clave)
    return json.dumps({**tuya, clave: {**(tuyos if isinstance(tuyos, dict) else {}), **valor}})


def pedido():
    """El comando de un pedido de una sola vez, que lee por stdin: responde con tu modelo de siempre, sin herramientas."""
    return ["sh", "-c", _PEDIDO, "zonda", _sumado(_AGENTE_1), _sumado(_AGENTE_2)]
