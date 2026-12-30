"""El README está en inglés (el principal) y en español, escritos a mano: que un cambio en uno no se olvide en el otro."""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
EN, ES = ((REPO / nombre).read_text(encoding="utf-8") for nombre in ("README.md", "README.es.md"))


def _sin_comentarios(bloque: str) -> list[str]:
    return [linea.split(" #")[0].rstrip() for linea in bloque.splitlines()]


def test_cada_uno_lleva_al_otro():
    assert "[Español](README.es.md)" in EN and "[English](README.md)" in ES


def test_tienen_las_mismas_partes_y_los_mismos_comandos():
    for patron in (r"^#+ ", r"^- ", r"^\d\. ", r"^\| `"):  # títulos, listas y la tabla de archivos
        assert len(re.findall(patron, EN, re.M)) == len(re.findall(patron, ES, re.M)), patron
    en, es = (re.findall(r"```bash\n(.*?)```", t, re.S) for t in (EN, ES))
    assert [_sin_comentarios(b) for b in en] == [_sin_comentarios(b) for b in es]
    archivos_en, archivos_es = (re.findall(r"^ *(\S+/|\S+\.py|bin/\S+) {2,}\S", t, re.M) for t in (EN, ES))
    assert archivos_en == archivos_es and len(archivos_en) > 30


@pytest.mark.parametrize("texto", [EN, ES], ids=["en", "es"])
def test_los_enlaces_a_archivos_existen(texto):
    rutas = [r for r in re.findall(r'(?:\]\(|src=")([^)"]+)', texto) if not re.match(r"https?:|#", r)]
    assert len(rutas) > 5
    for ruta in rutas:
        assert (REPO / ruta).exists(), ruta
