"""Un aviso al pasar el 80 % y el 95 % de cada período del plan, una vez por período."""

from datetime import UTC, datetime, timedelta

import pytest

from zonda import avisos_plan as ap

AHORA = datetime(2026, 12, 28, 12, tzinfo=UTC)
T = AHORA.timestamp()


def sesion(usado, horas=3.0, clave="five_hour"):
    return {"clave": clave, "titulo": "Sesión actual", "usado": usado, "reinicio": AHORA + timedelta(hours=horas)}


def test_un_aviso_por_umbral():
    avisado = {}
    salieron = [bool(ap.por_avisar(None, [sesion(u)], avisado, T)) for u in (50, 79.9, 80, 85, 94, 95, 99, 100)]
    assert salieron == [False, False, True, False, False, True, False, False]


def test_si_salta_del_70_al_96_avisa_una_vez():
    avisado = {}
    assert not ap.por_avisar(None, [sesion(70)], avisado, T)
    assert ap.por_avisar(None, [sesion(96)], avisado, T)
    assert not ap.por_avisar(None, [sesion(97)], avisado, T)


def test_ir_y_volver_del_80_no_repite():
    avisado = {}
    assert [len(ap.por_avisar(None, [sesion(u)], avisado, T)) for u in (81, 79, 81)] == [1, 0, 0]


def test_otro_periodo_vuelve_a_avisar():
    avisado = {}
    assert ap.por_avisar(None, [sesion(96)], avisado, T)
    assert not ap.por_avisar(None, [sesion(96, horas=3.02)], avisado, T)  # la hora se corrió un minuto
    assert ap.por_avisar(None, [sesion(81, horas=8)], avisado, T)


def test_cada_cuenta_y_cada_periodo_por_su_lado():
    avisado = {}
    for cuenta in (None, "personal", ("codex", None), ("codex", "personal")):
        semana = sesion(90, horas=50, clave="seven_day")
        assert len(ap.por_avisar(cuenta, [sesion(85), semana], avisado, T)) == 2
    assert len(avisado) == 8


def test_se_recuerda_al_reabrir_y_se_olvida_lo_viejo(monkeypatch, tmp_path):
    monkeypatch.setattr(ap, "ARCHIVO", tmp_path / "avisos-plan.json")
    avisado = {}
    ap.por_avisar(None, [sesion(85)], avisado, T)
    ap.guardar(avisado)
    assert not ap.por_avisar(None, [sesion(86)], ap.cargar(T), T)
    assert ap.cargar(T + 5 * 3600) == {}


@pytest.mark.parametrize("texto", ["", "[]", '{"a": 1, "b": [80], "c": ["x", "y"], "d": null}'])
def test_un_archivo_roto_no_molesta(monkeypatch, tmp_path, texto):
    archivo = tmp_path / "avisos-plan.json"
    archivo.write_text(texto)
    monkeypatch.setattr(ap, "ARCHIVO", archivo)
    assert ap.cargar(T) == {}
