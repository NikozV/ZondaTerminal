"""La bandeja de agentes, en la barra de arriba (Ctrl+Shift+J): qué hace cada agente de todas las sesiones, quién terminó y
quién pide permiso, y hace cuánto. Un clic lleva a su panel. El número del botón es cuántos te esperan."""

import time

from zonda import bandeja, cuentas
from zonda.agentes import AGENTES
from zonda.idioma import tr
from zonda.plataforma import teclas
from zonda.textos import plural
from zonda.ui.gtk import Gtk, Pango

CLASES = {"permiso": "estado-atencion", "termino": "estado-listo", "trabajando": "estado-trabajando"}


class BandejaAgentes:
    def __init__(self, app):
        self.app = app
        self.mostrado = None  # lo que dibuja la lista: si no cambia, solo se ponen al día los minutos
        self.boton = Gtk.MenuButton(no_show_all=True)  # aparece recién cuando un agente hace algo
        caja = Gtk.Box(spacing=6)
        campana = Gtk.Image.new_from_icon_name("preferences-system-notifications-symbolic", Gtk.IconSize.BUTTON)
        caja.pack_start(campana, False, False, 0)
        self.cuantos = Gtk.Label()
        caja.pack_start(self.cuantos, False, False, 0)
        caja.show_all()
        self.cuantos.hide()
        self.boton.add(caja)
        self.pop = Gtk.Popover(relative_to=self.boton)
        self.lista = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.lista.connect("row-activated", lambda _l, fila: self.ir(fila.panel))
        self.lista.set_header_func(self._titulo)
        scroll = Gtk.ScrolledWindow(
            hscrollbar_policy=Gtk.PolicyType.NEVER, max_content_height=460, propagate_natural_height=True, margin=6
        )
        self.lista.set_size_request(360, -1)
        scroll.add(self.lista)
        scroll.show_all()
        self.pop.add(scroll)
        self.boton.set_popover(self.pop)
        self.pop.connect("show", lambda *_: self.actualizar())
        self.actualizar()

    def agentes(self):
        salen = []
        for p in self.app.todos():
            for panel in p.paneles:
                grupo = bandeja.grupo_de(panel.estado, panel.por_ver) if panel.tipo == "agente" else None
                if grupo:
                    salen.append(bandeja.Agente(grupo, panel.desde, panel))
        return bandeja.ordenar(salen)

    def actualizar(self):
        """Barato si nada cambió: lo llama el reloj de cada segundo."""
        agentes = self.agentes()
        n = bandeja.te_esperan(agentes)
        self.boton.set_visible(bool(agentes))
        self.cuantos.set_visible(n > 0)
        if self.cuantos.get_text() != str(n):
            self.cuantos.set_text(str(n))
            ayuda = plural(n, "agente te espera", "agentes te esperan") if n else tr("Tus agentes: qué hace cada uno")
            self.boton.set_tooltip_text(teclas(f"{ayuda} (Ctrl+Shift+J)"))
        ctx = self.cuantos.get_style_context()
        permiso = any(a.grupo == "permiso" for a in agentes)
        (ctx.add_class if permiso else ctx.remove_class)("estado-atencion")
        (ctx.remove_class if permiso else ctx.add_class)("estado-listo")
        if not agentes:
            self.pop.popdown()
        if not self.pop.get_visible():
            return
        varias = len(self.app.sesiones) > 1
        ahora = [(a.grupo, a.panel, self._donde(a.panel, varias), a.panel.mensaje) for a in agentes]
        if ahora != self.mostrado:
            self.mostrado = ahora
            for fila in self.lista.get_children():
                fila.destroy()
            for a, (_, _, donde, mensaje) in zip(agentes, ahora, strict=True):
                self.lista.add(self._fila(a, donde, mensaje))
            self.lista.show_all()
        for fila, a in zip(self.lista.get_children(), agentes, strict=True):
            texto = bandeja.describir(a.grupo, time.time() - a.desde)
            if fila.cuando.get_text() != texto:
                fila.cuando.set_text(texto)

    def _donde(self, panel, varias):
        p = panel.proyecto
        return p.clave + (f"  ·  {self.app.sesion_de(p)}" if varias else "")

    def _fila(self, a, donde, mensaje):
        fila = Gtk.ListBoxRow()
        fila.panel, fila.grupo = a.panel, a.grupo
        caja = Gtk.Box(spacing=10, margin=6, margin_start=8, margin_end=8)
        glifo = Gtk.Label(label=AGENTES[a.panel.agente]["glifo"], width_chars=2)
        textos = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        titulo = Gtk.Label(label=donde, xalign=0, ellipsize=Pango.EllipsizeMode.MIDDLE)
        quien = Gtk.Box(spacing=6)
        nombre = cuentas.nombre(a.panel.cuenta, agente=a.panel.agente) or AGENTES[a.panel.agente]["nombre"]
        lbl = Gtk.Label(label=nombre, xalign=0, ellipsize=Pango.EllipsizeMode.END)
        lbl.get_style_context().add_class("dim-label")
        fila.cuando = Gtk.Label(xalign=0)
        fila.cuando.get_style_context().add_class(CLASES.get(a.grupo, "dim-label"))
        quien.pack_start(lbl, False, True, 0)
        quien.pack_start(fila.cuando, False, False, 0)
        textos.pack_start(titulo, False, False, 0)
        textos.pack_start(quien, False, False, 0)
        if a.grupo == "permiso" and mensaje:
            que = Gtk.Label(label=mensaje, xalign=0, ellipsize=Pango.EllipsizeMode.END, max_width_chars=48)
            que.get_style_context().add_class("dim-label")
            que.set_tooltip_text(mensaje)
            textos.pack_start(que, False, False, 0)
        caja.pack_start(glifo, False, False, 0)
        caja.pack_start(textos, True, True, 0)
        fila.add(caja)
        return fila

    @staticmethod
    def _titulo(fila, anterior):
        if anterior and anterior.grupo == fila.grupo:
            return fila.set_header(None)
        lbl = Gtk.Label(xalign=0, margin=8, margin_bottom=2)
        lbl.set_markup(f"<small><b>{bandeja.TITULOS[fila.grupo]}</b></small>")
        lbl.get_style_context().add_class("dim-label")
        lbl.show()
        return fila.set_header(lbl)

    def alternar(self):
        """Ctrl+Shift+J: la abre con el primero elegido (Enter va a su panel), o la cierra."""
        if self.pop.get_visible():
            self.pop.popdown()
        elif self.agentes():
            self.actualizar()
            self.pop.popup()
            if filas := self.lista.get_children():
                filas[0].grab_focus()

    def ir(self, panel):
        self.pop.popdown()
        if panel in panel.proyecto.paneles:  # pudo cerrarse mientras mirabas la lista
            self.app.ir_al_panel(panel)
