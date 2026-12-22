"""Lo que se puede hacer con commits, ramas y lo guardado aparte."""

import shlex

from zonda import cuentas
from zonda.agentes import carpeta_pedidos, nombre_agente, pedido_agente, ruta_agente
from zonda.colores import tono
from zonda.git import QUE_HACE, ErrorGit, en_conflicto, git, git_ok, rama_principal, salida_de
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
                    self.p.ofrecer_resolver(raiz, conflictos, abortar, QUE_HACE.get(argv[1], "La operación"))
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
                que = f"la rama «{rama}» (lo que tiene que «{base}» no tiene)"
            else:
                commits = git_ok(raiz, "log", "--no-merges", "-n", "20", "--format=%h %s", "--end-of-options", rama) or ""
                cambios = ""
                que = f"la rama «{rama}» (sus últimos commits)"
            contenido = f"Commits:\n{commits or '(ninguno)'}\n\nCambios:\n{cambios[:60000] or '(sin diferencias)'}"
            titulo = f"La rama «{rama}»"
        else:
            info = self.info(ref)
            if not info:
                return
            contenido = salida_de(
                ["git", "-C", raiz, "show", "--stat", "--patch", "--format=fuller", "--diff-merges=first-parent", info["hash"]]
            )[:60000]
            que = "este commit"
            titulo = f"{info['corto']}  {info['asunto']}"
        prompt = (
            f"Explícame {que} de git, en español, claro y breve, para alguien del equipo:\n"
            "1. Qué hace, en una o dos frases.\n"
            "2. Los cambios importantes, por archivo o por tema.\n"
            "3. Riesgos o cosas que convendría revisar.\n"
            "Usa Markdown simple. No inventes nada que no esté en lo que sigue.\n\n" + contenido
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
            return self.app.aviso("No hay cambios para guardar aparte", "La carpeta está igual que el último commit.")
        marcados = bool(git_ok(raiz, "diff", "--cached", "--name-only"))
        nombre = Gtk.Entry(activates_default=True, width_chars=34, placeholder_text="ej: login a medias")
        nuevos = Gtk.CheckButton(label="Incluir los archivos nuevos (los que git todavía no sigue)", active=True)
        solo = Gtk.CheckButton(label="Solo lo marcado para el commit", active=False, sensitive=marcados)
        solo.connect("toggled", lambda b: nuevos.set_sensitive(not b.get_active()))
        d, _, error = self._dialogo(
            "Guardar aparte",
            "Guardar aparte",
            [("Nombre", nombre), (None, nuevos), (None, solo)],
            "Saca tus cambios sin commitear y los guarda en una lista; la carpeta queda como el "
            "último commit. Los recuperas cuando quieras en Cambios, en la columna de la derecha: "
            "<b>Guardados aparte</b>.",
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
        self._correr(argv, "No se pudo guardar aparte")

    def menu_guardado(self, g, widget):
        menu = Gtk.Menu()
        for texto, fn, ayuda in (
            ("Ver los cambios", lambda: self.p.mostrar_commit(g["ref"]), None),
            (
                "Recuperar (y sacarlo de la lista)",
                lambda: self.recuperar(g, quitar=True),
                "Vuelve a poner esos cambios en la carpeta (git stash pop)",
            ),
            (
                "Aplicar (y dejarlo en la lista)",
                lambda: self.recuperar(g, quitar=False),
                "Pone esos cambios en la carpeta y lo conserva guardado (git stash apply)",
            ),
            (
                "Crear una rama con esto…",
                lambda: self.rama_de_guardado(g),
                "Una rama nueva desde donde lo guardaste, con esos cambios (git stash branch)",
            ),
            ("Borrar…", lambda: self.borrar_guardado(g), None),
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
        self._correr(["git", "stash", "pop" if quitar else "apply", g["ref"]], "No se pudo recuperar lo guardado")

    def rama_de_guardado(self, g):
        nombre = Gtk.Entry(activates_default=True, width_chars=32, placeholder_text="feature/nombre")
        d, _, error = self._dialogo(
            "Crear una rama con lo guardado",
            "Crear",
            [("Nombre", nombre)],
            f"Desde donde guardaste <b>{GLib.markup_escape_text(g['nombre'])}</b>, con esos cambios "
            "puestos. Te cambias a esa rama y lo guardado sale de la lista.",
        )
        while d.run() == Gtk.ResponseType.OK:
            problema = self._nombre_rama_valido(nombre.get_text().strip())
            if problema:
                error.set_text(problema)
                continue
            n = nombre.get_text().strip()
            d.destroy()
            return self._correr(["git", "stash", "branch", n, g["ref"]], "No se pudo crear la rama")
        d.destroy()

    def borrar_guardado(self, g):
        if self.app.confirmar(
            f"¿Borrar «{g['nombre']}»?", "Se pierden esos cambios guardados (no se puede deshacer desde Zonda).", "Borrar"
        ):
            self._correr(["git", "stash", "drop", g["ref"]], "No se pudo borrar")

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
            item("Ver el detalle", lambda: self.p.mostrar_commit(info["hash"]))
        item(
            f"✨ Explícame este commit ({nombre_agente(self.p.agente)})",
            lambda: self.explicar(ref=info["hash"]),
            ayuda="El agente del proyecto lee el commit y te cuenta qué hace, qué cambia y qué revisar",
        )
        menu.append(Gtk.SeparatorMenuItem())
        item("Crear una rama acá…", lambda: self.crear_rama(info))
        item(
            f"Cherry-pick: traerlo a «{actual}»",
            lambda: self.cherry_pick(info),
            not en_rama and actual != "HEAD",
            "Ya está en tu rama" if en_rama else "Crea en tu rama un commit nuevo con los mismos cambios",
        )
        item(
            "Revert: deshacerlo con un commit nuevo",
            lambda: self.revertir(info),
            en_rama,
            "Crea un commit que deshace sus cambios, sin borrar el historial (seguro en ramas compartidas)"
            if en_rama
            else "Solo se puede revertir un commit que está en tu rama",
        )
        item("Poner un tag…", lambda: self.poner_tag(info))
        menu.append(Gtk.SeparatorMenuItem())
        item("Copiar el hash", lambda: Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(info["hash"], -1))
        item(
            "Copiar el mensaje",
            lambda: Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(
                git_ok(self.raiz(), "show", "-s", "--format=%B", info["hash"]) or info["asunto"], -1
            ),
        )
        menu.append(Gtk.SeparatorMenuItem())
        item(f"Llevar «{actual}» hasta este commit (reset)…", lambda: self.reset(info), actual != "HEAD")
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
        d.add_button("Cancelar", Gtk.ResponseType.CANCEL)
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
            return "Ponle un nombre."
        if git_ok(self.raiz(), "check-ref-format", "--branch", nombre) is None:
            return "Ese nombre no sirve para una rama (sin espacios, sin .. ni caracteres raros)."
        if git_ok(self.raiz(), "rev-parse", "--verify", "--quiet", f"refs/heads/{nombre}") is not None:
            return f"Ya existe una rama «{nombre}»."
        return None

    def crear_rama(self, info):
        esc = GLib.markup_escape_text
        nombre = Gtk.Entry(placeholder_text="feature/nombre", activates_default=True, width_chars=32)
        cambiar = Gtk.CheckButton(label="Cambiarme a esa rama", active=not self.p.padre, sensitive=not self.p.padre)
        if self.p.padre:
            cambiar.set_tooltip_text("Las tareas trabajan siempre en su rama")
        d, _, error = self._dialogo(
            "Crear una rama",
            "Crear",
            [("Nombre", nombre), (None, cambiar)],
            f"Desde el commit <tt>{esc(info['corto'])}</tt> <b>{esc(info['asunto'])}</b>",
        )
        while d.run() == Gtk.ResponseType.OK:
            n = nombre.get_text().strip()
            problema = self._nombre_rama_valido(n)
            if problema:
                error.set_text(problema)
                continue
            argv = ["git", "switch", "-c", n, info["hash"]] if cambiar.get_active() else ["git", "branch", n, info["hash"]]
            d.destroy()
            return self._correr(argv, "No se pudo crear la rama")
        d.destroy()

    def cherry_pick(self, info):
        actual = self.actual()
        if not self.app.confirmar(
            f"¿Traer «{info['asunto']}» a «{actual}»?",
            f"Se crea en «{actual}» un commit nuevo con los mismos cambios de {info['corto']}. "
            "Si algo choca, eliges: cancelar (no cambia nada) o resolverlo.",
            "Cherry-pick",
            destructivo=False,
        ):
            return
        merge = ["-m", "1"] if len(info["padres"]) > 1 else []
        self._correr(
            ["git", "cherry-pick", *merge, info["hash"]], "No se pudo hacer el cherry-pick", abortar=["cherry-pick", "--abort"]
        )

    def revertir(self, info):
        if not self.app.confirmar(
            f"¿Deshacer «{info['asunto']}»?",
            f"Se crea un commit nuevo que deshace los cambios de {info['corto']}. El historial no "
            "se borra: es la forma segura de deshacer en una rama compartida.",
            "Revert",
            destructivo=False,
        ):
            return
        merge = ["-m", "1"] if len(info["padres"]) > 1 else []
        self._correr(["git", "revert", "--no-edit", *merge, info["hash"]], "No se pudo revertir", abortar=["revert", "--abort"])

    def poner_tag(self, info):
        esc = GLib.markup_escape_text
        nombre = Gtk.Entry(placeholder_text="v1.2.0", activates_default=True, width_chars=24)
        mensaje = Gtk.Entry(placeholder_text="(opcional) qué trae esta versión", activates_default=True, width_chars=40)
        hay_remoto = bool(git_ok(self.raiz(), "remote"))
        subir = Gtk.CheckButton(label="Subirlo también al remoto", active=False, sensitive=hay_remoto)
        d, _, error = self._dialogo(
            "Poner un tag",
            "Crear tag",
            [("Nombre", nombre), ("Mensaje", mensaje), (None, subir)],
            f"En el commit <tt>{esc(info['corto'])}</tt> <b>{esc(info['asunto'])}</b>",
        )
        while d.run() == Gtk.ResponseType.OK:
            n = nombre.get_text().strip()
            if not n or git_ok(self.raiz(), "check-ref-format", f"refs/tags/{n}") is None:
                error.set_text("Ese nombre no sirve para un tag.")
                continue
            if git_ok(self.raiz(), "rev-parse", "--verify", "--quiet", f"refs/tags/{n}") is not None:
                error.set_text(f"Ya existe el tag «{n}».")
                continue
            texto = mensaje.get_text().strip()
            push = subir.get_active()
            d.destroy()
            argv = ["git", "tag", *(["-a", "-m", texto] if texto else []), "--end-of-options", n, info["hash"]]
            remoto = (git_ok(self.raiz(), "remote") or "origin").split()[0]

            def subir_tag(_salida, remoto=remoto, n=n):
                self._correr(["git", "push", remoto, f"refs/tags/{n}"], "No se pudo subir el tag")

            return self._correr(argv, "No se pudo crear el tag", subir_tag if push else None)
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
            return self.app.aviso("No hay nada que mover", f"«{actual}» ya está en ese commit.")
        texto = f"«{esc(actual)}» va a apuntar a <tt>{esc(info['corto'])}</tt> <b>{esc(info['asunto'])}</b>."
        if salen:
            texto += (
                f"\n{plural(salen, 'commit')} sale{'n' if salen != 1 else ''} de la rama (git los guarda un tiempo en el reflog)."
            )
        if entran:
            texto += f"\nLa rama avanza {plural(entran, 'commit')}."
        if subidos:
            texto += (
                f"\n<span foreground='{tono('#f0883e')}'><b>{plural(subidos, 'commit')} "
                f"ya está{'n' if subidos != 1 else ''} en el "
                "remoto.</b> Para que el remoto quede igual habría que forzar el push (Zonda no lo hace). "
                "Si la rama es compartida, mejor usa Revert.</span>"
            )
        mixto = Gtk.RadioButton(label="Conservar los cambios en la carpeta, sin marcar (recomendado)")
        suave = Gtk.RadioButton(label="Conservar los cambios y dejarlos marcados para el próximo commit", group=mixto)
        duro = Gtk.RadioButton(
            label="Descartar todo: esos commits y "
            + (plural(cambios, "cambio") + " sin commitear" if cambios else "los cambios sin commitear")
            + " (los archivos nuevos que nunca agregaste a git se quedan)",
            group=mixto,
        )
        d, ok, _ = self._dialogo(
            "Llevar la rama a otro commit (reset)", "Hacer el reset", [(None, mixto), (None, suave), (None, duro)], texto
        )
        ok.get_style_context().remove_class("suggested-action")
        ok.get_style_context().add_class("destructive-action")
        r = d.run()
        modo = "--hard" if duro.get_active() else "--soft" if suave.get_active() else "--mixed"
        d.destroy()
        if r != Gtk.ResponseType.OK:
            return
        if modo == "--hard" and not self.app.confirmar(
            "¿Seguro que quieres descartar todo?",
            (f"Se pierden {plural(cambios, 'cambio')} sin commitear, que no se pueden recuperar. " if cambios else "")
            + (f"Y {plural(salen, 'commit')} sale{'n' if salen != 1 else ''} de la rama." if salen else ""),
            "Descartar todo",
        ):
            return
        try:
            git(raiz, "reset", modo, info["hash"])
        except ErrorGit as e:
            self.app.aviso("No se pudo hacer el reset", str(e))
        self._despues()

    # --- una rama ---
    def fusionar_rama(self, rama):
        raiz, actual = self.raiz(), self.actual()
        n = int(git_ok(raiz, "rev-list", "--count", "--end-of-options", f"HEAD..{rama}") or 0)
        if not n:
            return self.app.aviso("No hay nada para traer", f"«{actual}» ya tiene todos los commits de «{rama}».")
        if self.sin_commitear():
            return self.app.aviso(
                f"«{actual}» tiene cambios sin commitear",
                "Commitéalos (o guárdalos aparte) antes de fusionar, así un choque no los mezcla.",
            )
        if not self.app.confirmar(
            f"¿Fusionar «{rama}» en «{actual}»?",
            f"Trae {plural(n, 'commit')}. Si algo choca, eliges: cancelar (no cambia nada) o resolverlo.",
            "Fusionar",
            destructivo=False,
        ):
            return
        self._correr(["git", "merge", "--no-edit", "--end-of-options", rama], "No se pudo fusionar", abortar=["merge", "--abort"])

    def renombrar_rama(self, rama):
        tarea = self.rama_de_tarea(rama)
        if tarea:
            return self.app.aviso(
                "Esa rama es de una tarea", f"La usa la tarea «{tarea.nombre}». Cambiar su nombre la desarmaría."
            )
        nombre = Gtk.Entry(text=rama, activates_default=True, width_chars=32)
        subida = git_ok(self.raiz(), "for-each-ref", "--format=%(upstream:short)", f"refs/heads/{rama}") or None
        texto = (
            f"En el remoto sigue «{GLib.markup_escape_text(subida)}» con el nombre viejo. Con el nombre nuevo se publica la "
            "próxima vez que hagas Push."
            if subida
            else None
        )
        d, _, error = self._dialogo(f"Renombrar «{rama}»", "Renombrar", [("Nombre nuevo", nombre)], texto)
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
            return self.app.aviso("Es la rama en la que estás", "Cámbiate a otra rama antes de borrarla.")
        tarea = self.rama_de_tarea(rama)
        if tarea:
            return self.app.aviso("Esa rama es de una tarea", f"La usa la tarea «{tarea.nombre}». Bórrala con «Borrar tarea».")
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
                f"«{rama}» tiene {plural(solo_aca, 'commit')} que no está{'n' if solo_aca != 1 else ''} en ninguna otra rama",
                "Si la borras, se pierde ese trabajo (git lo guarda un tiempo en el reflog, pero no aparece en ninguna rama).",
                "Borrar igual",
            )
        else:
            ok = self.app.confirmar(
                f"¿Borrar la rama «{rama}»?",
                "Todos sus commits están en otras ramas: no se pierde nada. En el remoto no se toca.",
                "Borrar",
            )
        if not ok:
            return
        try:
            git(raiz, "branch", "-D", "--end-of-options", rama)
        except ErrorGit as e:
            self.app.aviso("No se pudo borrar la rama", str(e))
        self._despues()

    def comparar(self, rama):
        """Los commits que tiene esa rama y la tuya no (y cuántos al revés)."""
        raiz, actual = self.raiz(), self.actual()
        salida = git_ok(raiz, "log", "--format=%h%x1f%s%x1f%an%x1f%ar", "-n", "300", "--end-of-options", f"HEAD..{rama}") or ""
        al_reves = int(git_ok(raiz, "rev-list", "--count", "--end-of-options", f"{rama}..HEAD") or 0)
        commits = [renglon.split("\x1f") for renglon in salida.splitlines() if renglon.count("\x1f") == 3]
        d = Gtk.Dialog(
            title=f"«{rama}» comparada con «{actual}»",
            transient_for=self.app.win,
            modal=True,
            use_header_bar=True,
            default_width=720,
            default_height=460,
        )
        d.add_button("Cerrar", Gtk.ResponseType.CLOSE)
        caja = d.get_content_area()
        caja.set_spacing(6)
        caja.set_border_width(12)
        resumen = Gtk.Label(xalign=0, wrap=True)
        resumen.set_markup(
            f"<b>«{GLib.markup_escape_text(rama)}» tiene {plural(len(commits), 'commit')} que «"
            f"{GLib.markup_escape_text(actual)}» no tiene</b>"
            + (f"\nY «{GLib.markup_escape_text(actual)}» tiene {plural(al_reves, 'commit')} que ella no." if al_reves else "")
            + ("\nClic en un commit para ver su detalle." if commits else "")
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
