"""Deploy del viernes: tu logo corre por el piso y salta lo que viene (monitores, compus, servidores y bugs). Los bugs
con alas vuelan: a uno bajo lo esquivas agachándote, y a uno alto solo te lo chocas si saltas. Cada vez va más rápido.

Todo en una cancha de ANCHO × ALTO; la ventana la escala al tamaño que tenga."""

import random
from dataclasses import dataclass

ANCHO, ALTO = 640, 240
SUELO = 200
JUGADOR_X = 70
JUGADOR = (46, 46)
AGACHADO = 26  # alto agachado
GRAVEDAD = 2000
SALTO = 680  # velocidad hacia arriba al saltar
VELOCIDAD = (320, 720)  # al empezar y la de tope
ACELERA = 9  # por segundo
MARGEN = 6  # el choque perdona unos píxeles: que se sienta justo
# tipo → (ancho, alto, altura del piso a la que va)
COSAS = {
    "monitor": (34, 32, 0),
    "compu": (46, 26, 0),
    "servidor": (26, 50, 0),
    "bug": (34, 24, 0),
    "bug_bajo": (36, 26, 30),
    "bug_alto": (36, 26, 62),
}


@dataclass
class Cosa:
    tipo: str
    x: float

    @property
    def rect(self):
        ancho, alto, altura = COSAS[self.tipo]
        return (self.x, SUELO - altura - alto, ancho, alto)


def choca(a, b, margen=MARGEN):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax + margen < bx + bw and bx + margen < ax + aw and ay + margen < by + bh and by + margen < ay + ah


class Deploy:
    def __init__(self, azar=None):
        self.azar = azar or random.Random()
        self.y = 0.0  # altura sobre el piso
        self.vy = 0.0
        self.agachado = False
        self.cosas = []
        self.distancia = 0.0
        self.tiempo = 0.0
        self.terminado = False
        self.proxima = 260.0  # cuánto falta para la siguiente cosa

    @property
    def velocidad(self):
        return min(VELOCIDAD[1], VELOCIDAD[0] + ACELERA * self.tiempo)

    @property
    def puntos(self):
        return int(self.distancia / 12)

    @property
    def en_el_aire(self):
        return self.y > 0

    def rect_jugador(self):
        alto = AGACHADO if self.agachado and not self.en_el_aire else JUGADOR[1]
        return (JUGADOR_X, SUELO - self.y - alto, JUGADOR[0], alto)

    def paso(self, dt, saltar=False, agacharse=False):
        if self.terminado:
            return
        dt = min(dt, 0.05)
        self.tiempo += dt
        if saltar and not self.en_el_aire:
            self.vy = SALTO
        self.agachado = agacharse
        if self.en_el_aire or self.vy > 0:
            # agachado en el aire, cae más rápido: para bajar a tiempo si saltaste de más
            self.vy -= GRAVEDAD * (3 if agacharse else 1) * dt
            self.y = max(0.0, self.y + self.vy * dt)
            if self.y == 0:
                self.vy = 0.0
        avance = self.velocidad * dt
        self.distancia += avance
        for cosa in self.cosas:
            cosa.x -= avance
        self.cosas = [c for c in self.cosas if c.x + COSAS[c.tipo][0] > 0]
        self.proxima -= avance
        if self.proxima <= 0:
            self._otra()
        if any(choca(self.rect_jugador(), c.rect) for c in self.cosas):
            self.terminado = True

    def _otra(self):
        tipos = ["monitor", "compu", "servidor", "bug"]
        if self.tiempo > 8:  # los que vuelan, cuando ya te acostumbraste
            tipos += ["bug_bajo", "bug_alto"]
        self.cosas.append(Cosa(self.azar.choice(tipos), ANCHO + 10))
        segundos = self.azar.uniform(0.75, 1.6)
        self.proxima = max(230, self.velocidad * segundos)
