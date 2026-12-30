"""Paletas de los temas y el modo claro (cada color fijo pasa por un mapa oscuro → claro).

Los temas monocromos (Fósforo, Ámbar) además pasan cada color por una «rampa»: lo pintan del color del monitor con
el mismo brillo que tenía, como se vería en una pantalla de fósforo verde o ámbar.
"""

import re
from functools import lru_cache

from zonda.idioma import tr

FONDO = "#16161c"
TEXTO = "#f2f2f2"
PALETA = [
    "#2e3436",
    "#cc0000",
    "#4e9a06",
    "#c4a000",
    "#3465a4",
    "#75507b",
    "#06989a",
    "#d3d7cf",
    "#555753",
    "#ef2929",
    "#8ae234",
    "#fce94f",
    "#729fcf",
    "#ad7fa8",
    "#34e2e2",
    "#eeeeec",
]

# --- Temas: "Rústico" (el de siempre) y "Brisa" (moderno: íconos, esquinas redondeadas, colores suaves) ---
TEMA = {"actual": "rustico"}
TEMAS = {
    "rustico": {
        "nombre": "Rústico",
        "fondo": FONDO,
        "texto": TEXTO,
        "paleta": PALETA,
        "notas": "#1b1b22",
        "claro": {
            "fondo": "#ffffff",
            "texto": "#1f2328",
            "paleta": [
                "#171421",
                "#c01c28",
                "#26a269",
                "#a2734c",
                "#12488b",
                "#a347ba",
                "#2aa1b3",
                "#d0cfcc",
                "#5e5c64",
                "#f66151",
                "#33d17a",
                "#e9ad0c",
                "#2a7bde",
                "#c061cb",
                "#33c7de",
                "#ffffff",
            ],
        },
    },
    "brisa": {
        "nombre": "Brisa",
        "fondo": "#15151c",
        "texto": "#e2e0ec",
        "notas": "#15151c",
        "paleta": [
            "#3b3a4a",
            "#f2869e",
            "#93d6a0",
            "#f2d58a",
            "#8fb3f7",
            "#c3a6f5",
            "#8bd8cf",
            "#c8c5d6",
            "#56546a",
            "#f7a1b5",
            "#ace3b6",
            "#f6e2a6",
            "#a9c5fa",
            "#d3bdf8",
            "#a6e6de",
            "#e8e6f2",
        ],
        "claro": {
            "fondo": "#fbfbfe",
            "texto": "#2b2838",
            "paleta": [
                "#3b3a4a",
                "#d6336c",
                "#2b8a3e",
                "#b35c00",
                "#3b5bdb",
                "#7048e8",
                "#0c8599",
                "#c8c5d6",
                "#6e6a80",
                "#e64980",
                "#37b24d",
                "#d9a514",
                "#4c6ef5",
                "#845ef7",
                "#15aabf",
                "#ffffff",
            ],
        },
    },
}

# --- Temas retro. Solaris (el escritorio CDE de las estaciones Sun), Fósforo y Ámbar (los monitores monocromos de
# las terminales de los 80) y Turbo (el azul de los programas de DOS). Cada uno trae su versión clara y oscura: los
# monocromos, en claro, son papel de impresora; Solaris en oscuro es su variante nocturna. ---
RAMPAS = {
    "fosforo": {
        "oscuro": ((0.0, "#040904"), (0.18, "#0a1f0e"), (0.5, "#1fb84a"), (0.75, "#33ff66"), (1.0, "#e0ffe8")),
        "claro": ((0.0, "#06290f"), (0.35, "#0b3d1a"), (0.6, "#2e8a4a"), (0.85, "#b9d6bf"), (1.0, "#f2f8ee")),
    },
    "ambar": {
        "oscuro": ((0.0, "#0a0600"), (0.18, "#1f1300"), (0.5, "#cc8800"), (0.75, "#ffb000"), (1.0, "#ffe9bf")),
        "claro": ((0.0, "#2e1b00"), (0.35, "#4a2c00"), (0.6, "#9c6400"), (0.85, "#e3cfa6"), (1.0, "#fbf3e2")),
    },
}


def _rgb(color):
    return tuple(int(color[i : i + 2], 16) for i in (1, 3, 5))


