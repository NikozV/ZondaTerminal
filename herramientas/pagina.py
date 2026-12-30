#!/usr/bin/env python3
"""Arma la página web de Zonda (la que va en GitHub Pages) en una carpeta: la de pagina/, con las fotos del manual, los
íconos y lo que cambia en cada versión (el número y sus novedades, sacadas de novedades.md). Así nunca queda vieja.

Uso (desde la raíz del repo):  python3 herramientas/pagina.py CARPETA [REPO_APT]

Con REPO_APT (el que arma empaquetado/repo_apt.sh) la página lo lleva en apt/ y ofrece instalar con apt. Sin él, no lo
nombra: solo se ofrece lo que funciona.
"""

import html
import re
import shutil
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from zonda import CAFECITO, novedades  # noqa: E402

FUENTE = RAIZ / "pagina"
PAQUETE = RAIZ / "src" / "zonda"
NOVEDADES = PAQUETE / "novedades.md"
URL = "https://nikozv.github.io/ZondaTerminal/"
REPO = "https://github.com/NikozV/ZondaTerminal"
PAGINAS = ("index.html", "en/index.html")  # en español y en inglés (sin las novedades)
FOTOS = ("ventana", "tarea", "cambios", "vault", "adhesivas", "temas-retro")
ICONOS = ("zonda.svg", "zonda-beta.svg")
CLASES = {"Nuevo": "nuevo", "Mejoras": "mejoras", "Arreglos": "arreglos", "Seguridad": "seguridad"}


def version():
    """El __version__ de Zonda, leído del archivo: importarlo cargaría lo de la Beta instalada, si la hay."""
    texto = (PAQUETE / "__init__.py").read_text(encoding="utf-8")
    return re.search(r'^__version__ = "([^"]+)"', texto, re.M).group(1)


def linea(texto):
    """Una línea de novedades.md en HTML: escapada, con `código` y **negrita**."""
    texto = html.escape(texto, quote=False)
    texto = re.sub(r"`([^`]+)`", r"<code>\1</code>", texto)
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", texto)


def novedades_de(numero):
    """(fecha, HTML, destacado) de las novedades de esa versión. Falla si no las tiene: la página no puede salir sin
    ellas. Lo destacado va en la etiqueta de arriba de todo: lo primero de lo nuevo, si empieza en negrita."""
    secciones = novedades.leer(NOVEDADES.read_text(encoding="utf-8"))
    seccion = next((s for s in secciones if s.version == numero), None)
    if seccion is None:
        raise SystemExit(f"novedades.md no tiene la sección de la versión {numero}")
    partes = []
    for titulo, lineas in seccion.grupos:
        clase = CLASES.get(titulo, "")
        partes.append(f'      <h3 class="{clase}">{html.escape(titulo)}</h3>')
        partes.append("      <ul>" + "".join(f"\n        <li>{linea(x)}</li>" for x in lineas) + "\n      </ul>")
    titulo, lineas = seccion.grupos[0]
    negrita = re.match(r"\*\*(.+?)[.:]?\*\*", lineas[0])
    if titulo == "Nuevo" and negrita:
        nombre = negrita.group(1)
        # En una frase, solo la primera letra va en minúscula: «Varias cuentas de Codex» → «varias cuentas de Codex», no
        # «codex». Una palabra sola es el nombre de algo de Zonda («Ajustes») y queda como está.
        if " " in nombre:
            nombre = nombre[:1].lower() + nombre[1:]
        destacado = f"Nuevo en la {numero}: {nombre}"
    else:
        destacado = f"Lo nuevo de la {numero}"
    return seccion.fecha, "\n".join(partes), html.escape(destacado)


def mapa_del_sitio():
    """El sitemap.xml: le dice a los buscadores qué páginas hay (se registra en Google Search Console)."""
    direcciones = "".join(f"  <url><loc>{URL}{p.removesuffix('index.html')}</loc></url>\n" for p in PAGINAS)
    cabeza = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    return f"{cabeza}{direcciones}</urlset>\n"


def armar(destino, repo_apt=None):
    """Deja la página lista en `destino` (la borra antes si existía)."""
    if repo_apt and not (Path(repo_apt) / "dists" / "estable" / "InRelease").is_file():
        raise SystemExit(f"{repo_apt} no es un repo apt firmado")
    destino = Path(destino)
    shutil.rmtree(destino, ignore_errors=True)
    shutil.copytree(FUENTE, destino)
    if repo_apt:
        shutil.copytree(repo_apt, destino / "apt")
    (destino / "img").mkdir()
    (destino / "en" / "img").mkdir()  # las mismas fotos, con la app en inglés
    for foto in FOTOS:
        shutil.copy2(PAQUETE / "manual" / "img" / f"{foto}.png", destino / "img")
        shutil.copy2(PAQUETE / "manual" / "img" / "en" / f"{foto}.png", destino / "en" / "img")
    for icono in ICONOS:
        shutil.copy2(PAQUETE / "icono" / icono, destino / "img")
    numero = version()
    fecha, lista, destacado = novedades_de(numero)
    valores = {
        "VERSION": numero,
        "FECHA": fecha,
        "NOVEDADES": lista,
        "DESTACADO": destacado,
        "URL": URL,
        "REPO": REPO,
        "CAFECITO": CAFECITO,
    }
    for nombre in PAGINAS:
        pagina = destino / nombre
        texto = pagina.read_text(encoding="utf-8")
        texto = re.sub(r" *<!-- si apt -->\n(.*?) *<!-- fin apt -->\n", r"\1" if repo_apt else "", texto, flags=re.S)
        for clave, valor in valores.items():
            texto = texto.replace("{{" + clave + "}}", valor)
        if "{{" in texto:
            raise SystemExit(f"quedó algo sin completar en {nombre}: {re.findall(r'{{[^}]*}}', texto)}")
        pagina.write_text(texto, encoding="utf-8")
    (destino / "sitemap.xml").write_text(mapa_del_sitio(), encoding="utf-8")
    return destino


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    print(f"Lista: {armar(*sys.argv[1:]) / 'index.html'}")
