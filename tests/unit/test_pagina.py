"""La página web (herramientas/pagina.py): que se arme completa, con lo de la versión publicada y sin marcas ajenas."""

import importlib.util
import json
import re
from pathlib import Path

import pytest

from conftest import REPO
from zonda import CAFECITO, __version__, novedades

RAIZ = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("pagina", RAIZ / "herramientas" / "pagina.py")
pagina = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pagina)

DE_MENTIRA = """# Novedades

## Sin publicar

### Nuevo

- **Algo de develop** que todavía no salió.

## {version} · 2026-12-17

### Nuevo

- **Notas adhesivas.** Con `Ctrl+Shift+A` y <b>sin</b> HTML.

### Arreglos

- Un arreglo de esta versión.
"""


@pytest.fixture
def armada(tmp_path):
    """El index.html armado con el novedades.md de verdad."""
    return (pagina.armar(tmp_path / "sitio") / "index.html").read_text(encoding="utf-8")


def test_no_queda_nada_sin_completar(armada):
    assert "{{" not in armada and "}}" not in armada


@pytest.mark.parametrize("nombre", pagina.PAGINAS)
def test_lo_que_enlaza_existe_y_es_relativo(tmp_path, nombre):
    """Va en nikozv.github.io/ZondaTerminal/: una ruta desde la raíz (/img/…) apuntaría fuera de la página."""
    sitio = pagina.armar(tmp_path / "sitio")
    texto = (sitio / nombre).read_text(encoding="utf-8")
    locales = [r for r in re.findall(r'(?:src|href)="([^"]+)"', texto) if not r.startswith(("#", "https://"))]
    assert locales, "la página no enlaza nada propio"
    for ruta in locales:
        assert not ruta.startswith("/"), ruta
        assert ((sitio / nombre).parent / ruta).is_file(), f"falta {ruta}"


def test_la_version_y_sus_novedades_no_las_de_develop(armada):
    secciones = novedades.leer(pagina.NOVEDADES.read_text(encoding="utf-8"))
    publicada = next(s for s in secciones if s.version == __version__)
    assert f"Versión {__version__}" in armada
    for linea in publicada.lineas():
        assert pagina.linea(linea) in armada
    for seccion in secciones:
        if seccion.version is None:  # «Sin publicar»
            for linea in seccion.lineas():
                assert pagina.linea(linea) not in armada


def test_con_novedades_de_mentira(tmp_path, monkeypatch):
    fuente = tmp_path / "novedades.md"
    fuente.write_text(DE_MENTIRA.format(version=__version__), encoding="utf-8")
    monkeypatch.setattr(pagina, "NOVEDADES", fuente)
    texto = (pagina.armar(tmp_path / "sitio") / "index.html").read_text(encoding="utf-8")
    assert "Algo de develop" not in texto
    assert f"Nuevo en la {__version__}: notas adhesivas →" in texto
    assert "<strong>Notas adhesivas.</strong> Con <code>Ctrl+Shift+A</code> y &lt;b&gt;sin&lt;/b&gt; HTML." in texto
    assert '<h3 class="arreglos">Arreglos</h3>' in texto
    assert "17 de diciembre de 2026" in texto


def test_lo_destacado_respeta_los_nombres_propios(tmp_path, monkeypatch):
    fuente = tmp_path / "novedades.md"
    fuente.write_text("## 9.9.9 · 2026-12-18\n\n### Nuevo\n\n- **Varias cuentas de Codex y de Gemini**, como en Claude.\n")
    monkeypatch.setattr(pagina, "NOVEDADES", fuente)
    assert pagina.novedades_de("9.9.9")[2] == "Nuevo en la 9.9.9: varias cuentas de Codex y de Gemini"
    fuente.write_text("## 9.9.9 · 2026-12-22\n\n### Nuevo\n\n- **Ajustes**: ☰ → Ajustes junta todo lo que se configura.\n")
    assert pagina.novedades_de("9.9.9")[2] == "Nuevo en la 9.9.9: Ajustes"  # el nombre de una ventana, no «ajustes»


def test_sin_las_novedades_de_la_version_no_se_arma(tmp_path, monkeypatch):
    fuente = tmp_path / "novedades.md"
    fuente.write_text(DE_MENTIRA.format(version="0.0.1"), encoding="utf-8")
    monkeypatch.setattr(pagina, "NOVEDADES", fuente)
    with pytest.raises(SystemExit, match="no tiene la sección"):
        pagina.armar(tmp_path / "sitio")


