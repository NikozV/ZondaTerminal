"""El manual de uso.

Se escribe en manual.md (Markdown, con las capturas de img/), y la app abre manual.pdf con tu visor de PDF
(☰ → Manual de uso, o F1). herramientas/manual/pdf.py arma el PDF desde el Markdown, con el mismo motor que dibuja
las notas del Vault, y anota en `huella` de qué versión del Markdown y de las capturas salió: así una prueba avisa si
alguien cambió el manual y se olvidó de rehacer el PDF.

En inglés es lo mismo con manual.en.md, img/en/, manual.en.pdf y huella.en: cada función recibe el idioma.
"""

import hashlib
import html
import re
from datetime import date
from pathlib import Path

import zonda
from zonda.archivos import leer_texto

CARPETA = Path(__file__).resolve().parent
IDIOMAS = ("es", "en")

MESES = {
    "es": "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split(),
    "en": "January February March April May June July August September October November December".split(),
}
VERSION = {"es": "Versión {version} · {mes} de {anio}", "en": "Version {version} · {mes} {anio}"}
TITULO = {"es": "Manual de {nombre} {version}", "en": "{nombre} {version} manual"}

# Para papel: claro, A4, sin cortar imágenes, tablas ni avisos entre dos páginas.
CSS_PAPEL = """
:root { --fondo:#ffffff; --texto:#1f2328; --tenue:#59636e; --borde:#d1d9e0; --acento:#6f42c1; --enlace:#0969da;
        --caja:#f6f8fa; }
html, body { background:#ffffff !important; }
body { padding:0; font-size:11pt; line-height:1.5; color:var(--texto); }
article { max-width:none; }
h1, h2, h3, h4 { color:#1f2328; break-after:avoid; }
h2 { font-size:1.5em; margin-top:1.6em; padding-bottom:.2em; border-bottom:1px solid var(--borde); }
p, li { orphans:3; widows:3; }
img { display:block; max-width:100%; max-height:125mm; margin:10px auto 4px auto; break-inside:avoid; }
article img + br + em { display:block; text-align:center; color:var(--tenue); font-size:.9em; }
table, tr, .callout, pre, blockquote { break-inside:avoid; }
th { background:var(--caja); }
code, kbd { background:var(--caja); color:#1f2328; }
kbd { font-family:monospace; font-size:.85em; padding:1px 5px; border:1px solid var(--borde); border-bottom-width:2px;
      border-radius:3px; white-space:nowrap; }
.portada { break-after:page; }
.junto { break-inside:avoid; }
.portada h1 { font-size:2.6em; margin:12mm 0 0; border:none; }
.portada > img:first-child { width:24mm; margin:2mm 0 0; }
.portada p > img { max-height:95mm; }
.portada > img:first-child + h1 { margin-top:3mm; }
.portada .version { color:var(--tenue); font-size:1.1em; margin:2px 0 8mm; }
.portada ul { list-style:none; padding-left:0; }
.portada li { display:flex; align-items:baseline; margin:.1em 0; }
.portada li .t { flex:1; overflow:hidden; white-space:nowrap; }
.portada li .t::after { content:"PUNTOS"; color:var(--tenue); }
.portada li .pag { padding-left:6px; }
""".replace("PUNTOS", " ." * 120)  # los puntos del índice, hasta el número de página


def fuente(idioma="es"):
    return CARPETA / ("manual.md" if idioma == "es" else f"manual.{idioma}.md")


def pdf(idioma="es"):
    return fuente(idioma).with_suffix(".pdf")


def archivo_huella(idioma="es"):
    return CARPETA / ("huella" if idioma == "es" else f"huella.{idioma}")


def capturas(idioma="es"):
    carpeta = CARPETA / "img"
    return sorted((carpeta if idioma == "es" else carpeta / idioma).glob("*.png"))


def titulo(idioma="es"):
    return TITULO[idioma].format(nombre=zonda.NOMBRE, version=zonda.__version__)


def huella(idioma="es"):
    """Un resumen de la versión, el Markdown y las capturas: si cambia, el PDF quedó viejo."""
    h = hashlib.sha256(zonda.__version__.encode() + b"\0" + fuente(idioma).read_bytes())
    h.update(zonda.ICONO.read_bytes())
    for imagen in capturas(idioma):
        h.update(imagen.name.encode() + b"\0" + imagen.read_bytes())
    return h.hexdigest()


def pdf_al_dia(idioma="es"):
    anotada = archivo_huella(idioma)
    return pdf(idioma).is_file() and anotada.is_file() and anotada.read_text().strip() == huella(idioma)


VACIAS = {"img", "br", "hr", "input", "meta", "wbr", "col", "source"}


