"""Comandos personalizados en la interfaz: el submenú «Comandos» (clic derecho en una terminal, o el ⋮ del panel) y la
ventana para editarlos, como la de Terminator."""

from zonda import comandos
from zonda.idioma import tr
from zonda.textos import plural
from zonda.ui.gtk import Gtk, Pango

ACTIVO, NOMBRE, COMANDO, CARPETAS = range(4)


def armar_menu(lista, clave, al_elegir, vacio, editar):
    """Un submenú con lo que guardaste (con sus carpetas), y al final cómo editarlo. clave: el campo que se ve al pasar el
    mouse; editar: (etiqueta, función)."""
    menu = Gtk.Menu()
    arbol = comandos.arbol(lista)

    def llenar(destino, nivel):
        for tipo, nombre, contenido in nivel:
            item = Gtk.MenuItem(label=nombre, use_underline=False)
            if tipo == "carpeta":
                sub = Gtk.Menu()
                llenar(sub, contenido)
                item.set_submenu(sub)
            else:
                item.set_tooltip_text(contenido[clave])
                item.connect("activate", lambda _i, c=contenido: al_elegir(c))
            destino.append(item)

    llenar(menu, arbol)
    if not arbol:
        ninguno = Gtk.MenuItem(label=vacio)
        ninguno.set_sensitive(False)
        menu.append(ninguno)
    menu.append(Gtk.SeparatorMenuItem())
    item = Gtk.MenuItem(label=editar[0])
    item.connect("activate", lambda *_: editar[1]())
    menu.append(item)
    menu.show_all()
    return menu


def menu_comandos(panel):
    """El submenú con tus comandos."""
    return armar_menu(
        comandos.cargar(),
        "comando",
        lambda c: ejecutar(panel, c),
        tr("Todavía no tienes comandos"),
        (tr("Editar comandos…"), panel.app.editar_comandos),
    )


def ejecutar(panel, comando):
    """Escribe el comando en la terminal del panel, con Enter (como Terminator). En el panel de un agente o de un
    comando (npm run dev…) se escribiría en el programa que corre ahí: en ese caso abre una terminal abajo y lo corre
    en ella."""
    if panel.tipo == "terminal" and panel.pid:
        panel.term.feed_child(comandos.para_escribir(comando["comando"]).encode())
        panel.enfocar()
        return panel
    return panel.proyecto.agregar_panel("", "v", junto_a=panel, inicial=comando["comando"])


