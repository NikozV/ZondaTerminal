"""La página web (herramientas/pagina.py): que se arme completa, con lo de la versión publicada y sin marcas ajenas."""

import importlib.util
import re
from pathlib import Path

import pytest

from zonda import __version__, novedades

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


def test_lo_que_enlaza_existe_y_es_relativo(tmp_path):
    """Va en nikozv.github.io/ZondaTerminal/: una ruta desde la raíz (/img/…) apuntaría fuera de la página."""
    sitio = pagina.armar(tmp_path / "sitio")
    texto = (sitio / "index.html").read_text(encoding="utf-8")
    locales = [r for r in re.findall(r'(?:src|href)="([^"]+)"', texto) if not r.startswith(("#", "https://"))]
    assert locales, "la página no enlaza nada propio"
    for ruta in locales:
        assert not ruta.startswith("/"), ruta
        assert (sitio / ruta).is_file(), f"falta {ruta}"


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
