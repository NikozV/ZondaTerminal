"""Arriba a la derecha: cuánto llevas de tu plan de Claude (la sesión de 5 horas), con una barrita como la de /usage.
Un clic muestra cada período (la sesión, la semana, la de Opus…) con cuándo se reinicia. Con varias cuentas, arriba
se ve la del proyecto elegido y en el globo, todas. Se consulta cada 5 minutos, en un hilo (uso.py).

Si ninguna cuenta tiene un plan (usas una clave de API), en su lugar queda la cifra de «Hoy US$» (costo.py)."""

import math
import threading
import time

from zonda import cuentas, uso
from zonda.colores import tono
from zonda.config import OPCIONES
from zonda.costo import habilitado
from zonda.ui.gtk import GLib, Gtk

ESPERA_MAXIMA = 1800  # si Anthropic pide calma (demasiados pedidos), se espera cada vez más, hasta media hora


def color_de(usado):
    """Violeta como en /usage; naranja cerca del límite y rojo al llegar."""
    return tono("#f66151" if usado >= 95 else "#ffa348" if usado >= 80 else "#a78bfa")


class Medidor(Gtk.DrawingArea):
    """Una barra con lo usado y una rayita en cuánto pasó del período: si la barra va detrás de la rayita, te sobra."""

    def __init__(self, ancho, alto):
        super().__init__(valign=Gtk.Align.CENTER)
        self.set_size_request(ancho, alto + 4)
        self.alto = alto
        self.usado, self.pasado = 0.0, None
        self.connect("draw", self._dibujar)

    def poner(self, usado, pasado):
        self.usado, self.pasado = usado, pasado
        self.queue_draw()

    def _dibujar(self, _widget, cr):
        ancho, alto = self.get_allocated_width(), self.alto
        y = (self.get_allocated_height() - alto) / 2
        letra = self.get_style_context().get_color(self.get_state_flags())
        radio = alto / 2

        def redondeado(x0, ancho_barra):
            cr.new_sub_path()
            cr.arc(x0 + radio, y + radio, radio, math.pi / 2, 3 * math.pi / 2)
            cr.arc(x0 + max(radio, ancho_barra - radio), y + radio, radio, 3 * math.pi / 2, math.pi / 2)
            cr.close_path()

        cr.set_source_rgba(letra.red, letra.green, letra.blue, 0.18)
        redondeado(0, ancho)
        cr.fill()
        if self.usado > 0:
            r, g, b = (int(color_de(self.usado)[i : i + 2], 16) / 255 for i in (1, 3, 5))
            cr.set_source_rgb(r, g, b)
            redondeado(0, max(alto, ancho * self.usado / 100))
            cr.fill()
        if self.pasado is not None:
            x = round(min(ancho - 1, max(1, ancho * self.pasado)))
            cr.set_source_rgba(letra.red, letra.green, letra.blue, 0.95)
            cr.rectangle(x - 1, y - 2, 2, alto + 4)
            cr.fill()
        return False


def _tenue(widget):
    widget.get_style_context().add_class("info-git")
    return widget


