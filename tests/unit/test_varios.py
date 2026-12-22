import json
import os
import pty
import signal
import time

from zonda import config, revision, sistema
from zonda import divisiones as d


class P:
    def __init__(self, i):
        self.id = i


def test_el_programa_al_frente_de_una_terminal():
    pid, fd = pty.fork()
    if pid == 0:  # el hijo: un programa que se presenta como Claude, al frente de su terminal
        os.execv("/bin/sleep", ["claude", "30"])  # noqa: S606 (un programa fijo, sin shell)
    try:
        fin = time.time() + 5
        while sistema.programa_al_frente(fd) != ["claude", "30"] and time.time() < fin:
            time.sleep(0.05)
        assert sistema.programa_al_frente(fd) == ["claude", "30"]
    finally:
        os.kill(pid, signal.SIGKILL)
        os.waitpid(pid, 0)
        os.close(fd)
    assert sistema.programa_al_frente(fd) == []  # una terminal que ya no está


def test_divisiones_ida_y_vuelta():
    a, b, c = P("a"), P("b"), P("c")
    arbol = d.Division("h", a, d.Division("v", b, c, 0.3), 0.66)
    datos = d.serializar(arbol)
    por_id = {"a": a, "b": b, "c": c, "d": P("d")}
    rearmado = d.deserializar(json.loads(json.dumps(datos)), por_id)
    assert [x.id for x in d.hojas(rearmado)] == ["a", "b", "c"]
    assert list(por_id) == ["d"]  # el que no estaba en el árbol queda afuera
    assert d.deserializar({"division": "h", "a": {"panel": "zz"}, "b": {"panel": "a"}}, {"a": a}) is None


def test_quitar_y_reemplazar_paneles():
    a, b, c = P("a"), P("b"), P("c")
    arbol = d.en_fila([a, b, c])
    arbol = d.quitar_hoja(arbol, b)
    assert [x.id for x in d.hojas(arbol)] == ["a", "c"]
    arbol = d.reemplazar(arbol, c, d.Division("v", c, P("e")))
    assert [x.id for x in d.hojas(arbol)] == ["a", "c", "e"]


def test_mensaje_de_revision():
    comentarios = [{"archivo": "src/a.py", "nuevos": [3, 4], "viejos": [], "codigo": ["x = 1"], "texto": "renombrar\nmejor"}]
    m = revision.mensaje_revision(comentarios)
    assert "1. src/a.py:3-4" in m and "   → renombrar" in m and "     mejor" in m and "x = 1" in m


def test_json_se_escribe_entero(tmp_path):
    ruta = tmp_path / "sub" / "datos.json"
    config.escribir_json(ruta, {"ñ": 1})
    assert config.leer_json(ruta, None) == {"ñ": 1}
    assert config.leer_json(tmp_path / "no-existe.json", {"defecto": True}) == {"defecto": True}
    assert not list(ruta.parent.glob(".*tmp"))  # no quedan temporales


def test_la_carpeta_de_datos_de_las_pruebas_no_es_la_real():
    assert "zonda-pruebas-" in str(config.DIR)


def test_el_entorno_de_las_terminales_trae_el_path_de_tu_bashrc(tmp_path, monkeypatch):
    """git, los agentes y los hooks de husky se buscan con el PATH que arma tu .bashrc (nvm, ~/.local/bin…)."""
    from zonda import sistema

    (tmp_path / ".bashrc").write_text('echo "hola desde el bashrc"\nexport PATH="/opt/de-prueba/bin:$PATH"\n')
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(sistema, "SHELL", "/bin/bash")
    monkeypatch.setattr(sistema, "_ENTORNO", None)
    entorno = sistema.entorno_interactivo()
    assert entorno["PATH"].startswith("/opt/de-prueba/bin:/"), entorno["PATH"][:60]
