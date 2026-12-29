"""Los juegos del descanso, sin pantalla: de dónde salen las preguntas y cómo se gana y se pierde en cada uno."""

import json
import os
import random
import sys
import time

import pytest

from zonda.juegos import ahorcado, cazabugs, deploy, preguntas, records
from zonda.juegos.ahorcado import Ahorcado
from zonda.juegos.cazabugs import Cazabugs, Enemigo
from zonda.juegos.deploy import Cosa, Deploy
from zonda.juegos.preguntas import Pregunta

# --- las preguntas, del código del proyecto ---


def test_la_pista_es_la_primera_oracion_sin_markdown():
    texto = "Vacía la `terminal`, también lo que quedó arriba.\n\nLo demás es detalle que no va."
    assert preguntas.pista_de(texto, "limpiar") == "Vacía la terminal, también lo que quedó arriba"


def test_una_pista_que_dice_el_nombre_no_sirve():
    assert preguntas.pista_de("Llama a limpiar y después cierra", "limpiar") is None
    assert preguntas.pista_de("Guarda la sesion actual en el disco", "guardar_sesion") is not None
    assert preguntas.pista_de("Guarda la sesion de ahora", "sesion") is None
    assert preguntas.pista_de("Corta", "algo") is None  # muy corta: no ayuda a adivinar


def test_en_go_y_rust_el_comentario_empieza_con_el_nombre_y_se_saca():
    assert preguntas.pista_de("Limpiar vacía la pantalla entera", "Limpiar") == "Vacía la pantalla entera"


def test_python_se_lee_sin_correrlo(tmp_path):
    marca = tmp_path / "corrio"
    codigo = f'''
open({str(marca)!r}, "w").write("si")  # si se ejecutara, dejaría este archivo

def limpiar(self):
    """Vacía la terminal, también lo que quedó arriba."""

def sin_descripcion():
    pass

def test_algo():
    """Una prueba no es una pregunta: su nombre no dice qué hace."""

def __init__(self):
    """Arma la ventana con todo lo de adentro."""

async def traer_cambios():
    """Pide al remoto lo nuevo, sin tocar tu rama."""
'''
    encontradas = preguntas.de_python(codigo, "app.py")
    assert not marca.exists()
    assert [(p.nombre, p.donde) for p in encontradas] == [("limpiar", "app.py:4"), ("traer_cambios", "app.py:16")]
    assert preguntas.de_python("def roto(:\n", "x.py") == []


def test_javascript_con_jsdoc():
    codigo = """
/** Suma los precios de todo el carrito. */
export function totalCarrito(items) {}

/**
 * Formatea una fecha como dd/mm/aaaa.
 * @param {Date} fecha
 */
const formatearFecha = (fecha) => fecha;

class Lista {
  /** Saca el último elemento y lo devuelve. */
  quitarUltimo() { return 1 }
}

// un comentario común no es descripción
function sinDoc() {}
"""
    encontradas = preguntas.de_jsdoc(codigo, "app.js")
    assert [p.nombre for p in encontradas] == ["totalCarrito", "formatearFecha", "quitarUltimo"]
    assert encontradas[1].pista == "Formatea una fecha como dd/mm/aaaa"
    assert encontradas[0].donde == "app.js:3"


def test_jsdoc_despues_de_un_patron_de_archivos():
    codigo = "const todos = 'src/**';\n" + "x();\n" * 600 + "/** Trae a todos los que compraron. */\nfunction clientes() {}\n"
    assert [p.nombre for p in preguntas.de_jsdoc(codigo, "a.js")] == ["clientes"]


def test_go_y_rust():
    go = "// Sumar devuelve la suma de los dos enteros\nfunc Sumar(a, b int) int { return a + b }\n"
    rust = "/// Lee el archivo de configuración entero\n#[inline]\npub fn leer_config() {}\n"
    assert [(p.nombre, p.pista) for p in preguntas.LECTORES["go"](go, "a.go")] == [
        ("Sumar", "Devuelve la suma de los dos enteros")
    ]
    assert [p.nombre for p in preguntas.LECTORES["rust"](rust, "a.rs")] == ["leer_config"]


