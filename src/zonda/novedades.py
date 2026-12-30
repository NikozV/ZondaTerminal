"""Novedades: qué cambió desde la versión que tenías, para contártelo al abrir Zonda después de actualizarla.

La fuente es novedades.md, que viaja dentro del paquete: una sección por versión (lo nuevo, las mejoras, los
arreglos) y arriba «Sin publicar», lo de develop que todavía no salió en una versión: eso es lo que ve la Beta.

En la carpeta de datos queda novedades.json con la versión que ya te contó y las huellas de las líneas que viste.
Al abrir con una versión más nueva se muestra lo de las versiones que no tenías. En la Beta, además, las líneas de
«Sin publicar» que todavía no viste (la versión no cambia entre un push y otro: lo que cambia son las líneas).

Sin novedades.json (la primera vez) no se cuenta nada si Zonda recién se instala. Si ya tenías datos, vienes de una
versión de antes de este cartel: se cuenta lo de la versión que abriste.
"""

import functools
import hashlib
import html
import re
from dataclasses import dataclass, field

from zonda import AQUI, idioma
from zonda.config import DIR
from zonda.idioma import tr

FUENTE = AQUI / "novedades.md"
EN_INGLES = AQUI / "novedades.en.md"
VISTAS = DIR / "novedades.json"
RE_VERSION = re.compile(r"(\d+\.\d+\.\d+)(?:\s*·\s*(\d{4})-(\d{2})-(\d{2}))?")
RE_ITEM = re.compile(r"\s*[-*]\s+(.*)")
MESES = tr("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre").split()
# El color de cada grupo (pasa por tono() al dibujarse); los que no están aquí van en gris
COLORES = {"Nuevo": "#a78bfa", "Mejoras": "#539bf5", "Arreglos": "#57ab5a", "Seguridad": "#f0883e"}
# Los títulos de novedades.md están en español: así se muestran en el idioma de la interfaz
TITULOS = {
    "Nuevo": tr("Nuevo"),
    "Mejoras": tr("Mejoras"),
    "Arreglos": tr("Arreglos"),
    "Seguridad": tr("Seguridad"),
    "Cambios": tr("Cambios"),
}


@dataclass
class Seccion:
    version: str | None  # None: «Sin publicar»
    fecha: str = ""  # «11 de diciembre de 2026»
    grupos: list = field(default_factory=list)  # [(título, [líneas])]

    def lineas(self):
        return [linea for _, lineas in self.grupos for linea in lineas]


def tupla(version):
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", version or "")
    return tuple(int(x) for x in m.groups()) if m else None


def leer(texto):
    """Las secciones de novedades.md, de la más nueva a la más vieja, sin las que quedaron vacías."""
    texto = re.sub(r"<!--.*?-->", "", texto, flags=re.S)
    secciones, seccion, grupo, sigue = [], None, None, False
    for linea in texto.splitlines():
        if linea.startswith("## "):
            titulo = linea[3:].strip()
            m = RE_VERSION.fullmatch(titulo)
            if m:
                anio, mes, dia = m.group(2, 3, 4)
                fecha = (
                    tr("{dia} de {mes} de {anio}", dia=int(dia), mes=MESES[int(mes) - 1], anio=anio)
                    if anio and 1 <= int(mes) <= 12
                    else ""
                )
                seccion = Seccion(m.group(1), fecha)
            else:
                seccion = Seccion(None) if titulo.lower() in ("sin publicar", "unreleased") else None  # otro título: se salta
            if seccion:
                secciones.append(seccion)
            grupo, sigue = None, False
        elif not seccion:
            continue
        elif linea.startswith("### "):
            grupo, sigue = (linea[4:].strip(), []), False
            seccion.grupos.append(grupo)
        elif m := RE_ITEM.fullmatch(linea):
            if grupo is None:  # una línea antes de cualquier grupo
                grupo = ("Cambios", [])
                seccion.grupos.append(grupo)
            grupo[1].append(m.group(1).strip())
            sigue = True
        elif sigue and linea.strip() and linea[:1] in " \t":  # la línea anterior sigue en esta
            grupo[1][-1] += " " + linea.strip()
        else:
            sigue = False
    for s in secciones:
        s.grupos = [(t, lineas) for t, lineas in s.grupos if lineas]
    return [s for s in secciones if s.grupos]


def leer_fuente():
    try:
        return leer(FUENTE.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError):
        return []


@functools.cache
def _traducciones():
    """{línea en español: la misma en inglés}: novedades.en.md tiene las mismas líneas, en el mismo orden, de cada versión
    que está traducida."""
    try:
        ingles = {s.version: s.lineas() for s in leer(EN_INGLES.read_text(encoding="utf-8"))}
    except (OSError, UnicodeDecodeError):
        return {}
    pares = {}
    for s in leer_fuente():
        if len(ingles.get(s.version, ())) == len(s.lineas()):  # si no coinciden no se sabe cuál es cuál
            pares.update(zip(s.lineas(), ingles[s.version], strict=True))
    return pares


def en_tu_idioma(linea):
    """La línea como se muestra. Todo lo demás (qué viste y qué falta contarte) va siempre con las líneas en español: así
    cambiar de idioma no te cuenta todo otra vez."""
    return _traducciones().get(linea, linea) if idioma.ACTUAL == "en" else linea


def huella(linea):
    """Lo que identifica una línea ya vista: no importan los espacios ni los cortes de renglón."""
    return hashlib.sha256(" ".join(linea.split()).encode()).hexdigest()[:16]


def las_que_tienes(secciones, actual, beta):
    """Las secciones de lo que trae esta Zonda: hasta su versión y, en la Beta, también «Sin publicar»."""
    hasta = tupla(actual)
    return [s for s in secciones if (s.version is None and beta) or (s.version and hasta and tupla(s.version) <= hasta)]


def pendientes(secciones, guardado, actual, beta=False, commit="", habia_datos=False):
    """(lo que hay que contarte, lo que se guarda en novedades.json)."""
    tienes = las_que_tienes(secciones, actual, beta)
    nuevo = {"version": actual, "vistas": sorted({huella(linea) for s in tienes for linea in s.lineas()})}
    if commit:
        nuevo["commit"] = commit
    guardado = guardado if isinstance(guardado, dict) else {}
    previa = guardado.get("version") if isinstance(guardado.get("version"), str) else None
    if not tupla(previa):  # nunca te contó nada
        return (tienes[:1] if habia_datos else []), nuevo
    vistas = guardado.get("vistas") if beta and isinstance(guardado.get("vistas"), list) else []
    vistas = {h for h in vistas if isinstance(h, str)}
    contar = []
    for s in tienes:
        if s.version and tupla(s.version) <= tupla(previa):
            continue  # ya la tenías
        grupos = [(t, [linea for linea in lineas if huella(linea) not in vistas]) for t, lineas in s.grupos]
        grupos = [(t, lineas) for t, lineas in grupos if lineas]
        if grupos:
            contar.append(Seccion(s.version, s.fecha, grupos))
    return contar, nuevo


def markup(linea):
    """La línea en el markup de Pango: escapada, con `código` y **negrita**."""
    texto = html.escape(linea, quote=False)
    texto = re.sub(r"`([^`]+)`", r"<tt>\1</tt>", texto)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", texto)
