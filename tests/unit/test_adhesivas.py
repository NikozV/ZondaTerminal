"""Las notas adhesivas: qué se guarda, los recordatorios y cómo se dicen las horas."""

import json
from datetime import datetime

import pytest

from zonda.adhesivas import COLORES, Nota, Tablero, describir, opciones

JUEVES = datetime(2026, 12, 17, 14, 33, 48)


@pytest.fixture
def ruta(tmp_path):
    return tmp_path / "adhesivas.json"


def test_se_guardan_y_vuelven_igual(ruta):
    t = Tablero(ruta)
    general = t.crear()
    general.texto = "Renovar el dominio\nPedir la VPN"
    web = t.crear("web")
    web.texto, web.color = "Avisar a Marta", "rosa"
    web.recordar(datetime(2026, 12, 18, 9, 0))
    t.guardar()
    otra = Tablero(ruta)
    assert otra.notas == [web, general]  # la más nueva primero
    assert otra.en_proyecto("web") == [web]


def test_una_vacia_no_se_guarda_salvo_que_tenga_recordatorio(ruta):
    t = Tablero(ruta)
    t.crear()
    t.crear().recordar(JUEVES)
    t.guardar()
    assert len(Tablero(ruta).notas) == 1


def test_un_archivo_danado_se_aparta_y_no_se_pierde(ruta):
    ruta.write_text('{"notas": [{"texto": "importante"},')
    t = Tablero(ruta)
    assert t.notas == []
    t.crear().texto = "nueva"
    t.guardar()
    assert "importante" in t.apartado.read_text()
    assert "nueva" in ruta.read_text()


def test_lo_que_no_se_entiende_se_descarta_pero_el_texto_queda(ruta):
    notas = ["x", {"color": "rosa"}, {"texto": "queda", "color": "fucsia", "proyecto": 3, "cuando": "mañana", "avisada": True}]
    ruta.write_text(json.dumps({"notas": notas}))
    (n,) = Tablero(ruta).notas
    assert (n.texto, n.color, n.proyecto, n.cuando, n.avisada) == ("queda", next(iter(COLORES)), None, None, False)


def test_borrar_y_reponer_la_deja_donde_estaba(ruta):
    t = Tablero(ruta)
    a, b, c = t.crear(), t.crear(), t.crear()
    indice = t.borrar(b)
    assert t.notas == [c, a]
    t.reponer(b, indice)
    assert t.notas == [c, b, a]


def test_las_de_un_proyecto_que_ya_no_esta_se_ven_en_general(ruta):
    t = Tablero(ruta)
    vieja, web, general = t.crear("borrado"), t.crear("web"), t.crear()
    assert t.generales({"web"}) == [general, vieja]
    assert t.en_proyecto("web") == [web]


def test_cada_recordatorio_avisa_una_sola_vez(ruta):
    t = Tablero(ruta)
    n = t.crear()
    n.recordar(datetime(2026, 12, 17, 15, 0))
    assert t.por_avisar(JUEVES) == []
    tarde = datetime(2026, 12, 17, 15, 0)
    assert t.por_avisar(tarde) == [n]
    assert t.por_avisar(tarde) == []
    t.guardar()
    assert Tablero(ruta).por_avisar(tarde) == []  # tampoco al volver a abrir
    assert t.vencidas(tarde) == [n]  # pero sigue marcada hasta que la resuelvas
    n.recordar(datetime(2026, 12, 17, 16, 0))  # posponer: vuelve a avisar
    assert t.por_avisar(datetime(2026, 12, 17, 16, 5)) == [n]


def test_opciones():
    assert opciones(JUEVES) == [
        ("En 30 minutos", datetime(2026, 12, 17, 15, 3)),
        ("En 1 hora", datetime(2026, 12, 17, 15, 33)),
        ("Hoy a las 18:00", datetime(2026, 12, 17, 18, 0)),
        ("Mañana a las 9:00", datetime(2026, 12, 18, 9, 0)),
        ("El lunes a las 9:00", datetime(2026, 12, 21, 9, 0)),
    ]


def test_opciones_un_domingo_a_la_noche():
    textos = [t for t, _ in opciones(datetime(2026, 12, 20, 21, 0))]
    assert textos == ["En 30 minutos", "En 1 hora", "Mañana a las 9:00"]  # ni las 18 de hoy, ni el lunes dos veces


@pytest.mark.parametrize(
    ("cuando", "texto"),
    [
        ((2026, 12, 17, 18, 0), "hoy 18:00"),
        ((2026, 12, 18, 9, 5), "mañana 9:05"),
        ((2026, 12, 21, 9, 0), "lun 9:00"),
        ((2026, 12, 24, 9, 0), "24 dic 9:00"),
        ((2027, 1, 7, 9, 0), "7 ene 2027 9:00"),
        ((2026, 12, 17, 14, 33), "ahora"),
        ((2026, 12, 17, 14, 28), "hace 5 min"),
        ((2026, 12, 17, 11, 0), "hace 3 h"),
        ((2026, 12, 16, 23, 0), "ayer 23:00"),
        ((2026, 12, 10, 9, 0), "10 dic 9:00"),
    ],
)
def test_describir(cuando, texto):
    assert describir(datetime(*cuando), JUEVES) == texto


def test_una_nota_sin_recordatorio_no_vence():
    assert not Nota().vencida(JUEVES)
