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
    Pregunta("len", "Devuelve cuántos elementos tiene una lista", "Python"),
    Pregunta("strip", "Saca los espacios del principio y del final de un texto", "Python"),
    Pregunta("enumerate", "Recorre una lista dándote cada elemento con su posición", "Python"),
    Pregunta("isinstance", "Dice si un objeto es de un tipo (o de uno que hereda de él)", "Python"),
    Pregunta("sorted", "Devuelve una lista nueva, ordenada, sin tocar la original", "Python"),
    Pregunta("startswith", "Dice si un texto empieza con otro", "Python"),
    Pregunta("zip", "Junta dos listas de a pares", "Python"),
    Pregunta("splitlines", "Parte un texto en sus renglones", "Python"),
    Pregunta("push", "Agrega un elemento al final de un arreglo", "JavaScript"),
    Pregunta("filter", "Devuelve un arreglo nuevo solo con los elementos que cumplen una condición", "JavaScript"),
    Pregunta("reduce", "Recorre un arreglo acumulando un solo valor", "JavaScript"),
    Pregunta("splice", "Saca o mete elementos en el medio de un arreglo, cambiándolo", "JavaScript"),
    Pregunta("parseInt", "Convierte un texto en un número entero", "JavaScript"),
    Pregunta("setTimeout", "Corre una función después de unos milisegundos", "JavaScript"),
    Pregunta("querySelector", "Busca en la página el primer elemento que cumple un selector CSS", "JavaScript"),
    Pregunta("addEventListener", "Hace que un elemento escuche un evento, como un clic", "JavaScript"),
    Pregunta("toUpperCase", "Pasa un texto a mayúsculas", "JavaScript"),
    Pregunta("fetch", "Pide algo por la red y devuelve una promesa", "JavaScript"),
    Pregunta("includes", "Dice si un arreglo o un texto contiene algo", "JavaScript"),
    Pregunta("printf", "Escribe un texto con formato en la salida", "C"),
    Pregunta("malloc", "Pide memoria y te devuelve un puntero a ella", "C"),
    Pregunta("strlen", "Cuenta los caracteres de un texto, hasta el cero del final", "C"),
    Pregunta("append", "Agrega elementos al final de un slice y devuelve el nuevo", "Go"),
    Pregunta("unwrap", "Saca el valor de un Option o un Result, o hace que el programa entre en pánico", "Rust"),
]

_SUFIJOS = {
    ".py": "python",
    ".js": "jsdoc", ".jsx": "jsdoc", ".mjs": "jsdoc", ".cjs": "jsdoc", ".ts": "jsdoc", ".tsx": "jsdoc", ".php": "jsdoc",
    ".go": "go",
    ".rs": "rust",
}  # fmt: skip

# /** descripción */ y después la función: function nombre(, const nombre = (…) =>, o un método nombre(…) {
_JSDOC = re.compile(
    r"/\*\*((?:(?!\*/).){1,2000}?)\*/\s*"
    r"(?:export\s+)?(?:default\s+)?(?:public\s+|private\s+|protected\s+|static\s+|async\s+)*"
    r"(?:function\s*\*?\s*([A-Za-z_$][\w$]*)"
    r"|(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:function\b|\([^)]*\)\s*(?::[^=]{1,80})?=>|[A-Za-z_$][\w$]*\s*=>)"
    r"|([A-Za-z_$][\w$]*)\s*\([^)]*\)\s*(?::[^{;]{1,80})?\{)",
    re.S,
)
_GO = re.compile(r"((?:^[ \t]*//[^\n]*\n)+)func\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w*)\s*[\[(]", re.M)
_RUST = re.compile(
    r"((?:^[ \t]*///[^\n]*\n)+)(?:[ \t]*#\[[^\n]*\n)*[ \t]*(?:pub(?:\([^)]*\))?\s+)?(?:const\s+)?(?:async\s+)?(?:unsafe\s+)?"
    r"fn\s+([A-Za-z_]\w*)",
    re.M,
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
    except (SyntaxError, ValueError, RecursionError):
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


def de_jsdoc(texto, donde):
    preguntas = []
    for m in _JSDOC.finditer(texto):
        nombre = next(g for g in m.groups()[1:] if g)
        lineas = (linea.strip().lstrip("*").strip() for linea in m.group(1).splitlines())
        descripcion = "\n".join(linea for linea in lineas if not linea.startswith("@"))
        if nombre_valido(nombre) and (pista := pista_de(descripcion, nombre)):
            preguntas.append(Pregunta(nombre, pista, f"{donde}:{_linea(texto, m.start(2) if m.group(2) else m.end())}"))
    return preguntas


def _de_comentarios(texto, donde, patron, marca):
    preguntas = []
    for m in patron.finditer(texto):
        nombre = m.group(2)
        descripcion = "\n".join(linea.strip()[len(marca) :].strip() for linea in m.group(1).splitlines())
        if nombre_valido(nombre) and (pista := pista_de(descripcion, nombre)):
            preguntas.append(Pregunta(nombre, pista, f"{donde}:{_linea(texto, m.start(2))}"))
    return preguntas


LECTORES = {
    "python": de_python,
    "jsdoc": de_jsdoc,
    "go": lambda texto, donde: _de_comentarios(texto, donde, _GO, "//"),
    "rust": lambda texto, donde: _de_comentarios(texto, donde, _RUST, "///"),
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
        for p in LECTORES[_SUFIJOS[ruta.suffix.lower()]](texto, str(ruta.relative_to(raiz))):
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
