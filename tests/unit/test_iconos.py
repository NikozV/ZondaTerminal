"""Los íconos del árbol de archivos vienen con Zonda: no hace falta tener VS Code ni su extensión."""

import json
import os
import shutil
import subprocess

import pytest

from zonda.ui import iconos


@pytest.fixture
def tema(monkeypatch):
    """El tema recién leído, con la escala fija (en GitHub no hay pantalla a la que preguntarle)."""
    monkeypatch.setattr(iconos, "_MATERIAL", {})
    datos = iconos.material()
    iconos._MATERIAL["escala"] = 1
    return datos


def test_vienen_todos_los_iconos_del_tema():
    datos = json.loads(iconos.TEMA_ICONOS.read_text(encoding="utf-8"))
    rutas = [d["iconPath"] for d in datos["iconDefinitions"].values()]
    assert len(rutas) > 1000
    faltan = [r for r in rutas if not os.path.isfile(os.path.normpath(os.path.join(iconos.TEMA_ICONOS.parent, r)))]
    assert faltan == []


def test_todo_el_tema_esta_en_git():
    """Que no quede nada afuera (el .gitignore ignora las carpetas dist/): si falta en git, falta al instalar."""
    raiz = iconos.TEMA_ICONOS.parents[5]
    if not shutil.which("git") or not (raiz / ".git").exists():
        pytest.skip("no es un repo de git")
    material = iconos.TEMA_ICONOS.parents[1]
    en_git = set(
        subprocess.run(
            ["git", "ls-files", "--", str(material)], cwd=raiz, capture_output=True, text=True, check=True
        ).stdout.split()
    )
    en_disco = {str(r.relative_to(raiz)) for r in material.rglob("*") if r.is_file()}
    assert en_disco - en_git == set()
    assert str(iconos.TEMA_ICONOS.relative_to(raiz)) in en_git


def test_viene_con_su_licencia():
    licencia = iconos.TEMA_ICONOS.parent.parent / "LICENSE.txt"
    assert "MIT License" in licencia.read_text(encoding="utf-8")


def test_no_busca_nada_en_vs_code():
    codigo = (iconos.TEMA_ICONOS.parents[3] / "ui" / "iconos.py").read_text(encoding="utf-8")
    assert ".vscode/extensions" not in codigo and ".cursor/extensions" not in codigo


@pytest.mark.parametrize(
    ("nombre", "carpeta", "esperado"),
    [
        ("main.py", False, "python"),
        ("package.json", False, "nodejs"),
        ("componente.test.ts", False, "test-ts"),
        ("Dockerfile", False, "docker"),
        ("sin-extension-conocida.zzz", False, "file"),
        ("src", True, "folder-src"),
        ("una-carpeta-cualquiera", True, "folder"),
    ],
)
def test_cada_archivo_con_su_icono(tema, monkeypatch, nombre, carpeta, esperado):
    pedidos = []
    original = iconos.GdkPixbuf.Pixbuf.new_from_file_at_size
    monkeypatch.setattr(
        iconos.GdkPixbuf.Pixbuf, "new_from_file_at_size", lambda ruta, *a: pedidos.append(ruta) or original(ruta, *a)
    )
    imagen = iconos.icono_material(nombre, carpeta=carpeta)
    assert imagen is not None and imagen.get_width() == 16
    assert [os.path.basename(r) for r in pedidos] == [f"{esperado}.svg"]


def test_sin_el_tema_quedan_los_del_sistema(monkeypatch, tmp_path):
    monkeypatch.setattr(iconos, "_MATERIAL", {})
    monkeypatch.setattr(iconos, "TEMA_ICONOS", tmp_path / "no-esta.json")
    assert iconos.material() is None
    assert iconos.icono_material("main.py") is None
