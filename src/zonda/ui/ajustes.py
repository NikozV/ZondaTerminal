"""☰ → Ajustes (Ctrl+,): todo lo que se configura en Zonda, en una ventana con secciones a la izquierda.

Los cambios valen al momento, sin «Aceptar»: al elegir un tema, Zonda cambia detrás de la ventana. Cada ajuste llama a
la misma función de la app que usaba el menú (aplicar_tema, poner_opcion, poner_agente_defecto…). La ventana es modal,
así que nada más los cambia mientras está abierta; lo que sí puede cambiar desde afuera (un diálogo que cancelaste)
se vuelve a leer al momento.
"""

import logging
from pathlib import Path

import zonda
from zonda import BETA, NOMBRE, avisos_mac, comandos, cuentas, gestor, idioma, pedidos
from zonda.agentes import AGENTE, AGENTES, ruta_agente
from zonda.buscador import normal
from zonda.colores import MODO, TEMA, TEMAS, tono
from zonda.config import AUTOSTART, DIR, HOME, OPCIONES
from zonda.idioma import tr
from zonda.plataforma import ES_MAC, teclas
from zonda.textos import bonita, plural
from zonda.ui.adhesivas import PRUEBA_SEG
from zonda.ui.elegir import elegir_carpeta
from zonda.ui.gtk import Gdk, GdkPixbuf, GLib, Gtk, Pango, primario

log = logging.getLogger(__name__)

SECCIONES = (
    ("apariencia", tr("Apariencia"), "preferences-desktop-appearance-symbolic"),
    ("agentes", tr("Agentes"), "✳"),
    ("terminales", tr("Terminales"), "utilities-terminal-symbolic"),
    ("notas", tr("Notas y recordatorios"), "accessories-text-editor-symbolic"),
    ("general", "General", "preferences-system-symbolic"),
    ("atajos", tr("Atajos de teclado"), "input-keyboard-symbolic"),
)

# Las fotos de los temas salen de las del manual (grillas de 2 × 2 que rehace herramientas/manual/capturas.py), así
# que siguen solas cualquier cambio de un tema. Por tema: archivo, cuadro en oscuro y cuadro en claro.
FOTOS = Path(__file__).resolve().parent.parent / "manual" / "img"
MINIATURAS = {
    "rustico": ("temas.png", 1, 3),
    "brisa": ("temas.png", 0, 2),
    "solaris": ("temas-retro.png", 0, 0),
    "fosforo": ("temas-retro.png", 1, 1),
    "ambar": ("temas-retro.png", 2, 2),
    "turbo": ("temas-retro.png", 3, 3),
}
_grillas = {}

ATAJOS = (
    (
        tr("Proyectos y sesiones"),
        (
            ("Ctrl+Shift+N", tr("Agregar proyecto")),
            ("Ctrl+Shift+B", tr("Nueva tarea (rama + worktree)")),
            ("Ctrl+Shift+S", tr("Pasar a la siguiente sesión")),
            (tr("Ctrl+RePág / AvPág"), tr("Anterior / siguiente")),
            (tr("Ctrl+Shift+RePág / AvPág"), tr("Subir / bajar el proyecto en la lista")),
            (tr("Arrastrar en la lista"), tr("Cambiar de lugar un proyecto")),
            ("Alt+1 … Alt+9", tr("Ir al elemento N de la lista")),
        ),
    ),
    (
        tr("Paneles y terminales"),
        (
            ("Ctrl+Shift+T", tr("Nueva terminal")),
            ("Ctrl+Shift+E", tr("Dividir: terminal al lado")),
            ("Ctrl+Shift+O", tr("Dividir: terminal abajo")),
            ("Ctrl+Shift+X", tr("Maximizar / restaurar el panel")),
            ("Ctrl+Shift+W", tr("Cerrar el panel")),
            ("Ctrl+Shift+R", tr("Reabrir el último panel cerrado")),
            (tr("Alt+flechas"), tr("Pasar al panel de al lado")),
            ("Ctrl+Shift+F", tr("Buscar en la terminal (Enter: anterior, Shift+Enter: siguiente)")),
            ("Ctrl+Shift+C / V", tr("Copiar / pegar")),
            ("Shift+Enter", tr("En un agente: otra línea, sin enviar")),
            (tr("Clic derecho"), tr("En la terminal: copiar, pegar y tus comandos personalizados")),
            (tr("Ctrl+clic"), tr("Abrir un enlace")),
            ("Ctrl + / − / 0", tr("Tamaño de letra")),
        ),
    ),
    (
        tr("Vistas"),
        (
            ("Ctrl+Shift+D", tr("Ver Terminales / Cambios (diff)")),
            (tr("Enter o doble clic"), tr("En el diff: comentar líneas")),
            ("Ctrl+Shift+P", tr("Buscar: ir a un proyecto, un archivo, una nota o una acción")),
            ("Ctrl+Shift+G", tr("Buscar un texto en los archivos del proyecto")),
            ("Ctrl+Shift+J", tr("Tus agentes: quién terminó y quién pide permiso")),
            ("Ctrl+Shift+L", tr("Mostrar / ocultar el explorador")),
            ("Ctrl+Shift+M", tr("Vault (tus notas de Obsidian)")),
            ("Ctrl+Shift+A", tr("Notas adhesivas y recordatorios (Esc: volver a la terminal)")),
        ),
    ),
    (
        tr("En las notas"),
        (
            ("Ctrl+E", tr("Leer / editar")),
            ("Ctrl+O", tr("Buscar una nota")),
            ("Ctrl+N", tr("Nota nueva")),
            ("Alt+← / Alt+→", tr("Atrás / adelante")),
            ("[[", tr("Enlazar otra nota")),
            (tr("Ctrl+clic / Alt+Enter"), tr("Al editar: seguir un enlace")),
        ),
    ),
    (
        NOMBRE,
        (
            ("Ctrl+,", tr("Ajustes")),
            ("Ctrl+?", tr("Atajos de teclado")),
            ("F1", tr("Manual de uso")),
        ),
    ),
)


