"""Lo que el visor de archivos necesita saber de un archivo, sin GTK: qué es (texto, imagen, binario…) y, si es
código, sus partes con el estilo de cada una (palabras clave, textos, comentarios…) para pintarlo con colores.

Los colores salen de Pygments si está (python3-pygments, que en Ubuntu suele venir instalado); si no, el código se
muestra igual, sin colores.
"""

import os

from zonda.notas.texto import EXT_IMAGEN

TOPE_TEXTO = 5_000_000  # más que esto no se muestra: se ofrece abrirlo con su programa
TOPE_COLORES = 400_000  # más que esto se muestra sin colores (colorearlo tardaría)
EXT_MARKDOWN = {".md", ".markdown", ".mdx"}

try:
    from pygments.lexers import get_lexer_for_filename
    from pygments.lexers.special import TextLexer
    from pygments.token import Token
    from pygments.util import ClassNotFound

    HAY_COLORES = True
except ImportError:  # sin Pygments: sin colores
    HAY_COLORES = False

# Cada estilo, con su color (los del resto de Zonda: cambian con el tema y el modo claro u oscuro)
ESTILOS = {
    "comentario": "#7f849c",
    "palabra": "#cba6f7",
    "cadena": "#a6e3a1",
    "numero": "#fab387",
    "funcion": "#89b4fa",
    "clase": "#f9e2af",
    "propio": "#f38ba8",
    "operador": "#89dceb",
    "decorador": "#fab387",
    "etiqueta": "#89b4fa",
    "atributo": "#f9e2af",
    "titulo": "#89b4fa",
    "agregado": "#a6e3a1",
    "borrado": "#f38ba8",
}

if HAY_COLORES:
    _POR_TOKEN = {
        Token.Comment: "comentario",
        Token.Keyword: "palabra",
        Token.Literal.String: "cadena",
        Token.Literal.Number: "numero",
        Token.Literal: "numero",
        Token.Name.Function: "funcion",
        Token.Name.Class: "clase",
        Token.Name.Namespace: "clase",
        Token.Name.Builtin: "propio",
        Token.Name.Exception: "propio",
        Token.Name.Constant: "numero",
        Token.Name.Decorator: "decorador",
        Token.Name.Tag: "etiqueta",
        Token.Name.Attribute: "atributo",
        Token.Name.Variable: "atributo",
        Token.Operator.Word: "palabra",
        Token.Operator: "operador",
        Token.Generic.Heading: "titulo",
        Token.Generic.Subheading: "titulo",
        Token.Generic.Inserted: "agregado",
        Token.Generic.Deleted: "borrado",
    }


def tipo(ruta):
    """Qué es: "imagen", "markdown", "texto", "binario", "grande" (no se muestra) o "falta"."""
    try:
        tam = os.path.getsize(ruta)
    except OSError:
        return "falta"
    ext = os.path.splitext(ruta)[1].lower()
    if ext in EXT_IMAGEN:
        return "imagen"
    if tam > TOPE_TEXTO:
        return "grande"
    try:
        with open(ruta, "rb") as f:
            principio = f.read(8192)
    except OSError:
        return "falta"
    if b"\0" in principio:
        return "binario"
    return "markdown" if ext in EXT_MARKDOWN else "texto"


def _estilo(token):
    while token is not None:
        if token in _POR_TOKEN:
            return _POR_TOKEN[token]
        token = token.parent
    return None


def partes(texto, nombre):
    """(nombre del lenguaje o None, [(estilo o None, fragmento), …]). Los fragmentos, pegados, son el texto tal cual."""
    if not HAY_COLORES or len(texto) > TOPE_COLORES:
        return None, [(None, texto)]
    try:
        lexer = get_lexer_for_filename(nombre, texto, stripnl=False, ensurenl=False)
    except ClassNotFound:
        lexer = TextLexer(stripnl=False, ensurenl=False)
    lenguaje = None if isinstance(lexer, TextLexer) else lexer.name
    salida = []
    for token, fragmento in lexer.get_tokens(texto):
        estilo = _estilo(token)
        if salida and salida[-1][0] == estilo:  # juntar los seguidos del mismo estilo: menos etiquetas que poner
            salida[-1] = (estilo, salida[-1][1] + fragmento)
        else:
            salida.append((estilo, fragmento))
    return lenguaje, salida