def luminancia(color):
    """Luminancia relativa (0 negro, 1 blanco), la de WCAG."""

    def lineal(v):
        v /= 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = (lineal(v) for v in _rgb(color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


@lru_cache(maxsize=1024)
def rampa(color, puntos):
    """El color en un monitor monocromo: el de la rampa que corresponde a su brillo. puntos: ((brillo, color), …)
    de 0 a 1, en orden."""
    if not _HEX_SOLO.fullmatch(color):
        return color
    t = luminancia(color) ** (1 / 2.2)  # brillo percibido, más parejo que la luminancia
    for (t0, c0), (t1, c1) in zip(puntos, puntos[1:], strict=False):
        if t <= t1:
            f = (t - t0) / (t1 - t0) if t1 > t0 else 0.0
            return "#" + "".join(f"{round(a + (b - a) * f):02x}" for a, b in zip(_rgb(c0), _rgb(c1), strict=True))
    return puntos[-1][1]


def _monocromo(nombre, oscuro, claro):
    """Fondo, texto, color de las notas y paleta de terminal de un tema monocromo, en oscuro y en claro. La paleta sale
    de la de Rústico pasada por la rampa: cada color queda con su brillo."""
    rampas = RAMPAS[nombre]
    return {
        "fondo": oscuro[0],
        "texto": oscuro[1],
        "notas": oscuro[0],
        "paleta": [rampa(c, rampas["oscuro"]) for c in PALETA],
        "claro": {
            "fondo": claro[0],
            "texto": claro[1],
            "notas": claro[0],
            "paleta": [rampa(c, rampas["claro"]) for c in TEMAS["rustico"]["claro"]["paleta"]],
        },
    }


_HEX_SOLO = re.compile(r"#[0-9a-fA-F]{6}")
TEMAS.update(
    {
        "solaris": {
            "nombre": "Solaris",
            "retro": True,
            "fondo": "#1c1f27",
            "texto": "#dcdcd2",
            "notas": "#1c1f27",
            "paleta": [
                "#2b2f3a",
                "#e06c6c",
                "#8fc77b",
                "#d9c27a",
                "#7f9fd6",
                "#c398d4",
                "#7cc4c4",
                "#c8c8c0",
                "#565c6e",
                "#f28b8b",
                "#a8dd95",
                "#ecd690",
                "#9ab6e6",
                "#d6b0e3",
                "#98d8d8",
                "#f2f2ea",
            ],
            "claro": {  # el dtterm de CDE: texto negro sobre crema
                "fondo": "#f0f0e6",
                "texto": "#000000",
                "notas": "#f0f0e6",
                "paleta": [
                    "#000000",
                    "#b00000",
                    "#007a00",
                    "#8a6a00",
                    "#0000b0",
                    "#8a008a",
                    "#007a7a",
                    "#b8b8b0",
                    "#555555",
                    "#d00000",
                    "#00a000",
                    "#a08000",
                    "#2020e0",
                    "#b000b0",
                    "#009090",
                    "#ffffff",
                ],
            },
        },
        "fosforo": {"nombre": "Fósforo", "retro": True, **_monocromo("fosforo", ("#050a05", "#33ff66"), ("#f2f8ee", "#0b3d1a"))},
        "ambar": {"nombre": "Ámbar", "retro": True, **_monocromo("ambar", ("#0d0800", "#ffb000"), ("#fbf3e2", "#4a2c00"))},
        "turbo": {
            "nombre": "Turbo",
            "retro": True,
            "fondo": "#0000aa",
            "texto": "#ffff55",
            "notas": "#0000aa",
            # Los 16 colores de la CGA, aclarados los que no se leerían sobre azul (azul, rojo, magenta)
            "paleta": [
                "#000000",
                "#ff6b6b",
                "#55ff55",
                "#ffcc55",
                "#7f9fff",
                "#ff7fff",
                "#55ffff",
                "#c0c0c0",
                "#7f7f7f",
                "#ff9b9b",
                "#99ff99",
                "#ffff55",
                "#a5bbff",
                "#ffa5ff",
                "#a5ffff",
                "#ffffff",
            ],
            "claro": {  # los cuadros de diálogo grises
                "fondo": "#c0c0c0",
                "texto": "#000000",
                "notas": "#c0c0c0",
                "paleta": [
                    "#000000",
                    "#aa0000",
                    "#006e00",
                    "#7a4a00",
                    "#0000aa",
                    "#8a008a",
                    "#006e6e",
                    "#5a5a5a",
                    "#3a3a3a",
                    "#cc0000",
                    "#008800",
                    "#8a6a00",
                    "#0000ff",
                    "#aa00aa",
                    "#008888",
                    "#ffffff",
                ],
            },
        },
    }
)
# Colores que un tema retro decide él mismo en cada modo, sin pasar por el mapa claro ni por la rampa: el fondo de
# las notas y, en los monocromos, el de las líneas agregadas y borradas de un diff (con la rampa quedarían iguales).
DIFF_MONOCROMO = {
    "fosforo": {"oscuro": ("#145224", "#0a1f0e"), "claro": ("#c4dfc6", "#e6ede2")},
    "ambar": {"oscuro": ("#4d3300", "#1f1300"), "claro": ("#ecd6a8", "#f5ecdb")},
}
for _clave, _t in TEMAS.items():
    if _t.get("retro"):
        _t["propios"] = {"oscuro": {_t["notas"]: _t["notas"]}, "claro": {_t["notas"]: _t["claro"]["notas"]}}
        for _modo, (_mas, _menos) in DIFF_MONOCROMO.get(_clave, {}).items():
            _t["propios"][_modo].update({"#163521": _mas, "#3a1b20": _menos})

# --- Modo claro / oscuro (botón ☀/☾ de la barra de arriba). Todo está pensado en oscuro; en claro, cada color
# fijo pasa por este mapa. Los fondos oscuros pasan a claros y los textos claros a oscuros. Los de acento,
# a versiones más fuertes que se lean sobre blanco. ---
MODO = {"actual": "oscuro"}
CLARO = {
    # fondos
    "#3a3358": "#e2d9fb",  # la línea que buscaste, en el visor
    "#0d0d12": "#e6e5ee",
    "#121218": "#f4f3f8",
    "#15151c": "#fbfbfe",
    "#16161c": "#ffffff",
    "#17171e": "#eeedf4",
    "#1b1b22": "#ffffff",
    "#1b1b23": "#f4f3f8",
    "#1b1b24": "#e9e8f0",
    "#1e1e27": "#ffffff",
    "#1f1f29": "#ffffff",
    "#202129": "#f6f8fa",
    "#24252e": "#f1f2f5",
    "#262631": "#dcdae6",
    "#2a2836": "#e6e3f2",
    "#2b2b37": "#d0cddc",
    "#30303c": "#d6d3e0",
    "#30313b": "#d0d7de",
    "#3a3a48": "#e2e0ea",
    # textos
    "#e7e5f0": "#24212e",
    "#d9d6e6": "#3a3648",
    "#dcd9e8": "#2b2838",
    "#8f8ba0": "#6d6980",
    "#9894ab": "#6b6880",
    "#e6dcff": "#4b2fb0",
    "#ece4ff": "#4b2fb0",
    "#e2d7ff": "#4b2fb0",
    "#f2edff": "#3b2a80",
    "#dcdde3": "#1f2328",
    "#f0f0f5": "#1f2328",
    "#f3f3f8": "#1f2328",
    "#c6c8d1": "#24292f",
    "#cdd6f4": "#24292f",
    "#b8bac4": "#57606a",
    "#a6adc8": "#57606a",
    "#8b8d98": "#6e7781",
    "#7f849c": "#6e7781",
    "#7c7f8c": "#6e7781",
    "#6c7086": "#8c959f",
    "#9399b2": "#6e7781",
    "#8b949e": "#6e7781",
    "#15131c": "#ffffff",
    # acento violeta
    "#a78bfa": "#7c5ce0",
    "#baa4fc": "#6a4bd0",
    "#a48cf7": "#8250df",
    "#19142b": "#ffffff",
    "#cba6f7": "#8250df",
    "#986ee2": "#8250df",
    "#d6c8f4": "#6639ba",
    # estados, git y colores de proyecto
    "#ffa348": "#bc4c00",
    "#f0883e": "#bc4c00",
    "#fab387": "#bc4c00",
    "#57e389": "#1a7f37",
    "#a6e3a1": "#1a7f37",
    "#73c991": "#1a7f37",
    "#57ab5a": "#1a7f37",
    "#62a0ea": "#0969da",
    "#539bf5": "#0969da",
    "#89b4fa": "#0969da",
    "#8ab4f8": "#0969da",
    "#89dceb": "#1b7c83",
    "#39c5cf": "#1b7c83",
    "#f9e2af": "#9a6700",
    "#e2c08d": "#9a6700",
    "#e3b341": "#9a6700",
    "#f38ba8": "#cf222e",
    "#e5534b": "#cf222e",
    "#f5a3b9": "#b4233f",
    "#e275ad": "#bf3989",
    "#f5c2e7": "#bf3989",
    "#a0785a": "#7d5236",
    # fondos de diff, referencias y resaltados
    "#163521": "#dafbe1",
    "#3a1b20": "#ffebe9",
    "#1b2133": "#ddf4ff",
    "#4a3d12": "#fff8c5",
    "#2d3b55": "#ddf4ff",
    "#3b2d55": "#fbefff",
    "#26304a": "#dbe9f9",
    "#0d1117": "#ffffff",
    "#4a3f1e": "#fff8c5",
    "#6b5414": "#ffe58f",
    # blanco translúcido (hover, separadores) sobre fondo oscuro → negro translúcido sobre fondo claro
    "#ffffff": "#000000",
}
_HEX = re.compile(r"#[0-9a-fA-F]{6}\b")


def tono(color):
    """El color según el tema y el modo: tal cual en oscuro, su equivalente en claro, y en un tema monocromo,
    pasado por su rampa."""
    if not isinstance(color, str):
        return color
    tema = TEMAS.get(TEMA["actual"], {})
    modo = MODO["actual"]
    propio = tema.get("propios", {}).get(modo, {}).get(color.lower())
    if propio:
        return propio
    if modo == "claro":
        color = CLARO.get(color.lower(), color)
    puntos = RAMPAS.get(TEMA["actual"], {}).get(modo)
    return rampa(color, puntos) if puntos else color


def tono_css(css):
    """Pasa por tono() cada color #rrggbb de un CSS (str o bytes)."""
    if isinstance(css, bytes):
        return tono_css(css.decode()).encode()
    if MODO["actual"] != "claro" and TEMA["actual"] not in RAMPAS and "propios" not in TEMAS.get(TEMA["actual"], {}):
        return css
    return _HEX.sub(lambda m: tono(m.group(0)), css)


def colores_terminal():
    """(texto, fondo, paleta) de las terminales según el tema y el modo."""
    tema = TEMAS[TEMA["actual"]]
    t = tema["claro"] if MODO["actual"] == "claro" else tema
    return t["texto"], t["fondo"], t["paleta"]


def color_notas():
    return tono(TEMAS[TEMA["actual"]]["notas"])


COLORES_PROYECTO = [
    (tr("Rojo"), "#e5534b"),
    (tr("Naranja"), "#f0883e"),
    (tr("Amarillo"), "#e3b341"),
    (tr("Verde"), "#57ab5a"),
    (tr("Turquesa"), "#39c5cf"),
    (tr("Azul"), "#539bf5"),
    (tr("Violeta"), "#986ee2"),
    (tr("Rosa"), "#e275ad"),
    (tr("Marrón"), "#a0785a"),
    (tr("Gris"), "#8b949e"),
]

COLORES_ESTADO = {"M": "#f9e2af", "A": "#a6e3a1", "?": "#a6e3a1", "D": "#f38ba8", "R": "#89b4fa"}


# ---------------------------------------------------------------------------
# Explorador: archivos y git (ramas + historial) del proyecto seleccionado,
# en una columna que se muestra u oculta con un botón (Ctrl+Shift+L).
# ---------------------------------------------------------------------------

COLORES_GIT = {"M": "#e2c08d", "A": "#73c991", "?": "#73c991", "D": "#f38ba8", "R": "#89b4fa", "U": "#f38ba8"}
CARRILES = ["#539bf5", "#e5534b", "#57ab5a", "#e3b341", "#986ee2", "#39c5cf", "#e275ad", "#f0883e"]
