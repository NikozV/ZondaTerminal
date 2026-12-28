"""Los avisos del escritorio: de Zonda (agrupados y con su ícono), uno por proyecto, y nunca desde las pruebas."""

import struct
import time
import wave
from types import SimpleNamespace

import pytest
from gi.repository import Gio, GLib

from zonda import ID_APP, NOMBRE, sistema


class _Escritorio:
    """Un servicio de avisos de mentira: anota cada Notify y contesta con un id nuevo, o con el que reemplaza (como
    GNOME mientras el aviso sigue en la lista)."""

    def __init__(self):
        self.avisos = []
        self.proximo = 41
        self.escuchan = {}

    def signal_subscribe(self, _servicio, _interfaz, senal, _ruta, _arg, _flags, llego):
        self.escuchan[senal] = llego

    def emitir(self, senal, id_aviso, dato):
        self.escuchan[senal](self, ":1.9", "/", "org.freedesktop.Notifications", senal, GLib.Variant("(us)", (id_aviso, dato)))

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
def conexion_nueva(monkeypatch):
    monkeypatch.setattr(sistema, "ES_MAC", False)  # acá se prueba lo de Linux; en Mac llegarían avisos de verdad
    conexion = sistema._bus_de_sesion
    conexion.cache_clear()
    yield
    conexion.cache_clear()


@pytest.fixture
def escritorio(monkeypatch):
    monkeypatch.delenv("ZONDA_DIR", raising=False)
    monkeypatch.setattr(sistema, "_ULTIMO_AVISO", {})
    monkeypatch.setattr(sistema, "_PROYECTO_DEL_AVISO", {})
    monkeypatch.setattr(sistema, "_AL_TOCAR", {"ir": None})
    falso = _Escritorio()
    monkeypatch.setattr(Gio, "bus_get_sync", lambda *_: falso)
    return falso.avisos


def test_tocar_un_aviso_lleva_a_su_proyecto(escritorio):
    ido = []
    sistema.escuchar_avisos(lambda proyecto, ficha: ido.append((proyecto, ficha)))
    bus = sistema._bus_de_sesion()
    sistema.avisar("tienda", "Claude terminó", grupo="tienda", proyecto="tienda")
    sistema.avisar("blog", "Codex terminó", grupo="blog", proyecto="blog")
    sistema.avisar("Recordatorio", "Llamar a Marta")
    assert [a[5] for a in escritorio] == [["default", "Abrir"], ["default", "Abrir"], []]
    bus.emitir("ActivationToken", 42, "ficha-1")
    bus.emitir("ActionInvoked", 42, "default")
    bus.emitir("ActionInvoked", 41, "default")  # un escritorio que no da fichas
    assert ido == [("blog", "ficha-1"), ("tienda", None)]


def test_los_avisos_de_otras_apps_no_cuentan(escritorio):
    ido = []
    sistema.escuchar_avisos(lambda *a: ido.append(a))
    sistema.avisar("Recordatorio", "Llamar a Marta")  # el 41, que no es de un proyecto
    bus = sistema._bus_de_sesion()
    for id_aviso in (41, 7):
        bus.emitir("ActivationToken", id_aviso, "ficha")
        bus.emitir("ActionInvoked", id_aviso, "default")
    assert ido == []


def test_si_nadie_escucha_el_aviso_sale_como_siempre(escritorio):
    sistema.avisar("tienda", "Claude terminó", grupo="tienda", proyecto="tienda")
    assert escritorio[0][5] == []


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


@pytest.fixture
def programas(monkeypatch, tmp_path):
    """Un PATH vacío para poner reproductores de mentira: ninguna prueba hace ruido."""
    carpeta = tmp_path / "bin"
    carpeta.mkdir()
    monkeypatch.setenv("PATH", str(carpeta))
    return carpeta


def _reproductor(programas, nombre):
    """Uno de mentira, que anota con qué argumentos lo llamaron."""
    tocado = programas / "tocado"
    guion = f'#!/bin/sh\necho "$0" "$@" > "{tocado}.nuevo" && /bin/mv "{tocado}.nuevo" "{tocado}"\n'
    (programas / nombre).write_text(guion)
    (programas / nombre).chmod(0o755)

    def llamado():
        for _ in range(200):
            if tocado.exists():
                return tocado.read_text().strip().removeprefix(f"{programas}/")
            time.sleep(0.02)
        return None

    return llamado


