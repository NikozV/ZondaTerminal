"""El buscador rápido (Ctrl+Shift+P): una caja para ir a cualquier parte sin soltar el teclado.

Encuentra proyectos y tareas (de todas las sesiones), sesiones, archivos del proyecto elegido, notas del Vault y acciones de
Zonda. Los archivos y las notas se leen en un hilo cada vez que se abre: mientras llegan, ya se puede buscar lo demás.
"""

import html
import os
import threading

from zonda import NOMBRE, buscador, pedidos
from zonda.archivos import nombre_visible
from zonda.colores import MODO
from zonda.plataforma import teclas
from zonda.textos import bonita, plural
from zonda.ui.gtk import Gdk, GLib, Gtk, Pango
from zonda.ui.iconos import imagen_archivo
from zonda.ui.pedidos import pedir

ICONOS = {
    "proyecto": "folder-symbolic",
    "sesion": "view-grid-symbolic",
    "accion": "system-run-symbolic",
    "nota": "text-x-generic-symbolic",
    "archivo": "text-x-generic-symbolic",
}
QUE_ES = {"proyecto": "Proyecto", "sesion": "Sesión", "accion": "Acción", "nota": "Nota", "archivo": ""}


def marcado(texto, palabras):
    """El texto para Pango, con lo que coincide en negrita."""
    plano = buscador.normal(texto)
    marcas = [False] * len(texto)
    if len(plano) == len(texto):  # si no, las posiciones no son las mismas (una «ﬁ» pasa a ser dos letras)
        for p in palabras:
            i = plano.find(p)
            if i >= 0:
                marcas[i : i + len(p)] = [True] * len(p)
    salida, previa = [], False
    for c, marca in zip(texto, marcas, strict=True):
        if marca != previa:
            salida.append("<b>" if marca else "</b>")
            previa = marca
        salida.append(html.escape(c, quote=False))
    return "".join(salida) + ("</b>" if previa else "")


