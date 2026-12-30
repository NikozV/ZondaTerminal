"""Tómate un descanso: el menú de los juegos (se abre tocando el ícono en «Acerca de») y las ventanas donde se juegan.

Cómo funciona cada juego está en zonda/juegos; acá, cómo se ve y qué teclas toma. Todo se dibuja con cairo en una
cancha de tamaño fijo que se escala a la ventana, con los colores del tema (tono()), así anda igual en claro, en los
temas retro y en Mac. Si la ventana deja de estar adelante (vuelves a tu terminal), el juego se pausa."""

import logging
import math
import threading

from zonda.colores import tono
from zonda.idioma import decimal, tr
from zonda.juegos import ahorcado, cazabugs, deploy, preguntas, records
from zonda.textos import plural
from zonda.ui.gtk import Gdk, GLib, Gtk, Pango, PangoCairo, cairo

log = logging.getLogger(__name__)

FONDO = "#121218"
TEXTO = "#e7e5f0"
TENUE = "#8f8ba0"
APAGADO = "#6c7086"
CASILLA = "#2a2836"
ACENTO = "#a78bfa"
ROJO = "#e5534b"
VERDE = "#57e389"
AZUL = "#62a0ea"
AMARILLO = "#e3b341"
ENTER = ("Return", "KP_Enter")
CON_COMANDO = (
    Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK | Gdk.ModifierType.SUPER_MASK | Gdk.ModifierType.META_MASK
)
ESCUDO_ENTERO = cazabugs.Escudo.COLUMNAS * cazabugs.Escudo.FILAS
ARRIBA = {"space", "Up", "w"}

# --- dibujar ---


def color(cr, c, alfa=1.0):
    rgba = Gdk.RGBA()
    rgba.parse(tono(c))
    cr.set_source_rgba(rgba.red, rgba.green, rgba.blue, alfa)


def texto(cr, s, x, y, tam=14, c=TEXTO, mono=False, negrita=False, alinear=0.0, ancho=None, alfa=1.0):
    """Escribe `s` con su borde de arriba en y. `alinear`: 0 empieza en x, 0.5 queda centrado en x, 1 termina en x.
    Con `ancho`, parte las líneas. Va como texto, nunca como marcado: lo que viene de un proyecto puede traer «<b>»."""
    capa = PangoCairo.create_layout(cr)
    fuente = Pango.FontDescription.from_string("Monospace" if mono else "Sans")
    fuente.set_absolute_size(tam * Pango.SCALE)
    if negrita:
        fuente.set_weight(Pango.Weight.BOLD)
    capa.set_font_description(fuente)
    if ancho:
        capa.set_width(int(ancho * Pango.SCALE))
        capa.set_wrap(Pango.WrapMode.WORD_CHAR)
        capa.set_alignment({0.5: Pango.Alignment.CENTER, 1.0: Pango.Alignment.RIGHT}.get(alinear, Pango.Alignment.LEFT))
    capa.set_text(s.encode("utf-8", "replace").decode(), -1)  # un «\\ud800» en una descripción no se puede dibujar
    w, h = capa.get_pixel_size()
    color(cr, c, alfa)
    cr.move_to(x - (ancho or w) * alinear, y)
    PangoCairo.show_layout(cr, capa)
    cr.new_path()  # si no, el próximo arco saldría con una raya desde acá
    return w, h


def miles(n):
    return decimal(f"{n:,}")


def seguidas(n):
    return plural(n, "seguida")


# El logo de Paroz Labs en trazos, en las coordenadas de la imagen original (la cabeza ocupa x 40-370, y 15-360).
LOGO = (40, 15, 330, 345)
LOGO_TRAZOS = [  # (puntos, el circulito donde termina)
    ([(52, 52), (155, 58), (255, 40), (275, 52), (358, 33), (358, 75), (262, 125), (128, 233), (118, 306)], (118, 313)),
    ([(52, 52), (63, 90), (98, 115), (55, 188)], (52, 195)),
    ([(358, 86), (272, 132), (247, 177), (230, 252)], (229, 259)),
    ([(356, 100), (292, 138), (270, 180), (274, 272)], (275, 279)),
]
LOGO_FINOS = [  # las pistas de circuito, en gris: (puntos, el punto donde terminan)
    ([(142, 44), (96, 22), (96, 38)], (96, 40)),
    ([(240, 158), (185, 345)], (185, 349)),
    ([(240, 162), (145, 238), (139, 280)], (139, 284)),
]
LOGO_OJO = [(224, 74), (246, 63), (272, 62), (250, 75)]


