"""Comandos personalizados (como los de Terminator): guardarlos, traerlos de Terminator y armar el menú."""

from conftest import DATOS
from zonda import comandos
from zonda.comandos import arbol, cargar, de_terminator, importar_de_terminator, nuevo, para_escribir

TERMINATOR = DATOS / "terminator.conf"


def test_trae_los_de_terminator_en_su_orden_y_con_sus_comillas():
    lista = de_terminator(TERMINATOR)
    assert [c["nombre"] for c in lista] == ["saludo", "deploy/estado", "deploy/pull", "apagado", "con/barra"]
    estado = lista[1]
    assert estado["comando"] == 'git status -sb; echo "listo, sin #comentarios"', "las comillas de ConfigObj se sacan"
    assert lista[3]["activo"] is False
    assert lista[4] == nuevo("con/barra", "ls -la, sin comillas", True, False), "una coma sin comillas no lo parte"


def test_sin_terminator_no_trae_nada(tmp_path):
    assert de_terminator(tmp_path / "no-existe") == []
    (tmp_path / "roto").write_text("[plugins\n  esto no es ConfigObj = = =\n")
    assert de_terminator(tmp_path / "roto") == []


def test_la_primera_vez_se_traen_solos_y_despues_son_tuyos(tmp_path, monkeypatch):
    monkeypatch.setattr(comandos, "ARCHIVO", tmp_path / "comandos.json")
    monkeypatch.setattr(comandos, "TERMINATOR", TERMINATOR)
    lista = cargar()
    assert len(lista) == 5 and (tmp_path / "comandos.json").exists()
    lista.pop(0)
    comandos.guardar(lista)
    assert [c["nombre"] for c in cargar()][0] == "deploy/estado", "ya no se vuelve a importar: manda tu archivo"


def test_un_comandos_json_roto_no_se_pisa(tmp_path, monkeypatch):
    """Antes se reemplazaba por los de Terminator (o por ninguno) y tus comandos se perdían."""
    archivo = tmp_path / "comandos.json"
    monkeypatch.setattr(comandos, "ARCHIVO", archivo)
    monkeypatch.setattr(comandos, "TERMINATOR", TERMINATOR)
    roto = '{"version": 1, "comandos": [{"nombre": "vpn", "comando": "sudo vpn up"},]}'
    archivo.write_text(roto)
    assert cargar() == [] and cargar() == []
    assert archivo.read_text() == roto, "el archivo queda como estaba"
    copias = list(tmp_path.glob("comandos.json.roto-*"))
    assert len(copias) == 1 and copias[0].read_text() == roto, "con una sola copia, aunque se lea muchas veces"


def test_escribir_json_no_usa_un_temporal_fijo(tmp_path):
    """Dos guardados a la vez (dos Zondas) usaban el mismo .nombre.tmp y uno pisaba al otro a medio escribir."""
    from zonda import config

    destino = tmp_path / "datos.json"
    (tmp_path / ".datos.json.tmp").symlink_to(tmp_path / "no-tocar")
    config.escribir_json(destino, {"a": 1})
    assert config.leer_json(destino, None) == {"a": 1}
    assert not (tmp_path / "no-tocar").exists(), "no escribe por un enlace con el nombre del temporal de antes"
    assert sorted(p.name for p in tmp_path.iterdir()) == [".datos.json.tmp", "datos.json"], "y no deja temporales"


def test_importar_suma_solo_los_que_faltan():
    lista = [nuevo("saludo", "echo hola-desde-zonda"), nuevo("mio", "make")]
    assert importar_de_terminator(lista, TERMINATOR) == 4
    assert importar_de_terminator(lista, TERMINATOR) == 0
    assert [c["nombre"] for c in lista][:2] == ["saludo", "mio"]


def test_el_menu_agrupa_por_carpetas_y_saltea_los_apagados():
    menu = arbol(de_terminator(TERMINATOR))
    assert [(t, nombre) for t, nombre, _ in menu] == [("comando", "saludo"), ("carpeta", "deploy"), ("comando", "con/barra")]
    deploy = menu[1][2]
    assert [nombre for _, nombre, _ in deploy] == ["estado", "pull"]
    assert arbol([nuevo("a/b/c", "x"), nuevo("a/d", "y")]) == [
        ("carpeta", "a", [("carpeta", "b", [("comando", "c", nuevo("a/b/c", "x"))]), ("comando", "d", nuevo("a/d", "y"))])
    ]


def test_se_escribe_con_un_enter():
    assert para_escribir("git pull") == "git pull\n"
    assert para_escribir("git pull\n") == "git pull\n"
