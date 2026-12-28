"""Markdown de Obsidian: expresiones, enlaces, frontmatter y secciones."""

import re
import time
from html import escape as html_escape
from urllib.parse import quote

from zonda.textos import URL

EXT_IMAGEN = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp", ".avif"}
EXT_VIDEO = {".mp4", ".webm", ".mov", ".ogv"}
EXT_AUDIO = {".mp3", ".wav", ".ogg", ".m4a", ".flac", ".opus"}
RE_WIKI = re.compile(r"!?\[\[([^\[\]]+?)\]\]")
RE_MDLINK = re.compile(r"\[[^\]]*\]\(\s*<?([^)>\s]+?\.md)(?:#[^)\s>]*)?>?\s*\)", re.I)
RE_ENLACE_MD = re.compile(
    r"(?<!\])\[([^\[\]]+)\]\(\s*+<?([^()<>\s]*(?:\([^()\s]*\)[^()<>\s]*)*)>?(?:\s++\"[^\"]*\")?\s*+\)"
)  # [texto](dirección "título"). Los espacios, sin volver atrás (*+): con miles seguidos, la ventana quedaba trabada
RE_TAG = re.compile(r"(?:(?<=\s)|^)#([\w/-]*[^\W\d_][\w/-]*)", re.M)
RE_CERCADO = re.compile(r"^ *(`{3,}|~{3,}).*?(?:^ *\1|\Z)", re.S | re.M)
RE_CODIGO_LINEA = re.compile(r"`[^`\n]*`")
RE_CODIGO_VARIAS = re.compile(r"(?<!`)(`{1,9})(?!`)[^\n]+?(?<!`)\1(?!`)")  # también entre dos o más: ``con ` adentro``
RE_ITEM = re.compile(r"^( *)([-*+]|\d{1,9}[.)])( +|$)(.*)$")
RE_HR = re.compile(r"^ {0,3}([-*_])( *\1){2,} *$")
RE_TITULO = re.compile(r"^ {0,3}(#{1,6})(?: +(.*?))?(?: +#+)? *$")
RE_VALLA = re.compile(r"^( *)(`{3,}|~{3,})(.*)$")
RE_DELIM = re.compile(r"^ *\|? *:?-+ *:?(?: *\| *:?-+ *:?)* *\|? *$")
RE_EMBEBIDO_SOLO = re.compile(r"^ *!\[\[([^\[\]]+)\]\] *$")
RE_WIKI_PARTES = re.compile(r"(!?\[\[)((?:[^\[\]|#\n\\]|\\(?!\|))*)((?:#[^\[\]|\n]*)?)((?:\\?\|[^\[\]\n]*)?)(\]\])")
RE_MDLINK_PARTES = re.compile(r"(\[[^\]\n]*\]\(\s*)(<?)([^)>\n]+?\.md)(#[^)\s>]*)?(>?)(\s*\))", re.I)
RE_CODIGO_TODO = re.compile(r"^ *(`{3,}|~{3,}).*?(?:^ *\1|\Z)|`[^`\n]*`", re.S | re.M)
RE_TAREA = re.compile(r"^(?:\s*>)*\s*(?:[-*+]|\d+[.)])\s+\[(.)\](?:\s+(.*))?$")
PERMITIDAS = set(
    "a abbr b big blockquote br center code del details div em figcaption figure font h1 h2 h3 h4 h5 h6 "
    "hr i img ins kbd li mark ol p pre s small span strong sub summary sup table tbody td th thead tr u "
    "ul".split()
)
ATRIBUTOS = set("align alt border color colspan height href open rowspan src style title width".split())
CALLOUTS = {}
for _nombres, _icono, _color in [
    ("note", "✎", "#539bf5"),
    ("abstract summary tldr", "☰", "#39c5cf"),
    ("info", "ℹ", "#539bf5"),
    ("todo", "☑", "#539bf5"),
    ("tip hint important", "🔥", "#39c5cf"),
    ("success check done", "✔", "#57ab5a"),
    ("question help faq", "?", "#e3b341"),
    ("warning caution attention", "⚠", "#f0883e"),
    ("failure fail missing", "✘", "#e5534b"),
    ("danger error", "⚡", "#e5534b"),
    ("bug", "🐞", "#e5534b"),
    ("example", "☷", "#986ee2"),
    ("quote cite", "❝", "#8b949e"),
]:
    for _n in _nombres.split():
        CALLOUTS[_n] = (_icono, _color)


def _esc(texto):
    return html_escape(texto, quote=False)


def _attr(texto):
    return html_escape(str(texto), quote=True)


def _sangria(linea):
    return len(linea) - len(linea.lstrip(" "))


def _slug(texto):
    texto = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", texto)
    texto = re.sub(r"[*_`=~]", "", texto).lower().strip()
    texto = re.sub(r"[^\w\s-]", "", texto)
    return re.sub(r"\s+", "-", texto)


def fuera_de_codigo(texto, fn):
    """Aplica fn sin tocar el código (``` … ``` o `…`): los enlaces de ejemplo no se cambian.
    El código se reemplaza por marcas y se devuelve después, así [`código`](enlace.md) sigue siendo un enlace."""
    guardado = []

    def marcar(m):
        guardado.append(m.group(0))
        return f"{len(guardado) - 1}"

    resultado = fn(RE_CODIGO_TODO.sub(marcar, texto))
    return re.sub("(\\d+)", lambda m: guardado[int(m.group(1))], resultado)


