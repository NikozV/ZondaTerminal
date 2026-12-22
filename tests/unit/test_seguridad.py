"""Seguridad: lo que trae un repo o un vault ajeno no puede ejecutar nada ni pisar tus archivos."""

import os
import re
import stat
import sys

import pytest

from zonda import agentes, enlaces
from zonda.archivos import escribir_bytes, escribir_texto
from zonda.config import carpeta_privada
from zonda.hooks import evento_valido
from zonda.notas.boveda import Boveda
from zonda.notas.markdown import Markdown, politica_nota


@pytest.fixture
def boveda(vault):
    b = Boveda(str(vault))
    b.i = b.escanear()
    return b


def hrefs(boveda, texto):
    return re.findall(r'(?:href|src)="([^"]*)"', Markdown(boveda, "Inicio.md").documento(texto))


# --- enlaces ---
@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "JavaScript:alert(1)",
        " javascript:alert(1)",
        "\x01javascript:alert(1)",  # un carácter de control delante: el navegador lo saca
        "java\nscript:alert(1)",  # un salto de línea en el medio: el navegador lo saca
        "java\tscript:alert(1)",
        "vbscript:msgbox(1)",
        "data:text/html,<script>alert(1)</script>",
    ],
)
def test_el_codigo_en_una_url_se_reconoce_como_lo_lee_el_navegador(url):
    assert enlaces.es_codigo(url)
    assert enlaces.que_hacer(url) == "nada"


def test_que_hacer_con_cada_enlace():
    assert enlaces.que_hacer("https://ejemplo.test/a") == "abrir"
    assert enlaces.que_hacer("mailto:ana@ejemplo.test") == "abrir"
    assert enlaces.que_hacer("file:///home/ana/vault/informe.pdf") == "abrir"  # solo se mira
    assert enlaces.que_hacer("file:///home/ana/vault/foto%20linda.PNG") == "abrir"
    assert enlaces.que_hacer("file:///home/ana/vault/payload.jar") == "preguntar"  # puede ejecutar algo
    assert enlaces.que_hacer("file:///home/ana/vault/lanzar.desktop") == "preguntar"
    assert enlaces.que_hacer("file:///home/ana/script.sh") == "preguntar"
    assert enlaces.que_hacer("zoommtg://reunion") == "preguntar"  # otros programas: primero se pregunta


@pytest.mark.parametrize(
    "texto",
    [
        "[Docs](\x01javascript:document.title='x')",
        '<div>\n<a href="java\nscript:alert(1)">x</a>\n</div>',
        "<a href=' javascript:alert(1)'>x</a>",
        "[x](JAVASCRIPT:alert(1))",
        "<a href='vbscript:x'>x</a>",
    ],
)
def test_una_nota_no_puede_colar_javascript(boveda, texto):
    for url in hrefs(boveda, texto):
        assert not enlaces.es_codigo(url), url


def test_una_nota_no_puede_tapar_la_pantalla_con_un_enlace(boveda):
    html = Markdown(boveda, "Inicio.md").documento('<a href="https://x.test" style="position:fixed;top:0;width:100vw">x</a>')
    assert "position" not in html


def test_la_pagina_de_una_nota_solo_corre_nuestros_scripts():
    csp = dict(r.strip().split(" ", 1) for r in politica_nota("abc123").split(";"))
    assert csp["default-src"] == "'none'"
    assert csp["script-src"] == "'nonce-abc123' file:"  # sin 'unsafe-inline': un javascript: colado no corre
    assert csp["connect-src"] == "'none'"  # nada sale de la página por fetch o XHR
    assert "'unsafe-eval'" not in csp["script-src"]


# --- guardar archivos ---
def test_guardar_no_sigue_un_enlace_simbolico_con_el_nombre_del_temporal(tmp_path):
    victima = tmp_path / "bashrc"
    victima.write_text("lo tuyo\n")
    nota = tmp_path / "vault" / "Tareas.md"
    nota.parent.mkdir()
    nota.write_text("- [ ] algo\n")
    # Lo que podría traer un repo: el temporal de antes, apuntando a otro archivo
    (nota.parent / ".Tareas.md.zonda-tmp").symlink_to(victima)
    escribir_texto(nota, "- [x] algo\n")
    assert victima.read_text() == "lo tuyo\n"
    assert nota.read_text() == "- [x] algo\n"


def test_guardar_conserva_los_permisos_y_no_deja_temporales(tmp_path):
    nota = tmp_path / "a.md"
    nota.write_text("uno")
    os.chmod(nota, 0o640)
    escribir_texto(nota, "dos")
    assert nota.read_text() == "dos"
    assert stat.S_IMODE(nota.stat().st_mode) == 0o640
    assert [p.name for p in tmp_path.iterdir()] == ["a.md"]


def test_guardar_bytes_tampoco_deja_temporales(tmp_path):
    imagen = tmp_path / "a.png"
    escribir_bytes(imagen, b"\x89PNG\r\n")
    assert imagen.read_bytes() == b"\x89PNG\r\n"
    assert [p.name for p in tmp_path.iterdir()] == ["a.png"]