# Los que solo hay en Mac, en el grupo que les toca
ATAJOS_SOLO_MAC = {
    tr("Paneles y terminales"): (
        ("⌘K", tr("Limpiar la terminal")),
        ("⌘← / ⌘→", tr("Ir al principio / al final de la línea")),
        (tr("⌘Borrar"), tr("Borrar hasta el principio de la línea")),
    ),
}


def miniatura(tema, claro, ancho=184, alto=100):
    """Un recorte de la foto del tema (la esquina de arriba a la izquierda de la ventana), o None si no está."""
    archivo, oscuro_i, claro_i = MINIATURAS[tema]
    if archivo not in _grillas:
        try:
            _grillas[archivo] = GdkPixbuf.Pixbuf.new_from_file(str(FOTOS / archivo))
        except GLib.Error:
            log.warning("no está la foto de los temas %s", archivo)
            _grillas[archivo] = None
    grilla = _grillas[archivo]
    if grilla is None:
        return None
    i, borde = claro_i if claro else oscuro_i, 16
    cw, ch = (grilla.get_width() - borde) // 2, (grilla.get_height() - borde) // 2
    w = int(cw * 0.62)
    h = min(ch, int(w * alto / ancho))
    recorte = grilla.new_subpixbuf((i % 2) * (cw + borde), (i // 2) * (ch + borde), w, h)
    return recorte.scale_simple(ancho, alto, GdkPixbuf.InterpType.HYPER)


class Grupo:
    """Un grupo de una página: su título (y nota), y las filas que el buscador muestra u oculta."""

    def __init__(self, seccion, titulo, nota=""):
        self.seccion = seccion
        self.texto = normal(f"{titulo} {nota}")
        self.encabezado = []
        self.filas = []  # (widget, texto para buscar)


class VentanaAjustes:
    def __init__(self, app, seccion="apariencia"):
        self.app = app
        self.grupos = []
        self.radios_tema = {}
        self.imagenes_tema = {}
        self.radios_modo = {}
        self.radios_lista = {}
        self.radios_agente = {}
        self.interruptores = {}
        w = self.win = Gtk.Window(title=tr("Ajustes"), transient_for=app.win, modal=True, destroy_with_parent=True)
        w.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        w.set_default_size(980, 720)
        w.get_style_context().add_class("ajustes")
        w.set_titlebar(Gtk.HeaderBar(title=tr("Ajustes"), show_close_button=True))

        costado = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        costado.get_style_context().add_class("costado")
        costado.set_size_request(232, -1)
        self.buscador = Gtk.SearchEntry(placeholder_text=tr("Buscar un ajuste"))
        self.buscador.connect("search-changed", lambda *_: self.buscar(self.buscador.get_text()))
        costado.pack_start(self.buscador, False, False, 0)
        self.lista = Gtk.ListBox()
        self.pila = Gtk.Stack(transition_type=Gtk.StackTransitionType.NONE)
        armar = {
            "apariencia": self._apariencia,
            "agentes": self._agentes,
            "terminales": self._terminales,
            "notas": self._notas,
            "general": self._general,
            "atajos": self._atajos,
        }
        for clave, nombre, icono in SECCIONES:
            fila = Gtk.ListBoxRow()
            fila.clave, fila.nombre = clave, normal(nombre)
            caja = Gtk.Box(spacing=12)
            if icono.endswith("-symbolic"):
                caja.pack_start(Gtk.Image.new_from_icon_name(icono, Gtk.IconSize.MENU), False, False, 0)
            else:
                caja.pack_start(Gtk.Label(label=icono, width_chars=2), False, False, 0)
            caja.pack_start(Gtk.Label(label=nombre, xalign=0), False, False, 0)
            fila.add(caja)
            self.lista.add(fila)
            pagina = self._pagina(clave, nombre)
            armar[clave](pagina)
            desliza = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
            desliza.add(pagina)
            self.pila.add_named(desliza, clave)
        nada = Gtk.Label(label=tr("No hay ajustes con eso."), valign=Gtk.Align.START, margin_top=80)
        nada.get_style_context().add_class("sub-ajuste")
        self.pila.add_named(nada, "nada")
        self.lista.connect("row-selected", lambda _l, f: f and self.pila.set_visible_child_name(f.clave))
        costado.pack_start(self.lista, True, True, 0)
        todo = Gtk.Box()
        todo.pack_start(costado, False, False, 0)
        todo.pack_start(self.pila, True, True, 0)
        w.add(todo)
        w.connect("key-press-event", self._tecla)
        w.connect("destroy", self._cerrada)
        self.aplicar_tema()
        w.show_all()
        self.ir(seccion)
        # El foco, en el costado: en el buscador no se vería el «Buscar un ajuste»
        self.lista.get_selected_row().grab_focus()

    # --- lo de siempre ---
    def ir(self, seccion):
        """Muestra esa sección (apariencia, agentes, terminales, notas, general o atajos)."""
        fila = next((f for f in self.lista.get_children() if f.clave == seccion), None)
        if fila:
            self.lista.select_row(fila)

    def seccion(self):
        fila = self.lista.get_selected_row()
        return fila.clave if fila else None

    def cerrar(self):
        self.win.destroy()

    def _cerrada(self, *_):
        if self.app.ajustes is self:
            self.app.ajustes = None

    def _tecla(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            if self.buscador.get_text():
                self.buscador.set_text("")
            else:
                self.cerrar()
            return True
        if ev.state & primario() and ev.keyval == Gdk.KEY_f:
            self.buscador.grab_focus()
            return True
        return False

    def aplicar_tema(self):
        """Toma las clases del tema de la ventana principal (Brisa, retro) y pone al día lo que lo muestra."""
        principal, propia = self.app.win.get_style_context(), self.win.get_style_context()
        for clase in ("brisa", "retro"):
            (propia.add_class if principal.has_class(clase) else propia.remove_class)(clase)
        claro = MODO["actual"] == "claro"
        for clave, imagen in self.imagenes_tema.items():
            pb = miniatura(clave, claro)
            if pb:
                imagen.set_from_pixbuf(pb)
        self._marcar(self.radios_tema, TEMA["actual"])
        self._marcar(self.radios_modo, MODO["actual"])
        self._marcar(self.radios_lista, OPCIONES["proyectos_arriba"])
        # La marca ✓ (el primero de cada grupo nace elegido sin avisar, así que se pone acá también)
        for radio in list(self.radios_tema.values()) + list(self.radios_lista.values()):
            radio.marca.set_visible(radio.get_active())

    @staticmethod
    def _marcar(radios, valor):
        """Deja elegido el que corresponde (sin volver a aplicarlo: el valor ya está puesto)."""
        radio = radios.get(valor)
        if radio and not radio.get_active():
            radio._sin_aplicar = True
            radio.set_active(True)
            radio._sin_aplicar = False

    # --- piezas ---
    def _pagina(self, clave, titulo):
        bajadas = {
            "apariencia": tr("Cómo se ve {nombre}. Los cambios se aplican al momento.", nombre=NOMBRE),
            "agentes": tr("Qué agente abre cada proyecto y con qué cuenta."),
            "terminales": tr("Qué pasa con tus terminales al cerrar y al volver a abrir {nombre}.", nombre=NOMBRE),
            "notas": tr("El Vault, las notas adhesivas y cómo te avisan."),
            "general": tr("Inicio, tus datos y las actualizaciones."),
            "atajos": tr("Para hacer todo sin soltar el teclado."),
        }
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, margin=28, margin_top=20, halign=Gtk.Align.CENTER)
        caja.set_size_request(640, -1)
        caja.clave = clave
        caja.pack_start(self._etiqueta(titulo, "titulo-pagina"), False, False, 0)
        caja.pack_start(self._etiqueta(bajadas[clave], "bajada-pagina", wrap=True), False, False, 0)
        return caja

    @staticmethod
    def _etiqueta(texto, clase=None, **kw):
        kw.setdefault("xalign", 0)
        lbl = Gtk.Label(label=texto, **kw)
        if kw.get("wrap"):
            lbl.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        if clase:
            lbl.get_style_context().add_class(clase)
        return lbl

    def _boton(self, texto, al_pulsar):
        b = Gtk.Button(label=texto, valign=Gtk.Align.CENTER)
        b.get_style_context().add_class("boton-ajuste")
        b.connect("clicked", lambda *_: al_pulsar())
        return b

    @staticmethod
    def _icono(nombre, tip, al_pulsar):
        b = Gtk.Button(image=Gtk.Image.new_from_icon_name(nombre, Gtk.IconSize.BUTTON), valign=Gtk.Align.CENTER)
        b.set_relief(Gtk.ReliefStyle.NONE)
        b.set_tooltip_text(tip)
        b.get_style_context().add_class("icono-ajuste")
        b.connect("clicked", lambda *_: al_pulsar())
        return b

    def _fila(self, titulo, sub=None, *controles, antes=None, sub_clase="sub-ajuste"):
        fila = Gtk.ListBoxRow(activatable=False, selectable=False)
        caja = Gtk.Box(spacing=12)
        if antes:
            caja.pack_start(antes, False, False, 0)
        textos = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
        textos.pack_start(self._etiqueta(titulo, "titulo-ajuste", wrap=True), False, False, 0)
        if sub:
            textos.pack_start(self._etiqueta(sub, sub_clase, wrap=True, max_width_chars=64), False, False, 0)
        caja.pack_start(textos, True, True, 0)
        for control in reversed(controles):
            control.set_valign(Gtk.Align.CENTER)
            caja.pack_end(control, False, False, 0)
        fila.add(caja)
        fila.texto = normal(f"{titulo} {sub or ''}")
        return fila

    def _fila_agregar(self, texto, al_pulsar):
        fila = Gtk.ListBoxRow(activatable=True, selectable=False)
        fila.add(self._etiqueta(f"＋  {texto}", "agregar", xalign=0.5))
        fila.al_pulsar = al_pulsar
        fila.texto = normal(texto)
        return fila

    def _grupo(self, pagina, titulo, filas=(), nota=None, control=None):
        """Un grupo con su título, una nota opcional y una lista de filas; devuelve (grupo, lista) para rehacerla."""
        g = Grupo(pagina.clave, titulo, nota or "")
        cabeza = Gtk.Box()
        cabeza.pack_start(self._etiqueta(titulo, "grupo-ajuste", valign=Gtk.Align.END), False, False, 0)
        if control:
            control.set_valign(Gtk.Align.END)
            control.set_margin_bottom(6)
            cabeza.pack_end(control, False, False, 0)
        pagina.pack_start(cabeza, False, False, 0)
        g.encabezado.append(cabeza)
        if nota:
            lbl = self._etiqueta(nota, "nota-grupo", wrap=True, max_width_chars=80)
            pagina.pack_start(lbl, False, False, 0)
            g.encabezado.append(lbl)
        lista = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        lista.get_style_context().add_class("lista-ajustes")
        lista.connect("row-activated", lambda _l, f: getattr(f, "al_pulsar", None) and f.al_pulsar())
        pagina.pack_start(lista, False, False, 0)
        g.lista = lista
        self._llenar(g, filas)
        self.grupos.append(g)
        return g

    @staticmethod
    def _llenar(g, filas):
        for f in g.lista.get_children():
            f.destroy()
        g.filas = []
        for f in filas:
            g.lista.add(f)
            g.filas.append((f, f.texto))
        g.lista.set_visible(bool(filas))
        g.lista.show_all()

    def _bloque(self, pagina, titulo, widget, texto, control=None):
        """Un grupo sin lista (las tarjetas de los temas): el buscador lo muestra u oculta entero."""
        g = self._grupo(pagina, titulo, control=control)
        g.lista.destroy()
        g.lista = None
        pagina.pack_start(widget, False, False, 0)
        g.filas = [(widget, normal(texto))]
        return g

    def _interruptor(self, clave):
        """Un interruptor para una de OPCIONES. Si la app no aplica el cambio (cancelaste la pregunta), vuelve."""
        s = Gtk.Switch(active=OPCIONES[clave])

        def cambiado(sw, _p):
            if sw.get_active() == OPCIONES[clave]:
                return
            self.app.poner_opcion(clave, sw.get_active())
            if sw.get_active() != OPCIONES[clave]:
                GLib.idle_add(lambda: sw.set_active(OPCIONES[clave]) and False)

        s.connect("notify::active", cambiado)
        self.interruptores[clave] = s
        return s

    def _tarjeta(self, grupo_radio, contenido, nombre, al_elegir):
        """Una tarjeta para elegir (un tema, una forma de la lista): un botón de radio sin el circulito."""
        radio = Gtk.RadioButton.new_from_widget(grupo_radio)
        radio.set_mode(False)
        radio.set_relief(Gtk.ReliefStyle.NONE)
        radio.get_style_context().add_class("tarjeta")
        radio._sin_aplicar = False
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        caja.pack_start(contenido, False, False, 0)
        pie = Gtk.Box(spacing=6)
        pie.pack_start(self._etiqueta(nombre), False, False, 0)
        marca = self._etiqueta("✓", "marca")
        marca.set_no_show_all(True)
        pie.pack_end(marca, False, False, 0)
        caja.pack_start(pie, False, False, 0)
        radio.add(caja)

        def cambiado(r):
            marca.set_visible(r.get_active())
            if r.get_active() and not r._sin_aplicar:
                al_elegir()

        radio.connect("toggled", cambiado)
        radio.marca = marca
        return radio

    # --- Apariencia ---
    def _apariencia(self, p):
        modo = Gtk.Box()
        modo.get_style_context().add_class("linked")
        primero = None
        for valor, texto, icono in (
            ("oscuro", tr("Oscuro"), "weather-clear-night-symbolic"),
            ("claro", tr("Claro"), "weather-clear-symbolic"),
        ):
            radio = Gtk.RadioButton.new_from_widget(primero)
            primero = primero or radio
            radio.set_mode(False)
            radio.add(Gtk.Box(spacing=6))
            radio.get_child().pack_start(Gtk.Image.new_from_icon_name(icono, Gtk.IconSize.BUTTON), False, False, 0)
            radio.get_child().pack_start(Gtk.Label(label=texto), False, False, 0)
            radio._sin_aplicar = False
            radio.set_active(MODO["actual"] == valor)
            radio.connect("toggled", lambda r, v=valor: r.get_active() and not r._sin_aplicar and self._poner_modo(v))
            modo.pack_start(radio, False, False, 0)
            self.radios_modo[valor] = radio
        modo.set_tooltip_text(tr("Cada tema tiene los dos. El botón de arriba, al lado del menú, también lo cambia."))
        grilla = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, column_spacing=10, row_spacing=10)
        grilla.set_min_children_per_line(3)
        grilla.set_max_children_per_line(3)
        primero = None
        claro = MODO["actual"] == "claro"
        for clave, datos in TEMAS.items():
            imagen = Gtk.Image()
            pb = miniatura(clave, claro) if clave in MINIATURAS else None
            if pb:
                imagen.set_from_pixbuf(pb)
            else:
                imagen.set_size_request(184, 100)
            self.imagenes_tema[clave] = imagen
            nombre = datos["nombre"] + (" · retro" if datos.get("retro") else "")
            radio = self._tarjeta(primero, imagen, nombre, lambda c=clave: self.app.aplicar_tema(c))
            primero = primero or radio
            radio.set_tooltip_text(tr("Tema {nombre}", nombre=datos["nombre"]))
            grilla.add(radio)
            self.radios_tema[clave] = radio
        nombres = " ".join(d["nombre"] for d in TEMAS.values())
        self._bloque(p, tr("Tema"), grilla, tr("tema temas retro modo oscuro claro {nombres}", nombres=nombres), control=modo)

        formas = Gtk.Box(spacing=10)
        primero = None
        for arriba, nombre in ((False, tr("Lista a la izquierda")), (True, tr("Arriba, con barra de íconos"))):
            radio = self._tarjeta(
                primero, self._esquema(arriba), nombre, lambda a=arriba: self.app.poner_opcion("proyectos_arriba", a)
            )
            primero = primero or radio
            formas.pack_start(radio, False, False, 0)
            self.radios_lista[arriba] = radio
        ordenar = self._boton(tr("Ordenar de la A a la Z"), self.app.ordenar_alfabeticamente)
        ordenar.set_tooltip_text(tr("Una sola vez: después los puedes seguir moviendo a mano."))
        self._bloque(
            p,
            tr("Lista de proyectos"),
            formas,
            tr("lista de proyectos izquierda arriba barra de iconos pestañas ordenar a la z alfabetico"),
            control=ordenar,
        )

    def _poner_modo(self, valor):
        if MODO["actual"] != valor:
            self.app.alternar_modo()

    def _esquema(self, arriba):
        """Un dibujito de la ventana con esa forma de la lista, en los colores del tema."""
        area = Gtk.DrawingArea()
        area.set_size_request(184, 100)

        def dibujar(w, cr):
            ctx = w.get_style_context()
            texto = ctx.get_color(ctx.get_state())
            # El color de acento: el violeta de Brisa, el del texto en los retro (casi todos son de un color) y el del
            # tema de GTK en Rústico
            hay, acento = ctx.lookup_color("theme_selected_bg_color")
            if TEMA["actual"] == "brisa":
                acento = Gdk.RGBA()
                acento.parse(tono("#a78bfa"))
            elif TEMAS[TEMA["actual"]].get("retro") or not hay:
                acento = texto
            ancho, alto = w.get_allocated_width(), w.get_allocated_height()

            def caja(x, y, a, h, color, alfa):
                cr.set_source_rgba(color.red, color.green, color.blue, alfa)
                cr.rectangle(x, y, a, h)
                cr.fill()

            caja(0, 0, ancho, alto, texto, 0.06)
            caja(0, 0, ancho, 11, texto, 0.12)
            if arriba:
                caja(0, 11, ancho, 15, texto, 0.09)
                for i in range(5):
                    caja(8 + i * 34, 16, 26, 5, acento if i == 1 else texto, 0.9 if i == 1 else 0.35)
                caja(42, 24, 26, 2, acento, 1)
                caja(0, 26, 15, alto - 26, texto, 0.09)
                for i in range(5):
                    caja(4, 32 + i * 11, 7, 6, texto, 0.35)
                x0, y0 = 19, 30
            else:
                caja(0, 11, 56, alto - 11, texto, 0.09)
                for i in range(6):
                    if i == 1:
                        caja(3, 15 + i * 13, 50, 11, acento, 0.25)
                    caja(7, 18 + i * 13, 8, 5, acento if i == 1 else texto, 0.9 if i == 1 else 0.35)
                    caja(18, 18 + i * 13, 30, 5, acento if i == 1 else texto, 0.9 if i == 1 else 0.35)
                x0, y0 = 60, 15
            caja(x0, y0, ancho - x0 - 4, alto - y0 - 4, texto, 0.1)
            for i in range(4):
                caja(x0 + 6, y0 + 7 + i * 9, 40 + (i * 23) % 50, 4, texto, 0.4 if i == 0 else 0.22)

        area.connect("draw", dibujar)
        return area

    # --- Agentes ---
    def _agentes(self, p):
        self.grupo_agentes = self._grupo(
            p,
            tr("Agente por defecto"),
            nota=tr(
                "El de los proyectos que no eligieron uno: cada proyecto puede tener el suyo en la flecha del botón del agente."
            ),
        )
        self.grupo_cuentas = self._grupo(
            p,
            tr("Cuentas"),
            nota=tr(
                "Una carpeta por cuenta (la del trabajo, la personal), cada una con su propio login. La primera "
                "vez que uses una, el agente te pide entrar."
            ),
        )
        self._grupo(
            p,
            tr("Uso"),
            [
                self._fila(
                    tr("Mostrar arriba el uso de tu plan"),
                    tr("La barrita de la sesión de Claude o de Codex, o lo que llevas hoy en Claude si usas una clave de API."),
                    self._interruptor("costo_hoy"),
                ),
                self._fila(
                    tr("Avisar cuando queda poco de tu plan"),
                    tr(
                        "Un aviso del escritorio al llegar al 80 % y al 95 % de la sesión o la semana, mientras se "
                        "muestre arriba."
                    ),
                    self._interruptor("avisar_plan"),
                ),
            ],
        )
        self.grupo_pedidos = self._grupo(
            p,
            tr("Pedidos guardados"),
            nota=tr(
                "Lo que les pides seguido. Aparecen en «Pedidos al agente», con clic derecho en un panel o en su "
                "menú ⋮. El interruptor los muestra u oculta."
            ),
        )
        self.llenar_agentes()
        self.llenar_cuentas()
        self.llenar_pedidos()

    def llenar_pedidos(self):
        filas = []
        for i, x in enumerate(pedidos.cargar()):
            s = Gtk.Switch(active=x["activo"])
            s.connect("notify::active", lambda sw, _p, i=i: self._activar_pedido(i, sw.get_active()))
            filas.append(self._fila(x["nombre"], " ".join(x["texto"].split()), s))
        filas.append(self._fila_agregar(tr("Agregar o editar pedidos"), self.editar_pedidos))
        self._llenar(self.grupo_pedidos, filas)

    @staticmethod
    def _activar_pedido(i, activo):
        lista = pedidos.cargar()
        if i < len(lista) and lista[i]["activo"] != activo:
            lista[i]["activo"] = activo
            pedidos.guardar(lista)

    def editar_pedidos(self):
        v = self.app.editar_pedidos()
        v.d.connect("destroy", lambda *_: self.win.get_mapped() and self.llenar_pedidos())
        return v

    def llenar_agentes(self):
        filas, primero = [], None
        self.radios_agente = {}
        for clave, a in AGENTES.items():
            glifo = self._etiqueta(a["glifo"], "glifo-agente")
            if ruta_agente(clave, refrescar=True):
                radio = Gtk.RadioButton.new_from_widget(primero)
                primero = primero or radio
                radio.set_active(AGENTE["defecto"] == clave)
                radio.connect("toggled", lambda r, c=clave: r.get_active() and self.app.poner_agente_defecto(c))
                self.radios_agente[clave] = radio
                fila = self._fila(a["largo"], tr("Instalado"), radio, antes=glifo, sub_clase="estado-ok")
            else:
                instalar = self._boton(tr("Cómo instalarlo"), lambda c=clave: self._instalar(c))
                fila = self._fila(a["largo"], tr("No está instalado"), instalar, antes=glifo)
            filas.append(fila)
        self._llenar(self.grupo_agentes, filas)
        if AGENTE["defecto"] in self.radios_agente:
            self.radios_agente[AGENTE["defecto"]].set_active(True)

    def _instalar(self, clave):
        self.app.ofrecer_instalar(clave)
        self.llenar_agentes()  # quizás lo instalaste mientras tanto

    def llenar_cuentas(self):
        filas = []
        for c in cuentas.cargar():
            a = AGENTES[c["agente"]]
            filas.append(
                self._fila(
                    c["nombre"],
                    f"{a['largo']} · {bonita(c['dir'])}",
                    self._icono("document-edit-symbolic", tr("Editar"), lambda c=c: self.editar_cuenta(c)),
                    self._icono("user-trash-symbolic", tr("Quitar"), lambda c=c: self.quitar_cuenta(c)),
                    antes=self._etiqueta(a["glifo"], "glifo-agente"),
                )
            )
        filas.append(self._fila_agregar(tr("Agregar una cuenta"), self.editar_cuenta))
        self._llenar(self.grupo_cuentas, filas)

    def editar_cuenta(self, cuenta=None):
        """Agregar una cuenta, o editar el nombre y la carpeta de una (el agente no cambia: sería otra cuenta)."""
        return DialogoCuenta(self, cuenta)

    def guardar_cuentas(self, lista):
        """Escribe cuentas.json y pone al día los botones de los agentes. False si no se pudo."""
        try:
            cuentas.guardar(lista)
        except (OSError, ValueError) as e:
            self.app.aviso(tr("No se pudieron guardar las cuentas"), str(e))
            return False
        for p in self.app.todos():
            p.nombrar_agente()
        self.app.uso_plan.cuentas_cambiadas()
        self.llenar_cuentas()
        return True

    def quitar_cuenta(self, cuenta):
        usan = [p for p in self.app.todos() if p.cuenta_propia == cuenta["id"]]
        agente = AGENTES[cuenta["agente"]]["largo"]
        detalle = tr(
            "La carpeta {dir} queda donde está, con tu login y tus conversaciones: solo deja de aparecer en {nombre}.",
            dir=bonita(cuenta["dir"]),
            nombre=NOMBRE,
        )
        if len(usan) == 1:
            detalle += tr(
                " El proyecto {nombre} la usa: vuelve a {agente} con su cuenta de siempre.", nombre=usan[0].nombre, agente=agente
            )
        elif usan:
            detalle += tr(
                " {proyectos} la usan: vuelven a {agente} con su cuenta de siempre.",
                proyectos=plural(len(usan), "proyecto"),
                agente=agente,
            )
        if not self.app.confirmar(tr("¿Quitar la cuenta «{nombre}»?", nombre=cuenta["nombre"]), detalle, tr("Quitar")):
            return
        for p in usan:
            p.cuenta_propia = None
        if self.guardar_cuentas([c for c in cuentas.cargar() if c["id"] != cuenta["id"]]) and usan:
            self.app._guardar_proyectos()
            self.app.sesion_cambiada()

    # --- Terminales ---
    def _terminales(self, p):
        self._grupo(
            p,
            tr("Al volver a abrir"),
            [
                self._fila(
                    tr("Guardar lo que muestra cada terminal"),
                    tr(
                        "Cada terminal vuelve con lo último que tenía. Se guarda solo para ti, pero si por la pantalla "
                        "pasó una clave o un token, queda guardado. Si lo apagas, se borra lo que ya estaba guardado."
                    ),
                    self._interruptor("guardar_pantallas"),
                ),
                self._fila(
                    tr("Volver a correr los comandos de los paneles"),
                    tr(
                        "Como npm run dev. Si lo apagas, muestran el comando y esperan a que pulses Enter: así nada "
                        "corre sin que lo veas."
                    ),
                    self._interruptor("correr_comandos"),
                ),
            ],
        )
        if ES_MAC:
            self._grupo(
                p,
                tr("Teclado"),
                [
                    self._fila(
                        tr("Option como Meta"),
                        tr(
                            "Para los atajos con Meta de emacs o del shell: Option+B manda Esc y B. Mientras está prendido, "
                            "en la terminal no puedes escribir acentos ni signos con Option."
                        ),
                        self._interruptor("option_meta"),
                    ),
                ],
            )
        self.grupo_comandos = self._grupo(
            p,
            tr("Comandos personalizados"),
            nota=tr(
                "Aparecen con clic derecho en la terminal y se escriben en ella, con Enter. El interruptor los "
                "muestra u oculta; con «/» en el nombre se agrupan en submenús."
            ),
        )
        self.llenar_comandos()

    def llenar_comandos(self):
        filas = []
        for i, c in enumerate(comandos.cargar()):
            s = Gtk.Switch(active=c["activo"])
            s.connect("notify::active", lambda sw, _p, i=i: self._activar_comando(i, sw.get_active()))
            fila = self._fila(c["nombre"], c["comando"], s, sub_clase="comando")
            filas.append(fila)
        filas.append(self._fila_agregar(tr("Agregar o editar comandos"), self.editar_comandos))
        self._llenar(self.grupo_comandos, filas)

    @staticmethod
    def _activar_comando(i, activo):
        lista = comandos.cargar()
        if i < len(lista) and lista[i]["activo"] != activo:
            lista[i]["activo"] = activo
            comandos.guardar(lista)

    def editar_comandos(self):
        """La ventana de siempre para editarlos (con Aceptar): al cerrarla, la lista de acá se pone al día."""
        v = self.app.editar_comandos()
        v.d.connect("destroy", lambda *_: self.win.get_mapped() and self.llenar_comandos())
        return v

    # --- Notas y recordatorios ---
    def _notas(self, p):
        self._grupo(
            p,
            tr("Notas"),
            [
                self._fila(
                    tr("Cargar las imágenes de internet"),
                    tr(
                        "Como en Obsidian. Si lo apagas, cada imagen queda como un enlace para verla: así el autor de la "
                        "nota no se entera de que la abriste."
                    ),
                    self._interruptor("imagenes_remotas"),
                )
            ],
        )
        self._grupo(
            p,
            tr("Recordatorios"),
            [
                self._fila(
                    tr("Sonido"), tr("Una campanita cuando llega un recordatorio."), self._interruptor("sonido_recordatorios")
                ),
                self._fila(
                    tr("Zumbido"),
                    tr("Tiembla la ventana, o su ícono si estás en otra cosa."),
                    self._interruptor("zumbido_recordatorios"),
                ),
                self._fila(
                    tr("Probar un recordatorio"),
                    tr("Llega uno de ejemplo, con el sonido y el zumbido como los tengas."),
                    self._boton(tr("Probar en {prueba_seg} s", prueba_seg=PRUEBA_SEG), self.app.adhesivas.probar),
                ),
            ],
        )

    # --- General ---
    def _general(self, p):
        self.idioma = Gtk.ComboBoxText(valign=Gtk.Align.CENTER)
        self.idioma.append("sistema", tr("El del sistema"))
        for clave, nombre in idioma.IDIOMAS.items():
            self.idioma.append(clave, nombre)
        self.idioma.set_active_id(idioma.elegido() or "sistema")
        self.idioma.connect("changed", self._elegir_idioma)
        sub = tr("Los textos de {nombre}. Cambia al reiniciar.", nombre=NOMBRE)
        self._grupo(p, tr("Idioma"), [self._fila(tr("Idioma de {nombre}", nombre=NOMBRE), sub, self.idioma)])
        inicio = Gtk.Switch(active=AUTOSTART.exists())
        inicio.connect("notify::active", lambda s, _p: self.app._autoarranque(s.get_active()))
        self.interruptores["autoarranque"] = inicio
        self._grupo(p, tr("Inicio"), [self._fila(tr("Abrir {nombre} al iniciar sesión", nombre=NOMBRE), None, inicio)])
        self._grupo(
            p,
            tr("Tus datos"),
            [
                self._fila(
                    tr("Carpeta de datos"),
                    tr("{dir} · tus proyectos, sesiones, comandos y cuentas", dir=bonita(DIR)),
                    self._boton(
                        tr("Abrir"), lambda: Gtk.show_uri_on_window(self.win, DIR.as_uri(), Gtk.get_current_event_time())
                    ),
                )
            ],
        )
        if avisos_mac.programa():
            self.grupo_avisos = self._grupo(p, tr("Avisos del escritorio"), [self._fila_avisos(None)])
            self.app.permiso_avisos.mirar(self._llenar_avisos)
        canal = (
            tr("Beta: te llega cada cambio nuevo de develop, para probarlo antes que nadie.")
            if BETA
            else tr("Te llegan las versiones publicadas.")
        )
        if gestor.INSTALADO:
            nombre, comando = gestor.INSTALADO.nombre, gestor.INSTALADO.comando
            canal = tr("La instalaste con {nombre}, que ", nombre=nombre)
            canal += (
                tr("la actualiza: {comando}. Zonda te avisa cuando hay una nueva.", comando=comando)
                if comando
                else tr("la actualiza solo.")
            )
        self._grupo(
            p,
            tr("Actualizaciones"),
            [
                self._fila(
                    f"{NOMBRE} {zonda.VERSION_VISIBLE}",
                    canal,
                    self._boton(tr("Buscar ahora"), lambda: self.app.actualizaciones.buscar(a_mano=True)),
                )
            ],
        )

    def _elegir_idioma(self, combo):
        """Lo guarda, y si lo que se ve va a cambiar ofrece reiniciar: los textos se arman al arrancar."""
        cual = combo.get_active_id()
        try:
            idioma.elegir(None if cual == "sistema" else cual)
        except OSError as e:
            self.app.aviso(tr("No se pudo guardar el idioma"), str(e))
            return
        if idioma.proximo() != idioma.ACTUAL:
            self.app.actualizaciones.reiniciar()

    def _fila_avisos(self, estado):
        """En Mac: si macOS deja pasar los avisos de Zonda (None: todavía no se sabe), y adónde ir para cambiarlo."""
        sin_permiso = tr("llegan con el ícono del Editor de Scripts y, al tocarlos, no te traen a Zonda.")
        dice = {
            avisos_mac.SIN_PEDIR: tr("macOS todavía no te preguntó. Mientras tanto, {sin_permiso}", sin_permiso=sin_permiso),
            avisos_mac.SIN_PERMISO: tr(
                "Falta permitirlos en los Ajustes de macOS. Mientras tanto, {sin_permiso}", sin_permiso=sin_permiso
            ),
            avisos_mac.PERMITIDO: tr("Permitidos: al tocar uno, vas al proyecto que te avisó."),
            avisos_mac.APAGADO: tr("Los apagaste: no llega ninguno. Se permiten en los Ajustes de macOS."),
        }.get(estado, tr("Se permiten y se apagan en los Ajustes de macOS."))
        if estado == avisos_mac.SIN_PEDIR:
            boton = self._boton(tr("Pedir permiso"), self._pedir_avisos)
        else:
            boton = self._boton(tr("Abrir los Ajustes de macOS"), avisos_mac.abrir_ajustes)
        return self._fila(tr("Avisos de {nombre}", nombre=NOMBRE), dice, boton)

    def _llenar_avisos(self, estado):
        if estado and self.win.get_mapped():
            self._llenar(self.grupo_avisos, [self._fila_avisos(estado)])

    def _pedir_avisos(self):
        self.cerrar()  # la explicación queda en una barra de la ventana de atrás
        self.app.permiso_avisos.pedir()

    # --- Atajos ---
    def _atajos(self, p):
        for titulo, atajos in ATAJOS:
            filas = []
            for atajo, que in atajos + (ATAJOS_SOLO_MAC.get(titulo, ()) if ES_MAC else ()):
                fila = self._fila(que, None, self._etiqueta(teclas(atajo), "teclas"))
                fila.texto = normal(f"{que} {teclas(atajo)}")
                filas.append(fila)
            self._grupo(p, titulo, filas)

    # --- buscar ---
    def buscar(self, texto):
        """Deja a la vista solo los ajustes que tienen ese texto, y en el costado solo las secciones con alguno."""
        q = normal(texto.strip())
        con = set()
        nombres = {f.clave: f.nombre for f in self.lista.get_children()}
        for g in self.grupos:
            entero = not q or q in g.texto or q in nombres[g.seccion]
            visibles = 0
            for widget, texto_fila in g.filas:
                ver = entero or q in texto_fila
                widget.set_visible(ver)
                visibles += ver
            for widget in g.encabezado + ([g.lista] if g.lista else []):
                widget.set_visible(visibles > 0)
            if visibles:
                con.add(g.seccion)
        for f in self.lista.get_children():
            f.set_visible(not q or f.clave in con)
        if not q:
            self.ir(self.seccion() or "apariencia")
            self.pila.set_visible_child_name(self.seccion() or "apariencia")
        elif not con:
            self.lista.unselect_all()
            self.pila.set_visible_child_name("nada")
        elif self.seccion() not in con:
            self.ir(next(c for c, _n, _i in SECCIONES if c in con))
        else:
            self.pila.set_visible_child_name(self.seccion())
        return sorted(con)


class DialogoCuenta:
    """Agregar o editar una cuenta: nombre, agente y carpeta. Con «Guardar» se escribe cuentas.json."""

    def __init__(self, ajustes, cuenta=None):
        self.ajustes, self.cuenta = ajustes, cuenta
        titulo = tr("Editar la cuenta") if cuenta else tr("Agregar una cuenta")
        d = self.d = Gtk.Dialog(title=titulo, transient_for=ajustes.win, modal=True, destroy_with_parent=True)
        d.set_default_size(520, -1)
        caja = d.get_content_area()
        caja.set_spacing(10)
        caja.set_border_width(16)
        ayuda = Gtk.Label(
            label=tr(
                "Cada cuenta guarda su login, sus ajustes y sus conversaciones en su carpeta. Si la carpeta no "
                "existe, {nombre} la crea la primera vez que uses la cuenta.",
                nombre=NOMBRE,
            ),
            wrap=True,
            xalign=0,
            max_width_chars=60,
        )
        ayuda.get_style_context().add_class("info-git")
        caja.pack_start(ayuda, False, False, 0)
        grilla = Gtk.Grid(column_spacing=10, row_spacing=8)
        self.nombre = Gtk.Entry(hexpand=True, activates_default=True, placeholder_text="Claude - Personal")
        self.agente = Gtk.ComboBoxText()
        for clave in cuentas.VARIABLES:  # los que pueden tener otra carpeta (OpenCode no)
            self.agente.append(clave, AGENTES[clave]["largo"])
        self.agente.set_active_id(cuenta["agente"] if cuenta else "claude")
        if cuenta:
            self.agente.set_sensitive(False)
            self.agente.set_tooltip_text(tr("Para usar otro agente, agrega otra cuenta."))
        self.carpeta = Gtk.Entry(hexpand=True, activates_default=True)
        elegir = Gtk.Button(label=tr("Elegir…"))
        elegir.connect("clicked", lambda *_: self._elegir_carpeta())
        fila_carpeta = Gtk.Box(spacing=6)
        fila_carpeta.pack_start(self.carpeta, True, True, 0)
        fila_carpeta.pack_start(elegir, False, False, 0)
        for i, (texto, widget) in enumerate(
            ((tr("Nombre"), self.nombre), (tr("Agente"), self.agente), (tr("Carpeta"), fila_carpeta))
        ):
            grilla.attach(Gtk.Label(label=texto, xalign=1), 0, i, 1, 1)
            grilla.attach(widget, 1, i, 1, 1)
        caja.pack_start(grilla, False, False, 0)
        self.error = Gtk.Label(xalign=0, wrap=True, max_width_chars=60)
        self.error.get_style_context().add_class("error-ajuste")
        self.error.set_no_show_all(True)
        caja.pack_start(self.error, False, False, 0)
        # La carpeta se sugiere sola a partir del nombre, hasta que la escribas tú
        self._a_mano = bool(cuenta)
        if cuenta:
            self.nombre.set_text(cuenta["nombre"])
            self.carpeta.set_text(bonita(cuenta["dir"]))
        else:
            self._sugerir()
        self.nombre.connect("changed", lambda *_: self._sugerir())
        self.agente.connect("changed", lambda *_: self._sugerir())
        self.carpeta.connect("changed", lambda *_: self._carpeta_editada())
        d.add_button(tr("Cancelar"), Gtk.ResponseType.CANCEL)
        d.add_button(tr("Guardar"), Gtk.ResponseType.OK).get_style_context().add_class("suggested-action")
        d.set_default_response(Gtk.ResponseType.OK)
        d.connect("response", self._respuesta)
        d.show_all()

    def _sugerir(self):
        if not self._a_mano:
            self._sugiriendo = True
            self.carpeta.set_text(cuentas.carpeta_sugerida(self.agente.get_active_id(), self.nombre.get_text()))
            self._sugiriendo = False

    def _carpeta_editada(self):
        if not getattr(self, "_sugiriendo", False):
            self._a_mano = True

    def _elegir_carpeta(self):
        # Las de los agentes son ocultas y están en tu carpeta personal (~/.claude-personal)
        if ruta := elegir_carpeta(tr("Elegir la carpeta de la cuenta"), self.d, HOME, ocultas=True):
            self.carpeta.set_text(bonita(ruta))

    def guardar(self):
        """Valida y escribe. True si quedó guardada; si no, muestra qué falta y no cierra."""
        lista = cuentas.cargar()
        ident = self.cuenta["id"] if self.cuenta else None
        nombre, agente, carpeta = self.nombre.get_text().strip(), self.agente.get_active_id(), self.carpeta.get_text().strip()
        problema = cuentas.problema(nombre, agente, carpeta, lista, ident)
        if problema:
            self.error.set_text(problema)
            self.error.show()
            return False
        nueva = cuentas.armar(nombre, agente, carpeta, ident or cuentas.nuevo_id(nombre, {c["id"] for c in lista}))
        if ident:
            lista = [nueva if c["id"] == ident else c for c in lista]
        else:
            lista.append(nueva)
        return self.ajustes.guardar_cuentas(lista)

    def _respuesta(self, d, respuesta):
        if respuesta == Gtk.ResponseType.OK and not self.guardar():
            return
        d.destroy()
