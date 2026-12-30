"""La columna de git a la derecha de Cambios: las ramas, lo guardado aparte y el historial como grafo.

El grafo se dibuja con líneas continuas (una CeldaGrafo por renglón): los carriles los calcula zonda.grafo. Clic en
un commit: su detalle. Clic derecho: crear una rama ahí, cherry-pick, revert, tag, reset… (AccionesGit).
"""

import html
import math
import threading

from zonda import grafo
from zonda.agentes import nombre_agente
from zonda.colores import CARRILES, tono
from zonda.git import git_ok, guardados_git, salida_de
from zonda.idioma import tr
from zonda.textos import plural
from zonda.ui.gtk import Gdk, GLib, GObject, Gtk, Pango

CARRIL = 14  # ancho de cada carril, en píxeles
MAX_CARRILES = 10  # más allá no se dibuja: el asunto del commit no puede quedar fuera de la vista
ALTO = 24


def color_carril(n):
    """(r, g, b) de 0 a 1 del color de ese carril."""
    c = tono(CARRILES[n % len(CARRILES)])
    return tuple(int(c[i : i + 2], 16) / 255 for i in (1, 3, 5))


class CeldaGrafo(Gtk.CellRenderer):
    """El pedazo de grafo de un renglón: las líneas que lo cruzan, las que entran y salen del punto, y el punto."""

    __gtype_name__ = "ZondaCeldaGrafo"
    renglon = GObject.Property(type=object)

    def __init__(self):
        super().__init__()
        self.carriles = 1

    def do_get_preferred_width(self, _widget):
        ancho = CARRIL * min(self.carriles, MAX_CARRILES) + 6
        return ancho, ancho

    def do_get_preferred_height(self, _widget):
        return ALTO, ALTO

    def do_render(self, cr, _widget, fondo, celda, _flags):
        r = self.renglon
        if r is None:
            return
        arriba, abajo = fondo.y, fondo.y + fondo.height
        medio = fondo.y + fondo.height / 2
        cr.save()
        cr.rectangle(celda.x, fondo.y, CARRIL * MAX_CARRILES + 6, fondo.height)
        cr.clip()
        cr.set_line_width(2)
        cr.set_line_cap(1)  # redondeado

        def x(carril):
            return celda.x + 3 + CARRIL / 2 + carril * CARRIL

        def linea(color, *puntos, curva=None):
            cr.set_source_rgb(*color_carril(color))
            cr.move_to(*puntos[0])
            if curva:
                cr.curve_to(*curva, *puntos[1])
            else:
                cr.line_to(*puntos[1])
            cr.stroke()

        for carril, color in r.pasan:
            linea(color, (x(carril), arriba), (x(carril), abajo))
        punto = x(r.carril)
        for carril, color in r.entran:  # baja por su carril y dobla hacia el punto
            if carril == r.carril:
                linea(color, (punto, arriba), (punto, medio))
            else:
                linea(color, (x(carril), arriba), (punto, medio), curva=(x(carril), medio, x(carril), medio))
        for carril, color in r.salen:  # sale del punto hacia el costado y baja por el carril del padre
            if carril == r.carril:
                linea(color, (punto, medio), (punto, abajo))
            else:
                linea(color, (punto, medio), (x(carril), abajo), curva=(x(carril), medio, x(carril), medio))

        cr.set_source_rgb(*color_carril(r.color))
        if any(ref == "HEAD" or ref.startswith("HEAD -> ") for ref in r.refs):  # donde estás: un anillo
            cr.arc(punto, medio, 5, 0, 2 * math.pi)
            cr.stroke()
            cr.arc(punto, medio, 2, 0, 2 * math.pi)
        else:
            cr.arc(punto, medio, 3.2 if r.merge else 4.5, 0, 2 * math.pi)
        cr.fill()
        cr.restore()


def markup_refs(refs, remotos):
    """Las etiquetas de un commit (ramas, tags) como pastillas de color, en el markup de Pango."""
    salida = []
    for ref in refs:
        remoto, _, rama = ref.rpartition("/")
        if rama == "HEAD" and remoto in remotos:  # «origin/HEAD» solo repite la rama principal del remoto
            continue
        if ref.startswith("HEAD -> "):
            fondo, letra, ref = "#539bf5", "#0d1117", ref[8:]
        elif ref == "HEAD":
            fondo, letra = "#539bf5", "#0d1117"
        elif ref.startswith("tag: "):
            fondo, letra, ref = "#4a3d12", "#f9e2af", ref[5:]
        elif ref.split("/")[0] in remotos:
            fondo, letra = "#3b2d55", "#d6c8f4"
        else:
            fondo, letra = "#2d3b55", "#cdd6f4"
        salida.append(
            f"<span background='{tono(fondo)}' foreground='{tono(letra)}' weight='bold'> {html.escape(ref, quote=False)} </span>"
        )
    return " ".join(salida) + (" " if salida else "")


