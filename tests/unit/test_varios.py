import json
import os
import pty
import signal
import subprocess
import sys
import time
from pathlib import Path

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


def test_json_con_una_ruta_que_no_es_utf8(tmp_path):
    ruta = tmp_path / "sesion.json"
    datos = {"cwd": os.fsdecode(b"/casa/raro\xe9"), "ñ": 1}
    config.escribir_json(ruta, datos)
    assert config.leer_json(ruta, None) == datos


def test_leer_json_raro_no_falla_ni_espera(tmp_path):
    ruta = tmp_path / "hondo.json"
    ruta.write_text("[" * 200_000)
    assert config.leer_json(ruta, "defecto") == "defecto"
    ruta.write_text('"' + "a" * 500 + '"')
    assert config.leer_json(ruta, None, tope=100) is None
    os.mkfifo(tmp_path / "tuberia.json")
    assert config.leer_json(tmp_path / "tuberia.json", "defecto") == "defecto"
    assert not list(ruta.parent.glob(".*tmp"))  # no quedan temporales


def test_proyectos_json_con_entradas_que_no_sirven(tmp_path):
    ruta = tmp_path / "proyectos.json"
    tarea = {"nombre": "t", "ruta": "/r/t", "rama": "t", "base": "main"}
    bien = {"nombre": "web", "ruta": "/r/web", "paneles": ["claude", ""], "tareas": [tarea, {"nombre": "sin-ruta"}]}
    malas = [{"nombre": "sin-ruta", "paneles": [""]}, {"ruta": "/r/x"}, {"nombre": 3, "ruta": "/r"}, "api", None]
    ruta.write_text(json.dumps({"proyectos": [bien, *malas, {"nombre": "api", "ruta": "/r/api", "paneles": "claude"}]}))
    proyectos, completo = config.leer_proyectos(ruta)
    assert not completo
    assert [p["nombre"] for p in proyectos] == ["web", "api"]
    assert proyectos[0]["tareas"] == [tarea]  # la tarea sin ruta se saltea, la buena queda
    assert "paneles" not in proyectos[1]  # una plantilla que no es una lista: la de siempre


def test_proyectos_json_entero_roto_o_que_falta(tmp_path):
    ruta = tmp_path / "proyectos.json"
    assert config.leer_proyectos(ruta) == ([], True)  # todavía no hay: está bien
    for contenido in ('{"proyectos": [{"nombre": "web", "ru', "[]", '{"proyectos": {"web": 1}}', "\xff"):
        ruta.write_text(contenido)
        assert config.leer_proyectos(ruta) == ([], False), contenido
    ruta.write_text(json.dumps({"proyectos": [{"nombre": "web", "ruta": "/r/web"}]}))
    assert config.leer_proyectos(ruta) == ([{"nombre": "web", "ruta": "/r/web"}], True)


def test_respaldar_un_archivo_roto(tmp_path):
    ruta = tmp_path / "proyectos.json"
    ruta.write_text("{roto")
    copia = config.respaldar(ruta)
    assert copia.parent == tmp_path and copia.name.startswith("proyectos.json.roto-")
    assert copia.read_text() == "{roto" and ruta.read_text() == "{roto"
    assert config.respaldar(tmp_path / "no-existe.json") is None


def test_la_carpeta_de_datos_de_las_pruebas_no_es_la_real():
    assert "zonda-pruebas-" in str(config.DIR)


def test_el_entorno_de_las_terminales_trae_el_path_de_tu_bashrc(tmp_path, monkeypatch):
    """git, los agentes y los hooks de husky se buscan con el PATH que arma tu .bashrc (nvm, ~/.local/bin…)."""
    from zonda import sistema
    from zonda.plataforma import ES_MAC

    # En Mac las terminales son shells de login, que en bash leen ~/.bash_profile
    archivo = tmp_path / (".bash_profile" if ES_MAC else ".bashrc")
    archivo.write_text('echo "hola desde el bashrc"\nexport PATH="/opt/de-prueba/bin:$PATH"\n')
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr(sistema, "SHELL", "/bin/bash")
    monkeypatch.setattr(sistema, "_ENTORNO", None)
    entorno = sistema.entorno_interactivo()
    assert entorno["PATH"].startswith("/opt/de-prueba/bin:/"), entorno["PATH"][:60]


def test_una_zonda_abierta_desde_una_terminal_usa_sus_datos(tmp_path):
    """Las terminales le pasan la carpeta de datos a los hooks como ZONDA_DATOS: antes era ZONDA_DIR, y `zonda` escrito
    en una terminal abría otra Zonda aparte («modo prueba») sobre los mismos proyectos."""
    entorno = {k: v for k, v in os.environ.items() if not k.startswith("ZONDA_")}
    entorno |= {"HOME": str(tmp_path), "ZONDA_DATOS": str(tmp_path / "del-panel")}
    codigo = "import sys; sys.path.insert(0, sys.argv[1]); sys.argv = sys.argv[2:]\nfrom zonda import config; print(config.DIR)"
    src = str(Path(__file__).resolve().parents[2] / "src")

    def carpeta(*argv):
        r = subprocess.run([sys.executable, "-I", "-c", codigo, src, *argv], env=entorno, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        return r.stdout.strip()

    assert carpeta("zonda", "--hook") == str(tmp_path / "del-panel")  # el hook escribe donde lo espera su Zonda
    assert carpeta("zonda") == str(tmp_path / ".config" / "zonda")  # la ventana, en la de siempre


def test_los_datos_de_zonda_quedan_solo_para_ti(tmp_path):
    """La carpeta es 0700, pero los archivos quedaban 0664: si alguien la abría (o la copiaba), los leía."""
    from zonda import config
    from zonda.archivos import escribir_texto

    adentro = config.DIR / "prueba-permisos.json"
    adentro.write_text("{}")
    adentro.chmod(0o664)  # uno de antes
    config.escribir_json(adentro, {"a": 1})
    assert adentro.stat().st_mode & 0o777 == 0o600
    afuera = tmp_path / "settings.json"  # el de un agente: como estaba
    afuera.write_text("{}")
    afuera.chmod(0o644)
    config.escribir_json(afuera, {"a": 1})
    assert afuera.stat().st_mode & 0o777 == 0o644
    escribir_texto(tmp_path / "nuevo.json", "{}", privado=True)
    assert (tmp_path / "nuevo.json").stat().st_mode & 0o777 == 0o600
    adentro.unlink()


def test_acerca_de_sin_secuencias_de_escape_y_sin_correr_el_agente_cada_vez(tmp_path):
    """Un agente que cree estar en una terminal pone el título de la ventana y colores en su --version: «Acerca de»
    los mostraba crudos (]0;◇ Ready…). Y lo corría cada vez que lo abrías."""
    from zonda.ui import acerca

    veces = tmp_path / "veces"
    agente = tmp_path / "gemini"
    agente.write_text(
        f"#!/bin/sh\necho x >> {veces}\nprintf '\\033]0;\\342\\227\\207 Ready\\007\\n\\033[1mgemini 0.9.1\\033[0m\\r\\n'\n"
    )
    agente.chmod(0o755)
    assert acerca.version_agente(str(agente)) == "gemini 0.9.1"
    assert acerca.version_agente(str(agente)) == "gemini 0.9.1"
    assert veces.read_text().count("x") == 1, "la segunda vez no lo corre"
    assert acerca.sin_escapes("\x1b[31mrojo\x1b[0m \x1b]0;título\x1b\\listo") == "rojo listo"
