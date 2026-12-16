#!/usr/bin/env python3
"""Arma los íconos de las fiestas (src/zonda/icono/navidad/) desde los de siempre: el mismo ícono con un gorrito.

Los originales (zonda.svg y zonda-beta.svg) no se tocan. El ícono se achica un poco y baja, para que el gorro
apoye en la esquina y sobresalga. Cuándo se usan lo decide zonda/fiestas.py.

Uso (desde la raíz del repo):  .venv/bin/python herramientas/icono_navidad.py
"""

import re
from pathlib import Path

ICONOS = Path(__file__).resolve().parent.parent / "src" / "zonda" / "icono"
ESCALA = 0.84
X, Y = 256 - 254 * ESCALA - 2, 256 - 254 * ESCALA - 2  # pegado abajo a la derecha: el lugar libre es del gorro

# El gorro, derecho y con el centro de la piel en (0, 0); después se inclina y se apoya en la esquina.
GORRO = """\
  <g transform="translate(73 80) rotate(-22)">
    <path d="M-53 -6C-52 -42 -28 -73 6 -74C42 -75 72 -58 84 -24L66 -18C62 -32 56 -38 47 -40C52 -30 54 -18 53 -6Z" fill="#e5383b"/>
    <path d="M47 -40C40 -51 29 -56 15 -55C32 -47 42 -30 44 -6H53C54 -18 52 -30 47 -40Z" fill="#b3202a"/>
    <rect x="-66" y="-17" width="132" height="34" rx="17" fill="#f7f7fb" stroke="#1b1b22" stroke-width="4"/>
    <circle cx="77" cy="-19" r="17" fill="#f7f7fb" stroke="#1b1b22" stroke-width="4"/>
  </g>
"""


def con_gorro(original):
    """El SVG de un ícono, achicado y con el gorro en la esquina de arriba a la izquierda."""
    cabeza, dibujo = re.match(r"(<svg [^>]*>\n)(.*)</svg>", original, re.S).groups()
    dibujo = dibujo.rstrip().replace("\n", "\n  ")
    return f'{cabeza}  <g transform="translate({X:.1f} {Y:.1f}) scale({ESCALA})">\n  {dibujo}\n  </g>\n{GORRO}</svg>\n'


if __name__ == "__main__":
    (ICONOS / "navidad").mkdir(exist_ok=True)
    for nombre in ("zonda.svg", "zonda-beta.svg"):
        destino = ICONOS / "navidad" / nombre
        destino.write_text(con_gorro((ICONOS / nombre).read_text(encoding="utf-8")), encoding="utf-8")
        print(f"Listo: {destino}")