def dibujar_logo(cr, x, y, ancho, alto, claro=TEXTO, gris=TENUE, estirar=False):
    """El logo en la caja (x, y, ancho, alto), centrado. Con `estirar`, la llena aunque se deforme (agachado)."""
    ex, ey = ancho / LOGO[2], alto / LOGO[3]
    if not estirar:
        ex = ey = min(ex, ey)
    cr.save()
    cr.translate(x + (ancho - LOGO[2] * ex) / 2, y + (alto - LOGO[3] * ey) / 2)
    cr.scale(ex, ey)
    cr.translate(-LOGO[0], -LOGO[1])
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    minimo = min(ex, ey)
    grueso, fino = max(9, 2.8 / minimo), max(5, 1.3 / minimo)  # que se vea también chiquito
    chico = min(ancho, alto) < 60  # chiquito, las pistas finas lo vuelven un garabato
    color(cr, gris)
    cr.set_line_width(fino)
    for puntos, (px, py) in [] if chico else LOGO_FINOS:
        cr.move_to(*puntos[0])
        for p in puntos[1:]:
            cr.line_to(*p)
        cr.stroke()
        cr.arc(px, py, fino * 1.3, 0, 2 * math.pi)
        cr.fill()
    cr.move_to(*LOGO_OJO[0])
    for p in LOGO_OJO[1:]:
        cr.line_to(*p)
    cr.close_path()
    cr.fill()
    color(cr, claro)
    cr.set_line_width(grueso)
    for puntos, (cx, cy) in LOGO_TRAZOS:
        cr.move_to(*puntos[0])
        for p in puntos[1:]:
            cr.line_to(*p)
        cr.stroke()
        cr.arc(cx, cy, grueso * 0.85, 0, 2 * math.pi)
        cr.stroke()
    cr.restore()


def _elipse(cr, cx, cy, rx, ry):
    cr.new_sub_path()
    cr.save()
    cr.translate(cx, cy)
    cr.scale(rx, ry)
    cr.arc(0, 0, 1, 0, 2 * math.pi)
    cr.restore()


def dibujar_bug(cr, x, y, ancho, alto, fase=0, alas=False, c=ROJO):
    """Un bichito en la caja (x, y, ancho, alto): seis patas que se mueven con `fase`, y alas si vuela."""
    cr.save()
    cr.translate(x, y)
    cr.scale(ancho / 40, alto / 30)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    if alas:
        color(cr, TEXTO, 0.35)
        abiertas = 9 if fase else 4
        _elipse(cr, 9, 9, 9, abiertas)
        _elipse(cr, 31, 9, 9, abiertas)
        cr.fill()
    color(cr, c)
    cr.set_line_width(2.2)
    for i, py in enumerate((12, 18, 24)):
        d = 2.5 if (i + fase) % 2 else -2.5
        cr.move_to(13, py)
        cr.line_to(4, py - 3 + d)
        cr.move_to(27, py)
        cr.line_to(36, py - 3 - d)
    cr.move_to(18, 3)
    cr.line_to(14, -2)
    cr.move_to(22, 3)
    cr.line_to(26, -2)
    cr.stroke()
    _elipse(cr, 20, 18, 9, 10)
    cr.fill()
    cr.arc(20, 6, 5, 0, 2 * math.pi)
    cr.fill()
    color(cr, FONDO)
    cr.set_line_width(1.5)
    cr.move_to(20, 10)
    cr.line_to(20, 27)
    cr.stroke()
    cr.restore()


def dibujar_monitor(cr, x, y, ancho, alto, c=ACENTO):
    cr.save()
    cr.translate(x, y)
    cr.scale(ancho / 40, alto / 40)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    color(cr, c, 0.25)
    cr.rectangle(6, 6, 28, 17)
    cr.fill()
    color(cr, c)
    cr.set_line_width(3)
    cr.rectangle(2, 2, 36, 25)
    cr.move_to(20, 27)
    cr.line_to(20, 35)
    cr.move_to(11, 38)
    cr.line_to(29, 38)
    cr.stroke()
    cr.set_line_width(2)
    cr.move_to(10, 11)
    cr.line_to(18, 11)
    cr.move_to(10, 17)
    cr.line_to(25, 17)
    cr.stroke()
    cr.restore()


