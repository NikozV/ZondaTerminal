"""Lo que se puede hacer con commits, ramas y lo guardado aparte."""

import shlex

from zonda import cuentas
from zonda.agentes import carpeta_pedidos, nombre_agente, pedido_agente, ruta_agente
from zonda.colores import tono
from zonda.git import QUE_HACE, ErrorGit, en_conflicto, git, git_ok, rama_principal, salida_de
from zonda.idioma import segun, tr
from zonda.textos import plural
from zonda.ui.explicacion import VentanaExplicacion
from zonda.ui.gtk import Gdk, GLib, Gtk, Pango


class AccionesGit:
    """Lo que se puede hacer con un commit o una rama desde el historial. Lo que pierde trabajo avisa antes qué se pierde."""

    def __init__(self, proyecto):
        self.p, self.app = proyecto, proyecto.app

    def raiz(self):
        return self.p.raiz_repo()

    def actual(self):
        return git_ok(self.raiz(), "rev-parse", "--abbrev-ref", "HEAD") or "HEAD"

    def info(self, ref):
        ref = git_ok(self.raiz(), "rev-parse", "--verify", "--quiet", "--end-of-options", f"{ref}^{{commit}}") or ref
        formato = "--format=%H%x1f%h%x1f%s%x1f%P%x1fFIN"
        partes = (git_ok(self.raiz(), "show", "-s", formato, "--end-of-options", ref) or "").split("\x1f")
        if len(partes) < 5:
            return None
        return {"hash": partes[0], "corto": partes[1], "asunto": partes[2], "padres": partes[3].split()}

    def en_mi_rama(self, ref):
        return git_ok(self.raiz(), "merge-base", "--is-ancestor", "--end-of-options", ref, "HEAD") is not None

    def sin_commitear(self):
        return len((git_ok(self.raiz(), "status", "--porcelain", "--untracked-files=no") or "").splitlines())

    def rama_de_tarea(self, rama):
        principal = self.p.padre or self.p
        return next((t for t in principal.tareas if t.rama == rama), None)

    def _despues(self):
        self.app.rama_cambiada(self.p)
        self.app.refrescar_git(self.p)

    def _correr(self, argv, titulo_error, al_ok=None, abortar=None):
        """Corre git con los hooks del proyecto. Si queda a medias por un conflicto, ofrece cancelarlo o resolverlo."""
        raiz = self.raiz()

        def fin(ok, salida):
            if ok:
                if al_ok:
                    al_ok(salida)
            else:
                conflictos = "\n".join(en_conflicto(raiz))
                if conflictos:
                    self.p.ofrecer_resolver(raiz, conflictos, abortar, QUE_HACE.get(argv[1], tr("La operación")))
                else:
                    if abortar:
                        git_ok(raiz, *abortar)
                    self.app.aviso_salida(titulo_error, salida, self.p, " ".join(shlex.quote(a) for a in argv))
            self._despues()

        self.app.correr(raiz, argv, fin)

    # --- explicar con el agente ---
    def explicar(self, ref=None, rama=None):
        """El agente del proyecto explica un commit o una rama (un pedido de una vez, sin herramientas)."""
        raiz, agente = self.raiz(), self.p.agente
        if not ruta_agente(agente, refrescar=True):
            return self.app.ofrecer_instalar(agente, self.p)
        if rama:
            actual = self.actual()
            base = actual if rama != actual else rama_principal(raiz)
            if base and base != rama and git_ok(raiz, "merge-base", "--end-of-options", base, rama):
                commits = git_ok(raiz, "log", "--no-merges", "--format=%h %s", "--end-of-options", f"{base}..{rama}") or ""
                cambios = salida_de(["git", "-C", raiz, "diff", "--stat", "--patch", "--end-of-options", f"{base}...{rama}"])
                que = tr("la rama «{rama}» (lo que tiene que «{base}» no tiene)", rama=rama, base=base)
            else:
                commits = git_ok(raiz, "log", "--no-merges", "-n", "20", "--format=%h %s", "--end-of-options", rama) or ""
                cambios = ""
                que = tr("la rama «{rama}» (sus últimos commits)", rama=rama)
            contenido = tr(
                "Commits:\n{valor}\n\nCambios:\n{valor2}",
                valor=commits or "(ninguno)",
                valor2=cambios[:60000] or tr("(sin diferencias)"),
            )
            titulo = tr("La rama «{rama}»", rama=rama)
        else:
            info = self.info(ref)
            if not info:
                return
            contenido = salida_de(
                ["git", "-C", raiz, "show", "--stat", "--patch", "--format=fuller", "--diff-merges=first-parent", info["hash"]]
            )[:60000]
            que = tr("este commit")
            titulo = f"{info['corto']}  {info['asunto']}"
        prompt = (
            tr(
                "Explícame {que} de git, en español, claro y breve, para alguien del equipo:\n1. Qué hace, en una "
                "o dos frases.\n2. Los cambios importantes, por archivo o por tema.\n3. Riesgos o cosas que "
                "convendría revisar.\nUsa Markdown simple. No inventes nada que no esté en lo que sigue.\n\n",
                que=que,
            )
            + contenido
        )
        ventana = VentanaExplicacion(self.app, titulo, nombre_agente(agente))
        argv, entrada = pedido_agente(agente, prompt)
        entorno = cuentas.entorno(self.p.cuenta, agente=agente)  # la cuenta del agente del proyecto, si eligió una
        self.app.correr(carpeta_pedidos(), argv, ventana.mostrar, entrada=entrada, solo_stdout=True, extra_env=entorno)
        return ventana

    # --- guardar aparte (git stash) ---
    def guardar_aparte(self):
        raiz = self.raiz()
        if not git_ok(raiz, "status", "--porcelain"):
            return self.app.aviso(tr("No hay cambios para guardar aparte"), tr("La carpeta está igual que el último commit."))
        marcados = bool(git_ok(raiz, "diff", "--cached", "--name-only"))
        nombre = Gtk.Entry(activates_default=True, width_chars=34, placeholder_text=tr("ej: login a medias"))
        nuevos = Gtk.CheckButton(label=tr("Incluir los archivos nuevos (los que git todavía no sigue)"), active=True)
        solo = Gtk.CheckButton(label=tr("Solo lo marcado para el commit"), active=False, sensitive=marcados)
        solo.connect("toggled", lambda b: nuevos.set_sensitive(not b.get_active()))
        d, _, error = self._dialogo(
            tr("Guardar aparte"),
            tr("Guardar aparte"),
            [(tr("Nombre"), nombre), (None, nuevos), (None, solo)],
            tr(
                "Saca tus cambios sin commitear y los guarda en una lista; la carpeta queda como el último "
                "commit. Los recuperas cuando quieras en Cambios, en la columna de la derecha: <b>Guardados "
                "aparte</b>."
            ),
        )
        if d.run() != Gtk.ResponseType.OK:
            return d.destroy()
        argv = ["git", "stash", "push"]
        if solo.get_active():
            argv.append("--staged")
        elif nuevos.get_active():
            argv.append("--include-untracked")
        if nombre.get_text().strip():
            argv += ["-m", nombre.get_text().strip()]
        d.destroy()
        self._correr(argv, tr("No se pudo guardar aparte"))

    def menu_guardado(self, g, widget):
        menu = Gtk.Menu()
        for texto, fn, ayuda in (
            (tr("Ver los cambios"), lambda: self.p.mostrar_commit(g["ref"]), None),
            (
                tr("Recuperar (y sacarlo de la lista)"),
                lambda: self.recuperar(g, quitar=True),
                tr("Vuelve a poner esos cambios en la carpeta (git stash pop)"),
            ),
            (
                tr("Aplicar (y dejarlo en la lista)"),
                lambda: self.recuperar(g, quitar=False),
                tr("Pone esos cambios en la carpeta y lo conserva guardado (git stash apply)"),
            ),
            (
                tr("Crear una rama con esto…"),
                lambda: self.rama_de_guardado(g),
                tr("Una rama nueva desde donde lo guardaste, con esos cambios (git stash branch)"),
            ),
            (tr("Borrar…"), lambda: self.borrar_guardado(g), None),
        ):
            item = Gtk.MenuItem(label=texto)
            if ayuda:
                item.set_tooltip_text(ayuda)
            item.connect("activate", lambda _i, fn=fn: GLib.idle_add(lambda: fn() and False))
            menu.append(item)
        menu.show_all()
        menu.attach_to_widget(widget, None)
        menu.popup_at_widget(widget, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)
        self.menu = menu

    def recuperar(self, g, quitar=True):
        self._correr(["git", "stash", "pop" if quitar else "apply", g["ref"]], tr("No se pudo recuperar lo guardado"))

    def rama_de_guardado(self, g):
        nombre = Gtk.Entry(activates_default=True, width_chars=32, placeholder_text=tr("feature/nombre"))
        d, _, error = self._dialogo(
            tr("Crear una rama con lo guardado"),
            tr("Crear"),
            [(tr("Nombre"), nombre)],
            tr(
                "Desde donde guardaste <b>{nombre}</b>, con esos cambios puestos. Te cambias a esa rama y lo "
                "guardado sale de la lista.",
                nombre=GLib.markup_escape_text(g["nombre"]),
            ),
        )
        while d.run() == Gtk.ResponseType.OK:
            problema = self._nombre_rama_valido(nombre.get_text().strip())
            if problema:
                error.set_text(problema)
                continue
            n = nombre.get_text().strip()
            d.destroy()
            return self._correr(["git", "stash", "branch", n, g["ref"]], tr("No se pudo crear la rama"))
        d.destroy()

    def borrar_guardado(self, g):
        if self.app.confirmar(
            tr("¿Borrar «{nombre}»?", nombre=g["nombre"]),
            tr("Se pierden esos cambios guardados (no se puede deshacer desde Zonda)."),
            tr("Borrar"),
        ):
            self._correr(["git", "stash", "drop", g["ref"]], tr("No se pudo borrar"))

    # --- un commit ---
    def menu_commit(self, ref, evento=None, widget=None, con_detalle=True):
        info = self.info(ref)
        if not info:
            return
        actual, en_rama = self.actual(), self.en_mi_rama(info["hash"])
        menu = Gtk.Menu()

        def item(texto, fn, activo=True, ayuda=None):
            i = Gtk.MenuItem(label=texto)
            i.set_sensitive(activo)
            if ayuda:
                i.set_tooltip_text(ayuda)
            i.connect("activate", lambda *_: GLib.idle_add(lambda: fn() and False))
            menu.append(i)

        if con_detalle:
            item(tr("Ver el detalle"), lambda: self.p.mostrar_commit(info["hash"]))
        item(
            tr("✨ Explícame este commit ({nombre_agente})", nombre_agente=nombre_agente(self.p.agente)),
            lambda: self.explicar(ref=info["hash"]),
            ayuda=tr("El agente del proyecto lee el commit y te cuenta qué hace, qué cambia y qué revisar"),
        )
        menu.append(Gtk.SeparatorMenuItem())
        item(tr("Crear una rama acá…"), lambda: self.crear_rama(info))
        item(
            tr("Cherry-pick: traerlo a «{actual}»", actual=actual),
            lambda: self.cherry_pick(info),
            not en_rama and actual != "HEAD",
            tr("Ya está en tu rama") if en_rama else tr("Crea en tu rama un commit nuevo con los mismos cambios"),
        )
        item(
            tr("Revert: deshacerlo con un commit nuevo"),
            lambda: self.revertir(info),
            en_rama,
            tr("Crea un commit que deshace sus cambios, sin borrar el historial (seguro en ramas compartidas)")
            if en_rama
            else tr("Solo se puede revertir un commit que está en tu rama"),
        )
        item(tr("Poner un tag…"), lambda: self.poner_tag(info))
        menu.append(Gtk.SeparatorMenuItem())
        item(tr("Copiar el hash"), lambda: Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(info["hash"], -1))
        item(
            tr("Copiar el mensaje"),
            lambda: Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(
                git_ok(self.raiz(), "show", "-s", "--format=%B", info["hash"]) or info["asunto"], -1
            ),
        )
        menu.append(Gtk.SeparatorMenuItem())
        item(tr("Llevar «{actual}» hasta este commit (reset)…", actual=actual), lambda: self.reset(info), actual != "HEAD")
        menu.show_all()
        if evento:
            menu.attach_to_widget(widget or self.app.win, None)
            menu.popup_at_pointer(evento)
        else:
            menu.attach_to_widget(widget, None)
            menu.popup_at_widget(widget, Gdk.Gravity.SOUTH_EAST, Gdk.Gravity.NORTH_EAST, None)
        self.menu = menu

    def _dialogo(self, titulo, accion, filas, texto=None):
        """Un diálogo chico con campos. filas = [(etiqueta, widget)]. Devuelve (diálogo, botón, etiqueta de error)."""
        d = Gtk.Dialog(title=titulo, transient_for=self.app.win, modal=True, use_header_bar=True)
        d.add_button(tr("Cancelar"), Gtk.ResponseType.CANCEL)
        ok = d.add_button(accion, Gtk.ResponseType.OK)
        ok.get_style_context().add_class("suggested-action")
        d.set_default_response(Gtk.ResponseType.OK)
        caja = d.get_content_area()
        caja.set_spacing(8)
        caja.set_border_width(14)
        if texto:
            lbl = Gtk.Label(xalign=0, wrap=True, max_width_chars=64)
            lbl.set_markup(texto)
            caja.add(lbl)
        grid = Gtk.Grid(row_spacing=8, column_spacing=10)
        for n, (etiqueta, w) in enumerate(filas):
            if etiqueta:
                grid.attach(Gtk.Label(label=etiqueta, xalign=1), 0, n, 1, 1)
                grid.attach(w, 1, n, 1, 1)
            else:
                grid.attach(w, 0, n, 2, 1)
        caja.add(grid)
        error = Gtk.Label(xalign=0, wrap=True, max_width_chars=64)
        error.get_style_context().add_class("estado-atencion")
        caja.add(error)
        d.show_all()
        return d, ok, error

    def _nombre_rama_valido(self, nombre):
        if not nombre:
            return tr("Ponle un nombre.")
        if git_ok(self.raiz(), "check-ref-format", "--branch", nombre) is None:
            return tr("Ese nombre no sirve para una rama (sin espacios, sin .. ni caracteres raros).")
        if git_ok(self.raiz(), "rev-parse", "--verify", "--quiet", f"refs/heads/{nombre}") is not None:
            return tr("Ya existe una rama «{nombre}».", nombre=nombre)
        return None

    def crear_rama(self, info):
        esc = GLib.markup_escape_text
        nombre = Gtk.Entry(placeholder_text=tr("feature/nombre"), activates_default=True, width_chars=32)
        cambiar = Gtk.CheckButton(label=tr("Cambiarme a esa rama"), active=not self.p.padre, sensitive=not self.p.padre)
        if self.p.padre:
            cambiar.set_tooltip_text(tr("Las tareas trabajan siempre en su rama"))
        d, _, error = self._dialogo(
            tr("Crear una rama"),
            tr("Crear"),
            [(tr("Nombre"), nombre), (None, cambiar)],
            tr("Desde el commit <tt>{corto}</tt> <b>{asunto}</b>", corto=esc(info["corto"]), asunto=esc(info["asunto"])),
        )
        while d.run() == Gtk.ResponseType.OK:
            n = nombre.get_text().strip()
            problema = self._nombre_rama_valido(n)
            if problema:
                error.set_text(problema)
                continue
            argv = ["git", "switch", "-c", n, info["hash"]] if cambiar.get_active() else ["git", "branch", n, info["hash"]]
            d.destroy()
            return self._correr(argv, tr("No se pudo crear la rama"))
        d.destroy()

    def cherry_pick(self, info):
        actual = self.actual()
        if not self.app.confirmar(
            tr("¿Traer «{asunto}» a «{actual}»?", asunto=info["asunto"], actual=actual),
            tr(
                "Se crea en «{actual}» un commit nuevo con los mismos cambios de {corto}. Si algo choca, eliges: "
                "cancelar (no cambia nada) o resolverlo.",
                actual=actual,
                corto=info["corto"],
            ),
            "Cherry-pick",
            destructivo=False,
        ):
            return
        merge = ["-m", "1"] if len(info["padres"]) > 1 else []
        self._correr(
            ["git", "cherry-pick", *merge, info["hash"]],
            tr("No se pudo hacer el cherry-pick"),
            abortar=["cherry-pick", "--abort"],
        )

    def revertir(self, info):
        if not self.app.confirmar(
            tr("¿Deshacer «{asunto}»?", asunto=info["asunto"]),
            tr(
                "Se crea un commit nuevo que deshace los cambios de {corto}. El historial no se borra: es la "
                "forma segura de deshacer en una rama compartida.",
                corto=info["corto"],
            ),
            "Revert",
            destructivo=False,
        ):
            return
        merge = ["-m", "1"] if len(info["padres"]) > 1 else []
        self._correr(
            ["git", "revert", "--no-edit", *merge, info["hash"]], tr("No se pudo revertir"), abortar=["revert", "--abort"]
        )

    def poner_tag(self, info):
        esc = GLib.markup_escape_text
        nombre = Gtk.Entry(placeholder_text="v1.2.0", activates_default=True, width_chars=24)
        mensaje = Gtk.Entry(placeholder_text=tr("(opcional) qué trae esta versión"), activates_default=True, width_chars=40)
        hay_remoto = bool(git_ok(self.raiz(), "remote"))
        subir = Gtk.CheckButton(label=tr("Subirlo también al remoto"), active=False, sensitive=hay_remoto)
        d, _, error = self._dialogo(
            tr("Poner un tag"),
            tr("Crear tag"),
            [(tr("Nombre"), nombre), (tr("Mensaje"), mensaje), (None, subir)],
            tr("En el commit <tt>{corto}</tt> <b>{asunto}</b>", corto=esc(info["corto"]), asunto=esc(info["asunto"])),
        )
        while d.run() == Gtk.ResponseType.OK:
            n = nombre.get_text().strip()
            if not n or git_ok(self.raiz(), "check-ref-format", f"refs/tags/{n}") is None:
                error.set_text(tr("Ese nombre no sirve para un tag."))
                continue
            if git_ok(self.raiz(), "rev-parse", "--verify", "--quiet", f"refs/tags/{n}") is not None:
                error.set_text(tr("Ya existe el tag «{n}».", n=n))
                continue
            texto = mensaje.get_text().strip()
            push = subir.get_active()
            d.destroy()
            argv = ["git", "tag", *(["-a", "-m", texto] if texto else []), "--end-of-options", n, info["hash"]]
            remoto = (git_ok(self.raiz(), "remote") or "origin").split()[0]

            def subir_tag(_salida, remoto=remoto, n=n):
                self._correr(["git", "push", remoto, f"refs/tags/{n}"], tr("No se pudo subir el tag"))

            return self._correr(argv, tr("No se pudo crear el tag"), subir_tag if push else None)
        d.destroy()

    def reset(self, info):
        raiz, actual = self.raiz(), self.actual()
        esc = GLib.markup_escape_text
        salen = int(git_ok(raiz, "rev-list", "--count", f"{info['hash']}..HEAD") or 0)
        entran = int(git_ok(raiz, "rev-list", "--count", f"HEAD..{info['hash']}") or 0)
        subidos = 0
        if salen and git_ok(raiz, "rev-parse", "--abbrev-ref", "@{upstream}"):
            sin_subir = int(git_ok(raiz, "rev-list", "--count", f"{info['hash']}..HEAD", "--not", "@{upstream}") or 0)
            subidos = salen - sin_subir
        cambios = self.sin_commitear()
        if not salen and not entran:
            return self.app.aviso(tr("No hay nada que mover"), tr("«{actual}» ya está en ese commit.", actual=actual))
        texto = tr(
            "«{actual}» va a apuntar a <tt>{corto}</tt> <b>{asunto}</b>.",
            actual=esc(actual),
            corto=esc(info["corto"]),
            asunto=esc(info["asunto"]),
        )
        if salen:
            texto += segun(
                salen,
                "\n{n} commit sale de la rama (git los guarda un tiempo en el reflog).",
                "\n{n} commits salen de la rama (git los guarda un tiempo en el reflog).",
            )
        if entran:
            texto += tr("\nLa rama avanza {commits}.", commits=plural(entran, "commit"))
        if subidos:
            texto += segun(
                subidos,
                "\n<span foreground='{color}'><b>{n} commit ya está en el remoto.</b> Para que el remoto quede igual "
                "habría que forzar el push (Zonda no lo hace). Si la rama es compartida, mejor usa Revert.</span>",
                "\n<span foreground='{color}'><b>{n} commits ya están en el remoto.</b> Para que el remoto quede igual "
                "habría que forzar el push (Zonda no lo hace). Si la rama es compartida, mejor usa Revert.</span>",
                color=tono("#f0883e"),
            )
        mixto = Gtk.RadioButton(label=tr("Conservar los cambios en la carpeta, sin marcar (recomendado)"))
        suave = Gtk.RadioButton(label=tr("Conservar los cambios y dejarlos marcados para el próximo commit"), group=mixto)
        duro = Gtk.RadioButton(
            label=segun(
                cambios,
                "Descartar todo: esos commits y {n} cambio sin commitear (los archivos nuevos que nunca agregaste a git "
                "se quedan)",
                "Descartar todo: esos commits y {n} cambios sin commitear (los archivos nuevos que nunca agregaste a git "
                "se quedan)",
            )
            if cambios
            else tr(
                "Descartar todo: esos commits y los cambios sin commitear (los archivos nuevos que nunca agregaste a git "
                "se quedan)"
            ),
            group=mixto,
        )
        d, ok, _ = self._dialogo(
            tr("Llevar la rama a otro commit (reset)"), tr("Hacer el reset"), [(None, mixto), (None, suave), (None, duro)], texto
        )
        ok.get_style_context().remove_class("suggested-action")
        ok.get_style_context().add_class("destructive-action")
        r = d.run()
        modo = "--hard" if duro.get_active() else "--soft" if suave.get_active() else "--mixed"
        d.destroy()
        if r != Gtk.ResponseType.OK:
            return
        if modo == "--hard" and not self.app.confirmar(
            tr("¿Seguro que quieres descartar todo?"),
            (
                tr("Se pierden {cambios} sin commitear, que no se pueden recuperar. ", cambios=plural(cambios, "cambio"))
                if cambios
                else ""
            )
            + (segun(salen, "Y {n} commit sale de la rama.", "Y {n} commits salen de la rama.") if salen else ""),
            tr("Descartar todo"),
        ):
            return
        try:
            git(raiz, "reset", modo, info["hash"])
        except ErrorGit as e:
            self.app.aviso(tr("No se pudo hacer el reset"), str(e))
        self._despues()

    # --- una rama ---
    def fusionar_rama(self, rama):
        raiz, actual = self.raiz(), self.actual()
        n = int(git_ok(raiz, "rev-list", "--count", "--end-of-options", f"HEAD..{rama}") or 0)
        if not n:
            return self.app.aviso(
                tr("No hay nada para traer"), tr("«{actual}» ya tiene todos los commits de «{rama}».", actual=actual, rama=rama)
            )
        if self.sin_commitear():
            return self.app.aviso(
                tr("«{actual}» tiene cambios sin commitear", actual=actual),
                tr("Commitéalos (o guárdalos aparte) antes de fusionar, así un choque no los mezcla."),
            )
        if not self.app.confirmar(
            tr("¿Fusionar «{rama}» en «{actual}»?", rama=rama, actual=actual),
            tr("Trae {commits}. Si algo choca, eliges: cancelar (no cambia nada) o resolverlo.", commits=plural(n, "commit")),
            tr("Fusionar"),
            destructivo=False,
        ):
            return
        self._correr(
            ["git", "merge", "--no-edit", "--end-of-options", rama], tr("No se pudo fusionar"), abortar=["merge", "--abort"]
        )

    def renombrar_rama(self, rama):
        tarea = self.rama_de_tarea(rama)
        if tarea:
            return self.app.aviso(
                tr("Esa rama es de una tarea"),
                tr("La usa la tarea «{nombre}». Cambiar su nombre la desarmaría.", nombre=tarea.nombre),
            )
        nombre = Gtk.Entry(text=rama, activates_default=True, width_chars=32)
        subida = git_ok(self.raiz(), "for-each-ref", "--format=%(upstream:short)", f"refs/heads/{rama}") or None
        texto = (
            tr(
                "En el remoto sigue «{subida}» con el nombre viejo. Con el nombre nuevo se publica la próxima "
                "vez que hagas Push.",
                subida=GLib.markup_escape_text(subida),
            )
            if subida
            else None
        )
        d, _, error = self._dialogo(tr("Renombrar «{rama}»", rama=rama), tr("Renombrar"), [(tr("Nombre nuevo"), nombre)], texto)
        while d.run() == Gtk.ResponseType.OK:
            n = nombre.get_text().strip()
            if n == rama:
                break
            problema = self._nombre_rama_valido(n)
            if problema:
                error.set_text(problema)
                continue
            try:
                git(self.raiz(), "branch", "-m", "--end-of-options", rama, n)
                if subida:
                    git_ok(self.raiz(), "branch", "--unset-upstream", n)
            except ErrorGit as e:
                error.set_text(str(e))
                continue
            break
        d.destroy()
        self._despues()

    def borrar_rama(self, rama):
        raiz, actual = self.raiz(), self.actual()
        if rama == actual:
            return self.app.aviso(tr("Es la rama en la que estás"), tr("Cámbiate a otra rama antes de borrarla."))
        tarea = self.rama_de_tarea(rama)
        if tarea:
            return self.app.aviso(
                tr("Esa rama es de una tarea"), tr("La usa la tarea «{nombre}». Bórrala con «Borrar tarea».", nombre=tarea.nombre)
            )
        # Con --branches, --exclude va sin "refs/heads/" (si no, la propia rama cuenta como "otra rama")
        solo_aca = int(
            git_ok(
                raiz,
                "rev-list",
                "--count",
                f"refs/heads/{rama}",
                "--not",
                f"--exclude={rama}",
                "--branches",
                "--remotes",
                "--tags",
            )
            or 0
        )
        if solo_aca:
            ok = self.app.confirmar(
                segun(
                    solo_aca,
                    "«{rama}» tiene {n} commit que no está en ninguna otra rama",
                    "«{rama}» tiene {n} commits que no están en ninguna otra rama",
                    rama=rama,
                ),
                tr(
                    "Si la borras, se pierde ese trabajo (git lo guarda un tiempo en el reflog, pero no aparece en ninguna rama)."
                ),
                tr("Borrar igual"),
            )
        else:
            ok = self.app.confirmar(
                tr("¿Borrar la rama «{rama}»?", rama=rama),
                tr("Todos sus commits están en otras ramas: no se pierde nada. En el remoto no se toca."),
                tr("Borrar"),
            )
        if not ok:
            return
        try:
            git(raiz, "branch", "-D", "--end-of-options", rama)
        except ErrorGit as e:
            self.app.aviso(tr("No se pudo borrar la rama"), str(e))
        self._despues()

    def comparar(self, rama):
        """Los commits que tiene esa rama y la tuya no (y cuántos al revés)."""
        raiz, actual = self.raiz(), self.actual()
        salida = git_ok(raiz, "log", "--format=%h%x1f%s%x1f%an%x1f%ar", "-n", "300", "--end-of-options", f"HEAD..{rama}") or ""
        al_reves = int(git_ok(raiz, "rev-list", "--count", "--end-of-options", f"{rama}..HEAD") or 0)
        commits = [renglon.split("\x1f") for renglon in salida.splitlines() if renglon.count("\x1f") == 3]
        d = Gtk.Dialog(
            title=tr("«{rama}» comparada con «{actual}»", rama=rama, actual=actual),
            transient_for=self.app.win,
            modal=True,
            use_header_bar=True,
            default_width=720,
            default_height=460,
        )
        d.add_button(tr("Cerrar"), Gtk.ResponseType.CLOSE)
        caja = d.get_content_area()
        caja.set_spacing(6)
        caja.set_border_width(12)
        resumen = Gtk.Label(xalign=0, wrap=True)
        resumen.set_markup(
            tr(
                "<b>«{rama}» tiene {commits} que «{actual}» no tiene</b>",
                rama=GLib.markup_escape_text(rama),
                commits=plural(len(commits), "commit"),
                actual=GLib.markup_escape_text(actual),
            )
            + (
                tr(
                    "\nY «{actual}» tiene {commits} que ella no.",
                    actual=GLib.markup_escape_text(actual),
                    commits=plural(al_reves, "commit"),
                )
                if al_reves
                else ""
            )
            + (tr("\nClic en un commit para ver su detalle.") if commits else "")
        )
        caja.add(resumen)
        lista = Gtk.ListBox(activate_on_single_click=True)
        for corto, asunto, autor, hace in commits:
            fila = Gtk.ListBoxRow()
            fila.corto = corto
            linea = Gtk.Box(spacing=10, margin_start=6, margin_end=6, margin_top=3, margin_bottom=3)
            h = Gtk.Label()
            h.set_markup(f"<tt>{GLib.markup_escape_text(corto)}</tt>")
            a = Gtk.Label(label=asunto, xalign=0, ellipsize=Pango.EllipsizeMode.END)
            q = Gtk.Label(label=f"{autor} · {hace}")
            q.get_style_context().add_class("info-git")
            linea.pack_start(h, False, False, 0)
            linea.pack_start(a, True, True, 0)
            linea.pack_end(q, False, False, 0)
            fila.add(linea)
            lista.add(fila)
        lista.connect("row-activated", lambda renglon, f: (d.response(Gtk.ResponseType.CLOSE), self.p.mostrar_commit(f.corto)))
        scroll = Gtk.ScrolledWindow(vexpand=True)
        scroll.add(lista)
        caja.add(scroll)
        d.show_all()
        d.run()
        d.destroy()
