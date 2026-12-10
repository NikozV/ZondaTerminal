"""El explorador: archivos y git del proyecto elegido."""

import os
import shlex
import threading
from pathlib import Path

from zonda.agentes import nombre_agente
from zonda.colores import CARRILES, COLORES_GIT, tono
from zonda.git import estados_git, git_ok, guardados_git, salida_de
from zonda.textos import bonita, plural
from zonda.ui.gtk import Gdk, Gio, GLib, Gtk, Pango
from zonda.ui.iconos import icono_material
from zonda.ui.tema import etiqueta_color


class Explorador:
    MAX_ENTRADAS = 2000
    COMMITS = 300

    def __init__(self, app):
        self.app = app
        self.p = None
        self.visible = False
        self.ancho_guardado = 280
        self.pagina_guardada = None
        self.estados = {}  # ruta relativa al repo → letra de git (M, A, D, R, ?, U)
        self.ignorados = set()
        self.carpetas_con_cambios = set()
        self.expandidas = {}  # por proyecto: carpetas abiertas en el árbol
        self.commits_por_linea = {}  # línea del historial → hash
        self._crear_widgets()

    def _crear_widgets(self):
        self.caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.caja.set_size_request(200, -1)
        cabecera = Gtk.Box(spacing=6, margin=6)
        self.paginas = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=100)
        refrescar = Gtk.Button.new_from_icon_name("view-refresh-symbolic", Gtk.IconSize.BUTTON)
        refrescar.set_tooltip_text("Actualizar")
        refrescar.connect("clicked", lambda *_: self.actualizar())
        cabecera.pack_start(Gtk.StackSwitcher(stack=self.paginas), True, True, 0)
        cabecera.pack_end(refrescar, False, False, 0)
        self.lbl_raiz = Gtk.Label(xalign=0, margin_start=10, margin_end=10, margin_bottom=4)
        self.lbl_raiz.set_ellipsize(Pango.EllipsizeMode.START)
        self.lbl_raiz.get_style_context().add_class("info-git")

        # Archivos: icono, nombre (markup), ruta, es carpeta, ya cargada, estado git (markup), nombre plano
        self.modelo = Gtk.TreeStore(Gio.Icon, str, str, bool, bool, str, str)
        self.arbol = Gtk.TreeView(model=self.modelo, headers_visible=False, enable_search=True, search_column=6, tooltip_column=2)
        columna = Gtk.TreeViewColumn()
        icono = Gtk.CellRendererPixbuf()
        texto = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END)
        estado = Gtk.CellRendererText(xalign=1)
        columna.pack_start(icono, False)
        columna.pack_start(texto, True)
        columna.pack_end(estado, False)
        columna.add_attribute(icono, "gicon", 0)
        columna.add_attribute(texto, "markup", 1)
        columna.add_attribute(estado, "markup", 5)
        self.arbol.append_column(columna)
        self.arbol.connect("test-expand-row", self._al_expandir)
        self.arbol.connect(
            "row-collapsed",
            lambda a, it, c: (
                icono_material(self.modelo[it][6], True)
                and self.modelo.set_value(it, 0, icono_material(self.modelo[it][6], True))
            ),
        )
        self.arbol.connect("row-activated", self._al_activar)
        self.arbol.connect("button-press-event", self._click_arbol)
        archivos = Gtk.ScrolledWindow()
        archivos.add(self.arbol)
        self.paginas.add_titled(archivos, "archivos", "Archivos")

        # Git: rama actual, ramas y el historial como grafo
        git_caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.lbl_rama = Gtk.Label(xalign=0, margin=8, wrap=True)
        self.lista_ramas = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.lista_ramas.connect("row-activated", self._menu_rama)
        ramas = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, max_content_height=220, propagate_natural_height=True)
        ramas.add(self.lista_ramas)
        self.expansor_ramas = Gtk.Expander(label="Ramas", expanded=True, margin_start=6, margin_end=6)
        self.expansor_ramas.add(ramas)
        historial = Gtk.Label(xalign=0, margin_start=8, margin_top=8, margin_bottom=4)
        historial.set_markup("<b>Historial</b>  <small>(clic: ver el commit · clic derecho: más)</small>")
        self.grafo = Gtk.TextView(
            editable=False, cursor_visible=False, monospace=True, wrap_mode=Gtk.WrapMode.NONE, left_margin=6, top_margin=4
        )
        self.grafo.connect("button-press-event", self._click_grafo)
        buf = self.grafo.get_buffer()
        for i, c in enumerate(CARRILES):
            etiqueta_color(buf, f"carril{i}", foreground=c, weight=Pango.Weight.BOLD)
        etiqueta_color(buf, "ref", background="#2d3b55", foreground="#cdd6f4")
        etiqueta_color(buf, "ref-actual", background="#539bf5", foreground="#0d1117", weight=Pango.Weight.BOLD)
        etiqueta_color(buf, "ref-remota", background="#3b2d55", foreground="#d6c8f4")
        etiqueta_color(buf, "ref-tag", background="#4a3d12", foreground="#f9e2af")
        etiqueta_color(buf, "tenue", foreground="#7f849c")
        etiqueta_color(buf, "elegido", paragraph_background="#26304a")
        grafo = Gtk.ScrolledWindow()
        grafo.add(self.grafo)
        git_caja.pack_start(self.lbl_rama, False, False, 0)
        self.fila_sync = Gtk.Box(spacing=4, margin_start=8, margin_end=8, margin_bottom=6)
        self.botones_sync = {}
        for cual, texto, tip in (
            ("pull", "↓ Pull", "Traer los cambios nuevos de la rama remota"),
            ("push", "↑ Push", "Subir tus commits a la rama remota"),
            ("fetch", "Fetch", "Consultar si hay cambios nuevos en el remoto"),
        ):
            b = Gtk.Button(label=texto, tooltip_text=tip)
            b.connect("clicked", lambda _b, c=cual: self._sincronizar(c))
            self.botones_sync[cual] = b
            self.fila_sync.pack_start(b, False, False, 0)
        git_caja.pack_start(self.fila_sync, False, False, 0)
        git_caja.pack_start(self.expansor_ramas, False, False, 0)
        # Guardados aparte (git stash)
        self.lista_guardados = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.lista_guardados.connect(
            "row-activated", lambda _l, fila: fila.guardado and self.p.acciones.menu_guardado(fila.guardado, fila)
        )
        guardar = Gtk.Button(
            label="Guardar aparte los cambios…",
            halign=Gtk.Align.START,
            margin_bottom=4,
            tooltip_text="Saca tus cambios sin commitear y los guarda en esta lista (git stash)",
        )
        guardar.connect("clicked", lambda *_: self.p and self.p.acciones.guardar_aparte())
        caja_guardados = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        caja_guardados.pack_start(guardar, False, False, 0)
        lista = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, max_content_height=160, propagate_natural_height=True)
        lista.add(self.lista_guardados)
        caja_guardados.pack_start(lista, False, False, 0)
        self.expansor_guardados = Gtk.Expander(
            label="Guardados aparte", expanded=True, margin_start=6, margin_end=6, margin_top=4
        )
        self.expansor_guardados.add(caja_guardados)
        git_caja.pack_start(self.expansor_guardados, False, False, 0)
        git_caja.pack_start(historial, False, False, 0)
        git_caja.pack_start(grafo, True, True, 0)
        self.paginas.add_titled(git_caja, "git", "Git")
        self.paginas.connect("notify::visible-child-name", lambda *_: (self.actualizar(), self.app.sesion_cambiada()))

        self.caja.pack_start(cabecera, False, False, 0)
        self.caja.pack_start(self.lbl_raiz, False, False, 0)
        self.caja.pack_start(self.paginas, True, True, 0)
        self.caja.set_no_show_all(True)

    # --- mostrar / ocultar ---
    def poner_visible(self, visible):
        if visible == self.visible:
            return
        if visible:
            self.caja.set_no_show_all(False)
            self.caja.show_all()
            self.app.cuerpo.set_position(self.ancho_guardado)
            if self.pagina_guardada:
                self.paginas.set_visible_child_name(self.pagina_guardada)
                self.pagina_guardada = None
            self.visible = True
            self.actualizar()
        else:
            self.ancho_guardado = self.app.cuerpo.get_position()
            self.visible = False
            self.caja.hide()
        self.app.sesion_cambiada()

    def ancho(self):
        return self.app.cuerpo.get_position() if self.visible else self.ancho_guardado

    def mostrar(self, proyecto):
        if self.p is not proyecto:
            self._recordar_expandidas()
            self.p = proyecto
            self.modelo.clear()
            if self.visible:
                self.actualizar()

    def raiz_git(self):
        if not self.p:
            return None
        return self.p.worktree if self.p.padre else self.p.git_top

    def actualizar(self):
        if not self.visible or not self.p:
            return
        self.lbl_raiz.set_text(bonita(self.p.ruta))
        if self.paginas.get_visible_child_name() == "git":
            self._cargar_git()
        else:
            self._cargar_arbol()

    # --- estado de git de cada archivo (como los colores de VS Code) ---
    def _leer_estados(self):
        raiz = self.raiz_git()
        self.estados, self.ignorados, self.carpetas_con_cambios = estados_git(raiz) if raiz else ({}, set(), set())

    def _relativa(self, ruta):
        raiz = self.raiz_git()
        if not raiz:
            return None
        rel = os.path.relpath(ruta, raiz)
        return None if rel.startswith("..") else rel

    def _ignorado(self, rel):
        partes = rel.split("/")
        return any("/".join(partes[:k]) in self.ignorados for k in range(1, len(partes) + 1))

    def _marcas(self, ruta, nombre, es_dir):
        """Nombre (con color según git) y la letra de estado de la derecha."""
        esc = GLib.markup_escape_text(nombre)
        rel = self._relativa(ruta)
        if rel is None:
            return esc, ""
        if self._ignorado(rel):
            return f"<span alpha='45%'>{esc}</span>", ""
        letra = self.estados.get(rel)
        if letra:
            c = tono(COLORES_GIT.get(letra, "#e2c08d"))
            return (
                f"<span foreground='{c}'>{esc}</span>",
                f"<span foreground='{c}'><b>{'U' if letra == '?' else letra}</b></span>",
            )
        if es_dir and rel in self.carpetas_con_cambios:
            return f"<span foreground='{tono('#e2c08d')}'>{esc}</span>", f"<span foreground='{tono('#e2c08d')}'>●</span>"
        return esc, ""

    # --- árbol de archivos (se carga de a una carpeta, al abrirla) ---
    def _recordar_expandidas(self):
        if not self.p:
            return
        abiertas = set()
        self.arbol.map_expanded_rows(lambda _v, camino: abiertas.add(self.modelo[camino][2]))
        self.expandidas[self.p.clave] = abiertas

    def _cargar_arbol(self):
        if self.modelo.get_iter_first():
            self._recordar_expandidas()
        self._leer_estados()
        self.modelo.clear()
        if not os.path.isdir(self.p.ruta):
            return
        self._llenar(None, self.p.ruta)
        abiertas = self.expandidas.get(self.p.clave, set())

        def reabrir(padre):
            hijo = self.modelo.iter_children(padre)
            while hijo:
                if self.modelo[hijo][3] and self.modelo[hijo][2] in abiertas:
                    self.arbol.expand_row(self.modelo.get_path(hijo), False)
                    reabrir(hijo)
                hijo = self.modelo.iter_next(hijo)

        reabrir(None)

    def _llenar(self, padre, carpeta):
        try:
            entradas = [e for e in os.scandir(carpeta) if e.name != ".git"]
        except OSError:
            return

        def es_carpeta(e):
            try:
                return e.is_dir()
            except OSError:
                return False

        entradas.sort(key=lambda e: (not es_carpeta(e), e.name.lower()))
        for e in entradas[: self.MAX_ENTRADAS]:
            dir_ = es_carpeta(e)
            nombre, estado = self._marcas(e.path, e.name, dir_)
            icono = icono_material(e.name, dir_) or (
                Gio.ThemedIcon.new("folder-symbolic")
                if dir_
                else Gio.content_type_get_symbolic_icon(Gio.content_type_guess(e.name, None)[0])
            )
            it = self.modelo.append(padre, [icono, nombre, e.path, dir_, False, estado, e.name])
            if dir_:
                self.modelo.append(it, [None, "<i>…</i>", "", False, True, "", ""])  # para que tenga flechita
        if len(entradas) > self.MAX_ENTRADAS:
            self.modelo.append(padre, [None, f"<i>… y {len(entradas) - self.MAX_ENTRADAS} más</i>", "", False, True, "", ""])

    def _al_expandir(self, arbol, it, camino):
        abierta = icono_material(self.modelo[it][6], True, True)
        if abierta:
            self.modelo[it][0] = abierta
        if not self.modelo[it][4]:
            while self.modelo.iter_has_child(it):
                self.modelo.remove(self.modelo.iter_children(it))
            self._llenar(it, self.modelo[it][2])
            self.modelo[it][4] = True
        return False

    def refrescar_estados(self):
        """Cada tanto: vuelve a pintar los colores de git sin cerrar las carpetas abiertas."""
        if not self.visible or not self.p or self.paginas.get_visible_child_name() != "archivos":
            return
        raiz, p = self.raiz_git(), self.p
        if not raiz or getattr(self, "_estados_en_curso", False):
            return
        self._estados_en_curso = True

        def repintar(_m, _camino, it):
            fila = self.modelo[it]
            if fila[2]:
                nuevo = self._marcas(fila[2], fila[6], fila[3])
                if (fila[1], fila[5]) != nuevo:
                    fila[1], fila[5] = nuevo
            return False

        def aplicar(datos):
            self._estados_en_curso = False
            if self.p is p:
                self.estados, self.ignorados, self.carpetas_con_cambios = datos
                self.modelo.foreach(repintar)
            return False

        threading.Thread(target=lambda: GLib.idle_add(aplicar, estados_git(raiz)), daemon=True).start()

    def _al_activar(self, arbol, camino, _col):
        fila = self.modelo[camino]
        if not fila[2]:
            return
        if fila[3]:
            if arbol.row_expanded(camino):
                arbol.collapse_row(camino)
            else:
                arbol.expand_row(camino, False)
        else:
            self.p.abrir_archivo(fila[2])  # en el visor, al costado de las terminales

    def _click_arbol(self, arbol, ev):
        if ev.button != 3:
            return False
        destino = arbol.get_path_at_pos(int(ev.x), int(ev.y))
        if not destino:
            return False
        camino = destino[0]
        arbol.get_selection().select_path(camino)
        ruta, es_dir = self.modelo[camino][2], self.modelo[camino][3]
        if not ruta:
            return True
        rel = os.path.relpath(ruta, self.p.ruta)
        quien = nombre_agente((self.p.panel_agente() or self.p).agente)
        opciones = [
            (f"Mencionar a {quien}   (@{rel})", lambda *_: self.mencionar(rel)),
            ("Pegar la ruta en la terminal", lambda *_: self.pegar_ruta(ruta)),
            ("Copiar la ruta", lambda *_: Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(ruta, -1)),
        ]
        if es_dir:
            opciones += [
                ("Abrir una terminal aquí", lambda *_: self.p.agregar_panel("", "h", cwd=ruta)),
                ("Abrir la carpeta", lambda *_: Gtk.show_uri_on_window(self.app.win, Path(ruta).as_uri(), ev.time)),
            ]
        else:
            opciones += [
                ("Abrir", lambda *_: self.p.abrir_archivo(ruta)),
                ("Abrir con su programa", lambda *_: Gtk.show_uri_on_window(self.app.win, Path(ruta).as_uri(), ev.time)),
                ("Mostrar en su carpeta", lambda *_: Gtk.show_uri_on_window(self.app.win, Path(ruta).parent.as_uri(), ev.time)),
            ]
        menu = Gtk.Menu()
        for texto, fn in opciones:
            item = Gtk.MenuItem(label=texto)
            item.connect("activate", fn)
            menu.append(item)
        menu.show_all()
        menu.attach_to_widget(arbol, None)
        menu.popup_at_pointer(ev)
        self.menu = menu
        return True

    def mencionar(self, rel):
        """Escribe @ruta en el agente del proyecto (sin enviar), para que lo tenga en cuenta."""
        p = self.p
        panel = p.panel_agente()
        if not panel:
            return self.app.aviso(
                "No hay ningún agente corriendo en este proyecto",
                f"Abre uno con el botón {nombre_agente(p.agente)} y vuelve a intentar.",
            )
        p.mostrar_vista("terminales")
        panel.term.paste_text(f"@{rel} ")
        GLib.idle_add(panel.enfocar)

    def pegar_ruta(self, ruta):
        p = self.p
        panel = p.ultimo_foco if p.ultimo_foco in p.paneles else (p.paneles[0] if p.paneles else None)
        if not panel:
            return
        cwd = panel.cwd_actual()
        rel = os.path.relpath(ruta, cwd)
        p.mostrar_vista("terminales")
        panel.term.paste_text(shlex.quote(ruta if rel.startswith("..") else rel) + " ")
        GLib.idle_add(panel.enfocar)

    # --- git ---
    def _cargar_git(self):
        """Lee git en un hilo (en repos grandes son cientos de ms) y pinta cuando llega; la ventana no se traba."""
        raiz = self.raiz_git()
        if not raiz or getattr(self, "_git_de", None) is not self.p:
            for fila in self.lista_ramas.get_children():
                fila.destroy()
            self.grafo.get_buffer().set_text("")
            self.commits_por_linea = {}
        self._git_de = self.p
        if not raiz:
            self.lbl_rama.set_markup("<i>Este proyecto no es un repositorio git.</i>")
            self.expansor_ramas.hide()
            self.expansor_guardados.hide()
            self.fila_sync.hide()
            return
        self._gen_git = getattr(self, "_gen_git", 0) + 1
        gen, p = self._gen_git, self.p

        def leer():
            datos = self._datos_git(p, raiz)
            GLib.idle_add(lambda: gen == self._gen_git and self.p is p and self._pintar_git(datos) and False)

        threading.Thread(target=leer, daemon=True).start()

    def _datos_git(self, p, raiz):
        """Todo lo que muestra la pestaña Git (sin tocar la interfaz: corre en un hilo)."""
        formato = "%(refname:short)\t%(committerdate:relative)"
        return {
            "e": p.estado_remoto() or {},
            "actual": git_ok(raiz, "rev-parse", "--abbrev-ref", "HEAD") or "?",
            "sync": git_ok(raiz, "rev-list", "--left-right", "--count", "@{upstream}...HEAD"),
            "cambios": len((salida_de(["git", "-C", raiz, "status", "--porcelain"]) or "").splitlines()),
            "remotos": set((git_ok(raiz, "remote") or "").split()),
            "locales": [
                linea.split("\t")
                for linea in (
                    git_ok(raiz, "for-each-ref", "--sort=-committerdate", f"--format={formato}", "refs/heads") or ""
                ).splitlines()
            ],
            "remotas": [
                linea.split("\t")
                for linea in (
                    git_ok(raiz, "for-each-ref", "--sort=-committerdate", f"--format={formato}", "refs/remotes") or ""
                ).splitlines()
            ],
            "guardados": guardados_git(raiz),
            # sin refs/stash: lo guardado aparte tiene su lista; en el grafo solo agregaba commits internos de git
            "grafo": salida_de(
                [
                    "git",
                    "-C",
                    raiz,
                    "log",
                    "--graph",
                    "--exclude=refs/stash",
                    "--all",
                    "--date-order",
                    "-n",
                    str(self.COMMITS),
                    "--color=never",
                    "--format=%x1f%h%x1f%D%x1f%s%x1f%ar",
                ]
            ),
        }

    def _pintar_git(self, d):
        for fila in self.lista_ramas.get_children():
            fila.destroy()
        buf = self.grafo.get_buffer()
        buf.set_text("")
        self.commits_por_linea = {}
        self.expansor_ramas.show()
        self.fila_sync.show()
        e = d["e"]
        self.botones_sync["pull"].set_label(f"↓ Pull {e['atras']}" if e.get("atras") else "↓ Pull")
        self.botones_sync["pull"].set_sensitive(bool(e.get("upstream")))
        self.botones_sync["push"].set_label(
            ("↑ Push " + str(e["adelante"]) if e.get("adelante") else "↑ Push") if e.get("upstream") else "↑ Publicar"
        )
        self.botones_sync["push"].set_sensitive(bool(e.get("remotos")) and bool(e.get("rama")))
        self.botones_sync["fetch"].set_sensitive(bool(e.get("remotos")))
        actual = d["actual"]
        texto = f"<b>⎇ {GLib.markup_escape_text(actual)}</b>"
        sync = d["sync"]
        if sync and len(sync.split()) == 2:
            atras, adelante = sync.split()
            texto += f"   <span foreground='{tono('#7f849c')}'>↓{atras} ↑{adelante}</span>"
        cambios = d["cambios"]
        if cambios:
            texto += f"   <span foreground='{tono('#e2c08d')}'>{plural(cambios, 'cambio')} sin commitear</span>"
        self.lbl_rama.set_markup(texto)

        remotos, locales = d["remotos"], d["locales"]
        remotas = [r for r in d["remotas"] if not r[0].endswith("/HEAD") and r[0] not in remotos]
        for nombre, cuando in [(r[0], r[1] if len(r) > 1 else "") for r in locales]:
            self.lista_ramas.add(self._fila_rama(nombre, cuando, nombre == actual, False))
        for nombre, cuando in [(r[0], r[1] if len(r) > 1 else "") for r in remotas[:50]]:
            self.lista_ramas.add(self._fila_rama(nombre, cuando, False, True))
        self.lista_ramas.show_all()
        for fila in self.lista_guardados.get_children():
            fila.destroy()
        guardados = d["guardados"]
        for g in guardados:
            fila = Gtk.ListBoxRow()
            fila.guardado = g
            caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin_start=6, margin_end=6, margin_top=3, margin_bottom=3)
            nombre = Gtk.Label(label=g["nombre"], xalign=0, ellipsize=Pango.EllipsizeMode.END)
            donde = Gtk.Label(label=f"en {g['rama']} · {g['cuando']}" if g["rama"] else g["cuando"], xalign=0)
            donde.get_style_context().add_class("info-git")
            caja.pack_start(nombre, False, False, 0)
            caja.pack_start(donde, False, False, 0)
            fila.add(caja)
            fila.set_tooltip_text("Clic: ver, recuperar, aplicar, crear una rama o borrar")
            self.lista_guardados.add(fila)
        if not guardados:
            vacio = Gtk.ListBoxRow(activatable=False)
            vacio.guardado = None
            lbl = Gtk.Label(label="Nada guardado aparte.", xalign=0, margin_start=6)
            lbl.get_style_context().add_class("info-git")
            vacio.add(lbl)
            self.lista_guardados.add(vacio)
        self.lista_guardados.show_all()
        self.expansor_guardados.set_label(f"Guardados aparte ({len(guardados)})" if guardados else "Guardados aparte")
        self.expansor_guardados.show()
        self.expansor_ramas.set_label(f"Ramas ({len(locales)} locales" + (f", {len(remotas)} remotas)" if remotas else ")"))

        salida = d["grafo"]
        for n, linea in enumerate(salida.splitlines()):
            partes = linea.split("\x1f")
            for i, ch in enumerate(partes[0]):
                if ch in "*|/\\_":
                    buf.insert_with_tags_by_name(
                        buf.get_end_iter(), {"*": "●", "|": "│"}.get(ch, ch), f"carril{(i // 2) % len(CARRILES)}"
                    )
                else:
                    buf.insert(buf.get_end_iter(), ch)
            if len(partes) >= 5:
                corto, refs, asunto, cuando = partes[1:5]
                self.commits_por_linea[n] = corto
                for ref in filter(None, refs.split(", ")):
                    if ref.startswith("HEAD -> "):
                        tag, ref = "ref-actual", ref[8:]
                    elif ref == "HEAD":
                        tag = "ref-actual"
                    elif ref.startswith("tag: "):
                        tag, ref = "ref-tag", ref[5:]
                    elif ref.split("/")[0] in remotos:
                        tag = "ref-remota"
                    else:
                        tag = "ref"
                    buf.insert_with_tags_by_name(buf.get_end_iter(), f" {ref} ", tag)
                    buf.insert(buf.get_end_iter(), " ")
                buf.insert(buf.get_end_iter(), asunto + "  ")
                buf.insert_with_tags_by_name(buf.get_end_iter(), f"{cuando} · {corto}", "tenue")
            buf.insert(buf.get_end_iter(), "\n")
        if not salida.strip():
            buf.insert_with_tags_by_name(buf.get_end_iter(), "Todavía no hay commits.", "tenue")
        return False

    def _sincronizar(self, cual):
        p = self.p
        if not p:
            return
        for b in self.botones_sync.values():
            b.set_sensitive(False)

        def fin(ok):
            self.actualizar()
            self.app.refrescar_git(p)

        {"pull": p.git_pull, "push": p.git_push, "fetch": p.git_fetch}[cual](fin)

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
        fila.set_tooltip_text(f"{nombre}\nClic: opciones")
        return fila

    def _menu_rama(self, lista, fila):
        p = self.p
        opciones = []
        if not p.padre and not fila.actual:
            opciones.append((f"Cambiar «{p.nombre}» a esta rama…", lambda *_: self._cambiar_rama(fila.rama, fila.remota)))
        if not p.padre and p.git_top and not fila.remota:
            opciones.append(("Nueva tarea desde esta rama…", lambda *_: self.app.dialogo_nueva_tarea(p, fila.rama)))
        if not fila.actual:
            actual = p.acciones.actual()
            opciones.append((f"Fusionar en «{actual}»…", lambda *_: p.acciones.fusionar_rama(fila.rama)))
            opciones.append((f"Ver qué commits tiene que «{actual}» no", lambda *_: p.acciones.comparar(fila.rama)))
        opciones.append(("Ver el último commit", lambda *_: p.mostrar_commit(fila.rama)))
        opciones.append((f"✨ Explícame esta rama ({nombre_agente(p.agente)})", lambda *_: p.acciones.explicar(rama=fila.rama)))
        opciones.append(("Copiar el nombre", lambda *_: Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(fila.rama, -1)))
        if not fila.remota:
            opciones.append(("Renombrar…", lambda *_: p.acciones.renombrar_rama(fila.rama)))
            if not fila.actual:
                opciones.append(("Borrar…", lambda *_: p.acciones.borrar_rama(fila.rama)))
        menu = Gtk.Menu()
        for texto, fn in opciones:
            item = Gtk.MenuItem(label=texto)
            item.connect("activate", fn)
            menu.append(item)
        menu.show_all()
        menu.attach_to_widget(fila, None)
        menu.popup_at_widget(fila, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)
        self.menu = menu

    def _cambiar_rama(self, rama, remota):
        self.p.cambiar_rama(rama, remota=remota)  # misma lógica que el selector de ramas

    def _click_grafo(self, vista, ev):
        """Clic en un commit: su detalle. Clic derecho: rama acá, cherry-pick, revert, tag, reset…"""
        if ev.type != Gdk.EventType.BUTTON_PRESS or ev.button not in (1, 3):
            return ev.type == Gdk.EventType._2BUTTON_PRESS
        x, y = vista.window_to_buffer_coords(Gtk.TextWindowType.WIDGET, int(ev.x), int(ev.y))
        resultado = vista.get_iter_at_location(x, y)
        it = resultado[1] if isinstance(resultado, tuple) else resultado
        linea = it.get_line()
        corto = self.commits_por_linea.get(linea)
        if not corto or not self.p:
            return False
        self.marcar_commit(linea)
        if ev.button == 1:
            self.p.mostrar_commit(corto)
        else:
            self.p.acciones.menu_commit(corto, evento=ev, widget=vista)
        return True

    def marcar_commit(self, linea):
        buf = self.grafo.get_buffer()
        buf.remove_tag_by_name("elegido", buf.get_start_iter(), buf.get_end_iter())
        inicio = buf.get_iter_at_line(linea)
        fin = inicio.copy()
        fin.forward_to_line_end()
        buf.apply_tag_by_name("elegido", inicio, fin)