class PanelGit:
    COMMITS = 300

    def __init__(self, proyecto):
        self.p = proyecto
        self.app = proyecto.app
        self.firma = None
        self.renglones = []
        self._gen = 0
        self._crear_widgets()

    def raiz(self):
        return self.p.worktree if self.p.padre else self.p.git_top

    def _crear_widgets(self):
        self.caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.caja.get_style_context().add_class("panel-git")
        self.caja.set_size_request(220, -1)

        self.lista_ramas = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.lista_ramas.connect("row-activated", self._menu_rama)
        ramas = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, max_content_height=200, propagate_natural_height=True)
        ramas.add(self.lista_ramas)
        self.expansor_ramas = Gtk.Expander(label=tr("Ramas"), expanded=True, margin_start=6, margin_end=6, margin_top=8)
        self.expansor_ramas.add(ramas)

        self.lista_guardados = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.lista_guardados.connect(
            "row-activated", lambda _l, fila: fila.guardado and self.p.acciones.menu_guardado(fila.guardado, fila)
        )
        guardar = Gtk.Button(
            label=tr("Guardar aparte los cambios…"),
            halign=Gtk.Align.START,
            margin_bottom=4,
            tooltip_text=tr("Saca tus cambios sin commitear y los guarda en esta lista (git stash)"),
        )
        guardar.connect("clicked", lambda *_: self.p.acciones.guardar_aparte())
        caja_guardados = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        caja_guardados.pack_start(guardar, False, False, 0)
        lista = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, max_content_height=140, propagate_natural_height=True)
        lista.add(self.lista_guardados)
        caja_guardados.pack_start(lista, False, False, 0)
        self.expansor_guardados = Gtk.Expander(
            label=tr("Guardados aparte"), expanded=False, margin_start=6, margin_end=6, margin_top=4
        )
        self.expansor_guardados.add(caja_guardados)

        historial = Gtk.Label(xalign=0, margin_start=8, margin_top=10, margin_bottom=4)
        historial.set_markup(f"<b>{tr('Historial')}</b>")
        historial.set_tooltip_text(tr("Clic: ver el commit · clic derecho: crear una rama, cherry-pick, revert, tag, reset…"))

        # Historial: el renglón (para el grafo), el texto (markup), el hash corto, la ayuda (markup)
        self.modelo = Gtk.ListStore(object, str, str, str)
        self.vista = Gtk.TreeView(model=self.modelo, headers_visible=False, enable_search=False, activate_on_single_click=True)
        self.vista.set_tooltip_column(3)
        self.celda = CeldaGrafo()
        columna = Gtk.TreeViewColumn()
        columna.pack_start(self.celda, False)
        columna.add_attribute(self.celda, "renglon", 0)
        texto = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END)
        columna.pack_start(texto, True)
        columna.add_attribute(texto, "markup", 1)
        self.vista.append_column(columna)
        self.vista.connect("row-activated", self._al_activar)
        self.vista.connect("button-press-event", self._click)
        grafo_ = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        grafo_.add(self.vista)

        self.caja.pack_start(self.expansor_ramas, False, False, 0)
        self.caja.pack_start(self.expansor_guardados, False, False, 0)
        self.caja.pack_start(historial, False, False, 0)
        self.caja.pack_start(grafo_, True, True, 0)

    # --- leer y mostrar ---
    def actualizar(self):
        """Lee git en un hilo (en repos grandes son cientos de ms) y pinta cuando llega, si algo cambió."""
        raiz = self.raiz()
        if not raiz:
            return
        self._gen += 1
        gen = self._gen

        def leer():
            datos = self._datos(raiz)
            GLib.idle_add(lambda: gen == self._gen and self._pintar(datos) and False)

        threading.Thread(target=leer, daemon=True).start()

    def _datos(self, raiz):
        """Lo que muestra la columna (sin tocar la interfaz: corre en un hilo)."""
        formato = "%(refname:short)\t%(committerdate:relative)"

        def refs(donde):
            salida = git_ok(raiz, "for-each-ref", "--sort=-committerdate", f"--format={formato}", donde) or ""
            return [linea.split("\t") for linea in salida.splitlines()]

        log = salida_de(
            # sin refs/stash: lo guardado aparte tiene su lista; en el grafo solo agregaba commits internos de git
            ["git", "-C", raiz, "log", "--exclude=refs/stash", "--all", "--date-order", "-n", str(self.COMMITS)]
            + ["--color=never", f"--format={grafo.FORMATO}"]
        )
        return {
            "actual": git_ok(raiz, "rev-parse", "--abbrev-ref", "HEAD") or "?",
            "remotos": set((git_ok(raiz, "remote") or "").split()),
            "locales": refs("refs/heads"),
            "remotas": refs("refs/remotes"),
            "guardados": guardados_git(raiz),
            "log": log,
            "renglones": grafo.historial(log),
        }

    def _pintar(self, d):
        firma = (d["actual"], str(d["locales"]), str(d["remotas"]), str(d["guardados"]), d["log"])
        if firma == self.firma:
            return False  # nada cambió: no se pierde dónde estabas en el historial
        self.firma = firma
        self._pintar_ramas(d)
        self._pintar_guardados(d["guardados"])
        self._pintar_historial(d["renglones"], d["remotos"])
        return False

    def _pintar_ramas(self, d):
        for fila in self.lista_ramas.get_children():
            fila.destroy()
        actual, remotos, locales = d["actual"], d["remotos"], d["locales"]
        remotas = [r for r in d["remotas"] if not r[0].endswith("/HEAD") and r[0] not in remotos]
        for nombre, cuando in [(r[0], r[1] if len(r) > 1 else "") for r in locales]:
            self.lista_ramas.add(self._fila_rama(nombre, cuando, nombre == actual, False))
        for nombre, cuando in [(r[0], r[1] if len(r) > 1 else "") for r in remotas[:50]]:
            self.lista_ramas.add(self._fila_rama(nombre, cuando, False, True))
        self.lista_ramas.show_all()
        cuantas = plural(len(locales), "local", "locales") + (f", {plural(len(remotas), 'remota')}" if remotas else "")
        self.expansor_ramas.set_label(tr("Ramas ({cuantas})", cuantas=cuantas))

    def _pintar_guardados(self, guardados):
        for fila in self.lista_guardados.get_children():
            fila.destroy()
        for g in guardados:
            fila = Gtk.ListBoxRow()
            fila.guardado = g
            caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin_start=6, margin_end=6, margin_top=3, margin_bottom=3)
            nombre = Gtk.Label(label=g["nombre"], xalign=0, ellipsize=Pango.EllipsizeMode.END)
            donde = Gtk.Label(
                label=tr("en {rama} · {cuando}", rama=g["rama"], cuando=g["cuando"]) if g["rama"] else g["cuando"], xalign=0
            )
            donde.get_style_context().add_class("info-git")
            caja.pack_start(nombre, False, False, 0)
            caja.pack_start(donde, False, False, 0)
            fila.add(caja)
            fila.set_tooltip_text(tr("Clic: ver, recuperar, aplicar, crear una rama o borrar"))
            self.lista_guardados.add(fila)
        if not guardados:
            vacio = Gtk.ListBoxRow(activatable=False)
            vacio.guardado = None
            lbl = Gtk.Label(label=tr("Nada guardado aparte."), xalign=0, margin_start=6)
            lbl.get_style_context().add_class("info-git")
            vacio.add(lbl)
            self.lista_guardados.add(vacio)
        self.lista_guardados.show_all()
        self.expansor_guardados.set_label(tr("Guardados aparte ({n})", n=len(guardados)) if guardados else tr("Guardados aparte"))
        if guardados:
            self.expansor_guardados.set_expanded(True)  # que no se olvide lo que dejaste ahí

    def _pintar_historial(self, renglones, remotos):
        elegido = self.elegido()
        self.renglones = renglones
        self.celda.carriles = max((r.ancho() for r in renglones), default=1)
        self.modelo.clear()
        tenue = tono("#7f849c")
        for r in renglones:
            texto = (
                markup_refs(r.refs, remotos)
                + html.escape(r.asunto, quote=False)
                + f"  <span foreground='{tenue}'>{html.escape(r.cuando, quote=False)}</span>"
            )
            ayuda = f"<b>{html.escape(r.asunto, quote=False)}</b>\n{r.corto} · {html.escape(r.cuando, quote=False)}"
            self.modelo.append([r, texto, r.corto, ayuda])
        if not renglones:
            self.modelo.append([None, tr("<span foreground='{tenue}'>Todavía no hay commits.</span>", tenue=tenue), "", ""])
        self.vista.columns_autosize()
        if elegido:
            self.elegir(elegido)

    # --- elegir un commit ---
    def elegido(self):
        modelo, it = self.vista.get_selection().get_selected()
        return modelo[it][2] if it else None

    def elegir(self, corto):
        for fila in self.modelo:
            if fila[2] == corto:
                self.vista.get_selection().select_iter(fila.iter)
                return True
        return False

    def _al_activar(self, vista, camino, _columna):
        corto = self.modelo[camino][2]
        if corto:
            self.p.mostrar_commit(corto)

    def _click(self, vista, ev):
        """Clic derecho en un commit: lo que se puede hacer con él."""
        if ev.type != Gdk.EventType.BUTTON_PRESS or ev.button != 3:
            return False
        donde = vista.get_path_at_pos(int(ev.x), int(ev.y))
        if not donde:
            return False
        corto = self.modelo[donde[0]][2]
        if not corto:
            return False
        vista.get_selection().select_path(donde[0])
        self.p.acciones.menu_commit(corto, evento=ev, widget=vista)
        return True

    # --- ramas ---
    def _fila_rama(self, nombre, cuando, actual, remota):
        fila = Gtk.ListBoxRow()
        fila.rama, fila.remota, fila.actual = nombre, remota, actual
        caja = Gtk.Box(spacing=6, margin_start=6, margin_end=6, margin_top=2, margin_bottom=2)
        etiqueta = Gtk.Label(xalign=0)
        etiqueta.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        esc = GLib.markup_escape_text(nombre)
        if actual:
            etiqueta.set_markup(f"<span foreground='{tono('#539bf5')}'><b>● {esc}</b></span>")
        else:
            etiqueta.set_markup(f"<span alpha='70%'>{esc}</span>" if remota else f"  {esc}")
        tiempo = Gtk.Label(label=cuando)
        tiempo.get_style_context().add_class("info-git")
        caja.pack_start(etiqueta, True, True, 0)
        caja.pack_end(tiempo, False, False, 0)
        fila.add(caja)
        fila.set_tooltip_text(tr("{nombre}\nClic: opciones", nombre=nombre))
        return fila

    def _menu_rama(self, lista, fila):
        p = self.p
        opciones = []
        if not p.padre and not fila.actual:
            opciones.append(
                (tr("Cambiar «{nombre}» a esta rama…", nombre=p.nombre), lambda *_: p.cambiar_rama(fila.rama, remota=fila.remota))
            )
        if not p.padre and p.git_top and not fila.remota:
            opciones.append((tr("Nueva tarea desde esta rama…"), lambda *_: self.app.dialogo_nueva_tarea(p, fila.rama)))
        if not fila.actual:
            actual = p.acciones.actual()
            opciones.append((tr("Fusionar en «{actual}»…", actual=actual), lambda *_: p.acciones.fusionar_rama(fila.rama)))
            opciones.append(
                (tr("Ver qué commits tiene que «{actual}» no", actual=actual), lambda *_: p.acciones.comparar(fila.rama))
            )
        opciones.append((tr("Ver el último commit"), lambda *_: p.mostrar_commit(fila.rama)))
        opciones.append(
            (
                tr("✨ Explícame esta rama ({nombre_agente})", nombre_agente=nombre_agente(p.agente)),
                lambda *_: p.acciones.explicar(rama=fila.rama),
            )
        )
        opciones.append((tr("Copiar el nombre"), lambda *_: Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(fila.rama, -1)))
        if not fila.remota:
            opciones.append((tr("Renombrar…"), lambda *_: p.acciones.renombrar_rama(fila.rama)))
            if not fila.actual:
                opciones.append((tr("Borrar…"), lambda *_: p.acciones.borrar_rama(fila.rama)))
        menu = Gtk.Menu()
        for texto, fn in opciones:
            item = Gtk.MenuItem(label=texto)
            item.connect("activate", fn)
            menu.append(item)
        menu.show_all()
        menu.attach_to_widget(fila, None)
        menu.popup_at_widget(fila, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)
        self.menu = menu
