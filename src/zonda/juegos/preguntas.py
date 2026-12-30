"""Las preguntas de «La función perdida»: qué hace una función de tu proyecto (lo que dice su descripción) y cómo se
llama, para adivinarlo letra por letra.

El código del proyecto es ajeno: solo se lee, nunca se corre. Python se lee con `ast` (que arma el árbol sin ejecutar
nada); JavaScript, TypeScript, PHP, Go y Rust, con el comentario que va justo antes de la función. No se siguen enlaces
simbólicos, y hay tope de archivos y de tamaño, así un repo enorme no traba nada (igual se busca fuera del hilo de GTK).
Si el proyecto no tiene funciones descritas, quedan las de siempre (GENERALES)."""

import ast
import os
import random
import re
from dataclasses import dataclass
from pathlib import Path

from zonda.archivos import nombre_visible
from zonda.idioma import tr

TOPE_ARCHIVOS = 2000
TOPE_CARPETAS = 4000  # si el proyecto es tu carpeta personal, no recorre el disco entero
TOPE_BYTES = 300_000
NO_ENTRAR = {
    "node_modules", "venv", "env", "__pycache__", "dist", "build", "target", "vendor", "site-packages", "coverage",
}  # fmt: skip
LARGO = (4, 24)  # letras del nombre: con menos es adivinar a ciegas, con más no entra
PISTA = (12, 160)


@dataclass(frozen=True)
class Pregunta:
    nombre: str  # lo que hay que adivinar
    pista: str  # qué hace
    donde: str = ""  # archivo y línea, o de qué lenguaje es una de las generales


# Por si el proyecto no tiene funciones descritas: las de todos los días
GENERALES = [
    Pregunta("len", tr("Devuelve cuántos elementos tiene una lista"), "Python"),
    Pregunta("strip", tr("Saca los espacios del principio y del final de un texto"), "Python"),
    Pregunta("enumerate", tr("Recorre una lista dándote cada elemento con su posición"), "Python"),
    Pregunta("isinstance", tr("Dice si un objeto es de un tipo (o de uno que hereda de él)"), "Python"),
    Pregunta("sorted", tr("Devuelve una lista nueva, ordenada, sin tocar la original"), "Python"),
    Pregunta("startswith", tr("Dice si un texto empieza con otro"), "Python"),
    Pregunta("zip", tr("Junta dos listas de a pares"), "Python"),
    Pregunta("splitlines", tr("Parte un texto en sus renglones"), "Python"),
    Pregunta("push", tr("Agrega un elemento al final de un arreglo"), "JavaScript"),
    Pregunta("filter", tr("Devuelve un arreglo nuevo solo con los elementos que cumplen una condición"), "JavaScript"),
    Pregunta("reduce", tr("Recorre un arreglo acumulando un solo valor"), "JavaScript"),
    Pregunta("splice", tr("Saca o mete elementos en el medio de un arreglo, cambiándolo"), "JavaScript"),
    Pregunta("parseInt", tr("Convierte un texto en un número entero"), "JavaScript"),
    Pregunta("setTimeout", tr("Corre una función después de unos milisegundos"), "JavaScript"),
    Pregunta("querySelector", tr("Busca en la página el primer elemento que cumple un selector CSS"), "JavaScript"),
    Pregunta("addEventListener", tr("Hace que un elemento escuche un evento, como un clic"), "JavaScript"),
    Pregunta("toUpperCase", tr("Pasa un texto a mayúsculas"), "JavaScript"),
    Pregunta("fetch", tr("Pide algo por la red y devuelve una promesa"), "JavaScript"),
    Pregunta("includes", tr("Dice si un arreglo o un texto contiene algo"), "JavaScript"),
    Pregunta("printf", tr("Escribe un texto con formato en la salida"), "C"),
    Pregunta("malloc", tr("Pide memoria y te devuelve un puntero a ella"), "C"),
    Pregunta("strlen", tr("Cuenta los caracteres de un texto, hasta el cero del final"), "C"),
    Pregunta("append", tr("Agrega elementos al final de un slice y devuelve el nuevo"), "Go"),
    Pregunta("unwrap", tr("Saca el valor de un Option o un Result, o hace que el programa entre en pánico"), "Rust"),
]

