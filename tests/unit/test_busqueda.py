"""Buscar texto en los archivos de un proyecto."""

import pytest

from zonda import busqueda as b


@pytest.fixture
def con_textos(repo):
    repo.commit(
        "inicio",
        **{
            ".gitignore": "ignorada/\n",
            "a.txt": "nada\n    Hola mundo\n",
            "sub/año nuevo.txt": "ñandú y hola\r\n",
            "c:3:d.txt": "hola\n",
        },
    )
    repo.escribir("nuevo.txt", "hola sin agregar\n")
    repo.escribir("ignorada/x.txt", "hola\n")
    (repo.ruta / "binario").write_bytes(b"hola\0hola\n")
    return repo


def lineas(*args, **k):
    return {(c.ruta, c.linea, c.texto) for c in b.Busqueda(*args, **k)}


def test_respeta_lo_ignorado_y_no_mira_los_binarios(con_textos):
    assert lineas(con_textos.ruta, "hola") == {
        ("a.txt", 2, "Hola mundo"),
        ("sub/año nuevo.txt", 1, "ñandú y hola"),
        ("c:3:d.txt", 1, "hola"),
        ("nuevo.txt", 1, "hola sin agregar"),
    }
    assert lineas(con_textos.ruta / "sub", "hola") == {("año nuevo.txt", 1, "ñandú y hola")}


def test_mayusculas_y_expresiones(con_textos):
    assert lineas(con_textos.ruta, "Hola", mayusculas=True) == {("a.txt", 2, "Hola mundo")}
    assert lineas(con_textos.ruta, "^hola$", expresion=True) == {("c:3:d.txt", 1, "hola")}
    assert lineas(con_textos.ruta, "^hola$") == set()  # sin la opción, es texto tal cual


def test_dice_donde_esta_lo_encontrado(con_textos):
    for c in b.Busqueda(con_textos.ruta, "HOLA"):
        assert c.texto[c.desde : c.desde + 4].lower() == "hola"


def test_una_expresion_mal_escrita(con_textos):
    mala = b.Busqueda(con_textos.ruta, "(", expresion=True)
    assert list(mala) == [] and mala.error
    nada = b.Busqueda(con_textos.ruta, "(")
    assert list(nada) == [] and not nada.error


def test_un_texto_que_parece_una_opcion(con_textos):
    con_textos.escribir("o.txt", "usa --open-files-in-pager=touch\n")
    assert lineas(con_textos.ruta, "--open-files-in-pager=touch") == {("o.txt", 1, "usa --open-files-in-pager=touch")}


def test_sin_git(tmp_path):
    for r in ("a.txt", "node_modules/b/c.js", "sub/d.txt"):
        (tmp_path / r).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / r).write_text("hola\n")
    assert {c.ruta for c in b.Busqueda(tmp_path, "hola", con_git=False)} == {"a.txt", "sub/d.txt"}


def test_un_renglon_larguisimo_se_recorta(repo):
    repo.commit("inicio", **{"min.js": "x" * 500_000 + "HOLA" + "y" * 500_000 + "\n"})
    (c,) = b.Busqueda(repo.ruta, "hola")
    assert len(c.texto) < 2 * b.ANCHO and c.texto[c.desde :].startswith("HOLA") and c.texto[0] == "…"


def test_corta_en_el_tope_y_se_cancela(repo, monkeypatch):
    repo.commit("inicio", **{"a.txt": "hola\n" * 100})
    monkeypatch.setattr(b, "TOPE", 10)
    larga = b.Busqueda(repo.ruta, "hola")
    assert len(list(larga)) == 10 and larga.hay_mas
    assert larga.proceso.poll() is not None
    justa = b.Busqueda(repo.ruta, "hola")
    monkeypatch.setattr(b, "TOPE", 100)
    assert len(list(justa)) == 100 and not justa.hay_mas
    otra = b.Busqueda(repo.ruta, "hola")
    for _ in otra:
        otra.cancelar()
    assert not otra.error and otra.proceso.poll() is not None


def test_una_ruta_que_sale_del_proyecto_no_vale():
    assert b.leer_entrada(b"a.txt\x003\x001\x00hola\n") == ("a.txt", 3, "hola", 0)
    for ruta in (b"/etc/passwd", b"../otro", b"a/../../b"):
        assert b.leer_entrada(ruta + b"\x001\x001\x00hola\n") is None
    assert b.leer_entrada(b"cualquier cosa\n") is None
