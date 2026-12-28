"""El uso del plan de Claude: el login de cada cuenta, el pedido (con un servidor de mentira, en esta PC), las ventanas
de la respuesta y cómo se cuentan los tiempos."""

import hashlib
import json
import logging
import threading
import time
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from zonda import uso

TOKEN = "token-de-mentira"  # noqa: S105


def login(carpeta, **cambios):
    oauth = {
        "accessToken": TOKEN,
        "refreshToken": "otro-de-mentira",
        "expiresAt": int((time.time() + 3600) * 1000),
        "subscriptionType": "max",
        **cambios,
    }
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / ".credentials.json").write_text(json.dumps({"claudeAiOauth": oauth}))
    return carpeta


def test_el_login_de_cada_cuenta(tmp_path):
    cred = uso.credenciales(login(tmp_path / "a"))
    assert cred["token"] == TOKEN and cred["plan"] == "Max" and not uso.vencido(cred)
    assert uso.credenciales(login(tmp_path / "b", subscriptionType="pro"))["plan"] == "Pro"
    assert uso.vencido(uso.credenciales(login(tmp_path / "c", expiresAt=int(time.time() * 1000) - 1)))
    assert uso.credenciales(tmp_path / "sin-login") is None
    (tmp_path / "api").mkdir()
    (tmp_path / "api" / ".credentials.json").write_text(json.dumps({"primaryApiKey": "x"}))  # clave de API: sin plan
    assert uso.credenciales(tmp_path / "api") is None
    (tmp_path / "roto").mkdir()
    (tmp_path / "roto" / ".credentials.json").write_text("{no es json")
    assert uso.credenciales(tmp_path / "roto") is None


def test_en_mac_el_login_esta_en_el_llavero(monkeypatch, tmp_path):
    def guardado(token):
        return json.dumps({"claudeAiOauth": {"accessToken": token, "subscriptionType": "pro"}})

    def token(carpeta):
        return uso.credenciales(carpeta)["token"]

    llavero = {"Claude Code-credentials": guardado("de-siempre")}
    monkeypatch.setattr(uso, "ES_MAC", True)
    monkeypatch.setattr(uso, "clave_del_llavero", llavero.get)
    monkeypatch.setattr(uso, "HOME", Path("/Users/ana"))
    assert token("/Users/ana/.claude") == "de-siempre"
    con_huella = "Claude Code-credentials-" + hashlib.sha256(b"/Users/ana/.claude-trabajo").hexdigest()[:8]
    assert uso.credenciales("/Users/ana/.claude-trabajo") is None  # la de otra cuenta no sirve
    llavero[con_huella] = guardado("trabajo")
    assert token("/Users/ana/.claude-trabajo") == "trabajo"
    # Si cerraste la sesión, queda la entrada sin el token
    llavero["Claude Code-credentials"] = guardado("")
    assert uso.credenciales("/Users/ana/.claude") is None
    # Sin nada en el Llavero, el archivo, como en Linux
    assert uso.credenciales(login(tmp_path / "archivo"))["token"] == TOKEN


def test_en_linux_no_se_busca_en_el_llavero(monkeypatch, tmp_path):
    monkeypatch.setattr(uso, "ES_MAC", False)
    monkeypatch.setattr(uso, "clave_del_llavero", lambda servicio: pytest.fail("en Linux no hay Llavero"))
    assert uso.credenciales(login(tmp_path / "a"))["token"] == TOKEN
    # Una carpeta con un nombre que no es UTF-8: Python lo guarda así, y no se puede pasar a bytes sin más
    assert uso.credenciales("/home/jos\udce9/.claude") is None


def test_solo_las_pruebas_cambian_adonde_se_pregunta(monkeypatch):
    monkeypatch.setenv("ZONDA_URL_USO", "http://127.0.0.1:9/uso")
    assert uso.direccion() == "http://127.0.0.1:9/uso"
    monkeypatch.setenv("ZONDA_URL_USO", "https://otro.ejemplo.test/robar")  # el token no se manda a cualquier lado
    assert uso.direccion() == uso.URL


AHORA = datetime(2026, 12, 11, 15, 0, tzinfo=UTC)


def test_las_ventanas_de_la_respuesta():
    datos = {
        "five_hour": {"utilization": 57.0, "resets_at": "2026-12-11T15:37:00.123+00:00"},
        "seven_day": {"utilization": 23, "resets_at": "2026-12-14T15:00:00Z"},
        "seven_day_opus": None,
        "seven_day_sonnet": {"utilization": True},  # raro: se salta
        "seven_day_oauth_apps": {"utilization": 5},  # no es de las que muestra /usage
        "extra_usage": {"is_enabled": False},
    }
    v = uso.ventanas(datos, AHORA)
    assert [x["titulo"] for x in v] == ["Sesión actual", "Esta semana"]
    sesion, semana = v
    assert sesion["usado"] == 57.0 and sesion["reinicio"] == datetime(2026, 12, 11, 15, 37, tzinfo=UTC)  # al minuto
    assert sesion["pasado"] == pytest.approx(1 - 37 / 300, abs=1e-4)  # faltan 37 min de 5 h
    assert semana["pasado"] == pytest.approx(4 / 7)
    assert uso.ventanas({"five_hour": {"utilization": 140, "resets_at": None}}, AHORA)[0] == {
        "clave": "five_hour",
        "titulo": "Sesión actual",
        "usado": 100.0,
        "reinicio": None,
        "pasado": None,
    }