class UsoDelPlan:
    def __init__(self, app):
        self.app = app
        self.datos = {}  # id de cuenta (None: la de siempre) → {"nombre", "plan", "ventanas", "error", "cuando"}
        self.con_plan = []  # [(id, nombre, carpeta)] de las cuentas que tienen un plan
        self.cuenta = None  # la que se ve arriba: la del proyecto elegido
        self.leyendo = False
        self.ultima = 0.0
        self.espera = uso.CADA
        self.boton = Gtk.MenuButton(relief=Gtk.ReliefStyle.NONE)
        caja = Gtk.Box(spacing=7)
        self.titulo = _tenue(Gtk.Label(label="Sesión"))
        self.medidor = Medidor(56, 6)
        self.etiqueta = Gtk.Label(label="—")
        caja.pack_start(self.titulo, False, False, 0)
        caja.pack_start(self.medidor, False, False, 0)
        caja.pack_start(self.etiqueta, False, False, 0)
        self.boton.add(caja)
        self.boton.set_no_show_all(True)
        self.detalle = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin=14, width_request=340)
        pop = Gtk.Popover(relative_to=self.boton)
        pop.add(self.detalle)
        pop.connect("show", lambda *_: self._al_abrir())
        self.boton.set_popover(pop)

    # --- cuentas y lectura ---
    def _cuentas(self):
        """La cuenta de siempre y las de Claude de cuentas.json, sin repetir carpetas."""
        lista = [(None, "Claude Code", uso.carpeta_por_defecto())]
        for c in cuentas.de("claude"):
            if all(str(carpeta) != c["dir"] for _i, _n, carpeta in lista):
                lista.append((c["id"], c["nombre"], c["dir"]))
        return lista

    def empezar(self):
        """Ve qué cuentas tienen un plan (solo mira si hay login: es leer un archivo) y empieza a consultar."""
        if habilitado():
            self.con_plan = [(i, n, c) for i, n, c in self._cuentas() if uso.credenciales(c)]
        self.app.costo.tapar(bool(self.con_plan))  # con un plan, «Hoy US$» sobra
        if not self.con_plan:
            return
        self._poner_arriba()
        self.consultar()
        GLib.timeout_add_seconds(60, self._cada_minuto)

    def _cada_minuto(self):
        if time.monotonic() - self.ultima >= self.espera:
            self.consultar()
        else:
            self._poner_arriba()  # el «faltan…» y la rayita avanzan solos
        return True

    def consultar(self):
        if self.leyendo or not self.con_plan or not OPCIONES["costo_hoy"]:
            return
        self.leyendo = True
        self.ultima = time.monotonic()
        cuentas_ahora = list(self.con_plan)

        def trabajo():
            resultados = {}
            for ident, nombre, carpeta in cuentas_ahora:
                try:
                    resultados[ident] = (nombre, uso.leer(carpeta), None)
                except uso.SinDato as e:
                    resultados[ident] = (nombre, None, e.motivo)
                except Exception:  # un error raro no tiene que dejar la barrita trabada en «leyendo»
                    uso.log.exception("no se pudo leer el uso del plan")
                    resultados[ident] = (nombre, None, "red")
            GLib.idle_add(self._recibir, resultados)

        threading.Thread(target=trabajo, daemon=True).start()

    def _recibir(self, resultados):
        self.leyendo = False
        limite = False
        for ident, (nombre, leido, error) in resultados.items():
            anterior = self.datos.get(ident, {})
            if leido:
                self.datos[ident] = {"nombre": nombre, **leido, "error": None, "cuando": time.time()}
            else:
                # Sin dato nuevo queda el de antes (si había), con el motivo para contarlo en el globo
                self.datos[ident] = {**anterior, "nombre": nombre, "error": error}
                limite = limite or error == "limite"
        self.espera = min(ESPERA_MAXIMA, self.espera * 2) if limite else uso.CADA
        self._poner_arriba()
        if self.boton.get_active():
            self._armar_detalle()
        return False

    def _al_abrir(self):
        self._armar_detalle()
        if time.monotonic() - self.ultima > 60 and self.espera == uso.CADA:
            self.consultar()

    def opcion_cambiada(self):
        """Se prendió o apagó en ☰ → Ajustes → Agentes."""
        self._poner_arriba()
        if OPCIONES["costo_hoy"]:
            self.consultar()

    # --- lo que se ve ---
    def mostrar_cuenta(self, cuenta):
        """La del proyecto elegido (None: la de siempre). Si esa no tiene plan, se ve la primera que tenga."""
        self.cuenta = cuenta
        self._poner_arriba()

    def _de_arriba(self):
        if self.cuenta in self.datos:
            return self.datos[self.cuenta]
        return next((self.datos[i] for i, _n, _c in self.con_plan if i in self.datos), None)

    def _poner_arriba(self):
        if not self.con_plan or not OPCIONES["costo_hoy"]:
            self.boton.hide()
            return
        datos = self._de_arriba() or {}
        ventana = next(iter(self._ventanas(datos)), None)
        if ventana:
            self.medidor.poner(ventana["usado"], ventana["pasado"])
            self.etiqueta.set_text(uso.porcentaje(ventana["usado"]))
            self.titulo.set_text("Sesión" if ventana["clave"] == "five_hour" else "Semana")
            partes = [f"{ventana['titulo']}: {uso.porcentaje(ventana['usado'])} usado."]
            if ventana["reinicio"]:
                partes.append(uso.reinicio(ventana["reinicio"]) + ".")
        else:
            self.medidor.poner(0, None)
            self.etiqueta.set_text("—")
            partes = ["Todavía no se sabe cuánto llevas de tu plan."]
        nombre = datos.get("nombre")
        if len(self.con_plan) > 1 and nombre:
            partes.insert(0, f"{nombre}:")
        partes.append("Clic: el detalle.")
        self.boton.set_tooltip_text(" ".join(partes))
        self.boton.get_child().show_all()  # show_all() no hace nada sobre un widget con no_show_all
        self.boton.show()

    @staticmethod
    def _ventanas(datos):
        """Las ventanas guardadas, con la rayita al momento de ahora (el dato es de hace hasta 5 minutos)."""
        salida = []
        for v in datos.get("ventanas") or []:
            v = dict(v)
            if v["reinicio"]:
                duracion = next(d for c, _t, d in uso.VENTANAS if c == v["clave"])
                faltan = v["reinicio"].timestamp() - time.time()
                v["pasado"] = min(1.0, max(0.0, 1 - faltan / duracion))
                if faltan <= 0:  # ya se reinició: lo usado vuelve a cero hasta la próxima consulta
                    v.update(usado=0.0, reinicio=None, pasado=None)
            salida.append(v)
        return salida

    def _armar_detalle(self):
        for hijo in self.detalle.get_children():
            hijo.destroy()
        varias = len(self.con_plan) > 1
        for ident, nombre, _carpeta in self.con_plan:
            datos = self.datos.get(ident, {"nombre": nombre})
            titulo = Gtk.Label(xalign=0)
            plan = f" · {datos['plan']}" if datos.get("plan") else ""
            cabeza = nombre if varias else "Tu plan de Claude"
            titulo.set_markup(f"<big><b>{GLib.markup_escape_text(cabeza)}</b></big>{GLib.markup_escape_text(plan)}")
            self.detalle.pack_start(titulo, False, False, 4)
            for v in self._ventanas(datos):
                self.detalle.pack_start(self._fila(v), False, False, 4)
            aviso = self._aviso(datos)
            if aviso:
                linea = Gtk.Label(label=aviso, xalign=0, wrap=True, max_width_chars=48)
                linea.get_style_context().add_class("estado-atencion")
                self.detalle.pack_start(linea, False, False, 0)
        nota = _tenue(
            Gtk.Label(
                label="La rayita marca cuánto pasó de cada período: si la barra va detrás, te sobra. Es lo mismo que "
                "muestra /usage en Claude Code; se consulta cada 5 minutos. Se oculta en ☰ → Ajustes → Agentes.",
                xalign=0,
                wrap=True,
                max_width_chars=48,
            )
        )
        self.detalle.pack_start(Gtk.Separator(margin_top=4), False, False, 0)
        self.detalle.pack_start(nota, False, False, 0)
        self.detalle.show_all()

    def _fila(self, v):
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        caja.pack_start(Gtk.Label(label=v["titulo"], xalign=0), False, False, 0)
        barra = Gtk.Box(spacing=10)
        medidor = Medidor(240, 9)
        medidor.poner(v["usado"], v["pasado"])
        barra.pack_start(medidor, True, True, 0)
        # De ancho fijo: si no, cada barra termina en otro lugar («9 %» es más angosto que «57 %»)
        barra.pack_start(Gtk.Label(label=f"{uso.porcentaje(v['usado'])} usado", xalign=1, width_chars=10), False, False, 0)
        caja.pack_start(barra, False, False, 0)
        cuando = uso.reinicio(v["reinicio"]) if v["reinicio"] else "Empieza a contar con tu próximo mensaje"
        caja.pack_start(_tenue(Gtk.Label(label=cuando, xalign=0)), False, False, 0)
        return caja

    @staticmethod
    def _aviso(datos):
        error = datos.get("error")
        if not error:
            return None
        if error == "vencido":
            return "Tu login de Claude Code venció: se actualiza cuando vuelvas a usar Claude con esta cuenta."
        hace = f" (el dato es de hace {max(1, round((time.time() - datos['cuando']) / 60))} min)" if datos.get("cuando") else ""
        return f"No se pudo actualizar{hace}. Se vuelve a intentar solo."
