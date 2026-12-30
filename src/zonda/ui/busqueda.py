"""Buscar en el proyecto (Ctrl+Shift+G): un texto en todos sus archivos, y con un clic se abre en el visor, en esa línea.

Busca mientras escribes, en un hilo: los resultados van llegando, y si sigues escribiendo o la cierras, lo que estaba en
curso se cancela. Al volver a abrirla en el mismo proyecto está como la dejaste, para seguir con el resultado que sigue.
"""

import html
import os
import threading
import time

from zonda.archivos import nombre_visible
from zonda.busqueda import TOPE, Busqueda
from zonda.idioma import tr
from zonda.textos import plural
from zonda.ui.gtk import Gdk, GLib, Gtk, Pango

TEXTO, RUTA, LINEA = range(3)


class VentanaBusqueda:
    def __init__(self, app):
        self.app, self.p = app, None
        self.en_curso = None  # la Busqueda que corre en el hilo
        self.t_buscar = None
        self.archivos = {}  # ruta → [su fila, cuántas coincidencias]
        self.total = 0

        self.win = Gtk.Window(title=tr("Buscar en el proyecto"), transient_for=app.win, modal=True, destroy_with_parent=True)
        self.win.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.win.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        self.win.set_default_size(820, 560)
        cabecera = Gtk.HeaderBar(show_close_button=True)
        self.entrada = Gtk.SearchEntry(placeholder_text=tr("Un texto en los archivos del proyecto"), width_chars=44)
        self.b_mayusculas = Gtk.ToggleButton(label="Aa", tooltip_text=tr("Distinguir mayúsculas de minúsculas"))
        self.b_expresion = Gtk.ToggleButton(label=".*", tooltip_text=tr("Expresión regular"))
        caja = Gtk.Box()
        caja.get_style_context().add_class("linked")
        for w in (self.entrada, self.b_mayusculas, self.b_expresion):
            caja.pack_start(w, w is self.entrada, True, 0)
        cabecera.set_custom_title(caja)
        self.win.set_titlebar(cabecera)

        self.modelo = Gtk.TreeStore(str, object, int)  # la ruta, como objeto: puede no ser UTF-8
        self.arbol = Gtk.TreeView(
            model=self.modelo, headers_visible=False, enable_search=False, activate_on_single_click=True, level_indentation=4
        )
        columna = Gtk.TreeViewColumn("", Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END), markup=TEXTO)
        self.arbol.append_column(columna)
        self.arbol.get_selection().set_mode(Gtk.SelectionMode.BROWSE)
        self.arbol.connect("row-activated", lambda _a, camino, _c: self.abrir(camino))
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        scroll.add(self.arbol)
        self.pie = Gtk.Label(xalign=0, margin=8, margin_start=12, ellipsize=Pango.EllipsizeMode.END)
        self.pie.get_style_context().add_class("dim-label")
        self.girando = Gtk.Spinner(margin_end=12)
        abajo = Gtk.Box()
        abajo.pack_start(self.pie, True, True, 0)
        abajo.pack_start(self.girando, False, False, 0)
        todo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        todo.pack_start(scroll, True, True, 0)
        todo.pack_start(Gtk.Separator(), False, False, 0)
        todo.pack_start(abajo, False, False, 0)
        self.win.add(todo)

        self.entrada.connect("changed", lambda *_: self.pedir())
        self.entrada.connect("activate", lambda *_: self._enter())
        for b in (self.b_mayusculas, self.b_expresion):
            b.connect("toggled", lambda *_: self.pedir(0))
        self.win.connect("key-press-event", self._tecla)
        self.win.connect("delete-event", lambda *_: self.cerrar() or True)
        self.win.connect("destroy", lambda *_: self.cancelar())
        self._decir()

    def mostrar(self, p, texto=None):
        """La abre para ese proyecto: si es el de la última vez, con lo que tenía. texto: lo que hay que buscar."""
        if texto is not None and texto != self.entrada.get_text():
            self.entrada.set_text(texto)
        if p is not self.p:
            self.p = p
            self.entrada.set_placeholder_text(tr("Un texto en los archivos de {nombre}", nombre=p.nombre))
            self.pedir(0)
        self.win.show_all()
        self.win.present()
        self.entrada.grab_focus()  # con lo escrito elegido: si escribes, lo reemplaza

    def cerrar(self):
        self.cancelar()
        self.win.hide()

    # --- buscar ---
    def cancelar(self):
        if self.t_buscar:
            GLib.source_remove(self.t_buscar)
            self.t_buscar = None
        if self.en_curso:
            self.en_curso.cancelar()
            self.en_curso = None
        self.girando.stop()

    def pedir(self, espera=250):
        """Busca dentro de un momento, si no sigues escribiendo."""
        self.cancelar()
        self.t_buscar = GLib.timeout_add(espera, self._buscar)

    def _buscar(self):
        self.t_buscar = None
        self.modelo.clear()
        self.archivos, self.total = {}, 0
        texto = self.entrada.get_text()
        if len(texto.strip()) < 2 or not os.path.isdir(self.p.ruta):
            self._decir()
            return False
        busqueda = self.en_curso = Busqueda(
            self.p.ruta,
            texto,
            con_git=bool(self.p.raiz_repo()),
            mayusculas=self.b_mayusculas.get_active(),
            expresion=self.b_expresion.get_active(),
        )
        largo = 0 if self.b_expresion.get_active() else len(texto)
        self.girando.start()
        self.pie.set_text(tr("Buscando…"))

        def correr():  # de a tandas: una por una, la ventana no haría otra cosa
            tanda, ultima = [], time.monotonic()
            for c in busqueda:
                tanda.append(c)
                if len(tanda) >= 200 or time.monotonic() - ultima > 0.1:
                    GLib.idle_add(self._llegaron, busqueda, tanda, largo)
                    tanda, ultima = [], time.monotonic()
            GLib.idle_add(self._llegaron, busqueda, tanda, largo)
            GLib.idle_add(self._termino, busqueda)

        threading.Thread(target=correr, daemon=True).start()
        return False

    def _llegaron(self, busqueda, tanda, largo):
        if busqueda is not self.en_curso:
            return False  # ya buscas otra cosa
        esc = lambda t: html.escape(t, quote=False)  # noqa: E731
        for c in tanda:
            grupo = self.archivos.get(c.ruta)
            if not grupo:
                fila = self.modelo.append(None, ["", c.ruta, c.linea])
                grupo = self.archivos[c.ruta] = [fila, 0]
            grupo[1] += 1
            a, b = c.desde, c.desde + largo
            texto = f"{esc(c.texto[:a])}<b>{esc(c.texto[a:b])}</b>{esc(c.texto[b:])}"
            numero = f"<span alpha='55%'>{c.linea:>5}</span>"
            self.modelo.append(grupo[0], [f"<tt>{numero}  {texto}</tt>", c.ruta, c.linea])
        for ruta in {c.ruta for c in tanda}:
            fila, cuantas = self.archivos[ruta]
            carpeta, nombre = os.path.split(nombre_visible(ruta))
            self.modelo[fila][TEXTO] = f"<b>{esc(nombre)}</b>  <span alpha='60%'><small>{esc(carpeta)}  {cuantas}</small></span>"
            self.arbol.expand_row(self.modelo.get_path(fila), False)
        if tanda and not self.total:
            self._marcar(Gtk.TreePath("0:0"))
        self.total += len(tanda)
        return False

    def _termino(self, busqueda):
        if busqueda is self.en_curso:
            self.en_curso = None
            self.girando.stop()
            self._decir(busqueda)
        return False

    def _decir(self, busqueda=None):
        if not busqueda:
            texto = tr("Escribe al menos dos letras. No busca en lo que git ignora.")
        elif busqueda.error:
            texto = tr("Esa expresión regular no es válida.") if self.b_expresion.get_active() else tr("No se pudo buscar.")
        elif not self.total:
            texto = tr("No está en ningún archivo.")
        else:
            cuantas = (
                tr("Las primeras {tope} coincidencias", tope=TOPE) if busqueda.hay_mas else plural(self.total, "coincidencia")
            )
            texto = tr(
                "{cuantas} en {archivos}  ·  Enter: abrir  ·  Esc: cerrar",
                cuantas=cuantas,
                archivos=plural(len(self.archivos), "archivo"),
            )
        self.pie.set_text(texto)

    # --- elegir ---
    def _marcar(self, camino):
        self.arbol.get_selection().select_path(camino)
        if camino.get_indices()[1:] == [0]:  # la primera de un archivo: que se vea también su nombre
            self.arbol.scroll_to_cell(Gtk.TreePath(camino.get_indices()[0]), None, False, 0, 0)
            GLib.idle_add(lambda: self.arbol.scroll_to_cell(camino, None, False, 0, 0) and False)
        else:
            self.arbol.scroll_to_cell(camino, None, False, 0, 0)

    def _elegido(self):
        modelo, it = self.arbol.get_selection().get_selected()
        return modelo.get_path(it) if it else None

    def _enter(self):
        if camino := self._elegido():
            self.abrir(camino)

    def abrir(self, camino):
        """En un archivo, su primera coincidencia."""
        ruta, linea = self.modelo[camino][RUTA], self.modelo[camino][LINEA]
        self.cerrar()
        if self.app.notas.modo == "completo":
            self.app.notas.poner_modo("oculto")
        self.p.abrir_archivo(os.path.join(self.p.ruta, ruta), linea=linea)

    def _mover(self, delta):
        """A la coincidencia de antes o de después, salteando los nombres de los archivos."""
        camino = self._elegido()
        if not camino:
            return
        i, j = camino.get_indices()[0], (camino.get_indices() + [0 if delta < 0 else -1])[1] + delta
        if j < 0:
            i -= 1
        elif j >= self.modelo.iter_n_children(self.modelo.get_iter(Gtk.TreePath(i))):
            i, j = i + 1, 0
        if not 0 <= i < len(self.modelo):
            return
        if j < 0:
            j = self.modelo.iter_n_children(self.modelo.get_iter(Gtk.TreePath(i))) - 1
        self.arbol.expand_row(Gtk.TreePath(i), False)
        self._marcar(Gtk.TreePath([i, j]))

    def _tecla(self, _win, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.cerrar()
            return True
        if self.entrada.has_focus() and ev.keyval in (Gdk.KEY_Down, Gdk.KEY_Up, Gdk.KEY_KP_Down, Gdk.KEY_KP_Up):
            self._mover(1 if ev.keyval in (Gdk.KEY_Down, Gdk.KEY_KP_Down) else -1)
            return True
        return False