def dibujar_compu(cr, x, y, ancho, alto, c=VERDE):
    cr.save()
    cr.translate(x, y)
    cr.scale(ancho / 46, alto / 26)
    color(cr, c, 0.25)
    cr.rectangle(7, 2, 32, 16)
    cr.fill()
    color(cr, c)
    cr.set_line_width(3)
    cr.rectangle(5, 1.5, 36, 18.5)
    cr.stroke()
    cr.rectangle(0, 20, 46, 6)
    cr.fill()
    cr.set_line_width(2)
    cr.move_to(11, 8)
    cr.line_to(22, 8)
    cr.move_to(11, 13)
    cr.line_to(30, 13)
    cr.stroke()
    cr.restore()


def dibujar_servidor(cr, x, y, ancho, alto, c=AZUL):
    cr.save()
    cr.translate(x, y)
    cr.scale(ancho / 26, alto / 50)
    color(cr, c)
    cr.set_line_width(2.5)
    cr.rectangle(1.5, 1.5, 23, 47)
    cr.stroke()
    for i in range(4):
        fila = 6 + i * 11
        cr.set_line_width(2)
        color(cr, c)
        cr.move_to(5, fila + 4)
        cr.line_to(15, fila + 4)
        cr.stroke()
        color(cr, VERDE if i % 2 else AMARILLO)
        cr.arc(20, fila + 4, 2, 0, 2 * math.pi)
        cr.fill()
    cr.restore()


DIBUJOS = {
    "monitor": dibujar_monitor,
    "compu": dibujar_compu,
    "servidor": dibujar_servidor,
}

# --- la ventana de un juego ---


class VentanaJuego:
    """Una ventana con su cancha: la escala al tamaño que tenga, toma las teclas y, si el juego es de acción, lo avanza
    en cada cuadro."""

    TITULO = CLAVE = ""
    ANCHO = ALTO = 0
    ANIMADO = True
    AYUDA = ""
    AYUDA_Y = 40  # dónde va la ayuda los primeros segundos: donde no tape nada

    def __init__(self, app):
        self.app = app
        w = self.win = Gtk.Window(title=self.TITULO, transient_for=app.win, destroy_with_parent=True)
        w.set_titlebar(Gtk.HeaderBar(title=self.TITULO, subtitle=tr("Tómate un descanso"), show_close_button=True))
        w.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        w.set_default_size(round(self.ANCHO * 1.25), round(self.ALTO * 1.25))
        self.area = Gtk.DrawingArea()
        self.area.set_size_request(self.ANCHO, self.ALTO)
        self.area.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.area.connect("draw", self._dibujar)
        self.area.connect("button-press-event", self._clic)
        w.add(self.area)
        w.connect("key-press-event", self._tecla)
        w.connect("key-release-event", lambda _w, ev: self.apretadas.discard(self._nombre(ev)))
        w.connect("notify::is-active", self._foco)
        self.apretadas = set()
        self.pausa = False
        self.antes = None
        self.reloj = 0.0  # segundos jugados en esta partida
        self.record = 0
        self.record_nuevo = False
        self.escala, self.origen = 1.0, (0.0, 0.0)
        self.empezar()
        if self.ANIMADO:
            self.area.add_tick_callback(self._cuadro)
        w.show_all()
        w.present()

    # lo que cambia en cada juego
    def empezar(self):
        self.reloj = 0.0
        self.record = records.leer().get(self.CLAVE, 0)
        self.record_nuevo = False

    def terminado(self):
        return False

    def puntaje(self):
        return 0

    def avanzar(self, dt):
        pass

    def dibujar(self, cr):
        pass

    def tecla(self, nombre, ev):
        """True si la usó el juego."""
        return False

    def clic(self, x, y):
        pass

    def cartel_fin(self):
        return tr("Fin"), ""

    # lo de todos
    @staticmethod
    def _nombre(ev):
        return Gdk.keyval_name(Gdk.keyval_to_lower(ev.keyval)) or ""

    def _tecla(self, _w, ev):
        nombre = self._nombre(ev)
        if self.tecla(nombre, ev):
            self.area.queue_draw()
        elif nombre == "Escape":
            self.win.destroy()
        elif self.ANIMADO and nombre == "p" and not self.terminado():
            self.pausar(not self.pausa)
        elif self.ANIMADO and nombre in ENTER and self.terminado():
            self.empezar()
            self.area.queue_draw()
        else:
            self.apretadas.add(nombre)
        return True  # todas: que Tab o las flechas no muevan el foco

    def pausar(self, si=True):
        self.pausa = si
        self.antes = None
        self.apretadas.clear()
        self.area.queue_draw()

    def _foco(self, w, _propiedad):
        if self.ANIMADO and not w.is_active() and not self.terminado() and not self.pausa:
            self.pausar()

    def _cuadro(self, _area, reloj):
        try:
            ahora = reloj.get_frame_time() / 1e6
            dt, self.antes = (0.0 if self.antes is None else ahora - self.antes), ahora
            if not self.pausa and not self.terminado():
                self.reloj += dt
                self.avanzar(dt)
                if self.terminado():
                    self._fin()
                self.area.queue_draw()
        except Exception:  # un error acá detendría el juego en cada cuadro: se anota una vez y se para
            log.exception("error en el juego %s", self.CLAVE)
            return GLib.SOURCE_REMOVE
        return GLib.SOURCE_CONTINUE

    def _fin(self):
        self.record_nuevo = records.anotar(self.CLAVE, self.puntaje())
        self.record = max(self.record, self.puntaje())

    def _clic(self, _area, ev):
        ox, oy = self.origen
        self.clic((ev.x - ox) / self.escala, (ev.y - oy) / self.escala)
        self.area.queue_draw()
        return True

    def _dibujar(self, area, cr):
        ancho, alto = area.get_allocated_width(), area.get_allocated_height()
        color(cr, FONDO)
        cr.paint()
        escala = min(ancho / self.ANCHO, alto / self.ALTO)
        self.escala = escala
        self.origen = ((ancho - self.ANCHO * escala) / 2, (alto - self.ALTO * escala) / 2)
        cr.translate(*self.origen)
        cr.scale(escala, escala)
        cr.rectangle(0, 0, self.ANCHO, self.ALTO)
        cr.clip()
        try:
            self.dibujar(cr)
            if self.AYUDA and self.reloj < 4 and not self.pausa and not self.terminado():
                texto(cr, self.AYUDA, self.ANCHO / 2, self.AYUDA_Y, 12, TENUE, alinear=0.5)
            if self.pausa:
                self._cartel(cr, tr("En pausa"), tr("P para seguir · Esc para salir"))
            elif self.ANIMADO and self.terminado():
                titulo, detalle = self.cartel_fin()
                record = tr("¡Récord nuevo!") if self.record_nuevo else tr("Récord {record}", record=miles(self.record))
                self._cartel(
                    cr,
                    titulo,
                    tr("{detalle}\n{record}\n\nEnter para jugar de nuevo · Esc para salir", detalle=detalle, record=record),
                )
        except Exception:
            log.exception("no se pudo dibujar el juego %s", self.CLAVE)
        return True

    def _cartel(self, cr, titulo, detalle):
        color(cr, FONDO, 0.82)
        cr.paint()
        y = self.ALTO / 2 - 46
        _, alto = texto(cr, titulo, self.ANCHO / 2, y, 24, TEXTO, negrita=True, alinear=0.5)
        texto(cr, detalle, self.ANCHO / 2, y + alto + 10, 14, TENUE, alinear=0.5, ancho=self.ANCHO - 40)


