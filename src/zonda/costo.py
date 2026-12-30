"""Cuánto llevas hoy en Claude Code, a precio de la API: la cifra de arriba de la ventana.

Sale de las conversaciones que Claude Code guarda en tu máquina (~/.claude/projects/**/*.jsonl, y las de cada
cuenta de cuentas.json): cada respuesta anota los tokens que usó y su modelo. Se suman las de hoy (las de Zonda y
las de afuera), cada respuesta una sola vez: Claude Code la escribe repartida en varias líneas con el mismo id. Es un
estimado a precio de la API; si usas un plan de Claude, no es lo que pagas, pero sirve para ver cuánto lo usaste.

La primera lectura del día recorre los archivos de hoy; después, cada vez, solo lo que se agregó.
"""

import json
import os
import threading
from datetime import date, datetime, time
from pathlib import Path

from zonda import cuentas
from zonda.config import HOME
from zonda.idioma import decimal, tr

# US$ por millón de tokens: (entrada, salida, lectura de caché). La escritura en caché cuesta 1,25× la entrada si dura
# 5 minutos y 2× si dura 1 hora. Precios de la API de Anthropic de noviembre de 2026.
PRECIOS = {
    "claude-fable-5-2": (8.0, 40.0, 0.20),
    "claude-mythos-5-2": (8.0, 40.0, 0.20),
    "claude-fable-5-1": (10.0, 50.0, 0.25),
    "claude-mythos-5-1": (10.0, 50.0, 0.25),
    "claude-fable-5": (10.0, 50.0, 1.00),
    "claude-mythos-5": (10.0, 50.0, 1.00),
    "claude-opus-5-5": (4.0, 20.0, 0.20),
    "claude-opus-5": (5.0, 25.0, 0.50),
    "claude-opus-4-8": (5.0, 25.0, 0.50),
    "claude-opus-4-7": (5.0, 25.0, 0.50),
    "claude-opus-4-6": (5.0, 25.0, 0.50),
    "claude-sonnet-5-5": (2.0, 10.0, 0.10),
    "claude-sonnet-5": (2.0, 10.0, 0.20),
    "claude-sonnet-4-6": (3.0, 15.0, 0.30),
    "claude-haiku-5-5": (0.10, 0.50, 0.01),
    "claude-haiku-4-5": (1.0, 5.0, 0.10),
}
HAIKU_LARGO = (0.50, 2.50, 0.05)  # Haiku 5.5 con más de 100 mil tokens de entrada
PRECIOS_DE = tr("noviembre de 2026")
NOMBRES = {"fable": "Fable", "mythos": "Mythos", "opus": "Opus", "sonnet": "Sonnet", "haiku": "Haiku"}


def carpeta_claude():
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or HOME / ".claude") / "projects"


def carpetas_claude():
    """La de siempre y la de cada cuenta (cuentas.py), sin repetir. Con una carpeta de datos elegida a mano (las
    pruebas) no se miran las cuentas: podrían apuntar a tus conversaciones de verdad."""
    lista = [carpeta_claude()]
    if not os.environ.get("ZONDA_DIR"):
        lista += [c / "projects" for c in cuentas.carpetas()]
    unicas = []
    for c in lista:
        if c not in unicas:
            unicas.append(c)
    return unicas


def habilitado():
    """Con una carpeta de datos elegida a mano (las pruebas, las capturas) solo se lee una carpeta de Claude elegida
    a mano: nunca tus conversaciones de verdad."""
    return not os.environ.get("ZONDA_DIR") or bool(os.environ.get("CLAUDE_CONFIG_DIR"))


def modelo_base(modelo):
    """El modelo de la tabla para un id («claude-opus-5-5», «anthropic.claude-opus-5-5», con fecha…), o None."""
    if not isinstance(modelo, str):
        return None
    modelo = modelo.removeprefix("anthropic.").split("@")[0]
    candidatos = [m for m in PRECIOS if modelo == m or modelo.startswith(m + "-")]
    return max(candidatos, key=len) if candidatos else None


def nombre_modelo(base):
    """«claude-opus-5-5» → «Opus 5.5»."""
    partes = base.removeprefix("claude-").split("-")
    return f"{NOMBRES.get(partes[0], partes[0].title())} {'.'.join(partes[1:])}".strip()


def costo(base, entrada, salida, cache_5m, cache_1h, leida, rapido=False):
    """US$ de una respuesta."""
    precio_entrada, precio_salida, precio_leida = PRECIOS[base]
    if base == "claude-haiku-5-5" and entrada + cache_5m + cache_1h + leida > 100_000:
        precio_entrada, precio_salida, precio_leida = HAIKU_LARGO
    total = (
        entrada * precio_entrada
        + salida * precio_salida
        + cache_5m * precio_entrada * 1.25
        + cache_1h * precio_entrada * 2
        + leida * precio_leida
    ) / 1_000_000
    return total * 2 if rapido else total  # el modo rápido cuesta el doble


