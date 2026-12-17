"""Los avisos del escritorio: de Zonda (agrupados y con su ícono), uno por proyecto, y nunca desde las pruebas."""

import struct
import time
import wave

import pytest
from gi.repository import Gio, GLib

from zonda import ID_APP, NOMBRE, sistema


class _Escritorio:
    """Un servicio de avisos de mentira: anota cada Notify y contesta con un id nuevo, o con el que reemplaza (como
    GNOME mientras el aviso sigue en la lista)."""

    def __init__(self, sabe=("body", "sound")):
        self.avisos = []
        self.proximo = 41
        self.sabe = sabe

    def call_sync(self, servicio, _ruta, _interfaz, metodo, *_):
        assert (servicio, metodo) == ("org.freedesktop.Notifications", "GetCapabilities")
        return GLib.Variant("(as)", (list(self.sabe),))

    def call(self, servicio, ruta, interfaz, metodo, parametros, tipo, flags, tiempo, cancelar, al_terminar, dato):
        assert (servicio, metodo) == ("org.freedesktop.Notifications", "Notify")
        aviso = parametros.unpack()
        self.avisos.append(aviso)
        al_terminar(self, aviso, dato)

    def call_finish(self, aviso):
        if aviso[1]:
            return GLib.Variant("(u)", (aviso[1],))
        self.proximo += 1
        return GLib.Variant("(u)", (self.proximo - 1,))


@pytest.fixture(autouse=True)
def conexion_nueva():
    sistema._bus_de_sesion.cache_clear()
    sistema._toca_sonidos.cache_clear()
    yield
    sistema._bus_de_sesion.cache_clear()
    sistema._toca_sonidos.cache_clear()


@pytest.fixture
def escritorio(monkeypatch):
    monkeypatch.delenv("ZONDA_DIR", raising=False)
    monkeypatch.setattr(sistema, "_ULTIMO_AVISO", {})
    falso = _Escritorio()
    monkeypatch.setattr(Gio, "bus_get_sync", lambda *_: falso)
    return falso.avisos


def test_la_conexion_queda_abierta(escritorio, monkeypatch):
    """Si la conexión se soltara después de cada aviso, se cerraría, y GNOME borra los avisos de quien se fue."""
    conexiones = []
    monkeypatch.setattr(Gio, "bus_get_sync", lambda *_: conexiones.append(_Escritorio()) or conexiones[-1])
    sistema.avisar("tienda", "uno", grupo="tienda")
    sistema.avisar("tienda", "dos", grupo="tienda")
    assert len(conexiones) == 1 and sistema._bus_de_sesion() is conexiones[0]


def test_el_aviso_dice_que_es_de_zonda():
    app, reemplaza, _icono, titulo, texto, acciones, pistas, tiempo = sistema.mensaje_aviso("-rf", "terminó").unpack()
    assert (app, reemplaza, titulo, texto, acciones, tiempo) == (NOMBRE, 0, "-rf", "terminó", [], -1)
    assert pistas == {"desktop-entry": ID_APP}


def test_los_del_mismo_proyecto_se_reemplazan(escritorio):
    sistema.avisar("tienda", "Claude terminó", grupo="tienda")
    sistema.avisar("blog", "Codex terminó", grupo="blog")
    sistema.avisar("tienda", "Claude necesita tu permiso", grupo="tienda")
    assert [a[1] for a in escritorio] == [0, 0, 41]  # el segundo de «tienda» reemplaza al primero, no al de «blog»
    assert sistema._ULTIMO_AVISO == {"tienda": 41, "blog": 42}


def test_sin_grupo_no_reemplaza(escritorio):
    sistema.avisar("Zonda", "uno")
    sistema.avisar("Zonda", "dos")
    assert [a[1] for a in escritorio] == [0, 0]


def test_las_pruebas_no_avisan_en_tu_escritorio(escritorio, monkeypatch, tmp_path):
    monkeypatch.setenv("ZONDA_DIR", str(tmp_path / "cfg"))
    sistema.avisar("tienda", "Claude terminó", grupo="tienda")
    monkeypatch.setenv("ZONDA_AVISOS", str(tmp_path / "avisos.log"))
    sistema.avisar("tienda", "Claude necesita tu permiso")
    assert escritorio == []
    assert (tmp_path / "avisos.log").read_text(encoding="utf-8") == "tienda | Claude necesita tu permiso\n"


def test_sin_sesion_de_escritorio_no_pasa_nada(monkeypatch):
    monkeypatch.delenv("ZONDA_DIR", raising=False)

    def sin_bus(*_):
        raise GLib.Error("sin bus de sesión")

    monkeypatch.setattr(Gio, "bus_get_sync", sin_bus)
    sistema.avisar("tienda", "hola", grupo="tienda")


def test_sin_servicio_de_avisos_no_anota_nada(escritorio, monkeypatch):
    def sin_servicio(self, aviso):
        raise GLib.Error("no hay servicio de avisos")

    monkeypatch.setattr(_Escritorio, "call_finish", sin_servicio)
    sistema.avisar("tienda", "hola", grupo="tienda")
    assert len(escritorio) == 1 and sistema._ULTIMO_AVISO == {}


def test_el_sonido_lo_toca_el_escritorio(escritorio, monkeypatch):
    """Así respeta «No molestar» y el volumen de los avisos."""
    monkeypatch.setattr(sistema, "tocar", lambda _: pytest.fail("lo tocaría dos veces"))
    sistema.avisar("Recordatorio", "Llamar a Marta", sonido=sistema.SONIDO_RECORDATORIO)
    sistema.avisar("tienda", "Claude terminó")
    assert [a[6].get("sound-file") for a in escritorio] == [str(sistema.SONIDO_RECORDATORIO), None]


def test_si_el_escritorio_no_sabe_lo_toca_zonda(escritorio, monkeypatch):
    tocados = []
    monkeypatch.setattr(Gio, "bus_get_sync", lambda *_: _Escritorio(sabe=("body",)))
    monkeypatch.setattr(sistema, "tocar", tocados.append)
    sistema.avisar("Recordatorio", "Llamar a Marta", sonido=sistema.SONIDO_RECORDATORIO)
    assert tocados == [sistema.SONIDO_RECORDATORIO]


def test_tocar_usa_lo_que_haya_y_si_no_hay_nada_no_falla(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))
    assert sistema.tocar(sistema.SONIDO_RECORDATORIO) is None
    programa = tmp_path / "paplay"
    programa.write_text(f'#!/bin/sh\necho "$1" > "{tmp_path}/tocado"\n')
    programa.chmod(0o755)
    assert sistema.tocar(sistema.SONIDO_RECORDATORIO) == str(programa)
    for _ in range(100):
        if (tmp_path / "tocado").exists() and (tmp_path / "tocado").read_text():
            break
        time.sleep(0.02)
    assert (tmp_path / "tocado").read_text().strip() == str(sistema.SONIDO_RECORDATORIO)


def test_el_sonido_es_corto_y_no_satura():
    with wave.open(str(sistema.SONIDO_RECORDATORIO)) as w:
        muestras = struct.unpack(f"<{w.getnframes()}h", w.readframes(w.getnframes()))
        assert w.getnframes() / w.getframerate() <= 1.5
    assert 8_000 < max(map(abs, muestras)) < 24_000 and abs(muestras[0]) < 50 and abs(muestras[-1]) < 50  # sin chasquidos
