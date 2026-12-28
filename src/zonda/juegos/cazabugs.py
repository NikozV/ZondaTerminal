"""Cazabugs: tu logo abajo, y bajando en formación, bugs y pedazos de código. Que no lleguen a producción (abajo) ni
te den sus disparos; los «tests» te cubren hasta que los rompen. Al limpiar una tanda viene otra, más rápida.

Todo en una cancha de ANCHO × ALTO; la ventana la escala al tamaño que tenga."""

import random
from dataclasses import dataclass, field

ANCHO, ALTO = 640, 420
JUGADOR = (52, 46)  # ancho y alto del logo
JUGADOR_Y = ALTO - 66
VELOCIDAD = 270  # del jugador, por segundo
COLUMNAS, FILAS = 8, 5
CELDA = (58, 34)
BALA = (3, 12)
MAX_BALAS = 2
RECARGA = 0.3
VIDAS = 3
INVULNERABLE = 1.2  # segundos después de que te dan
TOKENS = ["null", "NaN", "TODO", "404", "{ }", "</>", ";;", "0/0", "NPE", "sudo", "eval", "FIXME", "-1", "goto"]
PUNTOS_FILA = [30, 30, 20, 10, 10]  # los bugs de arriba valen más


@dataclass
class Enemigo:
    x: float
    y: float
    tipo: str  # "bug" o el pedazo de código que muestra
    puntos: int
    ancho: float = 40
    alto: float = 24
    vivo: bool = True


@dataclass
class Escudo:
    x: float
    y: float
    celdas: set = field(default_factory=set)  # (columna, fila) de las que quedan

    TAM = (10, 8)
    COLUMNAS, FILAS = 7, 3

    def rects(self):
        w, h = self.TAM
        return [((c, f), (self.x + c * w, self.y + f * h, w, h)) for c, f in self.celdas]


