"""El manual de uso (☰ → Manual de uso): se escribe en manual.md y la app abre manual.pdf. Y «Acerca de»."""

import re
from datetime import date

import pytest

import zonda
from zonda.manual import CARPETA, IDIOMAS, bloques, capturas, fuente, html_manual, pdf, pdf_al_dia, secciones, titulos_con_lo_suyo
from zonda.ui.acerca import componentes

TEXTOS = {idioma: fuente(idioma).read_text(encoding="utf-8") for idioma in IDIOMAS}
TEXTO = TEXTOS["es"]
en_cada_idioma = pytest.mark.parametrize("idioma", IDIOMAS)


@en_cada_idioma
def test_el_pdf_esta_al_dia_con_el_markdown_y_las_capturas(idioma):
    assert pdf(idioma).read_bytes()[:5] == b"%PDF-"
    assert pdf_al_dia(idioma), (
        f"cambió {fuente(idioma).name}, las capturas o la versión: rehace el PDF con herramientas/manual/pdf.py"
    )


@en_cada_idioma
def test_cada_imagen_del_manual_existe_y_cada_captura_se_usa(idioma):
    usadas = re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", TEXTOS[idioma])
    assert usadas, "el manual tiene capturas"
    assert [i for i in usadas if not (CARPETA / i).is_file()] == []
    sueltas = [p.name for p in capturas(idioma) if str(p.relative_to(CARPETA)) not in usadas]
    assert sueltas == [], "capturas que el manual no muestra (¿sobran o falta nombrarlas?)"


def test_el_indice_nombra_cada_seccion_y_lleva_su_pagina():
    html = html_manual()
    indice = re.findall(r"^- \[[^\]]+\]\(#([^)]+)\)", TEXTO, re.M)
    assert indice == [ancla for ancla, _ in secciones(html)], "el índice del principio, en el orden de las secciones"
    ids = set(re.findall(r'id="([^"]+)"', html))
    assert [a for a in re.findall(r"\]\(#([^)]+)\)", TEXTO) if a not in ids] == [], "enlaces a secciones que no existen"
    con_paginas = html_manual(paginas={"primeros-pasos": 2, "los-avisos": 4})
    assert '<a href="#primeros-pasos" data-pag="2">Primeros pasos</a></span><span class="pag">2</span>' in con_paginas
    assert '<span class="pag">4</span>' in con_paginas and '<span class="pag">' not in html


def test_el_manual_en_ingles_dice_lo_mismo_que_el_de_siempre():
    """Las mismas partes, en el mismo orden: si cambias uno y te olvidas del otro, esta prueba lo dice."""

    def partes(texto):
        tipos = {"#": "título", "- ": "lista", "|": "tabla", "![": "captura", ">": "aviso", "```": "código"}
        lineas = [x for x in texto.splitlines() if x.strip()]
        return [next((t for m, t in tipos.items() if x.strip().startswith(m)), "texto") for x in lineas]

    assert partes(TEXTOS["en"]) == partes(TEXTO)
    imagenes = [re.findall(r"!\[[^\]]*\]\(img/([^)]+)\)", TEXTOS[i]) for i in IDIOMAS]
    assert imagenes[1] == [f"en/{i}" for i in imagenes[0]]
    html = html_manual(idioma="en")
    assert re.findall(r"^- \[[^\]]+\]\(#([^)]+)\)", TEXTOS["en"], re.M) == [ancla for ancla, _ in secciones(html)]
    ids = set(re.findall(r'id="([^"]+)"', html))
    assert [a for a in re.findall(r"\]\(#([^)]+)\)", TEXTOS["en"]) if a not in ids] == []
    assert (CARPETA / "img" / "en" / "ventana.png").as_uri() in html, "con las capturas en inglés, no las otras"


def test_la_portada_lleva_la_version_y_la_fecha():
    html = html_manual(hoy=date(2026, 12, 9))
    assert f"Versión {zonda.__version__} · diciembre de 2026" in html
    assert f"Version {zonda.__version__} · December 2026" in html_manual(hoy=date(2026, 12, 9), idioma="en")
    portada = html[html.index('<section class="portada">') : html.index("</section>")]
    assert "<h1" in portada and "En este manual" in portada and "<h2" not in portada


def test_el_manual_se_dibuja_en_claro_con_sus_capturas_y_los_avisos():
    html = html_manual()
    assert html.startswith("<!doctype html>") and 'data-modo="claro"' in html
    assert html.count("<img") == TEXTO.count("![") + TEXTO.count("<img ")
    assert f'<img src="{zonda.ICONO.as_uri()}"' in html, "el ícono va en la portada"
    assert "<kbd>F1</kbd>" in html
    for aviso in ("necesita tu permiso", "Claude te espera", "Claude trabajando…", "hay salida nueva"):
        assert aviso in html, aviso


def test_un_titulo_no_queda_solo_al_pie_de_una_hoja():
    partes = bloques('<h2 id="a">A</h2>\n<p>Mirá:</p>\n<table><tr><td><p>x</p></td></tr></table>\n<p>otro</p><hr>')
    assert partes == ['<h2 id="a">A</h2>', "<p>Mirá:</p>", "<table><tr><td><p>x</p></td></tr></table>", "<p>otro</p>", "<hr>"]
    juntas = titulos_con_lo_suyo("\n".join(partes))
    assert juntas.startswith('<div class="junto"><h2 id="a">A</h2>\n<p>Mirá:</p>\n<table>')
    assert juntas.endswith("</table></div>\n<p>otro</p>\n<hr>")
    assert titulos_con_lo_suyo("<p>Clic derecho:</p>\n<ul><li>uno</li></ul>").startswith('<div class="junto"><p>Clic')


@en_cada_idioma
def test_los_parrafos_van_en_una_sola_linea(idioma):
    """Un salto de línea dentro de un párrafo se dibuja como salto (como en Obsidian), no como espacio."""
    bloques_md = re.split(r"\n\s*\n", re.sub(r"```.*?```", "", TEXTOS[idioma], flags=re.S))
    cortados = [
        b.splitlines()[0]
        for b in bloques_md
        if len(b.splitlines()) > 1 and not re.match(r"\s*([-*|>]|\d+\.|!\[)", b.splitlines()[1])
    ]
    assert cortados == []


def test_acerca_de_empieza_por_la_version_de_la_app():
    filas = componentes()
    assert filas[0] == ("Zonda", zonda.__version__)
    assert [nombre for nombre, _ in filas] == ["Zonda", "Python", "GTK", "VTE", "WebKitGTK", "git"]
    assert all(version for _, version in filas)