def test_si_falla_al_guardar_no_queda_el_temporal(tmp_path, monkeypatch):
    nota = tmp_path / "a.md"
    nota.write_text("uno")

    def falla(*_):
        raise OSError("disco lleno")

    monkeypatch.setattr(os, "replace", falla)
    with pytest.raises(OSError):
        escribir_texto(nota, "dos")
    assert nota.read_text() == "uno"
    assert [p.name for p in tmp_path.iterdir()] == ["a.md"]


# --- agentes de una sola vez ---
def test_los_pedidos_al_agente_no_corren_en_el_repo(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    carpeta = agentes.carpeta_pedidos()
    assert carpeta.is_dir() and not any(carpeta.iterdir())
    argv, _ = agentes.pedido_agente("claude", "x")
    i = argv.index("--setting-sources")
    assert argv[i + 1] == "user"  # ni la configuración ni los hooks de la carpeta


# --- datos de la app ---
def test_la_carpeta_de_datos_es_solo_tuya(tmp_path):
    carpeta = tmp_path / "zonda"
    carpeta.mkdir(mode=0o775)
    os.chmod(carpeta, 0o775)
    carpeta_privada(carpeta)
    assert stat.S_IMODE(carpeta.stat().st_mode) == 0o700
    assert stat.S_IMODE(carpeta_privada(tmp_path / "nueva").stat().st_mode) == 0o700


@pytest.mark.parametrize(
    "info",
    [[], "texto", None, 3, {"evento": ["Stop"]}, {"session_id": 123}, {"mensaje": {"a": 1}}],
)
def test_un_evento_con_otra_forma_se_ignora(info):
    assert evento_valido(info) is None


def test_un_evento_normal_pasa():
    info = {"agente": "claude", "evento": "Stop", "session_id": "abc", "transcript": None}
    assert evento_valido(info) == info


def test_el_vault_no_lee_lo_que_no_es_un_archivo(boveda, vault):
    (vault / "infinito.md").symlink_to("/dev/zero")  # leerlo no terminaría nunca
    i = boveda.escanear()
    assert "infinito.md" not in i.notas
    assert "Inicio.md" in i.notas


# --- imágenes de internet en las notas (☰ → Ajustes → Notas y recordatorios) ---
@pytest.fixture
def sin_imagenes_remotas():
    from zonda.config import OPCIONES

    OPCIONES["imagenes_remotas"] = False
    yield
    OPCIONES["imagenes_remotas"] = True


def test_las_imagenes_de_internet_se_cargan_como_en_obsidian(boveda):
    html = Markdown(boveda, "Inicio.md").documento("![logo](https://ejemplo.test/logo.png)")
    assert '<img src="https://ejemplo.test/logo.png"' in html
    assert "https:" in politica_nota("n")


def test_sin_imagenes_de_internet_queda_un_enlace(boveda, sin_imagenes_remotas):
    html = Markdown(boveda, "Inicio.md").documento(
        '![logo](https://ejemplo.test/logo.png)\n\n<img src="https://ejemplo.test/pixel.gif">'
    )
    assert '<img src="https' not in html and "pixel.gif" not in html  # nada que avise al autor que abriste la nota
    assert 'class="imagen-remota" href="https://ejemplo.test/logo.png"' in html
    csp = politica_nota("n", remotas=False)
    assert "img-src file: data:;" in csp and "https:" not in csp


# --- el acceso del escritorio, con una carpeta personal con espacios ---
SOLO_LINUX = pytest.mark.skipif(sys.platform == "darwin", reason="los .desktop son de Linux")
RARA = 'casa con espacios y $signo `raro` "x"'


@SOLO_LINUX
def test_el_acceso_del_escritorio_anda_con_cualquier_ruta(tmp_path):
    import time

    import gi

    gi.require_version("Gio", "2.0")
    from gi.repository import Gio

    from zonda.sistema import valor_exec

    carpeta = tmp_path / RARA
    (carpeta / "bin").mkdir(parents=True)
    marca = tmp_path / "lanzado"
    programa = carpeta / "bin" / "zonda"
    programa.write_text(f"#!/bin/sh\necho ok > '{marca}'\n")
    programa.chmod(0o755)
    acceso = tmp_path / "prueba.desktop"
    acceso.write_text(f"[Desktop Entry]\nType=Application\nName=Prueba\nExec={valor_exec(programa)}\n")
    Gio.DesktopAppInfo.new_from_filename(str(acceso)).launch([], None)
    fin = time.time() + 5
    while time.time() < fin and not marca.exists():
        time.sleep(0.05)
    assert marca.exists()


@SOLO_LINUX
def test_el_instalador_escribe_el_acceso_con_comillas(tmp_path):
    import subprocess

    import gi

    gi.require_version("GLib", "2.0")
    from gi.repository import GLib

    from conftest import REPO

    casa = tmp_path / RARA
    casa.mkdir()
    entorno = {"HOME": str(casa), "PATH": os.environ["PATH"], "XDG_DATA_HOME": str(casa / ".local" / "share")}
    subprocess.run(["bash", str(REPO / "instalar.sh")], env=entorno, check=True, capture_output=True)
    k = GLib.KeyFile()
    k.load_from_file(str(casa / ".local/share/applications/ar.zonda.Terminal.desktop"), GLib.KeyFileFlags.NONE)
    argv = GLib.shell_parse_argv(k.get_string("Desktop Entry", "Exec"))[1]
    assert argv == [str(casa / ".local" / "bin" / "zonda")]
