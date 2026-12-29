"""Pedidos guardados para los agentes: los de ejemplo, guardarlos y no perder los tuyos."""

import json

from zonda import comandos, pedidos


def test_los_de_ejemplo_hasta_que_guardas_los_tuyos(tmp_path, monkeypatch):
    monkeypatch.setattr(pedidos, "ARCHIVO", tmp_path / "pedidos.json")
    assert pedidos.cargar() == pedidos.DE_EJEMPLO and not pedidos.ARCHIVO.exists()
    pedidos.cargar()[0]["activo"] = False
    assert pedidos.DE_EJEMPLO[0]["activo"]  # lo que se lee es una copia
    mio = pedidos.nuevo(" pruebas/escribir ", "Escribe pruebas\ncon pytest\n", enviar=False)
    pedidos.guardar([mio])
    assert pedidos.cargar() == [mio] == [{**mio, "nombre": "pruebas/escribir", "texto": "Escribe pruebas\ncon pytest"}]
    pedidos.guardar([])
    assert pedidos.cargar() == []  # los borraste todos: los de ejemplo no vuelven


def test_uno_roto_no_se_pisa(tmp_path, monkeypatch):
    monkeypatch.setattr(pedidos, "ARCHIVO", tmp_path / "pedidos.json")
    roto = '{"pedidos": [{"nombre": "a", "texto": "b"},]}'
    pedidos.ARCHIVO.write_text(roto)
    assert pedidos.cargar() == []
    pedidos.guardar([pedidos.nuevo("c", "d")])
    assert any(f.read_text() == roto for f in tmp_path.iterdir() if f != pedidos.ARCHIVO)


def test_lo_que_no_es_un_pedido_se_saltea(tmp_path, monkeypatch):
    monkeypatch.setattr(pedidos, "ARCHIVO", tmp_path / "pedidos.json")
    lista = [{"nombre": "a", "texto": "b"}, {"nombre": 3, "texto": "b"}, {"nombre": "a", "texto": " "}, "x", None]
    pedidos.ARCHIVO.write_text(json.dumps({"pedidos": lista}))
    assert pedidos.cargar() == [pedidos.nuevo("a", "b")]
    pedidos.ARCHIVO.write_text('{"pedidos": 3}')
    assert pedidos.cargar() == []


def test_el_menu_con_carpetas():
    lista = [pedidos.nuevo("pruebas/escribir", "x"), pedidos.nuevo("pruebas/correr", "y"), pedidos.nuevo("z", "z", activo=False)]
    ((tipo, nombre, hijos),) = comandos.arbol(lista)
    assert (tipo, nombre, [h[1] for h in hijos]) == ("carpeta", "pruebas", ["escribir", "correr"])
