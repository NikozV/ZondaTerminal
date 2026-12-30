"""El detalle de un commit."""

import os
import re

from zonda.colores import COLORES_ESTADO, tono
from zonda.git import NOMBRES_ESTADO, ErrorGit, git, git_ok, parsear_cambios, salida_de
from zonda.idioma import tr
from zonda.ui.gtk import Gdk, GLib, Gtk, Pango
from zonda.ui.iconos import imagen_archivo
from zonda.ui.tema import etiqueta_color, tematizar

# ---------------------------------------------------------------------------
# GitKraken, tandas 2 y 3: el detalle de un commit, lo que se puede hacer con commits y ramas,
# guardar aparte (stash) y «Explícame» con el agente. Lo que crea commits corre con los hooks del
# proyecto (App.correr). Si algo choca, eliges: cancelar (la carpeta queda como estaba) o resolverlo
# en Cambios. Nada borra trabajo sin avisar qué se pierde.
# ---------------------------------------------------------------------------


def pintar_diff(buf, salida, max_lineas):
    """Escribe un diff en el buffer, con números de línea y colores (mismos tags que la vista de Cambios)."""
    buf.set_text("")

    def info(texto, tag="info"):
        buf.insert_with_tags_by_name(buf.get_end_iter(), texto + "\n", tag)

    viejo = nuevo = 0
    en_hunk = False
    renglones = salida.splitlines()
    lineas = 0
    for n, linea in enumerate(renglones):
        if n >= max_lineas:
            info(tr("… el diff sigue ({n} líneas más).", n=len(renglones) - n))
            break
        if linea.startswith("diff --git"):
            en_hunk = False
            continue
        if linea.startswith("@@"):
            m = re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@(.*)", linea)
            if m:
                viejo, nuevo = int(m.group(1)), int(m.group(2))
                en_hunk = True
                info(tr("{valor:>11} @@ línea {nuevo}{group}", valor="", nuevo=nuevo, group=m.group(3)), "hunk")
            continue
        if not en_hunk:
            if linea.startswith("Binary files") or linea.startswith("Archivos binarios"):
                info(tr("Archivo binario: no se muestra el diff."))
            elif linea.startswith("rename from"):
                info(tr("Renombrado desde {linea}", linea=linea[12:]))
            elif linea.startswith("deleted file"):
                info(tr("Archivo borrado."))
            elif linea.startswith("new file"):
                info(tr("Archivo nuevo."))
            continue
        if linea.startswith("\\"):
            info(tr("{valor:>12}(sin salto de línea al final)", valor=""))
            continue
        signo, texto = linea[:1], linea[1:]
        if signo == "+":
            v, nv, tag = None, nuevo, "mas"
            nuevo += 1
        elif signo == "-":
            v, nv, tag = viejo, None, "menos"
            viejo += 1
        else:
            v, nv, tag = viejo, nuevo, None
            viejo += 1
            nuevo += 1
        margen = f"{'' if v is None else v:>5} {'' if nv is None else nv:>5} "
        buf.insert_with_tags_by_name(buf.get_end_iter(), margen, *(["gutter", tag] if tag else ["gutter"]))
        if tag:
            buf.insert_with_tags_by_name(buf.get_end_iter(), f"{signo}{texto}\n", tag)
        else:
            buf.insert(buf.get_end_iter(), f" {texto}\n")
        lineas += 1
    if not lineas and buf.get_char_count() == 0:
        info(tr("Sin diferencias de texto."))
    buf.place_cursor(buf.get_start_iter())