def _numero(v):
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 else 0


def _dia_local(marca):
    """La fecha local de una marca de tiempo ISO («2026-12-10T15:20:01.123Z»), o None."""
    try:
        return datetime.fromisoformat(marca.replace("Z", "+00:00")).astimezone().date()
    except (AttributeError, ValueError):
        return None


class UsoDelDia:
    """Lo que lleva hoy cada modelo en Claude Code. actualizar() se puede llamar desde un hilo."""

    def __init__(self, carpeta=None, hoy=date.today):
        self.carpeta = Path(carpeta) if carpeta else None
        self.hoy = hoy
        self._lock = threading.Lock()
        self._empezar(self.hoy())

    def _empezar(self, dia):
        self.dia = dia
        self.vistos = set()
        self.leido = {}  # archivo → hasta dónde se leyó
        self.modelos = {}  # modelo → totales

    def actualizar(self):
        with self._lock:
            dia = self.hoy()
            if dia != self.dia:  # pasó la medianoche
                self._empezar(dia)
            medianoche = datetime.combine(dia, time()).timestamp()
            carpetas = [self.carpeta] if self.carpeta else carpetas_claude()
            rutas = (r for c in carpetas if c.is_dir() for r in c.rglob("*.jsonl"))
            for ruta in rutas:
                try:
                    info = ruta.stat()
                except OSError:
                    continue
                if info.st_mtime < medianoche:
                    continue  # no se tocó hoy: no tiene nada de hoy
                desde = self.leido.get(ruta, 0)
                if info.st_size < desde:
                    desde = 0  # lo reescribieron
                if info.st_size > desde:
                    self.leido[ruta] = self._leer(ruta, desde)
            return self

    def _leer(self, ruta, desde):
        """Suma las respuestas de hoy desde `desde` y devuelve hasta dónde leyó (solo líneas completas)."""
        try:
            with open(ruta, "rb") as f:
                f.seek(desde)
                for linea in f:
                    if not linea.endswith(b"\n"):
                        break  # la está escribiendo: se lee la próxima vez
                    desde += len(linea)
                    if b'"usage"' in linea and b'"assistant"' in linea:
                        self._sumar(linea)
        except OSError:
            pass
        return desde

    def _sumar(self, linea):
        try:
            fila = json.loads(linea)
        except ValueError:
            return
        if not isinstance(fila, dict) or fila.get("type") != "assistant":
            return
        mensaje = fila.get("message") if isinstance(fila.get("message"), dict) else {}
        uso = mensaje.get("usage") if isinstance(mensaje.get("usage"), dict) else None
        if uso is None or _dia_local(fila.get("timestamp")) != self.dia:
            return
        clave = (mensaje.get("id"), fila.get("requestId")) if mensaje.get("id") else fila.get("uuid")
        if clave in self.vistos:
            return  # la misma respuesta, en otra línea (o en otra conversación retomada)
        self.vistos.add(clave)
        nombre = mensaje.get("model")
        if nombre == "<synthetic>":  # mensajes que arma Claude Code, sin llamar a la API
            return
        base = modelo_base(nombre)
        partes = uso.get("cache_creation") if isinstance(uso.get("cache_creation"), dict) else {}
        cache_1h = _numero(partes.get("ephemeral_1h_input_tokens"))
        cache_5m = _numero(partes.get("ephemeral_5m_input_tokens")) if partes else _numero(uso.get("cache_creation_input_tokens"))
        datos = {
            "entrada": _numero(uso.get("input_tokens")),
            "salida": _numero(uso.get("output_tokens")),
            "cache_5m": cache_5m,
            "cache_1h": cache_1h,
            "leida": _numero(uso.get("cache_read_input_tokens")),
        }
        total = self.modelos.setdefault(
            base or str(nombre), {**dict.fromkeys(datos, 0), "costo": 0.0, "respuestas": 0, "con_precio": bool(base)}
        )
        for k, v in datos.items():
            total[k] += v
        total["respuestas"] += 1
        if base:
            total["costo"] += costo(base, **datos, rapido=uso.get("speed") == "fast")

    # --- lo que se muestra ---
    def total(self):
        return sum(m["costo"] for m in self.modelos.values())

    def resumen(self):
        """[(nombre, costo, totales)] de mayor a menor costo; los modelos sin precio al final (costo None)."""
        filas = [
            (nombre_modelo(k) if m["con_precio"] else k, m["costo"] if m["con_precio"] else None, m)
            for k, m in self.modelos.items()
        ]
        return sorted(filas, key=lambda f: -(f[1] if f[1] is not None else -1))


def dinero(valor):
    """3.4567 → «US$ 3,46»."""
    return "US$ " + decimal(f"{valor:,.2f}")
