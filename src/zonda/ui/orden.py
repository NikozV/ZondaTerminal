"""El mouse en la lista de proyectos: el menú del clic derecho y arrastrar un proyecto (o una tarea) para cambiarlo de
lugar.

Todo se escucha en la lista y no en cada fila: en GTK 3 un Gtk.ListBoxRow no tiene ventana propia, así que los clics
le llegan a la lista, y un manejador (o un arrastre) puesto en la fila no corre nunca."""

import logging

from zonda.ui.gtk import Gdk, GLib, Gtk, cairo
from zonda.ui.tema import OBJETIVO_ARRASTRE

log = logging.getLogger(__name__)

BORDE = 32  # a esta distancia del borde de arriba o de abajo, la lista se desplaza sola mientras arrastras
COSTADO = 18  # lo que separa del puntero a la fila que arrastras
PASO = 9  # cuánto se desplaza cada vez (cada 20 ms)


class OrdenConMouse:
    def __init__(self, app, zona, desplazable):
        """zona: lo que se desplaza (la lista y, debajo, «Agregar proyecto»): ahí también se puede soltar, y va al final."""
        self.app, self.lista, self.desplazable = app, app.lista, desplazable
        self.presionado = None  # el proyecto donde apretaste el botón: es el que se arrastra
        self.arrastrado = None
        self.marcada = None  # la fila con la línea de dónde va a caer
        self.reloj, self.sentido, self.altura = 0, 0, 0  # el desplazamiento solo, mientras arrastras junto a un borde
        self.lista.connect("button-press-event", self._al_apretar)
        self.lista.drag_source_set(Gdk.ModifierType.BUTTON1_MASK, [OBJETIVO_ARRASTRE], Gdk.DragAction.MOVE)
        self.lista.connect("drag-begin", self._al_empezar)
        self.lista.connect("drag-data-get", self._al_pedir_datos)
        self.lista.connect("drag-end", self._al_terminar)
        # Sin DestDefaults.MOTION: si ahí no se puede soltar (una tarea fuera de su proyecto), el puntero lo dice
        zona.drag_dest_set(Gtk.DestDefaults.DROP, [OBJETIVO_ARRASTRE], Gdk.DragAction.MOVE)
        zona.connect("drag-motion", self._al_pasar)
        zona.connect("drag-leave", lambda *_: self._dejar_de_marcar())
        zona.connect("drag-data-received", lambda _z, _c, _x, y, *_: self.arrastrado and self.soltar(self.arrastrado, y))

    # --- clics ---
    def _al_apretar(self, lista, ev):
        quien = Gtk.get_event_widget(ev)
        # Sobre algo con ventana propia (el punto de color), las coordenadas son las suyas y no las de la lista
        fila = lista.get_row_at_y(int(ev.y)) if quien in (None, lista) else quien.get_ancestor(Gtk.ListBoxRow)
        self.presionado = fila.proyecto if fila else None
        if self.presionado and ev.type == Gdk.EventType.BUTTON_PRESS and ev.button == Gdk.BUTTON_SECONDARY:
            self.presionado.mostrar_menu(ev)
            return True
        return False

    # --- arrastrar ---
    def _al_empezar(self, _lista, contexto):
        p = self.arrastrado = self.presionado
        if not p:
            Gtk.drag_cancel(contexto)
            return
        try:  # la fila va al costado del puntero: encima taparía los nombres y la línea de dónde va a caer
            a = p.fila.get_allocation()
            superficie = cairo.ImageSurface(cairo.FORMAT_ARGB32, max(1, a.width), max(1, a.height))
            cr = cairo.Context(superficie)
            cr.push_group()
            Gtk.render_background(self.lista.get_style_context(), cr, 0, 0, a.width, a.height)  # la fila sola no tiene fondo
            p.fila.draw(cr)
            cr.pop_group_to_source()
            cr.paint_with_alpha(0.85)
            superficie.set_device_offset(COSTADO, -a.height / 2)
            Gtk.drag_set_icon_surface(contexto, superficie)
        except Exception:  # sin dibujo propio: GTK usa el ícono de arrastre por defecto
            log.debug("no pude dibujar la fila arrastrada", exc_info=True)
        p.fila.get_style_context().add_class("arrastrando")

    def _al_pedir_datos(self, _lista, _contexto, datos, _info, _tiempo):
        datos.set(datos.get_target(), 8, self.arrastrado.clave.encode() if self.arrastrado else b"")

    def _al_terminar(self, *_):
        if self.arrastrado:
            self.arrastrado.fila.get_style_context().remove_class("arrastrando")
        self.arrastrado = None
        self._dejar_de_marcar()

    def _al_pasar(self, _zona, contexto, _x, y, tiempo):
        lugar = self._marcar(y)
        Gdk.drag_status(contexto, Gdk.DragAction.MOVE if lugar else Gdk.DragAction(0), tiempo)
        ajuste = self.desplazable.get_vadjustment()
        self.altura = y - ajuste.get_value()
        self.sentido = -1 if self.altura < BORDE else 1 if self.altura > ajuste.get_page_size() - BORDE else 0
        if self.sentido and not self.reloj:
            self.reloj = GLib.timeout_add(20, self._desplazar)
        return True

    def _desplazar(self):
        ajuste = self.desplazable.get_vadjustment()
        antes = ajuste.get_value()
        if self.sentido and self.arrastrado:
            ajuste.set_value(antes + self.sentido * PASO)
        if ajuste.get_value() == antes:  # llegó al final, o te alejaste del borde
            self.reloj = 0
            return False
        self._marcar(self.altura + ajuste.get_value())  # con el puntero quieto no hay otro aviso
        return True

    def _marcar(self, y):
        """Pone la línea donde caería lo que arrastras. Devuelve el lugar, o None si ahí no se puede (o ya está ahí)."""
        lugar = self.lugar(self.arrastrado, y) if self.arrastrado else None
        fila, clase = lugar[2:] if lugar else (None, None)
        if self.marcada != (fila, clase):
            self._borrar_linea()
            if fila:
                fila.get_style_context().add_class(clase)
                self.marcada = (fila, clase)
        return lugar

    def _borrar_linea(self):
        if self.marcada:
            self.marcada[0].get_style_context().remove_class(self.marcada[1])
        self.marcada = None

    def _dejar_de_marcar(self):
        self._borrar_linea()
        self.sentido = 0
        if self.reloj:
            GLib.source_remove(self.reloj)
            self.reloj = 0

    # --- dónde cae ---
    def lugar(self, origen, y):
        """Dónde quedaría `origen` si lo sueltas a esa altura de la lista: (la lista que lo tiene, su índice, la fila
        junto a la que va la línea, la clase que la dibuja). None si ahí no puede ir o no cambiaría nada."""
        visibles = self.app.visibles()
        if origen not in visibles:  # se fue mientras lo arrastrabas (p. ej. con `zt quitar`)
            return None
        fila = self.lista.get_row_at_y(int(y))
        if fila:
            a = fila.get_allocation()
            destino, antes = fila.proyecto, y < a.y + a.height / 2  # mitad de arriba: va antes; de abajo: después
        else:  # debajo de la última
            destino, antes = visibles[-1], False
        if origen.padre:  # una tarea solo se reordena dentro de su proyecto (vive en su repositorio)
            hermanos = origen.padre.tareas
            if destino is origen.padre:
                indice, junto, antes = 0, destino, False
            elif destino.padre is origen.padre:
                indice, junto = hermanos.index(destino) + (0 if antes else 1), destino
            else:
                return None
        else:
            hermanos = self.app.proyectos
            grupo = destino.padre or destino  # sobre una tarea cuenta como su proyecto: va después de todas
            antes = antes and destino is grupo
            indice = hermanos.index(grupo) + (0 if antes else 1)
            junto = grupo if antes else [grupo, *grupo.tareas][-1]
        # Entre los proyectos puede haber de otras sesiones, que no se ven: cambia solo si cambia el orden a la vista
        despues = list(hermanos)
        self.app.mover_en(despues, origen, indice)
        if [p for p in despues if p.sesion == origen.sesion] == [p for p in hermanos if p.sesion == origen.sesion]:
            return None
        return hermanos, indice, junto.fila, "soltar-antes" if antes else "soltar-despues"

    def soltar(self, origen, y):
        """Mueve el proyecto (o la tarea) al lugar donde lo soltaste."""
        lugar = self.lugar(origen, y)
        if not lugar:
            return False
        self.app.mover_en(lugar[0], origen, lugar[1])
        self.app.orden_cambiado()
        return True