def choca(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


class Cazabugs:
    def __init__(self, azar=None):
        self.azar = azar or random.Random()
        self.puntos = 0
        self.vidas = VIDAS
        self.nivel = 0
        self.x = ANCHO / 2 - JUGADOR[0] / 2
        self.balas = []  # [x, y] tuyas
        self.disparos = []  # [x, y] de ellos
        self.explosiones = []  # [x, y, tiempo que le queda]
        self.recarga = 0.0
        self.invulnerable = 0.0
        self.terminado = False
        self.motivo = None  # "produccion" si llegaron abajo, "vidas" si te quedaste sin
        self.escudos = []
        for i in range(4):
            ancho = Escudo.COLUMNAS * Escudo.TAM[0]
            x = (i + 0.5) * ANCHO / 4 - ancho / 2
            celdas = {(c, f) for c in range(Escudo.COLUMNAS) for f in range(Escudo.FILAS)}
            self.escudos.append(Escudo(x, JUGADOR_Y - 52, celdas))
        self._nueva_tanda()

    def _nueva_tanda(self):
        self.nivel += 1
        self.direccion = 1
        self.espera_disparo = 1.5
        x0 = (ANCHO - COLUMNAS * CELDA[0]) / 2
        y0 = 54 + min(self.nivel - 1, 4) * 10  # cada tanda empieza un poco más abajo
        tokens = self.azar.sample(TOKENS, len(TOKENS))
        self.enemigos = []
        for f in range(FILAS):
            for c in range(COLUMNAS):
                tipo = "bug" if f < 2 else tokens[(f * COLUMNAS + c) % len(tokens)]
                ancho = 30 if tipo == "bug" else 46
                x = x0 + c * CELDA[0] + (CELDA[0] - ancho) / 2
                self.enemigos.append(Enemigo(x, y0 + f * CELDA[1], tipo, PUNTOS_FILA[f], ancho, 22))

    @property
    def vivos(self):
        return [e for e in self.enemigos if e.vivo]

    def rect_jugador(self):
        return (self.x, JUGADOR_Y, *JUGADOR)

    def velocidad_tanda(self):
        quedan = len(self.vivos) / len(self.enemigos)
        return (22 + 8 * self.nivel) * (1 + 2.5 * (1 - quedan))

    def paso(self, dt, izquierda=False, derecha=False, disparar=False):
        if self.terminado:
            return
        dt = min(dt, 0.05)  # después de una pausa no salta todo de golpe
        self.x += (derecha - izquierda) * VELOCIDAD * dt
        self.x = max(6, min(ANCHO - 6 - JUGADOR[0], self.x))
        self.recarga = max(0.0, self.recarga - dt)
        self.invulnerable = max(0.0, self.invulnerable - dt)
        if disparar and self.recarga == 0 and len(self.balas) < MAX_BALAS:
            self.balas.append([self.x + JUGADOR[0] / 2 - BALA[0] / 2, JUGADOR_Y - BALA[1]])
            self.recarga = RECARGA
        self._mover_tanda(dt)
        self._mover_balas(dt)
        self._disparan(dt)
        self.explosiones = [[x, y, t - dt] for x, y, t in self.explosiones if t - dt > 0]
        if not self.vivos:
            self.puntos += 100 * self.nivel
            self.balas.clear()
            self.disparos.clear()
            self._nueva_tanda()

    def _mover_tanda(self, dt):
        vivos = self.vivos
        dx = self.direccion * self.velocidad_tanda() * dt
        for e in vivos:
            e.x += dx
        if any(e.x < 8 or e.x + e.ancho > ANCHO - 8 for e in vivos):
            self.direccion *= -1
            for e in vivos:
                e.x -= dx
                e.y += 14
        for e in vivos:
            for escudo in self.escudos:  # al pasar por encima, se comen los tests
                for celda, r in escudo.rects():
                    if choca(r, (e.x, e.y, e.ancho, e.alto)):
                        escudo.celdas.discard(celda)
        if any(e.y + e.alto >= JUGADOR_Y for e in vivos):
            self.vidas = 0
            self.terminado, self.motivo = True, "produccion"

    def _pega_en_escudo(self, rect):
        for escudo in self.escudos:
            for celda, r in escudo.rects():
                if choca(r, rect):
                    escudo.celdas.discard(celda)
                    return True
        return False

    def _mover_balas(self, dt):
        quedan = []
        for x, y in self.balas:
            y -= 480 * dt
            rect = (x, y, *BALA)
            if y + BALA[1] < 0 or self._pega_en_escudo(rect):
                continue
            blanco = next((e for e in self.vivos if choca(rect, (e.x, e.y, e.ancho, e.alto))), None)
            if blanco:
                blanco.vivo = False
                self.puntos += blanco.puntos
                self.explosiones.append([blanco.x + blanco.ancho / 2, blanco.y + blanco.alto / 2, 0.3])
                continue
            quedan.append([x, y])
        self.balas = quedan
        quedan = []
        for x, y in self.disparos:
            y += (190 + 14 * self.nivel) * dt
            rect = (x, y, 4, 10)
            if y > ALTO or self._pega_en_escudo(rect):
                continue
            if choca(rect, self.rect_jugador()):
                if self.invulnerable == 0:
                    self._te_dieron()
                continue
            quedan.append([x, y])
        self.disparos = quedan

    def _te_dieron(self):
        self.vidas -= 1
        self.invulnerable = INVULNERABLE
        self.explosiones.append([self.x + JUGADOR[0] / 2, JUGADOR_Y + JUGADOR[1] / 2, 0.5])
        if self.vidas <= 0:
            self.terminado, self.motivo = True, "vidas"

    def _disparan(self, dt):
        self.espera_disparo -= dt
        if self.espera_disparo > 0 or not self.vivos:
            return
        self.espera_disparo = max(0.35, 1.1 - 0.1 * self.nivel) * self.azar.uniform(0.6, 1.4)
        columnas = {}
        for e in self.vivos:  # dispara el de más abajo de cada columna
            clave = round(e.x / CELDA[0])
            if clave not in columnas or e.y > columnas[clave].y:
                columnas[clave] = e
        tirador = self.azar.choice(list(columnas.values()))
        self.disparos.append([tirador.x + tirador.ancho / 2 - 2, tirador.y + tirador.alto])
