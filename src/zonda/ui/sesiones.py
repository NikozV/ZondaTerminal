"""La barra de abajo: a la derecha, la sesión abierta (un clic abre el menú para cambiar, crear, renombrar o borrar)
y, a su izquierda, las otras sesiones donde algo te espera («Personal ● 1»: un clic te lleva)."""

from zonda import sesiones
from zonda.textos import plural
from zonda.ui.gtk import GLib, Gtk, Pango


class BarraSesiones:
    def __init__(self, app):
        self.app = app
        self.mostrado = None  # lo último que se dibujó, para no rehacer la barra cada segundo si nada cambió
        self.caja = Gtk.Box(spacing=4)
        self.caja.get_style_context().add_class("barra-sesiones")
        self.otras = Gtk.Box(spacing=2)
        self.boton = Gtk.Button(relief=Gtk.ReliefStyle.NONE)
        self.boton.get_style_context().add_class("boton-sesion")
        contenido = Gtk.Box(spacing=5)
        contenido.pack_start(Gtk.Image.new_from_icon_name("view-grid-symbolic", Gtk.IconSize.MENU), False, False, 0)
        self.etiqueta = Gtk.Label(ellipsize=Pango.EllipsizeMode.END, max_width_chars=24)
        contenido.pack_start(self.etiqueta, False, False, 0)
        contenido.pack_start(Gtk.Image.new_from_icon_name("pan-up-symbolic", Gtk.IconSize.MENU), False, False, 0)
        self.boton.add(contenido)
        self.boton.connect("clicked", lambda *_: self.abrir_menu())
        self.caja.pack_end(self.boton, False, False, 0)
        self.caja.pack_end(self.otras, False, False, 0)

    def pendientes(self):
        estados = ((self.app.sesion_de(p), p.clave, p.estado()[0]) for p in self.app.todos())
        return sesiones.pendientes(estados, self.app.sesion_actual)

    def actualizar(self):
        """Rehace la barra si cambió algo: la sesión abierta, sus nombres o lo que te espera en las otras."""
        pendientes = self.pendientes()
        ahora = (self.app.sesion_actual, tuple(self.app.sesiones), tuple((s, tuple(v)) for s, v in pendientes.items()))
        if ahora == self.mostrado:
            return
        self.mostrado = ahora
        self.etiqueta.set_text(self.app.sesion_actual)
        self.boton.set_tooltip_text(
            f"Sesión «{self.app.sesion_actual}»: cada sesión tiene sus proyectos. "
            "Clic para cambiar de sesión, crear otra o renombrarla (Ctrl+Shift+S pasa a la siguiente)."
        )
        for hijo in self.otras.get_children():
            hijo.destroy()
        for nombre in self.app.sesiones:  # en el orden de las sesiones
            lista = pendientes.get(nombre)
            if not lista:
                continue
            aviso = Gtk.Button(relief=Gtk.ReliefStyle.NONE, label=f"{nombre} ● {len(lista)}")
            permiso = any(e == "atencion" for _p, e in lista)
            # En la etiqueta y no en el botón: algunos temas pintan las letras de los botones
            aviso.get_child().get_style_context().add_class("estado-atencion" if permiso else "estado-listo")
            aviso.set_tooltip_text(f"En «{nombre}»: {sesiones.describir(lista)}. Clic para ir.")
            aviso.connect("clicked", lambda _b, n=nombre: self.app.cambiar_sesion(n))
            self.otras.pack_start(aviso, False, False, 0)
        self.otras.show_all()

    def abrir_menu(self):
        """El globo de la sesión: las sesiones (la abierta marcada) y crear, renombrar o borrar. Un globo y no un menú:
        se dibuja dentro de la ventana, como el de «Hoy US$»."""
        app = self.app
        pop = Gtk.Popover(relative_to=self.boton, position=Gtk.PositionType.TOP)
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin=8)
        pendientes = self.pendientes()

        def opcion(texto, fn, activo=True, **extra):
            b = Gtk.ModelButton(text=texto, **extra)
            b.set_sensitive(activo)
            # Primero se cierra el globo y después se hace lo pedido (que puede abrir un diálogo)
            b.connect("clicked", lambda *_: (pop.popdown(), GLib.idle_add(lambda: fn() and False)))
            caja.pack_start(b, False, False, 0)
            return b

        for nombre in app.sesiones:
            cantidad = sum(1 for p in app.proyectos if p.sesion == nombre)
            texto = f"{nombre}   ·   {plural(cantidad, 'proyecto')}"
            if pendientes.get(nombre):
                texto += f"   ● {len(pendientes[nombre])}"
            opcion(texto, lambda n=nombre: app.cambiar_sesion(n), role=Gtk.ButtonRole.RADIO, active=nombre == app.sesion_actual)
        caja.pack_start(Gtk.Separator(margin_top=4, margin_bottom=4), False, False, 0)
        actual = app.sesion_actual
        opcion("Nueva sesión…", app.dialogo_sesion)
        opcion(f"Renombrar «{actual}»…", lambda: app.dialogo_sesion(renombrar=actual))
        opcion(f"Borrar «{actual}»…", lambda: app.borrar_sesion(actual), len(app.sesiones) > 1)
        pop.add(caja)
        caja.show_all()
        pop.popup()
        self.globo = pop
        return pop
