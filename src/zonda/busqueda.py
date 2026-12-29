"""Buscar un texto en todos los archivos de un proyecto, con git grep: respeta lo que git ignora y, sin repo, también anda.

Sin interfaz: se recorre desde un hilo y se puede cancelar en cualquier momento.
"""

import os
import re
import subprocess
from typing import NamedTuple

from zonda.archivos import nombre_visible
from zonda.git import entorno_git

TOPE = 2000  # coincidencias: con más, conviene escribir algo más preciso
ANCHO = 240  # letras que se muestran de cada renglón (uno de un archivo minificado puede tener un millón)
_ENTRADA = re.compile(rb"([^\0]+)\0(\d+)[\0:](\d+)[\0:](.*)", re.DOTALL)


class Coincidencia(NamedTuple):
    ruta: str  # relativa a la carpeta del proyecto
    linea: int
    texto: str  # el renglón, sin la sangría y recortado si es larguísimo
    desde: int  # dónde empieza lo encontrado, en ese texto


def leer_entrada(entrada):
    """Una línea de git grep -z --column → Coincidencia, o None si no se entiende (un nombre de archivo con un salto de
    línea, por ejemplo) o si apunta afuera del proyecto."""
    m = _ENTRADA.fullmatch(entrada)
    if not m:
        return None
    ruta = os.fsdecode(m[1])
    if ruta.startswith("/") or ".." in ruta.split("/"):
        return None
    renglon, columna = m[4].rstrip(b"\r\n"), int(m[3]) - 1
    antes = renglon[max(0, columna - 4 * ANCHO) : columna].decode("utf-8", "replace")
    antes = antes.lstrip() if columna <= 4 * ANCHO else antes
    if len(antes) > ANCHO // 3:
        antes = "…" + antes[-ANCHO // 3 :]
    resto = renglon[columna : columna + 4 * ANCHO].decode("utf-8", "replace")
    resto = resto if len(resto) <= ANCHO else resto[:ANCHO] + "…"
    return Coincidencia(ruta, int(m[2]), nombre_visible((antes + resto).replace("\0", "")), len(antes))


class Busqueda:
    """for c in Busqueda(...): cada coincidencia. Al terminar, error dice si la expresión no es válida, y hay_mas si se
    cortó en TOPE."""

    def __init__(self, raiz, texto, con_git=True, mayusculas=False, expresion=False):
        self.error = self.hay_mas = self.cancelada = False
        self.proceso = None
        self.cmd = ["git", "-C", str(raiz), "grep", "-n", "--column", "-z", "-I", "--no-color", "--no-full-name"]
        self.cmd += ["--untracked"] if con_git else ["--no-index", "--exclude-standard"]
        self.cmd += ["-E" if expresion else "-F"] + ([] if mayusculas else ["-i"]) + ["-e", texto, "--", "."]
        if not con_git:  # no hay .gitignore que lo diga
            self.cmd += [":(exclude,glob)**/node_modules/**", ":(exclude,glob)**/.git/**"]

    def __iter__(self):
        if self.cancelada:
            return
        try:
            self.proceso = subprocess.Popen(
                self.cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=entorno_git()
            )
        except OSError:
            self.error = True
            return
        try:
            if self.cancelada:  # justo mientras arrancaba
                return
            n = 0
            for entrada in self.proceso.stdout:
                if self.cancelada:
                    return
                if c := leer_entrada(entrada):
                    if n == TOPE:
                        self.hay_mas = True
                        return
                    n += 1
                    yield c
            self.error = self.proceso.wait() > 1 and not self.cancelada  # 1 es «no encontró nada»
        finally:
            if self.proceso.poll() is None:
                self.proceso.kill()
            self.proceso.stdout.close()
            self.proceso.wait()

    def cancelar(self):
        self.cancelada = True
        if self.proceso and self.proceso.poll() is None:
            self.proceso.kill()
