"""«Pull request» de una tarea: muestra el título y la descripción propuestos, y cuando aceptas sube la rama y abre la
página del sitio con todo cargado. Quien lo crea eres tú, ahí."""

import os

from zonda import pull_request as pr
from zonda.git import ErrorGit, git, git_ok
from zonda.idioma import tr
from zonda.textos import plural
from zonda.ui.gtk import Gdk, Gtk


def crear(tarea):
    app, raiz, base, rama = tarea.app, tarea.worktree, tarea.base, tarea.rama
    if getattr(tarea, "subiendo_pr", False):
        return
    if not os.path.isdir(raiz):
        return app.aviso(tr("No está la carpeta de la tarea"), raiz)
    if git_ok(raiz, "rev-parse", "--verify", "--quiet", f"refs/heads/{base}") is None:
        return app.aviso(
            tr("«{base}» no es una rama", base=base),
            tr("No sé contra qué rama pedir que se sume «{rama}». Créalo desde la web.", rama=rama),
        )
    try:
        datos = pr.preparar(raiz, base, rama)
        sucios = len(git(raiz, "status", "--porcelain").splitlines())
    except ErrorGit as e:
        return app.aviso(tr("No se puede crear el pull request"), str(e))
    sitio = datos["sitio"]
    if not sitio:
        return app.aviso(
            tr("No se puede crear el pull request"),
            tr("El remoto «{remoto}» no es un sitio web como GitHub o GitLab.", remoto=datos["remoto"]),
        )
    if not datos["commits"]:
        extra = tr("\n\nHay cambios sin commitear: commitéalos primero.") if sucios else ""
        return app.aviso(
            tr("Todavía no hay nada para pedir"),
            tr("La rama {rama} no tiene commits que no estén en {base}.{extra}", rama=rama, base=base, extra=extra),
        )
    elegido = Dialogo(app, tarea, datos, sucios).elegir()
    if not elegido:
        return
    titulo, descripcion = elegido
    argv = pr.argv_push(datos["remoto"], rama)

    def fin(ok, salida):
        tarea.subiendo_pr = False
        if not ok:
            return app.aviso_salida(tr("No se pudo subir la rama"), salida, tarea, " ".join(argv))
        tarea.actualizar_git()
        url, entera = pr.enlace(sitio, base, rama, titulo, descripcion)
        if sitio.clase == "otro":
            url = pr.enlace_del_push(salida, sitio) or url
        if not (sitio.recibe_texto and entera):
            Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(f"{titulo}\n\n{descripcion}".strip(), -1)
        app.abrir_enlace(url)

    tarea.subiendo_pr = True
    app.correr(raiz, argv, fin)


class Dialogo:
    def __init__(self, app, tarea, datos, sucios):
        sitio, n = datos["sitio"], len(datos["commits"])
        self.d = d = Gtk.Dialog(title=tr("Crear {que}", que=sitio.que), transient_for=app.win, modal=True)
        d.set_default_size(620, 420)
        caja = d.get_content_area()
        caja.set_spacing(8)
        caja.set_border_width(14)
        de_a = Gtk.Label(label=f"{tarea.rama}  →  {tarea.base}   ·   {plural(n, 'commit')}", xalign=0, wrap=True)
        titulo, descripcion = pr.propuesta(datos["commits"])
        self.titulo = Gtk.Entry(text=titulo, activates_default=True)
        vista = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=False)
        for lado in ("left", "right", "top", "bottom"):
            getattr(vista, f"set_{lado}_margin")(6)
        self.texto = vista.get_buffer()
        self.texto.set_text(descripcion)
        desliza = Gtk.ScrolledWindow(hexpand=True, vexpand=True)
        desliza.set_shadow_type(Gtk.ShadowType.IN)
        desliza.add(vista)
        self.nota = Gtk.Label(label=self._nota(tarea, datos, sucios), xalign=0, wrap=True, max_width_chars=80)
        self.nota.get_style_context().add_class("info-git")
        caja.pack_start(de_a, False, False, 0)
        caja.pack_start(Gtk.Label(label=tr("Título"), xalign=0), False, False, 0)
        caja.pack_start(self.titulo, False, False, 0)
        caja.pack_start(Gtk.Label(label=tr("Descripción"), xalign=0), False, False, 0)
        caja.pack_start(desliza, True, True, 0)
        caja.pack_start(self.nota, False, False, 0)
        d.add_button(tr("Cancelar"), Gtk.ResponseType.CANCEL)
        ok = d.add_button(tr("Subir y abrir {nombre}", nombre=sitio.nombre), Gtk.ResponseType.OK)
        ok.get_style_context().add_class("suggested-action")
        d.set_default_response(Gtk.ResponseType.OK)
        self.titulo.connect("changed", lambda *_: ok.set_sensitive(bool(self.titulo.get_text().strip())))

    @staticmethod
    def _nota(tarea, datos, sucios):
        sitio = datos["sitio"]
        partes = [
            tr(
                "Se sube la rama a «{remoto}» y se abre {nombre} con el {que} armado. No se crea hasta que lo envíes ahí.",
                remoto=datos["remoto"],
                nombre=sitio.nombre,
                que=sitio.que,
            )
        ]
        if not sitio.recibe_texto:
            partes.append(tr("El título y la descripción quedan copiados: pégalos en la página."))
        if sucios:
            partes.append(tr("Hay {archivos} sin commitear: no se van a incluir.", archivos=plural(sucios, "archivo")))
        if not datos["base_subida"]:
            partes.append(
                tr("No veo «{base}» en «{remoto}»: si nunca la subiste, hazlo primero.", base=tarea.base, remoto=datos["remoto"])
            )
        return "\n".join(partes)

    def elegir(self):
        """(título, descripción), o None si cancelas."""
        self.d.show_all()
        r = self.d.run()
        elegido = self.titulo.get_text().strip(), self.texto.get_text(*self.texto.get_bounds(), False).strip()
        self.d.destroy()
        return elegido if r == Gtk.ResponseType.OK and elegido[0] else None