def enlace_en(linea, columna, cerca=2000):
    """El enlace que hay en esa columna de la línea: ("wiki", lo de adentro de [[…]]), ("md", la dirección) o None. Los
    que están adentro de `código` no cuentan. Se mira solo alrededor, por si la línea es enorme."""
    desde = max(0, columna - cerca)
    linea, columna = linea[desde : columna + cerca], columna - desde
    for tipo, patron, grupo in (("wiki", RE_WIKI, 1), ("md", RE_ENLACE_MD, 2), ("md", re.compile(URL), 0)):
        for m in patron.finditer(linea):
            if m.start() <= columna < m.end():
                en_codigo = any(c.start() <= m.start() < c.end() for c in RE_CODIGO_VARIAS.finditer(linea))
                return None if en_codigo else (tipo, m.group(grupo))
    return None


def reescribir_enlaces(texto, cambio):
    """Cambia el destino de [[enlaces]] y [enlaces](x.md). cambio(destino, es_md) → destino nuevo o None.
    Devuelve (texto nuevo, cuántos cambió)."""
    cuenta = [0]

    def wiki(m):
        nuevo = cambio(m.group(2).strip(), False)
        if nuevo is None or nuevo == m.group(2):
            return m.group(0)
        cuenta[0] += 1
        return m.group(1) + nuevo + m.group(3) + m.group(4) + m.group(5)

    def md(m):
        nuevo = cambio(m.group(3), True)
        if nuevo is None or nuevo == m.group(3):
            return m.group(0)
        cuenta[0] += 1
        return m.group(1) + m.group(2) + nuevo + (m.group(4) or "") + m.group(5) + m.group(6)

    nuevo = fuera_de_codigo(texto, lambda t: RE_MDLINK_PARTES.sub(md, RE_WIKI_PARTES.sub(wiki, t)))
    return nuevo, cuenta[0]


def url_md(rel, original):
    """La ruta de un [enlace](…) con el mismo estilo que tenía (con %20 o con espacios)."""
    return quote(rel, safe="/._-()") if "%" in original else rel


def lineas_md(texto):
    """[(número de línea en el archivo, texto)], con las tabulaciones como 4 espacios."""
    return list(enumerate(texto.replace("\r", "").expandtabs(4).split("\n")))


def frontmatter(lineas):
    """Las propiedades (YAML simple) del principio de la nota → ([[clave, valor]], índice donde empieza el texto)."""
    if not lineas or lineas[0][1].strip() != "---":
        return [], 0
    fin = next((k for k in range(1, len(lineas)) if lineas[k][1].strip() in ("---", "...")), None)
    if fin is None:
        return [], 0
    props = []
    for _, linea in lineas[1:fin]:
        if not linea.strip() or linea.lstrip().startswith("#"):
            continue
        m = re.match(r"^([^\s:#-][^:]*?)\s*:(?:\s+(.*))?$", linea)
        if m and not linea[0].isspace():
            valor = (m.group(2) or "").strip()
            if valor.startswith("[") and valor.endswith("]"):
                valor = [x.strip().strip("'\"") for x in valor[1:-1].split(",") if x.strip()]
            elif valor in ("|", ">", "|-", ">-", "|+", ">+"):
                valor = ""
            else:
                valor = valor.strip("'\"")
            props.append([m.group(1).strip().strip("'\""), valor])
        elif props:
            item = re.match(r"^\s*-\s*(.*)$", linea)
            actual = props[-1][1]
            if item and (isinstance(actual, list) or actual == ""):
                if not isinstance(actual, list):
                    props[-1][1] = actual = []
                actual.append(item.group(1).strip().strip("'\""))
            elif isinstance(actual, str):
                props[-1][1] = (actual + " " + linea.strip()).strip()
    return props, fin + 1


def seccion(lineas, ancla):
    """Solo la parte de la nota que va de un título (o un bloque ^id) en adelante, para ![[Nota#Título]]."""
    if not ancla:
        return lineas
    if ancla.startswith("^"):
        patron = re.compile(r"\s\^" + re.escape(ancla[1:]) + r"\s*$")
        for k, (_, s) in enumerate(lineas):
            if patron.search(s):
                a = k
                while a > 0 and lineas[a - 1][1].strip() and not RE_ITEM.match(lineas[a][1]):
                    a -= 1
                return lineas[a : k + 1]
        return []
    objetivo = _slug(ancla)
    for k, (_, s) in enumerate(lineas):
        m = RE_TITULO.match(s)
        if m and _slug(m.group(2) or "") == objetivo:
            nivel, j = len(m.group(1)), k + 1
            while j < len(lineas):
                m2 = RE_TITULO.match(lineas[j][1])
                if m2 and len(m2.group(1)) <= nivel:
                    break
                j += 1
            return lineas[k:j]
    return []


def momento(formato, t):
    """Fechas con el formato de Obsidian (moment.js): YYYY-MM-DD, HH:mm, dddd…"""
    tokens = {
        "YYYY": "%Y",
        "YY": "%y",
        "MMMM": "%B",
        "MMM": "%b",
        "MM": "%m",
        "DD": "%d",
        "dddd": "%A",
        "ddd": "%a",
        "HH": "%H",
        "hh": "%I",
        "mm": "%M",
        "ss": "%S",
        "A": "%p",
    }
    partes = re.split(r"(YYYY|YY|MMMM|MMM|MM|M|DD|D|dddd|ddd|HH|H|hh|mm|ss|A)", formato)
    salida = []
    for p in partes:
        if p in tokens:
            salida.append(time.strftime(tokens[p], t))
        elif p == "M":
            salida.append(str(t.tm_mon))
        elif p == "D":
            salida.append(str(t.tm_mday))
        elif p == "H":
            salida.append(str(t.tm_hour))
        else:
            salida.append(p)
    return "".join(salida)
