"""Arriba a la derecha: cuánto llevas de tu plan (la sesión de 5 horas), con una barrita como la de /usage. Un clic
muestra cada período (la sesión, la semana, la de Opus…) con cuándo se reinicia. Con varias cuentas, arriba se ve la
del proyecto elegido y en el globo, todas.

El de Claude se le pregunta a Anthropic cada 5 minutos, en un hilo (uso.py). El de Codex se lee cada minuto de lo que
Codex anota con cada respuesta (uso_codex.py): es el de tu último uso de Codex.

Si ninguna cuenta de Claude tiene un plan (usas una clave de API), «Hoy US$» (costo.py) queda a la vista."""

import math
import threading
import time

from zonda import avisos_plan, cuentas, uso, uso_codex
from zonda.agentes import AGENTES
from zonda.colores import tono
from zonda.config import OPCIONES
from zonda.costo import habilitado
from zonda.idioma import tr
from zonda.plataforma import ES_MAC
from zonda.sistema import avisar
from zonda.ui.gtk import GLib, Gtk

ESPERA_MAXIMA = 1800  # si Anthropic pide calma (demasiados pedidos), se espera cada vez más, hasta media hora
CORTOS = {"five_hour": tr("Sesión"), "daily": tr("Hoy"), "seven_day": tr("Semana"), "monthly": tr("Mes"), "annual": tr("Año")}


def corto(clave):
    """Lo que dice arriba, al lado de la barrita."""
    return CORTOS.get(clave) or (tr("Semana") if clave.startswith("seven_day") else tr("Uso"))