def bloques(cuerpo):
    """Parte el HTML en sus elementos de primer nivel (párrafos, listas, tablas, títulos…)."""
    partes, nivel, inicio = [], 0, 0
    for m in re.finditer(r"<(/?)([a-zA-Z][a-zA-Z0-9]*)\b[^>]*?(/?)>", cuerpo):
        cierre, etiqueta, sola = m.group(1), m.group(2).lower(), m.group(3)
        if etiqueta in VACIAS or sola:
            if nivel == 0:
                partes.append(m.group(0))
        elif not cierre:
            if nivel == 0:
                inicio = m.start()
            nivel += 1
        else:
            nivel -= 1
            if nivel == 0:
                partes.append(cuerpo[inicio : m.end()])
    return partes


def presenta(parte):
    """Una frase corta que termina en «:» y presenta lo que sigue (una tabla, una lista, una captura)."""
    texto = re.sub(r"<[^>]+>", "", parte).strip()
    return parte.startswith("<p") and texto.endswith(":") and len(texto) < 200


def titulos_con_lo_suyo(cuerpo):
    """Cada título va en la misma hoja que lo que le sigue: si no entra, pasan juntos a la siguiente (un título solo
    al pie de una hoja se ve mal). Si lo que sigue es una frase corta que presenta una tabla o una captura, van los
    tres juntos. Lo mismo una frase que presenta una tabla o una lista ("Clic derecho en un commit:")."""
    partes, juntas, i = bloques(cuerpo), [], 0
    while i < len(partes):
        if re.match(r"<h[234]\b", partes[i]) and i + 1 < len(partes):
            grupo, i = partes[i : i + 2], i + 2
            corta = grupo[1].startswith("<p") and "<img" not in grupo[1] and len(re.sub(r"<[^>]+>", "", grupo[1])) < 300
            if corta and i < len(partes) and re.match(r"<(table|pre)\b|<p\b[^>]*>\s*<img", partes[i]):
                grupo.append(partes[i])
                i += 1
            juntas.append('<div class="junto">' + "\n".join(grupo) + "</div>")
        elif presenta(partes[i]) and i + 1 < len(partes) and re.match(r"<(table|ul|ol|pre)\b|<p\b[^>]*>\s*<img", partes[i + 1]):
            juntas.append('<div class="junto">' + partes[i] + "\n" + partes[i + 1] + "</div>")
            i += 2
        else:
            juntas.append(partes[i])
            i += 1
    return "\n".join(juntas)


def secciones(html_manual_):
    """Los títulos de sección (h2) del manual ya dibujado: [(id, texto), …] en orden."""
    return [
        (i, html.unescape(re.sub(r"<[^>]+>", "", t))) for i, t in re.findall(r'<h2 id="([^"]+)"[^>]*>(.*?)</h2>', html_manual_)
    ]


def html_manual(hoy=None, paginas=None, idioma="es"):
    """El manual como página HTML para imprimir: la portada (título, versión, presentación e índice) y el resto.
    paginas: {id de sección: número de página}, para ponerlos en el índice."""
    from zonda import colores
    from zonda.notas.boveda import Boveda
    from zonda.notas.markdown import CSS_NOTA, Markdown

    modo, colores.MODO["actual"] = colores.MODO["actual"], "claro"  # el papel es blanco: los colores del modo claro
    try:
        estilo = colores.tono_css(CSS_NOTA) + CSS_PAPEL
    finally:
        colores.MODO["actual"] = modo

    boveda = Boveda(str(CARPETA))
    boveda.i = boveda.escanear()
    cuerpo = Markdown(boveda, fuente(idioma).name).documento(leer_texto(fuente(idioma)))
    cuerpo = cuerpo.replace('src="../icono/zonda.svg"', f'src="{zonda.ICONO.as_uri()}"')  # en GitHub, la ruta relativa
    hoy = hoy or date.today()
    version = VERSION[idioma].format(version=zonda.__version__, mes=MESES[idioma][hoy.month - 1], anio=hoy.year)
    version = f'<p class="version">{version}</p>'
    cuerpo = cuerpo.replace("</h1>", "</h1>" + version, 1)
    corte = cuerpo.find("<h2")
    if corte > 0:
        portada = cuerpo[:corte]
        for ancla, pagina in (paginas or {}).items():
            portada = portada.replace(f'href="#{ancla}">', f'href="#{ancla}" data-pag="{pagina}">', 1)
        portada = re.sub(r'(data-pag="(\d+)">.*?</a></span>)', r'\1<span class="pag">\2</span>', portada)
        cuerpo = f'<section class="portada">{portada}</section>{titulos_con_lo_suyo(cuerpo[corte:])}'
    return (
        f'<!doctype html><html lang="{idioma}" data-modo="claro"><head><meta charset="utf-8">'
        f"<title>{html.escape(titulo(idioma))}</title>"
        f"<style>{estilo}</style></head><body><article>{cuerpo}</article></body></html>"
    )
