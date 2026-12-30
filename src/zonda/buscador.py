"""El buscador rápido (Ctrl+Shift+P): qué se puede encontrar y en qué orden se muestra. Sin interfaz.

Lo que escribes se parte en palabras y tienen que estar todas, en cualquier orden y sin fijarse en mayúsculas ni tildes:
«panel ui» encuentra ui/panel.py. Si no alcanza, se busca con letras salteadas: «revgit» encuentra revisor_git.py.
"""

import heapq
import os
import re
import unicodedata
from typing import NamedTuple

from zonda.archivos import enlace_afuera
from zonda.git import salida_de

MAX_ARCHIVOS = 100_000
SIN_ENTRAR = {"node_modules", "__pycache__", "venv", "target", "vendor"}  # en una carpeta sin git, que no dice qué ignorar
TIPOS = ("proyecto", "sesion", "accion", "nota", "archivo")  # a igual parecido, primero lo que hay menos


def normal(texto):
    """Para comparar: en minúsculas y sin tildes («Rústico» lo encuentra «rustico»)."""
    if texto.isascii():
        return texto.lower()
    return "".join(c for c in unicodedata.normalize("NFKD", texto.lower()) if not unicodedata.combining(c))


class Hallable(NamedTuple):
    """Algo que se puede encontrar. valor: lo que recibe quien lo abre (un proyecto, una ruta, una función…)."""

    tipo: str
    nombre: str
    detalle: str
    valor: object
    corto: str  # el nombre y todo junto, ya pasados por normal()
    todo: str


def hallable(tipo, nombre, detalle, valor, claves=""):
    """claves: otras palabras con las que se lo encuentra, y que no se ven."""
    corto = normal(nombre)
    return Hallable(tipo, nombre, detalle, valor, corto, f"{corto} {normal(detalle)} {normal(claves)}")


def de_ruta(tipo, rel):
    carpeta, nombre = os.path.split(rel)
    corto = normal(nombre)
    return Hallable(tipo, nombre, carpeta, rel, corto, normal(rel) if carpeta else corto)


def separar_linea(consulta):
    """«app.py:120» → («app.py», 120): el archivo, en esa línea."""
    m = re.fullmatch(r"(.*\S):(\d{1,7})", consulta.strip())
    return (m[1], int(m[2])) if m else (consulta, None)


def _puntos(h, palabras):
    """Cuánto se parece (menos es mejor), o None si le falta alguna palabra."""
    corto, todo = h.corto, h.todo
    total = 0
    for p in palabras:
        if p not in todo:
            return None
        i = corto.find(p)
        if i == 0:
            total += 0 if len(p) == len(corto) else 1
        elif i > 0:
            total += 3 if corto[i - 1].isalnum() else 2
        else:
            total += 6
    return total, TIPOS.index(h.tipo), len(todo)


def _salteadas(letras, texto):
    """Las letras están todas, en ese orden. Devuelve qué tan juntas (menos es mejor), o None."""
    inicio = i = texto.find(letras[0])
    if i < 0:
        return None
    for c in letras[1:]:
        i = texto.find(c, i + 1)
        if i < 0:
            return None
    return i - inicio


def buscar(hallables, consulta, tope=50):
    """Lo que se parece a la consulta, lo más parecido primero."""
    palabras = normal(consulta).split()
    if not palabras:
        return []
    con_puntos = ((p, i) for i, h in enumerate(hallables) if (p := _puntos(h, palabras)) is not None)
    salen = [i for _, i in heapq.nsmallest(tope, con_puntos)]
    letras = "".join(palabras)
    if len(salen) < 5 and len(letras) > 2:
        ya = set(salen)
        otras = (
            ((s, TIPOS.index(h.tipo), len(h.todo)), i)
            for i, h in enumerate(hallables)
            if i not in ya and (s := _salteadas(letras, h.corto)) is not None
        )
        salen += [i for _, i in heapq.nsmallest(tope - len(salen), otras)]
    return [hallables[i] for i in salen]


def archivos(raiz, con_git):
    """Los archivos de un proyecto, relativos a su carpeta: con git, los que no están ignorados. Para llamar desde un hilo."""
    if con_git:
        salida = salida_de(["git", "-C", str(raiz), "ls-files", "-z", "--cached", "--others", "--exclude-standard"])
        # Uno en conflicto sale una vez por versión: sin repetidos y en el mismo orden
        return list(dict.fromkeys(filter(None, salida.split("\0"))))[:MAX_ARCHIVOS]
    return recorrer(raiz)


def recorrer(raiz, extension=""):
    """Los archivos de una carpeta sin git, sin entrar en las ocultas."""
    raiz, salen = str(raiz), []
    for carpeta, dentro, nombres in os.walk(raiz):
        dentro[:] = sorted(d for d in dentro if not d.startswith(".") and d not in SIN_ENTRAR)
        rel = os.path.relpath(carpeta, raiz)
        for n in sorted(nombres):
            if n.endswith(extension):
                salen.append(n if rel == "." else os.path.join(rel, n))
        if len(salen) >= MAX_ARCHIVOS:
            break
    return salen[:MAX_ARCHIVOS]


def notas(vault):
    """Las notas de un vault, menos las que son enlaces a un archivo de afuera (igual que Boveda.escanear)."""
    return [r for r in recorrer(vault, ".md") if not enlace_afuera(os.path.join(vault, r), vault)]
