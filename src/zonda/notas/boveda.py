"""El vault: lectura de las notas (en un hilo) y el índice de enlaces."""

import os
import re
import stat
from urllib.parse import unquote

from zonda.archivos import enlace_afuera, leer_texto, nombre_visible
from zonda.config import leer_json
from zonda.notas.texto import (
    RE_CERCADO,
    RE_CODIGO_LINEA,
    RE_MDLINK,
    RE_TAG,
    RE_TAREA,
    RE_VALLA,
    RE_WIKI,
    frontmatter,
    lineas_md,
)


class Indice:
    """Una foto del vault: qué notas y adjuntos hay, y quién enlaza a quién."""

    def __init__(self, notas=None, otros=(), carpetas=()):
        self.notas = notas or {}
        self.otros, self.carpetas = list(otros), list(carpetas)
        self.firma = hash((tuple(sorted(self.notas)), tuple(self.otros), tuple(self.carpetas)))
        self.por_nombre, self.por_ruta, self.sufijos, self.alias = {}, {}, {}, {}
        self.adjuntos, self.sufijos_adj = {}, {}
        for rel, info in self.notas.items():
            sin = rel[:-3].lower()
            self.por_nombre.setdefault(os.path.basename(sin), []).append(rel)
            self.por_ruta[sin] = rel
            for k in range(1, sin.count("/") + 1):
                self.sufijos.setdefault(sin.split("/", k)[k], []).append(rel)
            for a in info["alias"]:
                self.alias.setdefault(a.lower(), rel)
        for rel in self.otros:
            bajo = rel.lower()
            self.adjuntos.setdefault(os.path.basename(bajo), []).append(rel)
            self.sufijos_adj.setdefault(bajo, []).append(rel)
            for k in range(1, bajo.count("/") + 1):
                self.sufijos_adj.setdefault(bajo.split("/", k)[k], []).append(rel)
        self.entrantes = {}
        for rel, info in self.notas.items():
            for destino in info["enlaces"]:
                d = self.resolver(destino, rel)
                if d and d != rel:
                    self.entrantes.setdefault(d, set()).add(rel)

    @staticmethod
    def _cercana(candidatas, desde):
        if len(candidatas) <= 1:
            return candidatas[0] if candidatas else None
        carpeta = os.path.dirname(desde or "")
        return min(candidatas, key=lambda r: (os.path.dirname(r) != carpeta, r.count("/"), r))

    def resolver(self, destino, desde=None):
        """[[destino]] → la nota a la que apunta (como Obsidian: por ruta, por nombre o por alias), o None."""
        destino = destino.replace("\\|", "|").split("|")[0].split("#")[0].strip()
        if not destino:
            return None
        clave = destino.lower()
        if clave.endswith(".md"):
            clave = clave[:-3]
        if clave.startswith("/"):
            return self.por_ruta.get(clave.lstrip("/"))
        if "/" in clave:
            candidatas = [self.por_ruta[clave]] if clave in self.por_ruta else self.sufijos.get(clave, [])
        else:
            candidatas = self.por_nombre.get(clave) or ([self.alias[clave]] if clave in self.alias else [])
        return self._cercana(candidatas, desde)

    def adjunto(self, destino, desde=None):
        clave = destino.split("|")[0].split("#")[0].strip().lower().lstrip("/")
        if not clave:
            return None
        return self._cercana(self.sufijos_adj.get(clave, []) if "/" in clave else self.adjuntos.get(clave, []), desde)

    def con_etiqueta(self, etiqueta):
        etiqueta = etiqueta.lower().lstrip("#")
        return [r for r, n in self.notas.items() if any(t == etiqueta or t.startswith(etiqueta + "/") for t in n["tags"])]


