"""Cuentas de los agentes: cuentas.json, qué variable le toca a cada panel y las opciones del menú de agente."""

import json
from datetime import date, datetime
from pathlib import Path

import pytest

from zonda import agentes, costo, cuentas

CUENTAS = [
    {"id": "trabajo", "nombre": "Claude - Trabajo", "dir": "~/.claude"},
    {"id": "personal", "nombre": "Claude - Personal", "dir": "/datos/claude-personal/"},
]


@pytest.fixture
def archivo(tmp_path, monkeypatch):
    """cuentas.json en una carpeta temporal (como el ARCHIVO de verdad, que vive en la carpeta de datos)."""
    ruta = tmp_path / "cuentas.json"
    monkeypatch.setattr(cuentas, "ARCHIVO", ruta)
    return ruta


def escribir(ruta, datos):
    ruta.write_text(json.dumps(datos) if not isinstance(datos, str) else datos, encoding="utf-8")


def test_sin_archivo_o_roto_no_hay_cuentas(archivo):
    assert cuentas.cargar() == []
    escribir(archivo, "{esto no es json")
    assert cuentas.cargar() == []
    escribir(archivo, {"version": 1, "cuentas": "trabajo"})
    assert cuentas.cargar() == []


def test_carga_las_cuentas_en_orden_con_la_carpeta_completa(archivo):
    escribir(archivo, {"version": 1, "cuentas": CUENTAS})
    lista = cuentas.cargar()
    assert [c["id"] for c in lista] == ["trabajo", "personal"]
    assert lista[0]["dir"].endswith("/.claude") and not lista[0]["dir"].startswith("~")
    assert lista[1] == {"id": "personal", "nombre": "Claude - Personal", "dir": "/datos/claude-personal", "agente": "claude"}


def test_salta_las_cuentas_mal_escritas_y_las_repetidas(archivo):
    escribir(
        archivo,
        {
            "cuentas": [
                {"id": "bien", "dir": "/a"},  # sin nombre: usa el id
                {"id": "con espacio", "dir": "/b"},
                {"id": "../afuera", "dir": "/c"},
                {"id": "relativa", "dir": "carpeta/suelta"},
                {"id": "sin-carpeta"},
                {"id": "bien", "dir": "/otra"},
                {"id": "copiloto", "dir": "/d", "agente": "copilot"},  # un agente que Zonda no conoce
                "trabajo",
            ]
        },
    )
    assert cuentas.cargar() == [{"id": "bien", "nombre": "bien", "dir": "/a", "agente": "claude"}]


def test_el_entorno_de_cada_cuenta(archivo):
    escribir(archivo, {"cuentas": CUENTAS})
    assert cuentas.entorno("personal") == {"CLAUDE_CONFIG_DIR": "/datos/claude-personal"}
    assert cuentas.entorno(None) == {}  # la de siempre
    assert cuentas.entorno("borrada") == {}  # una cuenta que ya no está en el archivo: la de siempre
    assert cuentas.nombre("trabajo") == "Claude - Trabajo" and cuentas.nombre("borrada") is None


def test_cada_agente_con_su_variable_y_su_carpeta(archivo, tmp_path):
    codex, gemini = tmp_path / "codex-trabajo", tmp_path / "gemini-casa"
    escribir(
        archivo,
        {
            "cuentas": [
                *CUENTAS,
                {"id": "codex-trabajo", "nombre": "Codex - Trabajo", "agente": "codex", "dir": str(codex)},
                {"id": "gemini-casa", "nombre": "Gemini - Casa", "agente": "gemini", "dir": str(gemini)},
            ]
        },
    )
    assert cuentas.entorno("codex-trabajo", agente="codex") == {"CODEX_HOME": str(codex)}
    assert cuentas.entorno("gemini-casa", agente="gemini") == {"GEMINI_CLI_HOME": str(gemini)}
    # Codex no arranca con un CODEX_HOME que no existe: la carpeta se crea, solo para ti
    assert codex.is_dir() and codex.stat().st_mode & 0o777 == 0o700
    assert cuentas.carpeta("codex-trabajo", agente="codex") == codex
    # La cuenta de otro agente no vale: un Codex con una cuenta de Claude usa la carpeta de siempre
    assert cuentas.entorno("personal", agente="codex") == {} and cuentas.nombre("codex-trabajo", agente="claude") is None
    assert [c["id"] for c in cuentas.de("codex")] == ["codex-trabajo"]
    assert cuentas.carpetas() == [Path(CUENTAS[0]["dir"]).expanduser(), Path("/datos/claude-personal")]  # solo Claude


