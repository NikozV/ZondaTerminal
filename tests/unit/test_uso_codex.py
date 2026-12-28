"""El uso del plan de ChatGPT en Codex: se lee de lo que Codex anota en sus conversaciones, sin preguntarle a nadie."""

import json
import os
from datetime import UTC, datetime, timedelta

import pytest

from zonda import uso_codex

AHORA = datetime(2026, 12, 23, 15, 0, tzinfo=UTC)


def limites(primary=(9.0, 300, 2), secondary=(31.0, 10080, 72), plan="plus", limit_id="codex", viejo=False):
    """Un `rate_limits` como lo escribe Codex: (usado, minutos, horas que faltan para el reinicio) por ventana."""

    def ventana(v):
        if v is None:
            return None
        usado, minutos, horas = v
        if viejo:  # Codex 0.41 a 0.47: segundos desde esa respuesta
            return {"used_percent": usado, "window_minutes": minutos, "resets_in_seconds": int(horas * 3600)}
        return {"used_percent": usado, "window_minutes": minutos, "resets_at": int((AHORA + timedelta(hours=horas)).timestamp())}

    datos = {"primary": ventana(primary), "secondary": ventana(secondary)}
    if not viejo:
        datos.update(limit_id=limit_id, limit_name=None, credits=None, plan_type=plan)
    return datos


def linea_tokens(cuando, rate_limits):
    carga = {"type": "token_count", "info": {"total_token_usage": {"total_tokens": 1}}, "rate_limits": rate_limits}
    return json.dumps({"timestamp": cuando.isoformat().replace("+00:00", "Z"), "type": "event_msg", "payload": carga})


def otra_linea(texto="hola"):
    carga = {"type": "message", "text": texto}
    return json.dumps({"timestamp": "2026-12-23T14:00:00Z", "type": "response_item", "payload": carga})


def conversacion(casa, dia, nombre, lineas, escrito=None, final="\n"):
    carpeta = casa / "sessions" / dia
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"rollout-{nombre}.jsonl"
    ruta.write_text("\n".join(lineas) + final)
    if escrito:
        os.utime(ruta, (escrito.timestamp(), escrito.timestamp()))
    return ruta


def test_lee_lo_ultimo_que_anoto_codex(tmp_path):
    conversacion(
        tmp_path,
        "2026/12/23",
        "a",
        [otra_linea(), linea_tokens(AHORA - timedelta(minutes=30), limites((5.0, 300, 2.5))), otra_linea()]
        + [linea_tokens(AHORA - timedelta(minutes=10), limites()), otra_linea("x" * 300_000)],
    )
    leido = uso_codex.leer(tmp_path, AHORA)
    assert leido["plan"] == "ChatGPT Plus"
    assert leido["del"] == AHORA - timedelta(minutes=10)
    sesion, semana = leido["ventanas"]
    assert (sesion["clave"], sesion["titulo"], sesion["usado"]) == ("five_hour", "Sesión actual", 9.0)
    assert sesion["reinicio"] == AHORA + timedelta(hours=2)
    assert sesion["pasado"] == pytest.approx(0.6)  # de 5 horas, faltan 2
    assert (semana["clave"], semana["titulo"], semana["usado"]) == ("seven_day", "Esta semana", 31.0)


def test_la_mas_corta_va_primero_aunque_venga_segunda(tmp_path):
    conversacion(tmp_path, "2026/12/23", "a", [linea_tokens(AHORA, limites((40.0, 10080, 50), (12.0, 300, 1)))])
    assert [v["clave"] for v in uso_codex.leer(tmp_path, AHORA)["ventanas"]] == ["five_hour", "seven_day"]


def test_codex_viejo_dice_cuanto_falta_y_no_la_hora(tmp_path):
    conversacion(tmp_path, "2026/12/23", "a", [linea_tokens(AHORA - timedelta(hours=1), limites(viejo=True))])
    sesion, semana = uso_codex.leer(tmp_path, AHORA)["ventanas"]
    assert sesion["reinicio"] == AHORA + timedelta(hours=1)  # 2 horas desde esa respuesta, que fue hace una
    assert semana["reinicio"] == AHORA + timedelta(hours=71)
    assert uso_codex.leer(tmp_path, AHORA)["plan"] is None  # esas versiones no decían el plan