class VentanaComandos:
    """Editar tus comandos. Como en Terminator, los cambios valen al pulsar «Aceptar». La de los pedidos (ui/pedidos.py) es
    esta con otros textos."""

    TITULO = tr("Comandos personalizados")
    AYUDA = tr(
        "Atajos a lo que escribes seguido. Aparecen con clic derecho en una terminal y se escriben en "
        "ella, con Enter. Usa «/» en el nombre para agruparlos en submenús: deploy/producción."
    )
    COLUMNA = tr("Comando")
    NUEVO, EDITAR = tr("Nuevo comando"), tr("Editar comando")
    EJEMPLO = tr("deploy/producción")
    OPCION = tr("La «/» del nombre arma submenús")
    modulo = comandos

    def __init__(self, app):
        self.app = app
        d = self.d = Gtk.Dialog(title=self.TITULO, transient_for=app.win, modal=True)
        d.set_default_size(760, 460)
        caja = d.get_content_area()
        caja.set_spacing(8)
        caja.set_border_width(12)
        ayuda = Gtk.Label(label=self.AYUDA, wrap=True, xalign=0)
        ayuda.get_style_context().add_class("info-git")
        caja.pack_start(ayuda, False, False, 0)

        self.modelo = Gtk.ListStore(bool, str, str, bool)
        for fila in self._cargar():
            self.modelo.append(fila)
        self.vista = Gtk.TreeView(model=self.modelo, reorderable=True)
        activo = Gtk.CellRendererToggle()
        activo.connect("toggled", self._alternar)
        self.vista.append_column(Gtk.TreeViewColumn(tr("Activo"), activo, active=ACTIVO))
        nombre = Gtk.TreeViewColumn(tr("Nombre"), Gtk.CellRendererText(), text=NOMBRE)
        nombre.set_resizable(True)
        nombre.set_min_width(170)
        self.vista.append_column(nombre)
        self.vista.append_column(Gtk.TreeViewColumn(self.COLUMNA, self._celda(), text=COMANDO))
        self.vista.connect("row-activated", lambda *_: self._editar())
        desliza = Gtk.ScrolledWindow(hexpand=True, vexpand=True)
        desliza.set_shadow_type(Gtk.ShadowType.IN)
        desliza.add(self.vista)

        botones = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        for texto_boton, fn in (
            (tr("Al principio"), lambda *_: self._mover("principio")),
            (tr("Subir"), lambda *_: self._mover(-1)),
            (tr("Bajar"), lambda *_: self._mover(1)),
            (tr("Al final"), lambda *_: self._mover("final")),
            (None, None),
            (tr("Nuevo…"), lambda *_: self._editar(nuevo=True)),
            (tr("Editar…"), lambda *_: self._editar()),
            (tr("Borrar"), lambda *_: self._borrar()),
        ):
            if texto_boton is None:
                botones.pack_start(Gtk.Separator(margin_top=4, margin_bottom=4), False, False, 0)
                continue
            b = Gtk.Button(label=texto_boton)
            b.connect("clicked", fn)
            botones.pack_start(b, False, False, 0)
        if self.modulo is comandos and comandos.TERMINATOR.is_file():
            traer = Gtk.Button(label=tr("Traer de Terminator"))
            traer.set_tooltip_text(tr("Suma los comandos de Terminator que todavía no tengas"))
            traer.connect("clicked", lambda *_: self._traer())
            botones.pack_end(traer, False, False, 0)
        fila = Gtk.Box(spacing=8)
        fila.pack_start(desliza, True, True, 0)
        fila.pack_start(botones, False, False, 0)
        caja.pack_start(fila, True, True, 0)
        self.estado = Gtk.Label(xalign=0)
        self.estado.get_style_context().add_class("info-git")
        caja.pack_start(self.estado, False, False, 0)

        d.add_button(tr("Cancelar"), Gtk.ResponseType.CANCEL)
        d.add_button(tr("Aceptar"), Gtk.ResponseType.OK).get_style_context().add_class("suggested-action")
        d.set_default_response(Gtk.ResponseType.OK)
        d.connect("response", self._respuesta)
        d.show_all()

    def lista(self):
        return [self.modulo.nuevo(f[NOMBRE], f[COMANDO], f[ACTIVO], f[CARPETAS]) for f in self.modelo]

    def _cargar(self):
        return [[c["activo"], c["nombre"], c["comando"], c["carpetas"]] for c in comandos.cargar()]

    def _celda(self):
        return Gtk.CellRendererText(family="monospace", ellipsize=Pango.EllipsizeMode.END)

    def _campo(self, texto):
        """Dónde se escribe lo guardado: (el widget, quién avisa «changed», cómo leerlo)."""
        entrada = Gtk.Entry(text=texto, activates_default=True, placeholder_text=tr("ssh servidor 'cd app && git pull'"))
        entrada.get_style_context().add_class("monospace")
        return entrada, entrada, entrada.get_text

    def _seleccion(self):
        return self.vista.get_selection().get_selected()[1]

    def _alternar(self, _celda, ruta):
        self.modelo[ruta][ACTIVO] = not self.modelo[ruta][ACTIVO]

    def _mover(self, a_donde):
        it = self._seleccion()
        if not it:
            return
        if a_donde == "principio":
            self.modelo.move_after(it, None)
        elif a_donde == "final":
            self.modelo.move_before(it, None)
        elif a_donde == -1:
            anterior = self.modelo.iter_previous(it)
            if anterior:
                self.modelo.move_before(it, anterior)
        else:
            siguiente = self.modelo.iter_next(it)
            if siguiente:
                self.modelo.move_after(it, siguiente)
        self.vista.scroll_to_cell(self.modelo.get_path(it), None, False, 0, 0)

    def _borrar(self):
        it = self._seleccion()
        if it:
            self.modelo.remove(it)

    def _traer(self):
        lista = self.lista()
        n = comandos.importar_de_terminator(lista)
        for c in lista[len(lista) - n :]:
            self.modelo.append([c["activo"], c["nombre"], c["comando"], c["carpetas"]])
        self.estado.set_text(
            tr("Se sumaron {comandos} de Terminator.", comandos=plural(n, "comando"))
            if n
            else tr("Ya tenías todos los de Terminator.")
        )

    def _editar(self, nuevo=False):
        it = None if nuevo else self._seleccion()
        if not nuevo and not it:
            return
        fila = self.modelo[it] if it else [True, "", "", True]
        d = Gtk.Dialog(title=self.NUEVO if nuevo else self.EDITAR, transient_for=self.d, modal=True)
        grilla = Gtk.Grid(row_spacing=8, column_spacing=10, margin=12)
        nombre = Gtk.Entry(text=fila[NOMBRE], activates_default=True, placeholder_text=self.EJEMPLO, width_chars=40)
        campo, avisa, leer = self._campo(fila[COMANDO])
        activo = Gtk.CheckButton(label=tr("Activo (aparece en el menú)"), active=fila[ACTIVO])
        carpetas = Gtk.CheckButton(label=self.OPCION, active=fila[CARPETAS])
        for i, (titulo, w) in enumerate(((tr("Nombre"), nombre), (self.COLUMNA, campo), ("", activo), ("", carpetas))):
            grilla.attach(Gtk.Label(label=titulo, xalign=1), 0, i, 1, 1)
            grilla.attach(w, 1, i, 1, 1)
        d.get_content_area().add(grilla)
        d.add_button(tr("Cancelar"), Gtk.ResponseType.CANCEL)
        ok = d.add_button(tr("Guardar"), Gtk.ResponseType.OK)
        ok.get_style_context().add_class("suggested-action")
        d.set_default_response(Gtk.ResponseType.OK)

        def validar(*_):
            ok.set_sensitive(bool(nombre.get_text().strip() and leer().strip()))

        nombre.connect("changed", validar)
        avisa.connect("changed", validar)
        validar()
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            valores = [activo.get_active(), nombre.get_text().strip(), leer().strip(), carpetas.get_active()]
            if it:
                self.modelo[it] = valores
            else:
                elegida = self._seleccion()
                it = self.modelo.insert_after(elegida, valores) if elegida else self.modelo.append(valores)
                self.vista.get_selection().select_iter(it)
        d.destroy()

    def _respuesta(self, d, respuesta):
        if respuesta == Gtk.ResponseType.OK:
            self.modulo.guardar(self.lista())
        d.destroy()