def test_las_opciones_del_menu_de_agente(archivo):
    assert [i for i, _ in agentes.opciones_agente()] == ["claude", "codex", "gemini", "opencode"]
    escribir(archivo, {"cuentas": CUENTAS})
    opciones = agentes.opciones_agente()
    assert opciones[:3] == [
        ("claude", "Claude Code"),
        ("claude@trabajo", "Claude - Trabajo"),
        ("claude@personal", "Claude - Personal"),
    ]
    assert [i for i, _ in opciones[3:]] == ["codex", "gemini", "opencode"]
    escribir(
        archivo,
        {
            "cuentas": [
                {"id": "casa", "nombre": "Gemini - Casa", "agente": "gemini", "dir": "/g"},
                {"id": "trabajo", "nombre": "Codex - Trabajo", "agente": "codex", "dir": "/c"},
                CUENTAS[1],
            ]
        },
    )
    assert [i for i, _ in agentes.opciones_agente()] == [
        "claude",
        "claude@personal",
        "codex",
        "codex@trabajo",
        "gemini",
        "gemini@casa",
        "opencode",
    ]  # cada cuenta debajo de su agente


def test_separar_y_armar_la_opcion():
    assert cuentas.separar("claude@personal") == ("claude", "personal")
    assert cuentas.separar("codex") == ("codex", None)
    assert cuentas.separar(None) == ("", None)
    assert cuentas.opcion("claude", "personal") == "claude@personal"
    assert cuentas.opcion("claude") == "claude"


def test_el_costo_suma_las_carpetas_de_todas_las_cuentas(tmp_path, monkeypatch):
    siempre, otra = tmp_path / "siempre", tmp_path / "otra"
    escribir(tmp_path / "cuentas.json", {"cuentas": [{"id": "a", "dir": str(siempre)}, {"id": "b", "dir": str(otra)}]})
    monkeypatch.setattr(cuentas, "ARCHIVO", tmp_path / "cuentas.json")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(siempre))
    monkeypatch.delenv("ZONDA_DIR")
    assert costo.carpetas_claude() == [siempre / "projects", otra / "projects"]  # sin repetir la de siempre

    hoy = date(2026, 12, 10)
    marca = datetime(2026, 12, 10, 15).astimezone().isoformat()
    for carpeta, ident in ((siempre, "uno"), (otra, "dos")):
        archivo = carpeta / "projects" / "p" / "s.jsonl"
        archivo.parent.mkdir(parents=True)
        fila = {
            "type": "assistant",
            "timestamp": marca,
            "message": {"id": ident, "model": "claude-opus-5-5", "usage": {"input_tokens": 1, "output_tokens": 1}},
        }
        archivo.write_text(json.dumps(fila) + "\n")
    uso = costo.UsoDelDia(hoy=lambda: hoy).actualizar()
    assert len(uso.vistos) == 2


def test_con_una_carpeta_de_pruebas_no_mira_las_cuentas(tmp_path, monkeypatch):
    escribir(tmp_path / "cuentas.json", {"cuentas": [{"id": "a", "dir": "/tus/conversaciones"}]})
    monkeypatch.setattr(cuentas, "ARCHIVO", tmp_path / "cuentas.json")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "elegida"))
    assert costo.carpetas_claude() == [tmp_path / "elegida" / "projects"]