class VentanaBuscador:
    def __init__(self, app):
        self.app = app
        self.p = app.seleccionado()
        self.fijos = self._proyectos() + self._sesiones() + self._acciones()
        self.leidos = []  # archivos y notas: llegan del hilo
        self.leyendo = True

        self.win = Gtk.Window(title="Buscar", transient_for=app.win, modal=True, destroy_with_parent=True)
        self.win.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.win.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        self.win.set_default_size(640, 460)
        cabecera = Gtk.HeaderBar(show_close_button=True)
        self.entrada = Gtk.SearchEntry(placeholder_text="Un proyecto, un archivo, una nota o una acción", width_chars=48)
        cabecera.set_custom_title(self.entrada)
        self.win.set_titlebar(cabecera)

        self.lista = Gtk.ListBox(selection_mode=Gtk.SelectionMode.BROWSE)
        self.lista.connect("row-activated", lambda _l, fila: self.elegir(fila))
        self.vacio = Gtk.Label(margin=24)
        self.vacio.get_style_context().add_class("dim-label")
        self.vacio.show()
        self.lista.set_placeholder(self.vacio)
        self.scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        self.scroll.add(self.lista)
        self.pie = Gtk.Label(xalign=0, margin=8, margin_start=12, ellipsize=Pango.EllipsizeMode.END)
        self.pie.get_style_context().add_class("dim-label")
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        caja.pack_start(self.scroll, True, True, 0)
        caja.pack_start(Gtk.Separator(), False, False, 0)
        caja.pack_start(self.pie, False, False, 0)
        self.win.add(caja)

        self.entrada.connect("changed", lambda *_: self.mostrar())  # «search-changed» espera, y acá no hace falta
        self.entrada.connect("activate", lambda *_: self.elegir(self.lista.get_selected_row()))
        self.win.connect("key-press-event", self._tecla)
        self.win.connect("destroy", self._cerrada)
        self.mostrar()
        self.win.show_all()
        self.entrada.grab_focus()
        self._leer()

    # --- qué se puede encontrar ---
    def _proyectos(self):
        app, salen = self.app, []
        varias = len(app.sesiones) > 1
        # Primero los de esta sesión, y el que ya estás viendo al final
        proyectos = sorted(app.todos(), key=lambda p: (p is self.p, app.sesion_de(p) != app.sesion_actual))
        for p in proyectos:
            detalle = f"tarea de {p.padre.nombre}" if p.padre else bonita(p.ruta)
            if varias and app.sesion_de(p) != app.sesion_actual:
                detalle += f"  ·  {app.sesion_de(p)}"
            salen.append(buscador.hallable("proyecto", p.nombre, detalle, lambda p=p: self._ir_a(p)))
        return salen

    def _sesiones(self):
        app = self.app
        return [
            buscador.hallable("sesion", s, "", lambda s=s: app.cambiar_sesion(s), "sesion")
            for s in app.sesiones
            if s != app.sesion_actual
        ]

    def _acciones(self):
        app, p = self.app, self.p
        panel = app._panel_enfocado()
        abierto = p is not None and p.abierto
        todas = (
            (bool(p), "Nueva terminal", "Ctrl+Shift+T", lambda: p.agregar_panel(""), "abrir panel"),
            (abierto, "Dividir: terminal al lado", "Ctrl+Shift+E", lambda: p.agregar_panel("", "h", junto_a=panel), "panel"),
            (abierto, "Dividir: terminal abajo", "Ctrl+Shift+O", lambda: p.agregar_panel("", "v", junto_a=panel), "panel"),
            (abierto, "Maximizar / restaurar el panel", "Ctrl+Shift+X", lambda: p.alternar_zoom(panel), "zoom"),
            (app.se_puede_reabrir(), "Reabrir el último panel cerrado", "Ctrl+Shift+R", app.reabrir_panel, "recuperar"),
            (bool(p), "Ver las terminales", "Ctrl+Shift+D", lambda: self._vista("terminales"), ""),
            (bool(p), "Ver los cambios", "Ctrl+Shift+D", lambda: self._vista("cambios"), "git diff commit"),
            (bool(p), "Nueva tarea", "Ctrl+Shift+B", lambda: app.dialogo_nueva_tarea(p.padre or p), "rama worktree"),
            (bool(p and p.padre), "Crear pull request", "", lambda: p.pull_request(), "merge request github gitlab tarea"),
            (bool(p), "Buscar en el proyecto", "Ctrl+Shift+G", app.buscar_texto, "texto archivos grep"),
            (
                bool(app.bandeja.agentes()),
                "Tus agentes",
                "Ctrl+Shift+J",
                app.bandeja.alternar,
                "bandeja permiso claude codex",
            ),
            (True, "Agregar proyecto", "Ctrl+Shift+N", app.dialogo_agregar, "nuevo carpeta"),
            (True, "Mostrar / ocultar el explorador", "Ctrl+Shift+L", self._explorador, "archivos arbol"),
            (True, "Vault", "Ctrl+Shift+M", app.notas.alternar, "notas obsidian"),
            (True, "Notas adhesivas", "Ctrl+Shift+A", app.adhesivas.alternar, "recordatorios"),
            (True, "Pasar a modo claro" if MODO["actual"] != "claro" else "Pasar a modo oscuro", "", app.alternar_modo, "tema"),
            (True, "Comandos personalizados", "", app.editar_comandos, ""),
            (True, "Pedidos guardados", "", app.editar_pedidos, "prompts agente"),
            (True, "Ajustes", "Ctrl+,", app.abrir_ajustes, "opciones configuracion preferencias tema"),
            (True, "Atajos de teclado", "Ctrl+?", lambda: app.abrir_ajustes("atajos"), ""),
            (True, "Manual de uso", "F1", app.abrir_manual, "ayuda pdf"),
            (True, "Novedades", "", app.ver_novedades, "version"),
            (True, "Buscar actualizaciones", "", lambda: app.actualizaciones.buscar(a_mano=True), "version"),
            (True, f"Acerca de {NOMBRE}", "", app.acerca_de, "version"),
        )
        salen = [
            buscador.hallable("accion", nombre, teclas(atajo), fn, claves) for hay, nombre, atajo, fn, claves in todas if hay
        ]
        if p:
            salen += [
                buscador.hallable("accion", f"Pedir: {x['nombre']}", "", lambda x=x: pedir(p, x, panel), "pedido prompt agente")
                for x in pedidos.cargar()
                if x["activo"]
            ]
        return salen

    def _leer(self):
        raiz = self.p.ruta if self.p and os.path.isdir(self.p.ruta) else None
        con_git = bool(self.p and self.p.raiz_repo())
        notas = self.app.notas
        vault = notas.boveda.raiz if notas.boveda else notas.vault_guardado
        vault = vault if vault and os.path.isdir(vault) else None

        def leer():
            salen = [buscador.de_ruta("archivo", r) for r in buscador.archivos(raiz, con_git)] if raiz else []
            salen += [buscador.de_ruta("nota", r) for r in buscador.recorrer(vault, ".md")] if vault else []
            GLib.idle_add(llego, salen)

        def llego(salen):
            self.leyendo = False
            if self.win:
                self.leidos = salen
                self.mostrar(conservar=True)
            return False

        threading.Thread(target=leer, daemon=True).start()

    # --- mostrar ---
    def mostrar(self, conservar=False):
        """conservar: llegaron los archivos mientras elegías; la fila elegida sigue siendo la misma si todavía está."""
        elegida = self.lista.get_selected_row() if conservar else None
        elegida = elegida and elegida.hallable
        consulta, self.linea = buscador.separar_linea(self.entrada.get_text())
        palabras = buscador.normal(consulta).split()
        if palabras:
            salen = buscador.buscar(self.fijos + self.leidos, consulta)
            if self.p:  # al final: por si lo que buscas no es un nombre
                texto = self.entrada.get_text().strip()
                que = f"Buscar «{texto}» en los archivos de {self.p.nombre}"
                salen.append(buscador.hallable("accion", que, "", lambda: self.app.buscar_texto(texto)))
        else:
            salen = [h for h in self.fijos if h.tipo != "accion"] + [h for h in self.fijos if h.tipo == "accion"]
        for fila in self.lista.get_children():
            fila.destroy()
        for h in salen:
            self.lista.add(self._fila(h, palabras))
        self.vacio.set_text("Leyendo los archivos…" if self.leyendo else "No hay nada con ese nombre.")
        self.lista.show_all()
        filas = self.lista.get_children()
        if filas:
            self._marcar(next((f for f in filas if f.hallable is elegida), filas[0]))
        self.pie.set_text(self._pie())

    def _pie(self):
        if self.leyendo:
            return "Leyendo los archivos…"
        n = sum(h.tipo == "archivo" for h in self.leidos)
        donde = f"{plural(n, 'archivo')} en {self.p.nombre}  ·  " if self.p else ""
        return f"{donde}Enter: abrir  ·  Esc: cerrar  ·  «archivo:120» va a esa línea"

    def _fila(self, h, palabras):
        fila = Gtk.ListBoxRow()
        fila.hallable = h
        caja = Gtk.Box(spacing=10, margin=6, margin_start=12, margin_end=12)
        nombre, detalle = nombre_visible(h.nombre), nombre_visible(h.detalle)
        icono = imagen_archivo(nombre) if h.tipo in ("archivo", "nota") else None
        caja.pack_start(icono or Gtk.Image.new_from_icon_name(ICONOS[h.tipo], Gtk.IconSize.MENU), False, False, 0)
        titulo = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.MIDDLE)
        titulo.set_markup(marcado(nombre, palabras))
        caja.pack_start(titulo, False, True, 0)
        de_archivo = h.tipo in ("archivo", "nota")
        lbl = Gtk.Label(xalign=0 if h.tipo != "accion" else 1, ellipsize=Pango.EllipsizeMode.START)
        lbl.set_markup(f"<small>{marcado(detalle, palabras if de_archivo else ())}</small>")
        lbl.get_style_context().add_class("dim-label")
        caja.pack_start(lbl, True, True, 0)
        if QUE_ES[h.tipo]:
            que = Gtk.Label()
            que.set_markup(f"<small>{QUE_ES[h.tipo]}</small>")
            que.get_style_context().add_class("dim-label")
            caja.pack_end(que, False, False, 0)
        fila.add(caja)
        return fila

    def _marcar(self, fila):
        """Elige la fila y la deja a la vista, sin sacar el foco de donde escribes."""
        self.lista.select_row(fila)

        def a_la_vista():
            if self.win and fila.get_parent():
                a = fila.get_allocation()
                self.scroll.get_vadjustment().clamp_page(a.y, a.y + a.height)
            return False

        GLib.idle_add(a_la_vista)

    # --- teclado ---
    def _tecla(self, _win, ev):
        k = ev.keyval
        if k == Gdk.KEY_Escape:
            self.cerrar()
            return True
        saltos = {
            Gdk.KEY_Down: 1,
            Gdk.KEY_KP_Down: 1,
            Gdk.KEY_Up: -1,
            Gdk.KEY_KP_Up: -1,
            Gdk.KEY_Page_Down: 8,
            Gdk.KEY_Page_Up: -8,
        }
        if k not in saltos:
            return False
        filas = self.lista.get_children()
        if filas:
            fila = self.lista.get_selected_row()
            i = (fila.get_index() if fila else 0) + saltos[k]
            # De a una da la vuelta; de a página se queda en la punta
            self._marcar(filas[i % len(filas) if abs(saltos[k]) == 1 else max(0, min(i, len(filas) - 1))])
        return True

    # --- abrir ---
    def elegir(self, fila):
        if not fila:
            return
        h, linea = fila.hallable, self.linea
        self.cerrar()
        if h.tipo == "archivo":
            self._a_las_terminales()
            self.p.abrir_archivo(os.path.join(self.p.ruta, h.valor), linea=linea)
        elif h.tipo == "nota":
            self.app.notas.ir_a(h.valor)
        else:
            h.valor()

    def _a_las_terminales(self):
        if self.app.notas.modo == "completo":  # el Vault ocupa toda la ventana: taparía lo que vas a ver
            self.app.notas.poner_modo("oculto")

    def _ir_a(self, p):
        self._a_las_terminales()
        self.app.ir_a(p)
        GLib.idle_add(lambda: p.enfocar() and False)

    def _vista(self, nombre):
        self._a_las_terminales()
        self.p.mostrar_vista(nombre)

    def _explorador(self):
        self.app.boton_explorador.set_active(not self.app.boton_explorador.get_active())

    def cerrar(self):
        if self.win:
            self.win.destroy()

    def _cerrada(self, *_):
        self.win = None
        self.app.buscador = None