_SUFIJOS = {
    ".py": "python",
    ".js": "jsdoc", ".jsx": "jsdoc", ".mjs": "jsdoc", ".cjs": "jsdoc", ".ts": "jsdoc", ".tsx": "jsdoc", ".php": "jsdoc",
    ".go": "go",
    ".rs": "rust",
}  # fmt: skip

# Lo que viene después de la descripción: function nombre(, const nombre = (…) =>, o un método nombre(…) {
# Todas con topes y sin repeticiones que se pisen: re no suelta el candado de Python, y una búsqueda lenta en un archivo
# raro congela la ventana aunque corra en un hilo.
_JS = re.compile(
    r"\s*(?:export\s+)?(?:default\s+)?(?:public\s+|private\s+|protected\s+|static\s+|async\s+)*"
    r"(?:function(?:\s*\*)?\s*([A-Za-z_$][\w$]*)"
    r"|(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?"
    r"(?:function\b|\([^)]{0,500}\)\s*(?::[^=]{1,80})?=>|[A-Za-z_$][\w$]*\s*=>)"
    r"|([A-Za-z_$][\w$]*)\s*\([^)]{0,500}\)\s*(?::[^{;]{1,80})?\{)",
)
_GO = re.compile(r"func\s+(?:\([^)\n]{0,200}\)\s*)?([A-Za-z_]\w*)\s*[\[(]")
_RUST = re.compile(
    r"[ \t]*(?:pub(?:\([^)]{0,200}\))?\s+)?(?:const\s+)?(?:async\s+)?(?:unsafe\s+)?fn\s+([A-Za-z_]\w*)",
)
_PALABRAS_JS = {"if", "for", "while", "switch", "catch", "function", "return", "constructor", "super", "else"}


def pista_de(texto, nombre=""):
    """La primera oración de una descripción, en una línea; None si no sirve como pista (muy corta, muy larga, o dice
    el nombre, que es lo que hay que adivinar)."""
    parrafo = re.split(r"\n\s*\n", (texto or "").strip())[0]
    linea = " ".join(parrafo.replace("`", "").split())  # sin el Markdown de `código`
    if nombre and re.match(rf"{re.escape(nombre)}\b", linea):  # «Limpiar vacía…» (Go y Rust nombran la función)
        linea = linea[len(nombre) :].lstrip(" :,-—")
        linea = linea[:1].upper() + linea[1:]
    oracion = re.split(r"(?<=[.!?])\s", linea)[0].rstrip(".")
    if not PISTA[0] <= len(oracion) <= PISTA[1]:
        return None
    sin_guiones = nombre.replace("_", " ").lower()
    if nombre and (nombre.lower() in oracion.lower() or sin_guiones in oracion.lower()):
        return None
    return oracion


def nombre_valido(nombre):
    letras = sum(c.isalpha() for c in nombre)
    return (
        LARGO[0] <= letras <= LARGO[1]
        and nombre.isascii()
        and not nombre.startswith("__")
        and not nombre.lower().startswith("test")
        and nombre not in _PALABRAS_JS
    )


def de_python(texto, donde):
    try:
        arbol = ast.parse(texto)
    except (SyntaxError, ValueError, RecursionError, MemoryError):  # MemoryError: «Parser stack overflowed»
        return []
    preguntas = []
    for nodo in ast.walk(arbol):
        if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)) and nombre_valido(nodo.name):
            pista = pista_de(ast.get_docstring(nodo), nodo.name)
            if pista:
                preguntas.append(Pregunta(nodo.name, pista, f"{donde}:{nodo.lineno}"))
    return preguntas


def _linea(texto, posicion):
    return texto.count("\n", 0, posicion) + 1


def _jsdocs(texto):
    """(descripción, dónde termina) de cada /** … */ de hasta 2000 letras."""
    fin = 0
    while (inicio := texto.find("/**", fin)) >= 0 and (cierre := texto.find("*/", inicio + 3)) >= 0:
        fin = cierre + 2
        if cierre - inicio - 3 > 2000:  # era un «/**» suelto (un patrón como 'src/**'): la descripción empieza más abajo
            inicio = texto.find("/**", cierre - 2003, cierre)
        if inicio >= 0 and cierre - inicio - 3 >= 1:
            yield texto[inicio + 3 : cierre], fin


