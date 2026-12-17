#!/usr/bin/env python3
"""Arma el sonido de los recordatorios (src/zonda/sonidos/recordatorio.wav): dos campanitas que suben, cortas y suaves.

Está hecho con cuentas, sin grabaciones ni sonidos de otro programa: es de Zonda y va con su misma licencia.

Uso (desde la raíz del repo):  python3 herramientas/sonido.py
"""

import math
import struct
import wave
from pathlib import Path

DESTINO = Path(__file__).resolve().parent.parent / "src" / "zonda" / "sonidos" / "recordatorio.wav"
MUESTRAS = 44100
DURA = 1.0
NOTAS = ((0.0, 880.0, 0.7), (0.14, 1318.5, 1.0))  # cuándo, qué nota (la5 y mi6) y con cuánta fuerza
# Una campanita: la nota y unos armónicos que se apagan antes. (cuántas veces la nota, fuerza, cuánto dura)
ARMONICOS = ((1.0, 1.0, 0.22), (2.0, 0.32, 0.12), (3.01, 0.12, 0.06), (5.4, 0.05, 0.03))
VOLUMEN = 0.5  # el pico, de 0 a 1: que avise, no que asuste


def onda(t):
    total = 0.0
    for inicio, nota, fuerza in NOTAS:
        u = t - inicio
        if u < 0:
            continue
        ataque = min(1.0, u / 0.004)  # sin esto, cada nota empieza con un chasquido
        total += fuerza * ataque * sum(a * math.exp(-u / d) * math.sin(2 * math.pi * nota * n * u) for n, a, d in ARMONICOS)
    return total * min(1.0, (DURA - t) / 0.05)  # y termina en cero


def main():
    valores = [onda(i / MUESTRAS) for i in range(int(MUESTRAS * DURA))]
    escala = VOLUMEN * 32767 / max(map(abs, valores))
    DESTINO.parent.mkdir(exist_ok=True)
    with wave.open(str(DESTINO), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(MUESTRAS)
        w.writeframes(b"".join(struct.pack("<h", round(v * escala)) for v in valores))
    print(f"Listo: {DESTINO}")


if __name__ == "__main__":
    main()
