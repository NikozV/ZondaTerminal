"""El manual de uso (☰ → Manual de uso): se escribe en manual.md y la app abre manual.pdf. Y «Acerca de»."""

import re
from datetime import date

import zonda
from zonda.manual import CARPETA, FUENTE, PDF, bloques, html_manual, pdf_al_dia, secciones, titulos_con_lo_suyo
from zonda.ui.acerca import componentes

TEXTO = FUENTE.read_text(encoding="utf-8")


def test_el_pdf_esta_al_dia_con_el_markdown_y_las_capturas():
    assert PDF.read_bytes()[:5] == b"%PDF-"
    assert pdf_al_dia(), "cambió manual.md, las capturas o la versión: rehace el PDF con herramientas/manual/pdf.py"


def test_cada_imagen_del_manual_existe_y_cada_captura_se_usa():
    usadas = re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", TEXTO)
    assert usadas, "el manual tiene capturas"
    assert [i for i in usadas if not (CARPETA / i).is_file()] == []
    sueltas = sorted(p.name for p in (CARPETA / "img").glob("*.png") if f"img/{p.name}" not in usadas)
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


def test_la_portada_lleva_la_version_y_la_fecha():
    html = html_manual(hoy=date(2026, 12, 9))
    assert f"Versión {zonda.__version__} · diciembre de 2026" in html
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


def test_los_parrafos_van_en_una_sola_linea():
    """Un salto de línea dentro de un párrafo se dibuja como salto (como en Obsidian), no como espacio."""
    bloques_md = re.split(r"\n\s*\n", re.sub(r"```.*?```", "", TEXTO, flags=re.S))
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