class Boveda:
    """Un vault de Obsidian: una carpeta con notas .md (las carpetas que empiezan con punto no cuentan)."""

    SALTEAR = {"node_modules", "__pycache__"}

    def __init__(self, raiz):
        self.raiz = os.path.realpath(raiz)
        self.nombre = os.path.basename(self.raiz)
        self.i = Indice()
        self.config = leer_json(os.path.join(self.raiz, ".obsidian", "app.json"), {})

    def ruta(self, rel):
        return os.path.join(self.raiz, rel)

    def afuera(self, rel):
        """Si esa nota es un enlace a un archivo de afuera del vault: escanear() no la da, pero se puede llegar igual."""
        return enlace_afuera(self.ruta(rel), self.raiz)

    def refrescar(self, rel):
        """Vuelve a leer una nota que acabamos de escribir (sus propiedades y tareas, para Dataview)."""
        try:
            self.i.notas[rel] = self._leer(rel, os.stat(self.ruta(rel)).st_mtime)
        except OSError:
            return
        getattr(self.i, "paginas_dv", {}).pop(rel, None)

    def rel_de(self, ruta):
        """La ruta relativa al vault, o None si el archivo está afuera."""
        ruta = os.path.realpath(ruta)
        return os.path.relpath(ruta, self.raiz) if ruta.startswith(self.raiz + os.sep) else None

    def escanear(self):
        """Recorre el vault (se llama desde un hilo). Solo vuelve a leer las notas que cambiaron."""
        notas, otros, carpetas = {}, [], []
        previas = self.i.notas
        for raiz, dirs, archivos in os.walk(self.raiz):
            # Sin los nombres que no son UTF-8: GTK no los puede mostrar (ver nombre_visible)
            dirs[:] = [d for d in dirs if not d.startswith(".") and d not in self.SALTEAR and nombre_visible(d) == d]
            rel_dir = os.path.relpath(raiz, self.raiz)
            rel_dir = "" if rel_dir == "." else rel_dir
            if rel_dir:
                carpetas.append(rel_dir)
            for nombre in archivos:
                if nombre.startswith(".") or nombre_visible(nombre) != nombre:
                    continue
                rel = os.path.join(rel_dir, nombre)
                if nombre.lower().endswith(".md"):
                    completa = os.path.join(raiz, nombre)
                    if enlace_afuera(completa, self.raiz):
                        continue  # un enlace a un archivo de afuera del vault (~/.ssh/…): no se lee ni se muestra
                    try:
                        info = os.stat(completa)
                    except OSError:
                        continue
                    if not stat.S_ISREG(info.st_mode):
                        continue  # un enlace a /dev/zero o a una tubería: no es una nota y leerlo no termina
                    mtime = info.st_mtime
                    previa = previas.get(rel)
                    notas[rel] = previa if previa and previa["mtime"] == mtime else self._leer(rel, mtime)
                else:
                    otros.append(rel)
        return Indice(notas, otros, carpetas)

    def _leer(self, rel, mtime):
        try:
            texto = leer_texto(self.ruta(rel), tope=3_000_000)
        except OSError:
            texto = ""
        originales = frontmatter(lineas_md(texto[:20000]))[0]
        props = dict((k.lower(), v) for k, v in originales)
        alias = props.get("aliases") or props.get("alias") or []
        etiquetas = props.get("tags") or props.get("tag") or []
        alias = [alias] if isinstance(alias, str) else alias
        etiquetas = re.split(r"[,\s]+", etiquetas) if isinstance(etiquetas, str) else etiquetas
        limpio = RE_CODIGO_LINEA.sub("", RE_CERCADO.sub("", texto))
        enlaces = {m.group(1) for m in RE_WIKI.finditer(limpio)}
        base = os.path.dirname(rel)
        for m in RE_MDLINK.finditer(limpio):
            url = unquote(m.group(1))
            if re.match(r"^[a-z][a-z0-9+.-]*:", url, re.I):
                continue
            relativa = os.path.normpath(os.path.join(base, url))
            enlaces.add("/" + (relativa if os.path.exists(self.ruta(relativa)) else os.path.normpath(url).lstrip("/")))
        tags = {str(t).lower().lstrip("#") for t in etiquetas if t} | {m.group(1).lower() for m in RE_TAG.finditer(limpio)}
        # Las tareas (- [ ] …) con su número de línea, para las consultas TASK de Dataview
        tareas, valla = [], None
        for n, linea in enumerate(texto.replace("\r", "").split("\n")):
            m = RE_VALLA.match(linea)
            if m:
                valla = None if valla and m.group(2).startswith(valla) else (valla or m.group(2)[:3])
                continue
            if not valla:
                m = RE_TAREA.match(linea)
                if m:
                    tareas.append((n, m.group(1), (m.group(2) or "").strip()))
        return {
            "mtime": mtime,
            "enlaces": enlaces,
            "tags": tags,
            "alias": [str(a) for a in alias if a],
            "props": originales,
            "tareas": tareas,
        }