@pytest.fixture
def hora_de_mendoza(monkeypatch):
    monkeypatch.setenv("TZ", "America/Argentina/Mendoza")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def test_cuando_se_reinicia(hora_de_mendoza):
    assert uso.reinicio(AHORA + timedelta(hours=4, minutes=23), AHORA) == "Se reinicia hoy a las 16:23 · faltan 4 h 23 min"
    assert uso.reinicio(AHORA + timedelta(hours=12), AHORA) == "Se reinicia mañana a las 00:00 · faltan 12 h"
    assert uso.reinicio(AHORA + timedelta(days=3, hours=1), AHORA) == "Se reinicia el lun 14 a las 13:00 · faltan 3 días"
    assert uso.falta(90_000) == "falta 1 día y 1 h"
    assert uso.falta(3 * 86400 - 60) == "faltan 3 días"
    assert uso.falta(2 * 86400 + 3600) == "faltan 2 días"
    assert uso.falta(60) == "falta 1 min"
    assert uso.falta(-5) == "faltan 0 min"
    assert uso.falta(86400 + 7 * 3600 + 59 * 60) == "falta 1 día y 8 h"  # redondeado, no cortado
    assert uso.falta(4 * 3600 + 22 * 60 + 40) == "faltan 4 h 23 min"


def test_como_lo_dice_usage(hora_de_mendoza):
    """Anthropic manda el instante anterior al reinicio: «8pm» en /usage, no «19:59»."""
    ahora = datetime(2026, 12, 11, 19, 1, tzinfo=UTC)  # las 16:01 en Mendoza
    datos = {
        "five_hour": {"utilization": 8, "resets_at": "2026-12-11T22:59:59.661+00:00"},
        "seven_day": {"utilization": 30, "resets_at": "2026-12-13T02:59:59.661+00:00"},
    }
    sesion, semana = uso.ventanas(datos, ahora)
    assert sesion["reinicio"] == datetime(2026, 12, 11, 23, 0, tzinfo=UTC)
    assert uso.reinicio(sesion["reinicio"], ahora) == "Se reinicia hoy a las 20:00 · faltan 3 h 59 min"
    assert uso.reinicio(semana["reinicio"], ahora) == "Se reinicia el dom 13 a las 00:00 · falta 1 día y 8 h"
    assert uso.porcentaje(56.6) == "57 %"


class Servidor:
    """Un servidor en esta PC que contesta como Anthropic (o con el error que se le pida)."""

    def __init__(self):
        self.pedidos, self.codigo, self.cuerpo = [], 200, b"{}"
        servidor = self

        class Manejador(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                servidor.pedidos.append((self.path, self.headers))  # sin importar mayúsculas
                self.send_response(servidor.codigo)
                self.end_headers()
                self.wfile.write(servidor.cuerpo)

            def log_message(self, *_):
                pass

        self.http = HTTPServer(("127.0.0.1", 0), Manejador)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.http.server_port}/api/oauth/usage"


@pytest.fixture
def servidor(monkeypatch):
    s = Servidor()
    monkeypatch.setenv("ZONDA_URL_USO", s.url)
    yield s
    s.http.shutdown()


def test_el_pedido_y_sus_errores(tmp_path, servidor, caplog):
    carpeta = login(tmp_path / "claude")
    servidor.cuerpo = json.dumps({"five_hour": {"utilization": 12.5, "resets_at": "2026-12-11T18:00:00Z"}}).encode()
    leido = uso.leer(carpeta, AHORA)
    assert leido["plan"] == "Max" and [v["usado"] for v in leido["ventanas"]] == [12.5]
    _ruta, cabeceras = servidor.pedidos[-1]
    assert cabeceras["authorization"] == f"Bearer {TOKEN}" and cabeceras["anthropic-beta"] == uso.CABECERA_BETA
    caplog.set_level(logging.DEBUG)
    for codigo, motivo in ((401, "vencido"), (429, "limite"), (500, "red")):
        servidor.codigo = codigo
        with pytest.raises(uso.SinDato) as error:
            uso.leer(carpeta)
        assert error.value.motivo == motivo
    servidor.codigo, servidor.cuerpo = 200, b"<html>no</html>"
    with pytest.raises(uso.SinDato) as error:
        uso.leer(carpeta)
    assert error.value.motivo == "formato"
    assert TOKEN not in caplog.text and TOKEN not in str(error.value)  # el token no termina en el registro


def test_con_el_login_vencido_no_se_pregunta(tmp_path, servidor):
    carpeta = login(tmp_path / "claude", expiresAt=int(time.time() * 1000) - 1)
    with pytest.raises(uso.SinDato) as error:
        uso.leer(carpeta)
    assert error.value.motivo == "vencido" and not servidor.pedidos
    assert uso.leer(tmp_path / "sin-login") is None and not servidor.pedidos


def test_el_token_no_sigue_una_redireccion(monkeypatch):
    """Si Anthropic redirigiera a otro sitio, tu login no va con el pedido."""
    recibido = []

    class Servidor(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            recibido.append(self.path)
            self.send_response(302 if self.path == "/uso" else 200)
            self.send_header("Location", "/otro")
            self.end_headers()

        def log_message(self, *_):
            pass

    servidor = HTTPServer(("127.0.0.1", 0), Servidor)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    monkeypatch.setenv("ZONDA_URL_USO", f"http://127.0.0.1:{servidor.server_port}/uso")
    try:
        with pytest.raises(uso.SinDato):
            uso.consultar("token-inventado")
    finally:
        servidor.shutdown()
        servidor.server_close()
    assert recibido == ["/uso"]