def test_los_limites_de_un_modelo_no_son_los_del_plan(tmp_path):
    conversacion(
        tmp_path,
        "2026/12/23",
        "a",
        [
            linea_tokens(AHORA - timedelta(minutes=5), limites()),
            linea_tokens(AHORA, limites((88.0, 300, 1), limit_id="codex_otro")),
        ],
    )
    assert uso_codex.leer(tmp_path, AHORA)["ventanas"][0]["usado"] == 9.0


def test_con_clave_de_api_no_hay_plan(tmp_path):
    conversacion(tmp_path, "2026/12/23", "a", [linea_tokens(AHORA, limites(None, None, plan=None))])
    conversacion(tmp_path, "2026/12/22", "b", [linea_tokens(AHORA, None)], escrito=AHORA - timedelta(days=1))
    assert uso_codex.leer(tmp_path, AHORA) is None


def test_sin_conversaciones_no_hay_nada(tmp_path):
    assert uso_codex.leer(tmp_path, AHORA) is None
    assert not uso_codex.tiene_conversaciones(tmp_path)
    (tmp_path / "sessions").mkdir()
    assert uso_codex.tiene_conversaciones(tmp_path) and uso_codex.leer(tmp_path, AHORA) is None


def test_la_linea_que_codex_esta_escribiendo_no_cuenta(tmp_path):
    a_medias = linea_tokens(AHORA, limites((77.0, 300, 1)))[:-20]
    conversacion(tmp_path, "2026/12/23", "a", [linea_tokens(AHORA - timedelta(minutes=2), limites()), a_medias], final="")
    assert uso_codex.leer(tmp_path, AHORA)["ventanas"][0]["usado"] == 9.0


def test_gana_la_respuesta_mas_nueva_aunque_la_conversacion_sea_de_otro_dia(tmp_path):
    # una conversación de ayer, retomada hoy: sigue escribiendo en la carpeta de su día
    conversacion(tmp_path, "2026/12/23", "hoy", [linea_tokens(AHORA - timedelta(hours=2), limites((20.0, 300, 3)))])
    conversacion(tmp_path, "2026/12/22", "ayer", [linea_tokens(AHORA - timedelta(minutes=1), limites((45.0, 300, 3)))])
    os.utime(tmp_path / "sessions/2026/12/23/rollout-hoy.jsonl", ((AHORA - timedelta(hours=2)).timestamp(),) * 2)
    assert uso_codex.leer(tmp_path, AHORA)["ventanas"][0]["usado"] == 45.0


def test_si_ya_se_reinicio_vuelve_a_cero(tmp_path):
    conversacion(tmp_path, "2026/12/23", "a", [linea_tokens(AHORA - timedelta(hours=6), limites((90.0, 300, -1)))])
    sesion = uso_codex.leer(tmp_path, AHORA)["ventanas"][0]
    assert (sesion["usado"], sesion["reinicio"], sesion["pasado"]) == (0.0, None, None)


def test_un_dato_de_hace_mas_de_una_semana_no_dice_nada(tmp_path):
    conversacion(tmp_path, "2026/12/10", "a", [linea_tokens(AHORA - timedelta(days=13), limites())])
    assert uso_codex.leer(tmp_path, AHORA) is None


def test_cada_ventana_se_nombra_por_lo_que_dura(tmp_path):
    conversacion(tmp_path, "2026/12/23", "a", [linea_tokens(AHORA, limites((10.0, 1440, 5), (20.0, 777, 5), plan="promax"))])
    leido = uso_codex.leer(tmp_path, AHORA)
    assert [(v["clave"], v["titulo"]) for v in leido["ventanas"]] == [("otra", "Uso"), ("daily", "Hoy")]
    assert leido["plan"] == "ChatGPT Pro Max"


def test_mas_de_cien_queda_en_cien(tmp_path):
    conversacion(tmp_path, "2026/12/23", "a", [linea_tokens(AHORA, limites((104.5, 300, 1)))])
    assert uso_codex.leer(tmp_path, AHORA)["ventanas"][0]["usado"] == 100.0