class JuegoCazabugs(VentanaJuego):
    TITULO, CLAVE = tr("Cazabugs"), "cazabugs"
    ANCHO, ALTO = cazabugs.ANCHO, cazabugs.ALTO
    AYUDA = tr("← → te mueves · Espacio dispara · P pausa · Esc sale")
    AYUDA_Y = 262  # entre los bugs y los tests

    def empezar(self):
        super().empezar()
        self.juego = cazabugs.Cazabugs()

    def terminado(self):
        return self.juego.terminado

    def puntaje(self):
        return self.juego.puntos

    def cartel_fin(self):
        titulo = tr("Los bugs llegaron a producción") if self.juego.motivo == "produccion" else tr("Te quedaste sin vidas")
        return titulo, tr("Puntos {puntos} · nivel {nivel}", puntos=miles(self.juego.puntos), nivel=self.juego.nivel)

    def avanzar(self, dt):
        a = self.apretadas
        self.juego.paso(dt, izquierda=bool(a & {"Left", "a"}), derecha=bool(a & {"Right", "d"}), disparar=bool(a & ARRIBA))

    def dibujar(self, cr):
        j = self.juego
        texto(cr, tr("Nivel {nivel}", nivel=j.nivel), 16, 10, 13, TENUE)
        texto(cr, tr("Puntos {puntos}", puntos=miles(j.puntos)), self.ANCHO / 2, 10, 13, TEXTO, alinear=0.5)
        for i in range(j.vidas):
            dibujar_logo(cr, self.ANCHO - 34 - i * 28, 6, 24, 24)
        texto(cr, tr("Vidas"), self.ANCHO - 34 - j.vidas * 28, 10, 13, TENUE, alinear=1)
        fase = int(self.reloj * 3) % 2
        for e in j.vivos:
            if e.tipo == "bug":
                dibujar_bug(cr, e.x, e.y, e.ancho, e.alto, fase)
            else:
                c = AMARILLO if e.puntos >= 20 else AZUL
                texto(cr, e.tipo, e.x + e.ancho / 2, e.y + 2, 15, c, mono=True, negrita=True, alinear=0.5)
        for escudo in j.escudos:
            color(cr, VERDE)
            for _celda, (x, y, w, h) in escudo.rects():
                cr.rectangle(x, y, w, h)
            cr.fill()
            if len(escudo.celdas) > ESCUDO_ENTERO * 0.6:  # roto, el cartel ya no se lee
                ancho = cazabugs.Escudo.COLUMNAS * cazabugs.Escudo.TAM[0]
                texto(cr, "tests", escudo.x + ancho / 2, escudo.y + 4, 11, FONDO, negrita=True, alinear=0.5)
        color(cr, TEXTO)
        for x, y in j.balas:
            cr.rectangle(x, y, *cazabugs.BALA)
        cr.fill()
        color(cr, ROJO)
        cr.set_line_width(2)
        for x, y in j.disparos:  # un rayito en zigzag
            cr.move_to(x + 2, y)
            cr.line_to(x, y + 3)
            cr.line_to(x + 4, y + 6)
            cr.line_to(x + 2, y + 10)
        cr.stroke()
        for x, y, queda in j.explosiones:
            color(cr, AMARILLO, min(1.0, queda * 3))
            radio = 18 * (1 - queda / 0.5) + 4
            for k in range(8):
                ang = k * math.pi / 4
                cr.move_to(x + math.cos(ang) * radio * 0.5, y + math.sin(ang) * radio * 0.5)
                cr.line_to(x + math.cos(ang) * radio, y + math.sin(ang) * radio)
            cr.stroke()
        piso = cazabugs.JUGADOR_Y + cazabugs.JUGADOR[1] + 8
        color(cr, APAGADO, 0.6)
        cr.set_line_width(1)
        cr.move_to(0, piso)
        cr.line_to(self.ANCHO, piso)
        cr.stroke()
        texto(cr, tr("producción"), self.ANCHO - 10, piso - 16, 10, APAGADO, alinear=1)
        if not (j.invulnerable and int(self.reloj * 10) % 2):  # recién tocado, titila
            dibujar_logo(cr, j.x, cazabugs.JUGADOR_Y, *cazabugs.JUGADOR)