def de_jsdoc(texto, donde):
    preguntas = []
    for doc, fin in _jsdocs(texto):
        if not (m := _JS.match(texto, fin)):
            continue
        nombre = next(g for g in m.groups() if g)
        lineas = (linea.strip().lstrip("*").strip() for linea in doc.splitlines())
        descripcion = "\n".join(linea for linea in lineas if not linea.startswith("@"))
        if nombre_valido(nombre) and (pista := pista_de(descripcion, nombre)):
            preguntas.append(Pregunta(nombre, pista, f"{donde}:{_linea(texto, m.start(1) if m.group(1) else m.end())}"))
    return preguntas


def _de_comentarios(texto, donde, patron, marca, atributo=None):
    """Las funciones con un bloque de comentarios justo arriba (en Rust puede haber atributos en el medio, `#[…]`). Línea
    por línea: una sola expresión para el bloque y la función tardaba segundos con miles de comentarios seguidos."""
    preguntas, comentarios, con_atributo, pos = [], [], False, 0
    for linea in texto.split("\n"):
        inicio, pos = pos, pos + len(linea) + 1
        limpia = linea.lstrip(" \t")
        if limpia.startswith(marca):
            if con_atributo:
                comentarios, con_atributo = [], False
            comentarios.append(limpia[len(marca) :].strip())
            continue
        if not comentarios:
            continue
        if atributo and limpia.startswith(atributo):
            con_atributo = True
            continue
        if m := patron.match(texto, inicio):
            nombre = m.group(1)
            if nombre_valido(nombre) and (pista := pista_de("\n".join(comentarios), nombre)):
                preguntas.append(Pregunta(nombre, pista, f"{donde}:{_linea(texto, m.start(1))}"))
        comentarios, con_atributo = [], False
    return preguntas


LECTORES = {
    "python": de_python,
    "jsdoc": de_jsdoc,
    "go": lambda texto, donde: _de_comentarios(texto, donde, _GO, "//"),
    "rust": lambda texto, donde: _de_comentarios(texto, donde, _RUST, "///", "#["),
}


def archivos(raiz, tope=TOPE_ARCHIVOS):
    """Los archivos de código del proyecto que se pueden leer: sin carpetas ocultas ni de dependencias, sin seguir
    enlaces simbólicos y sin los muy grandes (suelen ser generados)."""
    vistos = 0
    for numero, (carpeta, subcarpetas, nombres) in enumerate(os.walk(raiz, followlinks=False)):
        if numero >= TOPE_CARPETAS:
            return
        subcarpetas[:] = sorted(s for s in subcarpetas if not s.startswith(".") and s not in NO_ENTRAR)
        for nombre in sorted(nombres):
            ruta = Path(carpeta) / nombre
            if ruta.suffix.lower() not in _SUFIJOS or ruta.name.endswith((".min.js", ".d.ts")):
                continue
            try:
                info = ruta.lstat()
            except OSError:
                continue
            if not ruta.is_symlink() and ruta.is_file() and info.st_size <= TOPE_BYTES:
                yield ruta
                vistos += 1
                if vistos >= tope:
                    return


def del_proyecto(raiz):
    """Las preguntas que salen de las funciones descritas del proyecto, sin nombres repetidos."""
    raiz = Path(raiz)
    preguntas = {}
    for ruta in archivos(raiz):
        try:
            texto = ruta.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for p in LECTORES[_SUFIJOS[ruta.suffix.lower()]](texto, nombre_visible(ruta.relative_to(raiz))):
            preguntas.setdefault(p.nombre.lower(), p)
    return list(preguntas.values())


def mezcladas(raiz=None, azar=random):
    """(preguntas en desorden, si son del proyecto): las del proyecto si hay al menos unas cuantas; si no, las
    generales."""
    propias = del_proyecto(raiz) if raiz and Path(raiz).is_dir() else []
    del_proyecto_ = len(propias) >= 5
    lista = propias if del_proyecto_ else list(GENERALES)
    azar.shuffle(lista)
    return lista, del_proyecto_