def test_lineas_al_reves_por_bloques_chicos(tmp_path, monkeypatch):
    monkeypatch.setattr(uso_codex, "BLOQUE", 7)
    ruta = tmp_path / "x.jsonl"
    ruta.write_bytes(b"uno\ndos dos dos dos\n\ntres\ncuatro a medio")
    assert list(uso_codex.lineas_al_reves(ruta)) == [b"tres", b"", b"dos dos dos dos", b"uno"]
    ruta.write_bytes(b"una sola linea sin terminar")
    assert list(uso_codex.lineas_al_reves(ruta)) == []
    ruta.write_bytes(b"una sola terminada\n")
    assert list(uso_codex.lineas_al_reves(ruta)) == [b"una sola terminada"]
    assert list(uso_codex.lineas_al_reves(tmp_path / "no-esta")) == []


def test_no_sigue_enlaces_ni_lee_otros_archivos(tmp_path):
    afuera = tmp_path / "afuera.jsonl"
    afuera.write_text(linea_tokens(AHORA, limites((66.0, 300, 1))) + "\n")
    (tmp_path / "casa/sessions/2026/12/23").mkdir(parents=True)
    os.symlink(afuera, tmp_path / "casa/sessions/2026/12/23/rollout-enlace.jsonl")
    (tmp_path / "casa/sessions/2026/12/23/notas.jsonl").write_text(linea_tokens(AHORA, limites()) + "\n")
    assert uso_codex.leer(tmp_path / "casa", AHORA) is None


def test_la_carpeta_de_siempre(monkeypatch, tmp_path):
    monkeypatch.delenv("CODEX_HOME", raising=False)
    monkeypatch.setenv("ZONDA_DIR", str(tmp_path))
    assert uso_codex.carpeta_por_defecto() is None  # en las pruebas, nunca tu ~/.codex
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "codex"))
    assert uso_codex.carpeta_por_defecto() == tmp_path / "codex"


def test_solo_relee_las_conversaciones_que_cambiaron(tmp_path, monkeypatch):
    """Con una clave de API ninguna tiene el dato: cada minuto se releían todas."""
    abiertas = []
    leer = uso_codex.lineas_al_reves
    monkeypatch.setattr(uso_codex, "lineas_al_reves", lambda ruta: abiertas.append(ruta.name) or leer(ruta))
    for nombre in ("a", "b", "c"):
        conversacion(tmp_path, "2026/12/23", nombre, [linea_tokens(AHORA, None)], AHORA)
    assert uso_codex.leer(tmp_path, AHORA) is None and len(abiertas) == 3
    abiertas.clear()
    assert uso_codex.leer(tmp_path, AHORA) is None and abiertas == []
    # Si después usas un plan, se ve
    conversacion(tmp_path, "2026/12/23", "b", [linea_tokens(AHORA, None), linea_tokens(AHORA, limites())], AHORA)
    assert uso_codex.leer(tmp_path, AHORA)["plan"] == "ChatGPT Plus" and abiertas == ["rollout-b.jsonl"]


def test_una_conversacion_rara_no_esconde_el_uso():
    ahora = datetime.now(UTC)
    v = uso_codex.ventana({"used_percent": 5, "window_minutes": 300, "resets_at": 10**30}, ahora, ahora)
    assert (v["usado"], v["reinicio"]) == (5, None)
    hondo = b'{"type": "token_count", "payload": {"type":"token_count","rate_limits": ' + b"[" * 200_000
    assert uso_codex.foto(hondo) is None


def test_un_plan_con_caracteres_raros_no_se_muestra(monkeypatch):
    ahora = datetime.now(UTC)
    limites = {"primary": {"used_percent": 5, "window_minutes": 300}, "plan_type": "\ud800"}
    monkeypatch.setattr(uso_codex, "ultima_foto", lambda *_: (ahora, limites))
    assert uso_codex.leer("/x", ahora)["plan"] is None
    limites["plan_type"] = "plus"
    assert uso_codex.leer("/x", ahora)["plan"] == "ChatGPT Plus"