class JuegoDeploy(VentanaJuego):
    TITULO, CLAVE = tr("Deploy del viernes"), "deploy"
    ANCHO, ALTO = deploy.ANCHO, deploy.ALTO
    AYUDA = tr("Espacio o ↑ saltas · ↓ te agachas · P pausa · Esc sale")

    def empezar(self):
        super().empezar()
        self.juego = deploy.Deploy()

    def terminado(self):
        return self.juego.terminado

    def puntaje(self):
        return self.juego.puntos

    def cartel_fin(self):
        return tr("Se cayó producción"), tr("Puntos {puntos} · {hora}", puntos=miles(self.juego.puntos), hora=self.hora())

    def hora(self):
        """Viernes 17:59 y corriendo: cuanto más aguantas, más tarde se te hace."""
        minutos = 17 * 60 + 59 + self.juego.puntos // 40
        return tr("viernes {minutos:02d}:{minutos2:02d}", minutos=minutos // 60 % 24, minutos2=minutos % 60)

    def avanzar(self, dt):
        a = self.apretadas
        self.juego.paso(dt, saltar=bool(a & ARRIBA), agacharse=bool(a & {"Down", "s"}))

    def dibujar(self, cr):
        j = self.juego
        texto(cr, self.hora().capitalize(), 16, 10, 13, TENUE, mono=True)
        texto(
            cr,
            tr("Récord {record:05d}   {puntos:05d}", record=self.record, puntos=j.puntos),
            self.ANCHO - 16,
            10,
            13,
            TEXTO,
            mono=True,
            alinear=1,
        )
        color(cr, CASILLA)
        for base, alto in ((120, 58), (470, 46)):  # nubes, lejos: se mueven despacio
            x = (base - j.distancia * 0.08) % (self.ANCHO + 120) - 60
            _elipse(cr, x, alto, 26, 9)
            _elipse(cr, x + 16, alto - 7, 15, 9)
            cr.fill()
        color(cr, TENUE)
        cr.set_line_width(2)
        cr.move_to(0, deploy.SUELO)
        cr.line_to(self.ANCHO, deploy.SUELO)
        cr.stroke()
        color(cr, APAGADO, 0.6)
        for i in range(14):  # piedritas: dan la sensación de que corre
            x = (i * 97 - j.distancia) % (self.ANCHO + 20) - 10
            cr.move_to(x, deploy.SUELO + 6 + (i * 7) % 12)
            cr.line_to(x + 4 + (i * 5) % 10, deploy.SUELO + 6 + (i * 7) % 12)
        cr.stroke()
        fase = int(self.reloj * 8) % 2
        for c in j.cosas:
            x, y, w, h = c.rect
            if c.tipo.startswith("bug"):
                dibujar_bug(cr, x, y, w, h, fase, alas=c.tipo != "bug")
            else:
                DIBUJOS[c.tipo](cr, x, y, w, h)
        x, y, w, h = j.rect_jugador()
        rebote = 0 if j.en_el_aire or j.terminado else (1.5 if fase else 0)
        dibujar_logo(cr, x, y - rebote, w, h, estirar=True)


class JuegoFuncion(VentanaJuego):
    """El ahorcado: la pista es lo que hace una función de tu proyecto, y hay que adivinar cómo se llama."""

    TITULO, CLAVE = tr("La función perdida"), "funcion"
    ANCHO, ALTO = 640, 380
    ANIMADO = False
    LETRAS = "abcdefghijklmnopqrstuvwxyz"
    GRILLA = (210, 262, 26, 28, 6)  # x, y, ancho y alto de cada letra, y el espacio entre ellas

    def empezar(self):
        super().empezar()
        self.lista = None
        self.propias = False
        self.indice = 0
        self.racha = 0
        self.ronda = None
        self.arriesgando = None  # lo que vas escribiendo al arriesgar la palabra entera
        p = self.app.seleccionado()
        self.proyecto = p.nombre if p else None
        threading.Thread(target=self._buscar, args=(p.ruta if p else None,), daemon=True).start()

    def _buscar(self, ruta):
        try:
            lista, propias = preguntas.mezcladas(ruta)
        except Exception:
            log.exception("no se pudieron leer las funciones del proyecto")
            lista, propias = preguntas.mezcladas(None)
        GLib.idle_add(self._listas, lista, propias)

    def _listas(self, lista, propias):
        self.lista, self.propias = lista, propias
        self._otra()
        self.area.queue_draw()
        return False

    def _otra(self):
        self.ronda = ahorcado.Ahorcado(self.lista[self.indice % len(self.lista)])
        self.indice += 1
        self.arriesgando = None

    def _probar(self, letra):
        self.ronda.probar(letra)
        if self.ronda.terminado:
            self._resultado()

    def _resultado(self):
        if self.ronda.ganada:
            self.racha += 1
            if records.anotar(self.CLAVE, self.racha):
                self.record, self.record_nuevo = self.racha, True
        else:
            self.racha = 0
            self.record_nuevo = False

    def tecla(self, nombre, ev):
        r = self.ronda
        if r is None:
            return False
        if ev.state & CON_COMANDO:  # Ctrl+W no es la letra W
            return False
        letra = chr(Gdk.keyval_to_unicode(ev.keyval) or 0).lower()
        if self.arriesgando is not None:
            if nombre == "Escape":
                self.arriesgando = None
            elif nombre in ENTER and self.arriesgando.strip():
                r.arriesgar(self.arriesgando)
                self.arriesgando = None
                self._resultado()
            elif nombre == "BackSpace":
                self.arriesgando = self.arriesgando[:-1]
            elif (letra.isalnum() or letra in ("_", "$")) and letra.isascii() and len(self.arriesgando) < 30:
                self.arriesgando += chr(Gdk.keyval_to_unicode(ev.keyval))
            return True
        if nombre == "Escape":
            return False
        if r.terminado:
            if nombre in ENTER or nombre == "space":
                self._otra()
        elif nombre in ENTER:
            self.arriesgando = ""
        elif nombre == "Tab":  # saltear una corta la racha
            self.racha = 0
            self._otra()
        elif letra in self.LETRAS and letra:
            self._probar(letra)
        return True

    def _casillas(self):
        x0, y0, ancho, alto, espacio = self.GRILLA
        for i, letra in enumerate(self.LETRAS):
            yield letra, (x0 + (i % 13) * (ancho + espacio), y0 + (i // 13) * (alto + espacio), ancho, alto)

    def clic(self, x, y):
        r = self.ronda
        if r is None or self.arriesgando is not None:
            return
        if r.terminado:
            self._otra()
            return
        for letra, (cx, cy, w, h) in self._casillas():
            if cx <= x < cx + w and cy <= y < cy + h:
                self._probar(letra)

    def dibujar(self, cr):
        if self.lista is None:
            texto(cr, tr("Buscando funciones en tu proyecto…"), self.ANCHO / 2, self.ALTO / 2 - 10, 15, TENUE, alinear=0.5)
            return
        r = self.ronda
        if self.propias:
            origen = tr("De tu proyecto: {proyecto}", proyecto=self.proyecto)
        elif self.proyecto:
            origen = tr("Preguntas de siempre: tu proyecto casi no tiene funciones descritas")
        else:
            origen = tr("Preguntas de siempre")
        texto(cr, origen, 20, 14, 12, TENUE, ancho=400)
        texto(
            cr,
            tr("Seguidas {racha} · récord {record}", racha=self.racha, record=self.record),
            self.ANCHO - 20,
            14,
            12,
            TENUE,
            alinear=1,
        )
        self._horca(cr, r.errores, r.perdida)
        texto(
            cr,
            tr("Errores {errores} de {errores2}", errores=r.errores, errores2=ahorcado.ERRORES),
            30,
            318,
            12,
            ROJO if r.errores else APAGADO,
        )

        x = 210
        texto(cr, tr("¿Cómo se llama la función?"), x, 56, 13, TENUE)
        _, alto = texto(cr, f"«{r.pregunta.pista}»", x, 78, 16, TEXTO, ancho=self.ANCHO - x - 20)
        donde = r.pregunta.donde
        texto(cr, donde if self.propias else f"En {donde}", x, 84 + alto, 12, APAGADO, mono=True, ancho=self.ANCHO - x - 20)

        casilleros = r.casilleros()
        celda = min(26.0, (self.ANCHO - x - 20) / max(1, len(casilleros)))
        tam = celda * 1.05
        arriba = 196
        for i, c in enumerate(casilleros):
            cx = x + i * celda
            if c is None:  # una ficha: así no se confunde con un «_» del nombre, que se ve desde el principio
                color(cr, CASILLA)
                cr.rectangle(cx + 2, arriba, celda - 4, tam * 1.3)
                cr.fill()
                color(cr, ROJO if r.perdida else TENUE)
                cr.rectangle(cx + 2, arriba + tam * 1.3 - 2, celda - 4, 2)
                cr.fill()
                if r.perdida:  # la que faltaba, en rojo
                    texto(cr, r.nombre[i], cx + celda / 2, arriba + tam * 0.1, tam, ROJO, mono=True, alinear=0.5)
            else:
                texto(cr, c, cx + celda / 2, arriba + tam * 0.1, tam, TEXTO, mono=True, alinear=0.5)

        if self.arriesgando is not None:
            texto(cr, tr("¿Cuál es? {arriesgando}▏", arriesgando=self.arriesgando), x, 266, 16, ACENTO, mono=True)
            texto(cr, tr("Enter confirma · Esc vuelve a las letras"), x, 296, 12, APAGADO)
        elif r.terminado:
            if r.ganada:
                titulo = (
                    tr("¡Récord nuevo: {seguidas}!", seguidas=seguidas(self.racha))
                    if self.record_nuevo and self.racha > 1
                    else tr("¡Esa era!")
                )
                texto(cr, titulo, x, 262, 18, VERDE, negrita=True)
            else:
                texto(cr, tr("Era {nombre}", nombre=r.nombre), x, 262, 18, ROJO, negrita=True, mono=True)
            texto(cr, tr("Enter para otra pregunta · Esc para salir"), x, 294, 12, APAGADO)
        else:
            for letra, (cx, cy, w, h) in self._casillas():
                usada = letra in r.probadas
                acierto = usada and letra in r.nombre.lower()
                if not usada:
                    color(cr, CASILLA)
                    cr.rectangle(cx, cy, w, h)
                    cr.fill()
                c = VERDE if acierto else APAGADO if usada else TEXTO
                texto(cr, letra, cx + w / 2, cy + 5, 14, c, mono=True, alinear=0.5, alfa=0.5 if usada and not acierto else 1)
        texto(cr, tr("Escribe una letra · Enter arriesga la palabra entera · Tab salta a otra"), 20, self.ALTO - 26, 12, APAGADO)

    def _horca(self, cr, errores, perdida):
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        color(cr, TENUE)
        cr.set_line_width(4)
        cr.move_to(30, 290)
        cr.line_to(150, 290)
        cr.move_to(60, 290)
        cr.line_to(60, 70)
        cr.line_to(140, 70)
        cr.line_to(140, 96)
        cr.stroke()
        color(cr, ROJO if perdida else TEXTO)
        cr.set_line_width(3.5)
        partes = [
            lambda: cr.arc(140, 112, 16, 0, 2 * math.pi),
            lambda: (cr.move_to(140, 128), cr.line_to(140, 190)),
            lambda: (cr.move_to(140, 146), cr.line_to(116, 170)),
            lambda: (cr.move_to(140, 146), cr.line_to(164, 170)),
            lambda: (cr.move_to(140, 190), cr.line_to(120, 228)),
            lambda: (cr.move_to(140, 190), cr.line_to(160, 228)),
        ]
        for parte in partes[:errores]:
            cr.new_sub_path()
            parte()
        cr.stroke()


# --- el menú ---

JUEGOS = [
    ("cazabugs", tr("Cazabugs"), tr("Que ningún bug llegue a producción"), JuegoCazabugs),
    ("deploy", tr("Deploy del viernes"), tr("Salta monitores, compus y bugs"), JuegoDeploy),
    ("funcion", tr("La función perdida"), tr("Adivina funciones de tu proyecto"), JuegoFuncion),
]


def texto_record(clave, valor):
    if not valor:
        return ""
    return tr("Récord {seguidas}", seguidas=seguidas(valor)) if clave == "funcion" else tr("Récord {valor}", valor=miles(valor))


class MenuDescanso:
    """«Tómate un descanso»: los tres juegos con su récord. Al elegir uno se cierran el menú y «Acerca de»."""

    def __init__(self, app, padre, al_jugar=None):
        self.app = app
        self.al_jugar = al_jugar
        self.juego = None
        d = self.d = Gtk.Dialog(title=tr("Tómate un descanso"), transient_for=padre, modal=True)
        d.set_default_size(420, -1)
        caja = d.get_content_area()
        caja.set_spacing(10)
        caja.set_border_width(16)
        caja.pack_start(Gtk.Label(label=tr("Un juego corto y vuelves al código."), xalign=0), False, False, 0)
        self.lista = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.lista.get_style_context().add_class("frame")
        guardados = records.leer()
        for clave, nombre, descripcion, _clase in JUEGOS:
            fila = Gtk.ListBoxRow()
            fila.clave = clave
            caja_fila = Gtk.Box(spacing=12, margin=10)
            icono = Gtk.DrawingArea()
            icono.set_size_request(32, 32)
            icono.connect("draw", self._icono, clave)
            caja_fila.pack_start(icono, False, False, 0)
            textos = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            titulo = Gtk.Label(xalign=0)
            titulo.set_markup(f"<b>{GLib.markup_escape_text(nombre)}</b>")
            detalle = Gtk.Label(label=descripcion, xalign=0)
            detalle.get_style_context().add_class("info-git")
            textos.pack_start(titulo, False, False, 0)
            textos.pack_start(detalle, False, False, 0)
            caja_fila.pack_start(textos, True, True, 0)
            record = Gtk.Label(label=texto_record(clave, guardados.get(clave, 0)))
            record.get_style_context().add_class("info-git")
            caja_fila.pack_end(record, False, False, 0)
            fila.add(caja_fila)
            self.lista.add(fila)
        self.lista.connect("row-activated", lambda _l, fila: self.elegir(fila.clave))
        caja.pack_start(self.lista, False, False, 0)
        d.add_button(tr("Volver al trabajo"), Gtk.ResponseType.CLOSE)
        d.connect("response", lambda d, _r: d.destroy())
        d.show_all()

    @staticmethod
    def _icono(area, cr, clave):
        if clave == "cazabugs":
            dibujar_bug(cr, 2, 4, 28, 22)
        elif clave == "deploy":
            dibujar_monitor(cr, 2, 2, 28, 28)
        else:
            texto(cr, "a_c", 16, 6, 14, VERDE, mono=True, negrita=True, alinear=0.5)
        return True

    def elegir(self, clave):
        clase = next(c for k, _n, _d, c in JUEGOS if k == clave)
        self.d.destroy()
        if self.al_jugar:
            self.al_jugar()
        self.juego = clase(self.app)
        return self.juego