def hace(momento):
    """«hace un momento», «hace 12 min», «hace 3 h», «hace 2 días»."""
    segundos = max(0.0, time.time() - momento.timestamp())
    if segundos < 90:
        return tr("hace un momento")
    if segundos < 3600:
        return tr("hace {minutos} min", minutos=round(segundos / 60))
    if segundos < 86400:
        return tr("hace {horas} h", horas=round(segundos / 3600))
    dias = round(segundos / 86400)
    return tr("hace 1 día") if dias == 1 else tr("hace {dias} días", dias=dias)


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
        self.con_plan = []  # [(id, nombre, carpeta)] de las cuentas de Claude que tienen un plan
        self.de_codex = []  # [(("codex", id), nombre, carpeta)] de las cuentas de Codex con conversaciones
        self.con_codex = []  # las de esas que anotaron un plan
        self.cuenta = None  # la que se ve arriba: la del proyecto elegido
        self.agente = "claude"  # el de ese proyecto
        self.buscando = False  # mirando qué cuentas tienen un plan
        self.otra_vez = False  # cambiaron las cuentas mientras se miraba
        self.buscado = 0.0
        self.reloj = 0
        self.leyendo = False
        self.ultima = 0.0
        self.espera = uso.CADA
        self.boton = Gtk.MenuButton(relief=Gtk.ReliefStyle.NONE)
        caja = Gtk.Box(spacing=7)
        self.titulo = _tenue(Gtk.Label(label=tr("Sesión")))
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

    @staticmethod
    def _cuentas_codex():
        """La cuenta de siempre de Codex y las de cuentas.json, las que ya tienen conversaciones. La clave lleva
        «codex» adelante: así no se confunde con una cuenta de Claude que se llame igual."""
        lista = []
        defecto = uso_codex.carpeta_por_defecto()
        if defecto:
            lista.append((("codex", None), "Codex", defecto))
        for c in cuentas.de("codex"):
            if all(str(carpeta) != c["dir"] for _i, _n, carpeta in lista):
                lista.append((("codex", c["id"]), c["nombre"], c["dir"]))
        return [(i, n, c) for i, n, c in lista if uso_codex.tiene_conversaciones(c)]

    @property
    def vistas(self):
        """Las cuentas que se muestran: las de Claude con un plan y las de Codex que anotaron uno."""
        return self.con_plan + self.con_codex

    def empezar(self):
        """Ve qué cuentas tienen un plan y empieza. Hasta saberlo, «Hoy US$» no se muestra: así no aparece y se va."""
        self.app.costo.tapar(True)
        self._buscar_planes()

    def _buscar_planes(self):
        """En un hilo: en Mac el login está en el Llavero, y macOS puede preguntarte si lo dejas leer."""
        if self.buscando:
            self.otra_vez = True
            return
        self.buscando = True
        self.buscado = time.monotonic()

        def trabajo():
            con_plan = []
            try:
                if habilitado():
                    con_plan = [(i, n, c) for i, n, c in self._cuentas() if uso.credenciales(c)]
            finally:
                GLib.idle_add(self._empezar_con, con_plan)

        threading.Thread(target=trabajo, daemon=True).start()

    def _empezar_con(self, con_plan):
        self.buscando = False
        if self.otra_vez:  # lo que se encontró es de antes del cambio
            self.otra_vez = False
            self._buscar_planes()
            return False
        nuevas = [c for c in con_plan if c not in self.con_plan]
        # Una que ya estaba y se quedó sin login sigue, con lo último que se supo: así ve el aviso de que venció
        existen = self._cuentas()
        self.con_plan = [c for c in existen if c in con_plan or c in self.con_plan]
        self.de_codex = self._cuentas_codex()
        self.app.costo.tapar(bool(self.con_plan))  # con un plan de Claude, «Hoy US$» (que es de Claude) sobra
        self._poner_arriba()
        self.consultar(solo_codex=not nuevas)
        if not self.reloj:  # también sin ningún plan: puedes entrar a tu cuenta con Zonda abierta
            self.reloj = GLib.timeout_add_seconds(60, self._cada_minuto)
        return False

    def cuentas_cambiadas(self):
        """Agregaste, quitaste o cambiaste una cuenta en Ajustes. La que ya no está se deja de consultar en el momento."""
        self.con_plan = [c for c in self.con_plan if c in self._cuentas()]
        self.de_codex = self._cuentas_codex()
        self._olvidar_quitadas()
        self.app.costo.tapar(bool(self.con_plan))
        if p := self.app.seleccionado():
            self.mostrar_cuenta(p.cuenta, p.agente)
        self._buscar_planes()

    def _olvidar_quitadas(self):
        estan = {i for i, _n, _c in self.con_plan + self.de_codex}
        self.datos = {i: d for i, d in self.datos.items() if i in estan}
        self.con_codex = [c for c in self.de_codex if c[0] in self.datos]

    def _cada_minuto(self):
        self.de_codex = self._cuentas_codex()  # quizá usaste Codex por primera vez
        # En Mac no se vuelve a mirar solo: si le dijiste que no al Llavero, preguntaría cada 5 minutos
        if not ES_MAC and time.monotonic() - self.buscado >= uso.CADA:
            self._buscar_planes()
        if time.monotonic() - self.ultima >= self.espera:
            self.consultar()
        elif self.de_codex:
            self.consultar(solo_codex=True)  # es leer archivos: cada minuto
        else:
            self._poner_arriba()  # el «faltan…» y la rayita avanzan solos
        return True

    def consultar(self, solo_codex=False):
        claude = [] if solo_codex else list(self.con_plan)
        codex = list(self.de_codex)
        if self.leyendo or not (claude or codex) or not OPCIONES["costo_hoy"]:
            return
        self.leyendo = True
        if claude:
            self.ultima = time.monotonic()

        def trabajo():
            resultados, de_codex = {}, {}
            for clave, nombre, carpeta in codex:
                try:
                    de_codex[clave] = (nombre, uso_codex.leer(carpeta))
                except Exception:  # un archivo raro no tiene que dejar la barrita trabada en «leyendo»
                    uso.log.exception("no se pudo leer el uso del plan de Codex")
                    de_codex[clave] = (nombre, None)
            for ident, nombre, carpeta in claude:
                try:
                    resultados[ident] = (nombre, uso.leer(carpeta), None)
                except uso.SinDato as e:
                    resultados[ident] = (nombre, None, e.motivo)
                except Exception:  # un error raro no tiene que dejar la barrita trabada en «leyendo»
                    uso.log.exception("no se pudo leer el uso del plan")
                    resultados[ident] = (nombre, None, "red")
            GLib.idle_add(self._recibir, resultados, de_codex)

        threading.Thread(target=trabajo, daemon=True).start()

    def _recibir(self, resultados, de_codex=None):
        self.leyendo = False
        for clave, (nombre, leido) in (de_codex or {}).items():
            if leido:
                self.datos[clave] = {"nombre": nombre, **leido, "agente": "codex", "error": None, "cuando": time.time()}
            else:  # no hay plan (o ya no): no se muestra
                self.datos.pop(clave, None)
        limite = False
        for ident, (nombre, leido, error) in resultados.items():
            anterior = self.datos.get(ident, {})
            if leido:
                self.datos[ident] = {"nombre": nombre, **leido, "error": None, "cuando": time.time()}
            else:
                # Sin dato nuevo queda el de antes (si había), con el motivo para contarlo en el globo
                self.datos[ident] = {**anterior, "nombre": nombre, "error": error}
                limite = limite or error == "limite"
        self._olvidar_quitadas()  # una que quitaste mientras se consultaba
        if resultados:
            self.espera = min(ESPERA_MAXIMA, self.espera * 2) if limite else uso.CADA
        self._poner_arriba()
        self._avisar_si_queda_poco()
        if self.boton.get_active():
            self._armar_detalle()
        if any(i not in self.datos for i, _n, _c in self.con_plan):  # una que agregaste mientras se consultaba
            self.consultar()
        return False

    def _avisar_si_queda_poco(self):
        """Un aviso del escritorio al pasar el 80 % y el 95 % de cada período (avisos_plan.py), de cualquier cuenta."""
        if not OPCIONES["avisar_plan"]:
            return
        ahora = time.time()
        avisado = avisos_plan.cargar(ahora)
        algo = False
        for ident, nombre, _carpeta in self.vistas:
            datos = self.datos.get(ident, {})
            nuevas = avisos_plan.por_avisar(ident, self._ventanas(datos), avisado, ahora)
            if not nuevas:
                continue
            algo = True
            lineas = [
                tr("{titulo}: {porcentaje} usado.", titulo=v["titulo"], porcentaje=uso.porcentaje(v["usado"]))
                + (f" {uso.reinicio(v['reinicio'])}." if v["reinicio"] else "")
                for v in nuevas
            ]
            avisar(self._nombre_del_plan(nombre, datos), "\n".join(lineas), grupo=f"plan:{ident}")
        if algo:
            avisos_plan.guardar(avisado)

    def _nombre_del_plan(self, nombre, datos):
        """Con una sola cuenta, «Tu plan de Claude»; con varias, el nombre de la cuenta."""
        if len(self.vistas) > 1:
            return nombre
        return tr("Tu plan en Codex") if datos.get("agente") == "codex" else tr("Tu plan de Claude")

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
    def mostrar_cuenta(self, cuenta, agente="claude"):
        """La del proyecto elegido: su agente y su cuenta (None: la de siempre). Si esa no tiene plan, se ve la primera
        que tenga."""
        self.agente = agente
        self.cuenta = ("codex", cuenta) if agente == "codex" else cuenta if agente == "claude" else None
        self._poner_arriba()

    def _de_arriba(self):
        if self.cuenta in self.datos:
            return self.datos[self.cuenta]
        return next((self.datos[i] for i, _n, _c in self.vistas if i in self.datos), None)

    def _poner_arriba(self):
        if not self.vistas or not OPCIONES["costo_hoy"]:
            self.boton.hide()
            return
        datos = self._de_arriba() or {}
        ventana = next(iter(self._ventanas(datos)), None)
        ajeno = datos.get("agente", "claude") != self.agente  # el proyecto elegido usa otro agente, que no tiene plan
        if ventana:
            self.medidor.poner(ventana["usado"], ventana["pasado"])
            self.etiqueta.set_text(uso.porcentaje(ventana["usado"]))
            titulo = corto(ventana["clave"])
            if (self.con_plan and self.con_codex) or ajeno:  # con los dos agentes, de cuál es
                titulo = f"{AGENTES[datos.get('agente', 'claude')]['glifo']} {titulo}"
            self.titulo.set_text(titulo)
            partes = [tr("{titulo}: {porcentaje} usado.", titulo=ventana["titulo"], porcentaje=uso.porcentaje(ventana["usado"]))]
            if ventana["reinicio"]:
                partes.append(uso.reinicio(ventana["reinicio"]) + ".")
        else:
            self.medidor.poner(0, None)
            self.etiqueta.set_text("—")
            partes = [tr("Todavía no se sabe cuánto llevas de tu plan.")]
        nombre = datos.get("nombre")
        if (len(self.vistas) > 1 or ajeno) and nombre:
            partes.insert(0, f"{nombre}:")
        partes.append(tr("Clic: el detalle."))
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
                duracion = v.get("duracion") or next((d for c, _t, d in uso.VENTANAS if c == v["clave"]), None)
                faltan = v["reinicio"].timestamp() - time.time()
                if duracion:
                    v["pasado"] = min(1.0, max(0.0, 1 - faltan / duracion))
                if faltan <= 0:  # ya se reinició: lo usado vuelve a cero hasta la próxima consulta
                    v.update(usado=0.0, reinicio=None, pasado=None)
            salida.append(v)
        return salida

    def _armar_detalle(self):
        for hijo in self.detalle.get_children():
            hijo.destroy()
        for ident, nombre, _carpeta in self.vistas:
            datos = self.datos.get(ident, {"nombre": nombre})
            codex = datos.get("agente") == "codex"
            titulo = Gtk.Label(xalign=0)
            plan = f" · {datos['plan']}" if datos.get("plan") else ""
            cabeza = self._nombre_del_plan(nombre, datos)
            titulo.set_markup(f"<big><b>{GLib.markup_escape_text(cabeza)}</b></big>{GLib.markup_escape_text(plan)}")
            self.detalle.pack_start(titulo, False, False, 4)
            if codex and datos.get("del"):
                cuando = _tenue(Gtk.Label(label=tr("De tu último uso de Codex, {hace}", hace=hace(datos["del"])), xalign=0))
                self.detalle.pack_start(cuando, False, False, 0)
            for v in self._ventanas(datos):
                self.detalle.pack_start(self._fila(v), False, False, 4)
            aviso = self._aviso(datos)
            if aviso:
                linea = Gtk.Label(label=aviso, xalign=0, wrap=True, max_width_chars=48)
                linea.get_style_context().add_class("estado-atencion")
                self.detalle.pack_start(linea, False, False, 0)
        partes = [tr("La rayita marca cuánto pasó de cada período: si la barra va detrás, te sobra.")]
        los_dos = bool(self.con_plan and self.con_codex)  # con uno solo, no hace falta decir de cuál
        if self.con_plan:
            de = tr("El de Claude es") if los_dos else tr("Es")
            partes.append(tr("{de} lo mismo que muestra /usage en Claude Code; se consulta cada 5 minutos.", de=de))
        if self.con_codex:
            de = tr("El de Codex es") if los_dos else tr("Es")
            partes.append(tr("{de} lo que muestra /status en Codex: Codex lo anota con cada respuesta.", de=de))
        partes.append(tr("Se oculta en ☰ → Ajustes → Agentes."))
        nota = _tenue(
            Gtk.Label(
                label=" ".join(partes),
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
        barra.pack_start(
            Gtk.Label(label=tr("{porcentaje} usado", porcentaje=uso.porcentaje(v["usado"])), xalign=1, width_chars=10),
            False,
            False,
            0,
        )
        caja.pack_start(barra, False, False, 0)
        cuando = uso.reinicio(v["reinicio"]) if v["reinicio"] else tr("Empieza a contar con tu próximo mensaje")
        caja.pack_start(_tenue(Gtk.Label(label=cuando, xalign=0)), False, False, 0)
        return caja

    @staticmethod
    def _aviso(datos):
        error = datos.get("error")
        if not error:
            return None
        if error == "vencido":
            return tr("Tu login de Claude Code venció: se actualiza cuando vuelvas a usar Claude con esta cuenta.")
        hace = (
            tr(" (el dato es de hace {minutos} min)", minutos=max(1, round((time.time() - datos["cuando"]) / 60)))
            if datos.get("cuando")
            else ""
        )
        return tr("No se pudo actualizar{hace}. Se vuelve a intentar solo.", hace=hace)