def test_un_archivo_raro_no_congela_la_ventana():
    """re no suelta el candado de Python: una búsqueda lenta traba todo aunque corra en un hilo."""
    tope = preguntas.TOPE_BYTES
    raros = [
        ("go", "// un comentario cualquiera\n"),
        ("go", "// c\nfunc ("),
        ("rust", "/// un comentario cualquiera\n"),
        ("rust", "/// c\npub("),
        ("jsdoc", "/** hola "),
        ("jsdoc", "/** a */ f("),
        ("jsdoc", "/** a */ function" + " " * 20_000),
    ]
    for lector, trozo in raros:
        texto = (trozo * (tope // len(trozo) + 1))[:tope]
        antes = time.process_time()
        assert preguntas.LECTORES[lector](texto, "x") == []
        assert time.process_time() - antes < 1, (lector, trozo[:20])


def _modulo(n):
    return "".join(f'def funcion_{chr(97 + i)}():\n    """Hace la cosa número {i} del proyecto."""\n\n' for i in range(n))


def test_del_proyecto_salta_lo_que_no_es_tuyo(tmp_path):
    (tmp_path / "app.py").write_text(_modulo(3))
    for carpeta in ("node_modules", ".git", "venv"):
        (tmp_path / carpeta).mkdir()
        (tmp_path / carpeta / "lib.py").write_text('def ajena():\n    """De una dependencia, no tuya."""\n')
    (tmp_path / "grande.py").write_text(_modulo(1).replace("funcion_a", "generada") + "#" * preguntas.TOPE_BYTES)
    afuera = tmp_path.parent / f"{tmp_path.name}-afuera.py"
    afuera.write_text('def secreta():\n    """Esta vive fuera del proyecto."""\n')
    os.symlink(afuera, tmp_path / "enlace.py")
    encontradas = preguntas.del_proyecto(tmp_path)
    assert sorted(p.nombre for p in encontradas) == ["funcion_a", "funcion_b", "funcion_c"]
    assert encontradas[0].donde.startswith("app.py:")


def test_un_proyecto_enorme_no_se_recorre_entero(tmp_path, monkeypatch):
    monkeypatch.setattr(preguntas, "TOPE_CARPETAS", 3)
    for i in range(6):
        (tmp_path / f"c{i}").mkdir()
        (tmp_path / f"c{i}" / "m.py").write_text(_modulo(1).replace("funcion_a", f"funcion_{chr(97 + i)}"))
    assert len(preguntas.del_proyecto(tmp_path)) == 2  # la raíz y dos carpetas


def test_si_el_proyecto_tiene_pocas_quedan_las_generales(tmp_path):
    (tmp_path / "app.py").write_text(_modulo(2))
    lista, propias = preguntas.mezcladas(tmp_path, random.Random(1))
    assert not propias and {p.nombre for p in lista} == {p.nombre for p in preguntas.GENERALES}
    (tmp_path / "otro.py").write_text(_modulo(6).replace("funcion_", "otra_"))
    lista, propias = preguntas.mezcladas(tmp_path, random.Random(1))
    assert propias and len(lista) == 8
    assert preguntas.mezcladas(None, random.Random(1))[1] is False


def test_las_generales_sirven_de_pregunta():
    for p in preguntas.GENERALES:
        assert preguntas.nombre_valido(p.nombre) or len(p.nombre) == 3, p
        assert p.nombre.lower() not in p.pista.lower(), p


# --- La función perdida ---


def test_ahorcado_se_gana_letra_por_letra():
    juego = Ahorcado(Pregunta("_menu_agente", "El menú del agente"))
    assert juego.mostrar() == "_····_······"  # los guiones bajos se ven desde el principio
    for letra in "menu":
        assert juego.probar(letra)
    assert not juego.probar("e")  # repetida: no cuenta como error
    assert juego.errores == 0 and not juego.terminado
    assert juego.probar("A") and juego.probar("g") and juego.probar("t")
    assert juego.ganada and juego.mostrar() == "_menu_agente"
    assert not juego.probar("z")  # terminado: ya no cuenta


def test_ahorcado_se_pierde_con_seis_errores():
    juego = Ahorcado(Pregunta("limpiar", "Vacía la terminal"))
    for letra in "xyzqwo":
        assert not juego.probar(letra)
    assert juego.perdida and juego.errores == ahorcado.ERRORES
    assert juego.casilleros() == [None] * 7


def test_ahorcado_arriesgar_la_palabra():
    juego = Ahorcado(Pregunta("limpiar", "Vacía la terminal"))
    assert juego.arriesgar(" Limpiar ") and juego.ganada
    otro = Ahorcado(Pregunta("limpiar", "Vacía la terminal"))
    assert not otro.arriesgar("borrar") and otro.perdida


def test_ahorcado_solo_toma_letras():
    juego = Ahorcado(Pregunta("abrir2", "Abre el segundo"))
    assert not juego.probar("2") and not juego.probar("") and not juego.probar("ab")
    assert juego.errores == 0 and juego.mostrar() == "·····2"


# --- Cazabugs ---


def test_cazabugs_un_disparo_derriba_un_bug():
    juego = Cazabugs(random.Random(1))
    juego.escudos = []
    blanco = Enemigo(juego.x + 8, cazabugs.JUGADOR_Y - 60, "bug", 30, 30, 22)
    juego.enemigos = [blanco, Enemigo(20, 40, "null", 10, 46, 22)]
    juego.espera_disparo = 99
    juego.paso(0.016, disparar=True)
    for _ in range(20):
        juego.paso(0.016)
    assert not blanco.vivo and juego.puntos == 30 and not juego.terminado


def test_cazabugs_al_limpiar_la_tanda_viene_otra():
    juego = Cazabugs(random.Random(1))
    for e in juego.enemigos:
        e.vivo = False
    juego.paso(0.016)
    assert juego.nivel == 2 and len(juego.vivos) == cazabugs.COLUMNAS * cazabugs.FILAS
    assert juego.puntos == 100  # el bono por la tanda


def test_cazabugs_si_te_dan_pierdes_una_vida_y_quedas_a_salvo_un_rato():
    juego = Cazabugs(random.Random(1))
    juego.espera_disparo = 99
    juego.disparos = [[juego.x + 10, cazabugs.JUGADOR_Y - 5], [juego.x + 20, cazabugs.JUGADOR_Y - 5]]
    juego.paso(0.03)
    assert juego.vidas == cazabugs.VIDAS - 1 and juego.invulnerable > 0  # el segundo no cuenta
    juego.vidas = 1
    juego.invulnerable = 0
    juego.disparos = [[juego.x + 10, cazabugs.JUGADOR_Y - 5]]
    juego.paso(0.03)
    assert juego.terminado and juego.motivo == "vidas"


def test_cazabugs_si_llegan_a_produccion_se_termina():
    juego = Cazabugs(random.Random(1))
    juego.enemigos[-1].y = cazabugs.JUGADOR_Y - juego.enemigos[-1].alto + 1
    juego.paso(0.016)
    assert juego.terminado and juego.vidas == 0 and juego.motivo == "produccion"


def test_cazabugs_los_disparos_rompen_los_tests():
    juego = Cazabugs(random.Random(1))
    escudo = juego.escudos[0]
    antes = len(escudo.celdas)
    x = escudo.x + 12
    juego.espera_disparo = 99
    juego.disparos = [[x, escudo.y - 8]]
    juego.paso(0.03)
    assert len(escudo.celdas) == antes - 1 and not juego.disparos and juego.vidas == cazabugs.VIDAS


def test_cazabugs_el_jugador_no_sale_de_la_cancha():
    juego = Cazabugs(random.Random(1))
    for _ in range(200):
        juego.paso(0.05, izquierda=True)
    assert juego.x >= 0
    for _ in range(200):
        juego.paso(0.05, derecha=True)
    assert juego.x + cazabugs.JUGADOR[0] <= cazabugs.ANCHO


# --- Deploy del viernes ---


def _hasta_que_llegue(juego, cosa, **teclas):
    """Corre el juego hasta que la cosa pasa al jugador; `teclas(juego, distancia)` dice qué se aprieta."""
    juego.proxima = 10_000
    juego.cosas = [cosa]
    while cosa.x > deploy.JUGADOR_X - 60 and not juego.terminado:
        distancia = cosa.x - (deploy.JUGADOR_X + deploy.JUGADOR[0])
        juego.paso(1 / 60, **{k: f(juego, distancia) for k, f in teclas.items()})
    return juego


@pytest.mark.parametrize("tipo", ["monitor", "compu", "servidor", "bug"])
def test_deploy_lo_del_piso_se_salta(tipo):
    assert _hasta_que_llegue(Deploy(), Cosa(tipo, 400)).terminado  # sin saltar, chocas
    saltando = _hasta_que_llegue(Deploy(), Cosa(tipo, 400), saltar=lambda j, d: 0 < d < 40)
    assert not saltando.terminado


def test_deploy_al_bug_bajo_lo_esquivas_agachado():
    assert _hasta_que_llegue(Deploy(), Cosa("bug_bajo", 400)).terminado
    assert not _hasta_que_llegue(Deploy(), Cosa("bug_bajo", 400), agacharse=lambda j, d: True).terminado


def test_deploy_al_bug_alto_solo_lo_chocas_si_saltas():
    assert not _hasta_que_llegue(Deploy(), Cosa("bug_alto", 400)).terminado
    assert _hasta_que_llegue(Deploy(), Cosa("bug_alto", 400), saltar=lambda j, d: 0 < d < 40).terminado


def test_deploy_cada_vez_mas_rapido_y_suma_puntos():
    juego = Deploy(random.Random(2))
    juego.paso(0.016)
    lento = juego.velocidad
    juego.tiempo = 200
    assert juego.velocidad == deploy.VELOCIDAD[1] > lento
    juego.distancia = 1200
    assert juego.puntos == 100


def test_deploy_los_que_vuelan_vienen_despues():
    juego = Deploy(random.Random(3))
    for _ in range(50):
        juego._otra()
    assert not {c.tipo for c in juego.cosas} & {"bug_bajo", "bug_alto"}
    juego.tiempo = 30
    for _ in range(80):
        juego._otra()
    assert {"bug_bajo", "bug_alto"} <= {c.tipo for c in juego.cosas}


# --- los récords ---


def test_records_solo_guarda_si_supera(tmp_path, monkeypatch):
    monkeypatch.setattr(records, "DIR", tmp_path / "zonda")
    assert records.leer() == {}
    assert records.anotar("cazabugs", 120)
    assert not records.anotar("cazabugs", 80)
    assert records.anotar("deploy", 5)
    assert records.leer() == {"cazabugs": 120, "deploy": 5}
    assert (records.archivo().stat().st_mode & 0o777) == 0o600
    records.archivo().write_text("no es json")
    assert records.leer() == {}
    records.archivo().write_text(json.dumps({"cazabugs": "mucho", "deploy": 3}))
    assert records.leer() == {"deploy": 3}


def test_un_python_imposible_no_deja_sin_las_demas(tmp_path):
    (tmp_path / "a.py").write_text("x = " + "-" * 20_000 + "1\n")
    # El disco de Mac no acepta nombres que no sean UTF-8: ahí se prueba solo lo de a.py
    nombre = os.fsencode(tmp_path) + ("/café.py".encode() if sys.platform == "darwin" else b"/caf\xe9.py")
    with open(nombre, "w") as f:
        f.write('def sumar_todo():\n    """Suma todos los valores de la lista."""\n')
    (p,) = preguntas.del_proyecto(tmp_path)
    assert p.nombre == "sumar_todo"
    p.donde.encode("utf-8")  # se puede mostrar


def test_un_record_negativo_o_roto_no_cuenta(tmp_path, monkeypatch):
    monkeypatch.setattr(records, "DIR", tmp_path)
    (tmp_path / "descanso.json").write_text('{"funcion": -4, "deploy": 7}')
    assert records.leer() == {"deploy": 7}