def test_el_sonido_lo_toca_zonda_y_no_el_escritorio(escritorio, programas):
    """Con «No molestar», GNOME calla el sonido de los avisos: el recordatorio no sonaba."""
    llamado = _reproductor(programas, "paplay")
    sistema.avisar("Recordatorio", "Llamar a Marta", sonido=sistema.SONIDO_RECORDATORIO)
    assert llamado() == f"paplay --property=media.role=event {sistema.SONIDO_RECORDATORIO}"
    assert "sound-file" not in escritorio[0][6]  # si no, sonaría dos veces


def test_suena_con_tu_volumen_de_los_sonidos_del_sistema(programas):
    """pw-play pone el suyo y lo deja guardado para todos los avisos: va después, y con un papel propio."""
    llamado = _reproductor(programas, "pw-play")
    _reproductor(programas, "canberra-gtk-play")
    assert sistema.tocar(sistema.SONIDO_RECORDATORIO)
    assert llamado() == f"canberra-gtk-play --description=Recordatorio --file {sistema.SONIDO_RECORDATORIO}"
    (programas / "canberra-gtk-play").unlink()
    (programas / "tocado").unlink()
    assert sistema.tocar(sistema.SONIDO_RECORDATORIO)
    assert llamado() == f"pw-play --media-role=Zonda {sistema.SONIDO_RECORDATORIO}"


def test_si_no_hay_con_que_tocarlo_se_lo_pide_al_escritorio(escritorio, programas):
    sistema.avisar("Recordatorio", "Llamar a Marta", sonido=sistema.SONIDO_RECORDATORIO)
    sistema.avisar("tienda", "Claude terminó")
    assert [a[6].get("sound-file") for a in escritorio] == [str(sistema.SONIDO_RECORDATORIO), None]


def test_el_sonido_es_corto_y_no_satura():
    with wave.open(str(sistema.SONIDO_RECORDATORIO)) as w:
        muestras = struct.unpack(f"<{w.getnframes()}h", w.readframes(w.getnframes()))
        assert w.getnframes() / w.getframerate() <= 1.5
    assert 8_000 < max(map(abs, muestras)) < 24_000 and abs(muestras[0]) < 50 and abs(muestras[-1]) < 50  # sin chasquidos


def test_el_icono_se_mueve_en_el_dock(monkeypatch):
    """El pedido que entienden el dock de Ubuntu y KDE; en las pruebas no sale nada."""
    pedidos = []
    bus = SimpleNamespace(emit_signal=lambda *a: pedidos.append((*a[2:4], a[4].unpack())))
    monkeypatch.setattr(sistema, "_bus_de_sesion", lambda: bus)
    monkeypatch.setenv("ZONDA_DIR", "/tmp/otra")
    sistema.pedir_atencion(True)
    assert pedidos == []
    monkeypatch.delenv("ZONDA_DIR")
    sistema.pedir_atencion(True)
    assert pedidos == [
        ("com.canonical.Unity.LauncherEntry", "Update", ("application://ar.zonda.Terminal.desktop", {"urgent": True}))
    ]


def test_un_aviso_larguisimo_se_recorta(escritorio, monkeypatch, tmp_path):
    """El mensaje de un agente puede tener miles de caracteres: el aviso del escritorio lleva los primeros 200."""
    monkeypatch.setenv("ZONDA_DIR", str(tmp_path / "cfg"))
    monkeypatch.setenv("ZONDA_AVISOS", str(tmp_path / "avisos.log"))
    sistema.avisar("t" * 300, "x" * 5000)
    titulo, texto = (tmp_path / "avisos.log").read_text(encoding="utf-8").rstrip("\n").split(" | ")
    assert len(titulo) == 80 and titulo.endswith("…")
    assert len(texto) == sistema.TOPE_AVISO and texto.endswith("…")
    assert sistema.recortar("  corto  ") == "corto"
