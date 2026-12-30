"""El explorador: los archivos del proyecto elegido, con los colores de git. Las ramas y el historial están en
Cambios (ui/panel_git.py)."""

import os
import shlex
import threading
from pathlib import Path

from zonda.agentes import nombre_agente
from zonda.archivos import nombre_visible
from zonda.colores import COLORES_GIT, tono
from zonda.git import estados_git
from zonda.idioma import tr
from zonda.textos import bonita
from zonda.ui.gtk import Gdk, Gio, GLib, Gtk, Pango
from zonda.ui.iconos import icono_material


class Explorador:
    MAX_ENTRADAS = 2000

    def __init__(self, app):
        self.app = app
        self.p = None
        self.visible = False
        self.ancho_guardado = 280
        self.estados = {}  # ruta relativa al repo → letra de git (M, A, D, R, ?, U)
        self.ignorados = set()
        self.carpetas_con_cambios = set()
        self.expandidas = {}  # por proyecto: carpetas abiertas en el árbol
        self._crear_widgets()

    def _crear_widgets(self):
        self.caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.caja.set_size_request(200, -1)
        cabecera = Gtk.Box(spacing=6, margin=6)
        titulo = Gtk.Label(xalign=0, margin_start=4)
        titulo.set_markup(f"<b>{tr('Archivos')}</b>")
        refrescar = Gtk.Button.new_from_icon_name("view-refresh-symbolic", Gtk.IconSize.BUTTON)
        refrescar.set_tooltip_text(tr("Actualizar"))
        refrescar.connect("clicked", lambda *_: self.actualizar())
        cabecera.pack_start(titulo, True, True, 0)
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

        self.caja.pack_start(cabecera, False, False, 0)
        self.caja.pack_start(self.lbl_raiz, False, False, 0)
        self.caja.pack_start(archivos, True, True, 0)
        self.caja.set_no_show_all(True)

    # --- mostrar / ocultar ---
    def poner_visible(self, visible):
        if visible == self.visible:
            return
        if visible:
            self.caja.set_no_show_all(False)
            self.caja.show_all()
            self.app.cuerpo.set_position(self.ancho_guardado)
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
            self.actualizar()

    def raiz_git(self):
        if not self.p:
            return None
        return self.p.worktree if self.p.padre else self.p.git_top

    def actualizar(self):
        if not self.visible:
            return
        if not self.p:  # una sesión vacía: antes quedaba la ruta del proyecto anterior
            self.lbl_raiz.set_text("")
            self.modelo.clear()
            return
        self.lbl_raiz.set_text(bonita(self.p.ruta))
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
            if nombre_visible(e.name) != e.name:
                # Un nombre que no es UTF-8: GTK no lo puede guardar ni mostrar (fallaba el árbol entero). Se ve con �,
                # apagado y sin ruta, así que no se abre.
                visible = f"<span alpha='45%'><i>{GLib.markup_escape_text(nombre_visible(e.name))}</i></span>"
                self.modelo.append(padre, [None, visible, "", False, True, "", ""])
                continue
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
            self.modelo.append(
                padre, [None, tr("<i>… y {n} más</i>", n=len(entradas) - self.MAX_ENTRADAS), "", False, True, "", ""]
            )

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
        if not self.visible or not self.p:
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
            if self.p is p and datos != (self.estados, self.ignorados, self.carpetas_con_cambios):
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
            (tr("Mencionar a {quien}   (@{rel})", quien=quien, rel=rel), lambda *_: self.mencionar(rel)),
            (tr("Pegar la ruta en la terminal"), lambda *_: self.pegar_ruta(ruta)),
            (tr("Copiar la ruta"), lambda *_: Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(ruta, -1)),
        ]
        if es_dir:
            opciones += [
                (tr("Abrir una terminal aquí"), lambda *_: self.p.agregar_panel("", "h", cwd=ruta)),
                (tr("Abrir la carpeta"), lambda *_: Gtk.show_uri_on_window(self.app.win, Path(ruta).as_uri(), ev.time)),
            ]
        else:
            opciones += [
                (tr("Abrir"), lambda *_: self.p.abrir_archivo(ruta)),
                # Lo de un repo ajeno no es confiable: un .desktop o un script se abren ejecutándose. Se pregunta igual que
                # con un enlace (salvo lo que solo se mira: PDF, imágenes, documentos…)
                (tr("Abrir con su programa"), lambda *_: self.app.abrir_enlace(Path(ruta).as_uri(), ev.time)),
                (
                    tr("Mostrar en su carpeta"),
                    lambda *_: Gtk.show_uri_on_window(self.app.win, Path(ruta).parent.as_uri(), ev.time),
                ),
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
                tr("No hay ningún agente corriendo en este proyecto"),
                tr("Abre uno con el botón {nombre_agente} y vuelve a intentar.", nombre_agente=nombre_agente(p.agente)),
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
