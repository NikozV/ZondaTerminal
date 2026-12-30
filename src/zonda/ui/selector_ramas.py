"""El botón «⎇ rama ▾» para ver y cambiar de rama."""

import os

from zonda.colores import tono
from zonda.git import git_ok, rama_actual
from zonda.idioma import tr
from zonda.ui.arriba import prestar_globo
from zonda.ui.gtk import GLib, Gtk, Pango

# ---------------------------------------------------------------------------
# Selector de ramas: el botón "⎇ rama ▾" para ver en qué rama estás y cambiar
# a otra (con buscador), traer una remota o crear una nueva.
# ---------------------------------------------------------------------------


class SelectorRamas:
    def __init__(self, proyecto, ancho=26):
        self.p = proyecto
        self.app = proyecto.app
        self.boton = Gtk.MenuButton(tooltip_text=tr("Rama actual. Clic para cambiar de rama o crear una nueva."))
        caja = Gtk.Box(spacing=4)
        self.etiqueta = Gtk.Label(max_width_chars=ancho)
        self.etiqueta.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        caja.pack_start(self.etiqueta, True, True, 0)
        caja.pack_start(Gtk.Image.new_from_icon_name("pan-down-symbolic", Gtk.IconSize.MENU), False, False, 0)
        self.boton.add(caja)
        self.pop = Gtk.Popover()
        self.boton.set_popover(self.pop)
        self.boton.connect("toggled", lambda b: b.get_active() and self._llenar())
        self.rama = ""  # la que se muestra (o el commit, si no estás en una rama)

        contenido = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin=8)
        self.aviso_tarea = Gtk.Label(xalign=0, wrap=True, max_width_chars=40)
        self.buscar = Gtk.SearchEntry(placeholder_text=tr("Buscar rama…"))
        self.buscar.connect("search-changed", lambda *_: self.lista.invalidate_filter())
        self.buscar.connect("activate", lambda *_: self._elegir_primera())
        self.lista = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.lista.set_filter_func(self._filtrar)
        self.lista.connect("row-activated", lambda _l, fila: self._elegir(fila))
        desplazable = Gtk.ScrolledWindow(
            hscrollbar_policy=Gtk.PolicyType.NEVER,
            min_content_width=340,
            min_content_height=120,
            max_content_height=380,
            propagate_natural_height=True,
        )
        desplazable.add(self.lista)
        self.nueva = Gtk.Entry(placeholder_text=tr("Nombre de la rama nueva (ej: fix/login)"))
        self.nueva.connect("activate", lambda *_: self._crear())
        crear = Gtk.Button(label=tr("Crear"))
        crear.connect("clicked", lambda *_: self._crear())
        fila_nueva = Gtk.Box(spacing=6)
        fila_nueva.pack_start(self.nueva, True, True, 0)
        fila_nueva.pack_start(crear, False, False, 0)
        self.lbl_nueva = Gtk.Label(xalign=0)
        self.lbl_nueva.set_markup(tr("<small><b>+ Nueva rama</b> desde donde estás (se llevan tus cambios)</small>"))
        self.zona_ramas = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        for w in (self.buscar, desplazable, Gtk.Separator(), self.lbl_nueva, fila_nueva):
            self.zona_ramas.pack_start(w, False, False, 0)
        contenido.pack_start(self.aviso_tarea, False, False, 0)
        contenido.pack_start(self.zona_ramas, True, True, 0)
        contenido.show_all()
        self.pop.add(contenido)
        self.actualizar()

    def actualizar(self):
        raiz = self.p.raiz_repo()
        if not raiz or not os.path.isdir(raiz):
            self.boton.set_no_show_all(True)
            self.boton.hide()
            return
        texto = self.rama = rama_actual(raiz)
        if self.etiqueta.get_text() != f"⎇ {texto}":
            self.etiqueta.set_markup(f"<b>⎇ {GLib.markup_escape_text(texto)}</b>")
        self.boton.set_no_show_all(False)
        self.boton.show_all()

    def abrir_junto_a(self, widget):
        """Abre el globo de las ramas junto a otro botón (la barra de íconos de ui/arriba.py)."""
        prestar_globo(self.pop, widget)
        self._llenar()

    def _llenar(self):
        for fila in self.lista.get_children():
            fila.destroy()
        raiz = self.p.raiz_repo()
        actual = git_ok(raiz, "symbolic-ref", "--quiet", "--short", "HEAD")
        if self.p.padre:
            self.aviso_tarea.set_markup(
                tr(
                    "Esta tarea trabaja siempre en su rama <b>{valor}</b>.\nPara trabajar en otra rama, crea otra tarea.",
                    valor=GLib.markup_escape_text(actual or ""),
                )
            )
            self.aviso_tarea.show()
            self.zona_ramas.hide()
            return
        self.aviso_tarea.hide()
        self.zona_ramas.show()
        formato = "--format=%(refname:short)\t%(committerdate:relative)"
        locales = [
            linea.split("\t")
            for linea in (git_ok(raiz, "for-each-ref", "--sort=-committerdate", formato, "refs/heads") or "").splitlines()
        ]
        remotos = set((git_ok(raiz, "remote") or "").split())
        nombres_locales = {linea[0] for linea in locales}
        remotas = [
            linea.split("\t")
            for linea in (git_ok(raiz, "for-each-ref", "--sort=-committerdate", formato, "refs/remotes") or "").splitlines()
        ]
        remotas = [
            r
            for r in remotas
            if not r[0].endswith("/HEAD") and r[0] not in remotos and r[0].split("/", 1)[-1] not in nombres_locales
        ]
        # ramas que ya están abiertas en una tarea (git no deja tener la misma rama en dos carpetas)
        en_tareas = {t.rama: t.nombre for t in self.p.tareas}
        for nombre, *resto in locales:
            self.lista.add(self._fila(nombre, resto[0] if resto else "", nombre == actual, False, en_tareas.get(nombre)))
        if remotas:
            titulo = Gtk.ListBoxRow(activatable=False, selectable=False)
            titulo.rama = None
            lbl = Gtk.Label(xalign=0, margin_top=6, margin_start=4)
            lbl.set_markup(tr("<small><b>Remotas</b> (al elegir una se crea la rama local vinculada)</small>"))
            titulo.add(lbl)
            self.lista.add(titulo)
            for nombre, *resto in remotas[:80]:
                self.lista.add(self._fila(nombre, resto[0] if resto else "", False, True, None))
        self.lista.show_all()
        self.buscar.set_text("")
        self.nueva.set_text("")
        self.buscar.grab_focus()

    def _fila(self, nombre, cuando, actual, remota, tarea):
        fila = Gtk.ListBoxRow()
        fila.rama, fila.remota, fila.actual, fila.tarea = nombre, remota, actual, tarea
        caja = Gtk.Box(spacing=8, margin_start=4, margin_end=4, margin_top=3, margin_bottom=3)
        etiqueta = Gtk.Label(xalign=0)
        etiqueta.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        esc = GLib.markup_escape_text(nombre)
        if actual:
            etiqueta.set_markup(f"<span foreground='{tono('#539bf5')}'><b>● {esc}</b></span>")
        elif remota:
            etiqueta.set_markup(f"<span alpha='75%'>☁ {esc}</span>")
        else:
            etiqueta.set_markup(f"  {esc}")
        detalle = Gtk.Label(label=tr("tarea {tarea}", tarea=tarea) if tarea else cuando)
        detalle.get_style_context().add_class("info-git")
        caja.pack_start(etiqueta, True, True, 0)
        caja.pack_end(detalle, False, False, 0)
        fila.add(caja)
        if tarea:
            fila.set_tooltip_text(tr("La usa la tarea «{tarea}»: ábrela desde la lista de la izquierda", tarea=tarea))
        return fila

    def _filtrar(self, fila):
        texto = self.buscar.get_text().strip().lower()
        if not texto:
            return True
        return bool(fila.rama) and texto in fila.rama.lower()

    def _elegir_primera(self):
        for fila in self.lista.get_children():
            if fila.rama and fila.get_child_visible() and self._filtrar(fila):
                return self._elegir(fila)

    def _elegir(self, fila):
        if not fila.rama or fila.actual:
            self.pop.popdown()
            return
        if fila.tarea:
            self.pop.popdown()
            tarea = next((t for t in self.p.tareas if t.nombre == fila.tarea), None)
            if tarea:
                self.app.lista.select_row(tarea.fila)
            return
        self.pop.popdown()
        self.p.cambiar_rama(fila.rama, remota=fila.remota)

    def _crear(self):
        nombre = self.nueva.get_text().strip()
        if not nombre:
            return
        raiz = self.p.raiz_repo()
        if git_ok(raiz, "check-ref-format", "--branch", nombre) is None:
            self.lbl_nueva.set_markup(
                tr(
                    "<small><span foreground='{tono}'>«{nombre}» no sirve como nombre de rama</span></small>",
                    tono=tono("#ffa348"),
                    nombre=GLib.markup_escape_text(nombre),
                )
            )
            return
        if git_ok(raiz, "rev-parse", "--verify", "--quiet", f"refs/heads/{nombre}") is not None:
            self.lbl_nueva.set_markup(
                tr(
                    "<small><span foreground='{tono}'>Ya existe la rama «{nombre}»</span></small>",
                    tono=tono("#ffa348"),
                    nombre=GLib.markup_escape_text(nombre),
                )
            )
            return
        self.pop.popdown()
        self.p.cambiar_rama(nombre, nueva=True)
