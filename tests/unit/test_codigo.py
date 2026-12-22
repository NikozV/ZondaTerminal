"""El visor de archivos: qué es cada archivo y cómo se colorea el código."""

import os

import pytest

from zonda import codigo, git
from zonda.archivos import leer_texto


@pytest.fixture
def archivos(tmp_path):
    (tmp_path / "a.py").write_text("def f(x):\n    return 'hola'  # saludo\n")
    (tmp_path / "LEEME.md").write_text("# Título\n")
    (tmp_path / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (tmp_path / "dato.bin").write_bytes(b"ab\x00cd")
    return tmp_path


def test_que_es_cada_archivo(archivos, monkeypatch):
    assert codigo.tipo(archivos / "a.py") == "texto"
    assert codigo.tipo(archivos / "LEEME.md") == "markdown"
    assert codigo.tipo(archivos / "logo.png") == "imagen"
    assert codigo.tipo(archivos / "dato.bin") == "binario"
    assert codigo.tipo(archivos / "no-existe.txt") == "falta"
    monkeypatch.setattr(codigo, "TOPE_TEXTO", 10)
    assert codigo.tipo(archivos / "a.py") == "grande"


def test_una_tuberia_no_se_abre(tmp_path):
    """Leer una tubería (FIFO) sin nadie que escriba no termina nunca: colgaba toda la ventana."""
    fifo = tmp_path / "tubo.md"
    os.mkfifo(fifo)
    (tmp_path / "enlace.png").symlink_to(fifo)
    assert codigo.tipo(fifo) == "especial"
    assert codigo.tipo(tmp_path / "enlace.png") == "especial"  # aunque se llame como una imagen
    assert codigo.tipo(tmp_path) == "especial"  # una carpeta tampoco es para el visor
    assert git.contar_lineas(fifo) == "-"
    with pytest.raises(OSError):
        leer_texto(fifo)
    comun = tmp_path / "t.txt"
    comun.write_bytes(b"a\r\nb")
    assert leer_texto(comun) == "a\r\nb" and git.contar_lineas(comun) == "2"


@pytest.mark.skipif(not codigo.HAY_COLORES, reason="sin Pygments no hay colores")
def test_colores_del_codigo():
    texto = "def f(x):\n    return 'hola'  # saludo\n"
    lenguaje, partes = codigo.partes(texto, "a.py")
    assert lenguaje == "Python"
    assert "".join(f for _, f in partes) == texto  # pegadas, las partes son el texto tal cual
    estilos = {f.strip(): e for e, f in partes if f.strip()}
    assert estilos["def"] == "palabra" and estilos["f"] == "funcion"
    assert estilos["'hola'"] == "cadena" and estilos["# saludo"] == "comentario"
    assert all(e in codigo.ESTILOS for e, _ in partes if e)


def test_sin_lenguaje_conocido_o_muy_grande_va_sin_colores(monkeypatch):
    assert codigo.partes("hola\n", "notas.xyz123") == (None, [(None, "hola\n")])
    monkeypatch.setattr(codigo, "TOPE_COLORES", 3)
    assert codigo.partes("print(1)\n", "a.py") == (None, [(None, "print(1)\n")])


def test_sin_pygments_se_ve_igual(monkeypatch):
    monkeypatch.setattr(codigo, "HAY_COLORES", False)
    assert codigo.partes("x = 1\n", "a.py") == (None, [(None, "x = 1\n")])