def test_el_nombre_corto_para_el_boton_compacto():
    lista = [
        {"id": "personal", "nombre": "Claude - Personal", "dir": "/a"},
        {"id": "trabajo", "nombre": "Trabajo", "dir": "/b"},
        {"id": "empresa", "nombre": "Claude Code (Empresa)", "dir": "/c"},
        {"id": "solo", "nombre": "Claude", "dir": "/d"},
        {"id": "larga", "nombre": "Claude: Cliente Muy Importante", "dir": "/e"},
        {"id": "codex", "nombre": "Codex CLI (Oficina)", "dir": "/f", "agente": "codex"},
        {"id": "gemini", "nombre": "Gemini - Casa", "dir": "/g", "agente": "gemini"},
    ]
    cortos = [cuentas.corto(c["id"], lista) for c in lista]
    assert cortos == ["Personal", "Trabajo", "Empresa", "solo", "Cliente Muy…", "Oficina", "Casa"]
    assert cuentas.corto(None, lista) is None and cuentas.corto("borrada", lista) is None


def test_guardar_desde_ajustes_conserva_lo_mal_escrito(archivo):
    mala, repetida = {"id": "con espacios", "dir": "~/.x"}, {"id": "personal", "dir": "/otra"}
    escribir(archivo, {"version": 1, "cuentas": [{"id": "personal", "dir": "~/.claude-personal"}, mala, repetida]})
    lista = cuentas.cargar(archivo) + [cuentas.armar("Codex - Casa", "codex", "~/.codex-casa", "codex-casa")]
    cuentas.guardar(lista, archivo)
    guardadas = json.loads(Path(archivo).read_text())["cuentas"]
    assert guardadas[0] == {"id": "personal", "nombre": "personal", "agente": "claude", "dir": "~/.claude-personal"}
    assert guardadas[1] == {"id": "codex-casa", "nombre": "Codex - Casa", "agente": "codex", "dir": "~/.codex-casa"}
    assert guardadas[2:] == [mala, repetida]  # al final, tal cual
    assert [c["id"] for c in cuentas.cargar(archivo)] == ["personal", "codex-casa"]


def test_guardar_no_pisa_un_archivo_roto(archivo):
    Path(archivo).write_text("{ esto no es json")
    with pytest.raises(ValueError, match="mal escrito"):
        cuentas.guardar([cuentas.armar("Uno", "claude", "~/.claude-uno", "uno")], archivo)
    assert Path(archivo).read_text() == "{ esto no es json"


def test_guardar_sin_archivo_lo_crea(tmp_path):
    archivo = tmp_path / "datos" / "cuentas.json"
    cuentas.guardar([cuentas.armar("Uno", "gemini", "~/.gemini-uno", "uno")], archivo)
    assert cuentas.cargar(archivo)[0]["agente"] == "gemini"


def test_el_id_y_la_carpeta_de_una_cuenta_nueva():
    assert cuentas.nuevo_id("Claude - Personal", set()) == "claude-personal"
    assert cuentas.nuevo_id("Claude - Personal", {"claude-personal", "claude-personal-2"}) == "claude-personal-3"
    assert cuentas.nuevo_id("Ñandú Público", set()) == "nandu-publico"
    assert cuentas.nuevo_id("···", set()) == "cuenta"
    assert cuentas.carpeta_sugerida("claude", "Claude - Personal") == "~/.claude-personal"
    assert cuentas.carpeta_sugerida("codex", "Codex CLI (Trabajo)") == "~/.codex-trabajo"
    assert cuentas.carpeta_sugerida("gemini", "") == "~/.gemini-otra"


def test_que_le_falta_a_una_cuenta(tmp_path):
    otras = [{"id": "trabajo", "nombre": "Claude - Trabajo", "agente": "claude", "dir": str(tmp_path / "t")}]
    assert cuentas.problema("", "claude", "~/.x", otras) == "Ponle un nombre."
    assert cuentas.problema("Uno", "claude", "", otras) == "Elige su carpeta."
    assert "ruta completa" in cuentas.problema("Uno", "claude", "relativa", otras)
    archivo = tmp_path / "un-archivo"
    archivo.write_text("x")
    assert "archivo" in cuentas.problema("Uno", "claude", str(archivo), otras)
    assert "Claude - Trabajo" in cuentas.problema("Uno", "claude", str(tmp_path / "t"), otras)
    assert cuentas.problema("Uno", "codex", str(tmp_path / "t"), otras) is None  # otro agente: no choca
    assert cuentas.problema("Trabajo", "claude", str(tmp_path / "t"), otras, ident="trabajo") is None  # la misma
    assert cuentas.problema("Uno", "claude", "~/.claude-uno", otras) is None