def test_no_nombra_marcas_ajenas(armada):
    """Nombra solo lo que hace falta para saber con qué anda Zonda (Claude Code, Codex, Gemini, Terminator)."""
    for marca in ("obsidian", "gitkraken", "messenger"):
        assert marca not in armada.lower(), marca


def test_en_ingles_y_en_espanol_dicen_lo_mismo(tmp_path):
    """Las dos páginas se escriben a mano: que un cambio en una no se olvide en la otra."""
    sitio = pagina.armar(tmp_path / "sitio")
    es, en = ((sitio / p).read_text(encoding="utf-8") for p in pagina.PAGINAS)
    assert '<html lang="es">' in es and '<html lang="en">' in en
    comandos = [[re.sub("<[^>]+>", "", c) for c in re.findall(r"<pre><code>(.*?)</code></pre>", t, re.S)] for t in (es, en)]
    assert comandos[0] == comandos[1] and len(comandos[0]) == 3
    for etiqueta in ("<article", '<div class="tarjeta">'):
        assert es.count(etiqueta) == en.count(etiqueta), etiqueta
    assert "{{" not in en and not re.search("[¿¡«]", en)
    for ancla in re.findall(r'href="#([^"]+)"', en):
        assert f'id="{ancla}"' in en, ancla


def test_el_cafecito_es_el_mismo_en_todos_lados(tmp_path):
    sitio = pagina.armar(tmp_path / "sitio")
    for ruta in (
        *(sitio / p for p in pagina.PAGINAS),
        REPO / "README.md",
        REPO / "README.es.md",
        REPO / ".github" / "FUNDING.yml",
    ):
        assert CAFECITO in ruta.read_text(encoding="utf-8"), ruta


def test_lo_que_leen_los_buscadores(tmp_path):
    sitio = pagina.armar(tmp_path / "sitio")
    mapa = (sitio / "sitemap.xml").read_text(encoding="utf-8")
    for nombre, direccion in zip(pagina.PAGINAS, (pagina.URL, pagina.URL + "en/"), strict=True):
        texto = (sitio / nombre).read_text(encoding="utf-8")
        assert f"<loc>{direccion}</loc>" in mapa
        assert f'<link rel="canonical" href="{direccion}">' in texto
        for idioma, otra in (("es", pagina.URL), ("en", pagina.URL + "en/")):  # cada una nombra a las dos
            assert f'hreflang="{idioma}" href="{otra}"' in texto
        datos = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', texto, re.S).group(1))
        assert datos["softwareVersion"] == __version__ and datos["url"] == direccion


def test_sigue_el_archivo_de_google(tmp_path):
    """Google lo busca cada tanto: si falta, se pierde el acceso a Search Console."""
    nombre = "google05b5372959d60477.html"
    texto = (pagina.armar(tmp_path / "sitio") / nombre).read_text(encoding="utf-8")
    assert texto.strip() == f"google-site-verification: {nombre}"


@pytest.mark.parametrize("nombre", pagina.PAGINAS)
def test_ofrece_apt_solo_si_hay_repo(tmp_path, nombre):
    sin = (pagina.armar(tmp_path / "sin") / nombre).read_text(encoding="utf-8")
    assert "sudo apt install zonda" not in sin and "data-opcion" not in sin and "si apt" not in sin
    assert "./instalar.sh</code>" in sin
    repo = tmp_path / "repo"
    (repo / "dists/estable").mkdir(parents=True)
    with pytest.raises(SystemExit):  # sin firmar no se publica
        pagina.armar(tmp_path / "con", repo)
    (repo / "dists/estable/InRelease").write_text("firmado")
    con = (pagina.armar(tmp_path / "con", repo) / nombre).read_text(encoding="utf-8")
    assert "sudo dnf copr enable elaltillo/zonda" in con and "sudo dnf copr" not in sin
    assert "sudo apt install zonda" in con and "./instalar.sh</code>" in con and "si apt" not in con
    assert (tmp_path / "con/apt/dists/estable/InRelease").is_file()
    for opcion in re.findall(r'data-opcion="(\w+)"', con):
        assert f'data-para="{opcion}"' in con