class VistaCommit:
    """El detalle de un commit, como en GitKraken: mensaje, autor, archivos y el diff de cada uno."""

    MAX_LINEAS = 5000

    def __init__(self, proyecto):
        self.p, self.app = proyecto, proyecto.app
        self.info = None
        self.archivos = []
        self.caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        barra = Gtk.Box(spacing=6)
        barra.get_style_context().add_class("barra-proyecto")
        volver = Gtk.Button(
            label=tr("Volver"),
            image=Gtk.Image.new_from_icon_name("go-previous-symbolic", Gtk.IconSize.BUTTON),
            always_show_image=True,
            tooltip_text=tr("Volver a las terminales"),
        )
        volver.connect("clicked", lambda *_: self.p.mostrar_vista("terminales"))
        tematizar(volver, "go-previous-symbolic")
        self.lbl_titulo = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END)
        copiar = Gtk.Button.new_from_icon_name("edit-copy-symbolic", Gtk.IconSize.BUTTON)
        copiar.set_tooltip_text(tr("Copiar el hash"))
        copiar.connect(
            "clicked", lambda *_: self.info and Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(self.info["hash"], -1)
        )
        self.btn_acciones = Gtk.Button(
            label=tr("Acciones"),
            image=Gtk.Image.new_from_icon_name("view-more-symbolic", Gtk.IconSize.BUTTON),
            always_show_image=True,
            tooltip_text=tr("Crear una rama acá, cherry-pick, revert, tag o reset"),
        )
        self.btn_acciones.connect(
            "clicked", lambda b: self.info and self.p.acciones.menu_commit(self.info["hash"], widget=b, con_detalle=False)
        )
        tematizar(self.btn_acciones, "view-more-symbolic")
        barra.pack_start(volver, False, False, 0)
        barra.pack_start(self.lbl_titulo, True, True, 6)
        barra.pack_end(self.btn_acciones, False, False, 0)
        barra.pack_end(copiar, False, False, 0)
        self.lbl_info = Gtk.Label(
            xalign=0, yalign=0, wrap=True, selectable=True, margin_start=14, margin_end=14, margin_top=10, margin_bottom=10
        )
        info = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, max_content_height=220, propagate_natural_height=True)
        info.add(self.lbl_info)

        self.lista = Gtk.ListBox(selection_mode=Gtk.SelectionMode.BROWSE)
        self.lista.connect("row-selected", lambda _lista, f: f and self._mostrar_archivo(f.archivo))
        lateral = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        lateral.add(self.lista)
        self.lbl_archivo = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.START, margin=6)
        self.vista = Gtk.TextView(
            editable=False,
            cursor_visible=False,
            monospace=True,
            wrap_mode=Gtk.WrapMode.NONE,
            left_margin=4,
            top_margin=4,
            bottom_margin=4,
        )
        buf = self.vista.get_buffer()
        etiqueta_color(buf, "gutter", foreground="#6c7086")
        etiqueta_color(buf, "mas", paragraph_background="#163521")
        etiqueta_color(buf, "menos", paragraph_background="#3a1b20")
        etiqueta_color(buf, "hunk", foreground="#89b4fa", paragraph_background="#1b2133")
        etiqueta_color(buf, "info", foreground="#a6adc8", style=Pango.Style.ITALIC)
        desplazable = Gtk.ScrolledWindow()
        desplazable.get_style_context().add_class("diff")
        desplazable.add(self.vista)
        derecha = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        derecha.pack_start(self.lbl_archivo, False, False, 0)
        derecha.pack_start(desplazable, True, True, 0)
        division = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        division.pack1(lateral, False, False)
        division.pack2(derecha, True, False)
        division.set_position(290)
        self.caja.pack_start(barra, False, False, 0)
        self.caja.pack_start(info, False, False, 0)
        self.caja.pack_start(Gtk.Separator(), False, False, 0)
        self.caja.pack_start(division, True, True, 0)

    def cargar(self, ref):
        raiz = self.p.raiz_repo()
        # Un tag anotado (o una rama) se resuelve a su commit: si no, git show muestra primero los datos del tag
        ref = git_ok(raiz, "rev-parse", "--verify", "--quiet", "--end-of-options", f"{ref}^{{commit}}") or ref
        datos = git_ok(
            raiz,
            "show",
            "-s",
            "--format=%H%x1f%h%x1f%an%x1f%ae%x1f%ad%x1f%ar%x1f%P%x1f%D%x1f%s%x1f%b%x1fFIN",
            "--date=format:" + tr("%d/%m/%Y %H:%M"),
            "--end-of-options",
            ref,
        )
        partes = (datos or "").split("\x1f")
        if len(partes) < 11:
            self.info = None
            self.lbl_titulo.set_text("")
            self.lbl_info.set_text(tr("No encontré el commit {ref}.", ref=ref))
            return False
        h, corto, autor, correo, fecha, hace, padres, refs, asunto, cuerpo = partes[:10]
        self.info = {"hash": h, "corto": corto, "asunto": asunto, "padres": padres.split()}
        esc = GLib.markup_escape_text
        self.lbl_titulo.set_markup(f"<tt>{esc(corto)}</tt>  <b>{esc(asunto)}</b>")
        chips = []
        for r in filter(None, refs.split(", ")):
            if r.startswith("HEAD -> "):
                r = r[8:]
            if r == "HEAD":
                continue
            color = tono("#f9e2af" if r.startswith("tag: ") else "#89b4fa")
            chips.append(f"<span foreground='{color}'>{'🏷 ' + esc(r[5:]) if r.startswith('tag: ') else '⎇ ' + esc(r)}</span>")
        texto = f"<big><b>{esc(asunto)}</b></big>"
        if cuerpo.strip():
            texto += f"\n\n{esc(cuerpo.strip())}"
        texto += (
            f"\n\n<span foreground='{tono('#9894ab')}'>{esc(autor)} &lt;{esc(correo)}&gt;  ·  {esc(fecha)} ({esc(hace)})  ·  "
            f"<tt>{esc(h)}</tt></span>"
        )
        if len(self.info["padres"]) > 1:
            texto += tr(
                "\n<span foreground='{tono}'>Merge de {join}</span>",
                tono=tono("#9894ab"),
                join=" y ".join(p[:7] for p in self.info["padres"]),
            )
        if chips:
            texto += "\n" + "   ".join(chips)
        self.lbl_info.set_markup(texto)
        # Los archivos (en un merge: lo que trajo respecto de su primer padre)
        try:
            numstat = git(raiz, "show", "--format=", "-M", "--numstat", "-z", "--diff-merges=first-parent", h)
            estados = git(raiz, "show", "--format=", "-M", "--name-status", "-z", "--diff-merges=first-parent", h)
        except ErrorGit as e:
            numstat = estados = ""
            self.lbl_archivo.set_text(str(e))
        self.archivos = parsear_cambios(numstat, estados, "", raiz)
        for fila in self.lista.get_children():
            fila.destroy()
        for a in self.archivos:
            fila = Gtk.ListBoxRow()
            fila.archivo = a
            caja = Gtk.Box(spacing=8)
            caja.get_style_context().add_class("archivo-diff")
            estado = Gtk.Label()
            estado.set_markup(
                f"<tt><b><span foreground='{tono(COLORES_ESTADO.get(a['estado'], '#cdd6f4'))}'>{a['estado']}</span></b></tt>"
            )
            carpeta, nombre = os.path.split(a["ruta"])
            textos = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            textos.pack_start(Gtk.Label(label=nombre, xalign=0, ellipsize=Pango.EllipsizeMode.END), False, False, 0)
            if carpeta:
                d = Gtk.Label(label=carpeta + "/", xalign=0, ellipsize=Pango.EllipsizeMode.START)
                d.get_style_context().add_class("dir")
                textos.pack_start(d, False, False, 0)
            cifras = Gtk.Label()
            cifras.set_markup(
                f"<small>{tr('binario')}</small>"
                if a["mas"] == "-"
                else f"<small><span foreground='{tono('#a6e3a1')}'>+{a['mas']}</span> "
                f"<span foreground='{tono('#f38ba8')}'>−{a['menos']}</span></small>"
            )
            caja.pack_start(estado, False, False, 0)
            img = imagen_archivo(nombre)
            if img:
                caja.pack_start(img, False, False, 0)
            caja.pack_start(textos, True, True, 0)
            caja.pack_end(cifras, False, False, 0)
            fila.add(caja)
            self.lista.add(fila)
        self.lista.show_all()
        if self.archivos:
            self.lista.select_row(self.lista.get_row_at_index(0))
        else:
            self.lbl_archivo.set_text("")
            pintar_diff(self.vista.get_buffer(), "", self.MAX_LINEAS)
        return True

    def _mostrar_archivo(self, a):
        raiz = self.p.raiz_repo()
        rutas = [a["viejo"], a["ruta"]] if a["viejo"] else [a["ruta"]]
        salida = salida_de(
            [
                "git",
                "-C",
                raiz,
                "show",
                "--format=",
                "--no-color",
                "--no-ext-diff",
                "-M",
                "--diff-merges=first-parent",
                self.info["hash"],
                "--",
                *rutas,
            ]
        )
        titulo = a["ruta"] if not a["viejo"] else f"{a['viejo']} → {a['ruta']}"
        self.lbl_archivo.set_markup(
            f"<b>{GLib.markup_escape_text(titulo)}</b>  <small>{NOMBRES_ESTADO.get(a['estado'], '')}</small>"
        )
        pintar_diff(self.vista.get_buffer(), salida, self.MAX_LINEAS)
