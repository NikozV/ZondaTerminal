#!/usr/bin/env python3
"""Arma el ícono de la Zonda Beta (src/zonda/icono/zonda-beta.svg) desde el de siempre (zonda.svg).

Es el mismo ícono con una etiqueta «BETA» en la esquina, como la de Firefox Beta. El dibujo sube un poco para
dejarle lugar. Las letras salen de Noto Sans ExtraBold (licencia OFL) convertidas a trazados: el SVG no depende
de las fuentes que haya instaladas donde se muestre. Solo hace falta la fuente para correr esto.

Uso (desde la raíz del repo):  .venv/bin/python herramientas/icono_beta.py
"""

import re
import sys
from pathlib import Path

import gi

gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
import cairo  # noqa: E402
from gi.repository import Pango, PangoCairo  # noqa: E402

ICONOS = Path(__file__).resolve().parent.parent / "src" / "zonda" / "icono"
FUENTE = "Noto Sans ExtraBold"
FONDO = "#1b1b22"  # el del ícono: el borde de la etiqueta la recorta sobre él
DEGRADE = ("#54ffbd", "#00b3f4")  # de verde agua a celeste, como la de Firefox Beta
LETRAS = "#20123a"
X, Y, ANCHO, ALTO = 100, 186, 152, 62  # la etiqueta, en el lienzo de 256


def trazado(texto, alto_mayuscula, centro_x, base_y, espaciado):
    """El texto como trazado SVG («M… C… Z»), con las mayúsculas de ese alto y centrado en centro_x."""
    cr = cairo.Context(cairo.RecordingSurface(cairo.CONTENT_ALPHA, None))
    capa = PangoCairo.create_layout(cr)
    fuente = Pango.FontDescription.from_string(FUENTE)
    fuente.set_absolute_size(100 * Pango.SCALE)
    capa.set_font_description(fuente)
    atributos = Pango.AttrList()
    atributos.insert(Pango.attr_letter_spacing_new(int(espaciado * Pango.SCALE)))
    capa.set_attributes(atributos)
    capa.set_text(texto, -1)
    if FUENTE.split()[0] not in capa.get_context().load_font(fuente).describe().get_family():
        sys.exit(f"Falta la fuente {FUENTE} (en Ubuntu: sudo apt install fonts-noto-core)")
    PangoCairo.layout_path(cr, capa)
    x1, y1, x2, y2 = cr.fill_extents()
    x2 -= espaciado  # pango suma el espaciado también después de la última letra
    escala = alto_mayuscula / (y2 - y1)
    tx, ty = centro_x - (x1 + x2) / 2 * escala, base_y - y2 * escala
    partes = []
    for tipo, puntos in cr.copy_path():
        p = [f"{puntos[i] * escala + tx:.1f} {puntos[i + 1] * escala + ty:.1f}" for i in range(0, len(puntos), 2)]
        partes.append({cairo.PATH_MOVE_TO: "M", cairo.PATH_LINE_TO: "L", cairo.PATH_CURVE_TO: "C"}.get(tipo, "Z") + " ".join(p))
    return "".join(partes)


def icono_beta(original):
    """El SVG de zonda.svg con el dibujo un poco más arriba y la etiqueta BETA abajo a la derecha."""
    fondo, dibujo = re.match(r"(.*?<rect [^>]*/>\n)(.*)</svg>", original, re.S).groups()
    fondo = fondo.replace("<title>Zonda Terminal</title>", "<title>Zonda Terminal Beta</title>")
    letras = trazado("BETA", 29, X + ANCHO / 2, Y + ALTO / 2 + 14.5, 9)
    return (
        fondo.replace(
            "<title>",
            '<defs>\n    <linearGradient id="etiqueta" x1="0" y1="0" x2="1" y2="1">\n'
            f'      <stop offset="0" stop-color="{DEGRADE[0]}"/>\n      <stop offset="1" stop-color="{DEGRADE[1]}"/>\n'
            "    </linearGradient>\n  </defs>\n  <title>",
        )
        + '  <g transform="translate(0 -14)">\n  '
        + dibujo.rstrip().replace("\n", "\n  ")
        + "\n  </g>\n"
        + f'  <rect x="{X}" y="{Y}" width="{ANCHO}" height="{ALTO}" rx="17" fill="url(#etiqueta)"'
        + f' stroke="{FONDO}" stroke-width="6"/>\n'
        + f'  <path d="{letras}" fill="{LETRAS}"/>\n'
        + "</svg>\n"
    )


if __name__ == "__main__":
    destino = ICONOS / "zonda-beta.svg"
    destino.write_text(icono_beta((ICONOS / "zonda.svg").read_text(encoding="utf-8")), encoding="utf-8")
    print(f"Listo: {destino}")
