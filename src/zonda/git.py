"""Comandos de git y lectura de su estado (sin interfaz: se puede usar desde hilos)."""

import functools
import os
import re
import stat
import subprocess
from pathlib import Path

from zonda.archivos import leer_texto
from zonda.idioma import para_programas, tr

NOMBRES_ESTADO = {
    "M": tr("modificado"),
    "A": tr("nuevo"),
    "?": tr("nuevo (sin agregar a git)"),
    "D": tr("borrado"),
    "R": tr("renombrado"),
}


# --- git ---


class ErrorGit(Exception):
    pass


def entorno_git():
    """Para las lecturas de Zonda: git status no toma el candado opcional del índice (index.lock). Así un refresco en
    segundo plano nunca hace fallar un merge o un commit con «Another git process seems to be running»."""
    return dict(os.environ, GIT_OPTIONAL_LOCKS="0", **para_programas())


def git(ruta, *args):
    try:
        # errors="replace": un nombre de archivo que no es UTF-8 (git -z lo da tal cual) hacía fallar todo con UnicodeDecodeError
        r = subprocess.run(
            ["git", "-C", str(ruta), *args], capture_output=True, text=True, errors="replace", timeout=300, env=entorno_git()
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ErrorGit(str(e)) from e
    if r.returncode:
        raise ErrorGit((r.stderr or r.stdout).strip() or tr("git {args} falló", args=args[0]))
    return r.stdout.strip()


def git_ok(ruta, *args):
    try:
        return git(ruta, *args)
    except ErrorGit:
        return None


_RAMA = re.compile(r"ref: refs/heads/([^\x00-\x20\x7f~^:?*\[\\\ufffd]+)\n?")
_COMMIT = re.compile(r"([0-9a-f]{40}|[0-9a-f]{64})\n?")


def rama_actual(raiz):
    """La rama en la que está una carpeta, o «(1a2b3c4)», el commit, si no está en ninguna. Se lee del archivo HEAD: lo
    pide la ventana cada pocos segundos, y lanzar git cada vez la frena. Si HEAD no tiene lo de siempre, se le pregunta a
    git."""
    head = _leer_head(raiz)
    if m := _RAMA.fullmatch(head):
        if m[1] != ".invalid":  # con el formato reftable, HEAD dice siempre eso y la rama está en otro lado
            return m[1]
    elif m := _COMMIT.fullmatch(head):
        return f"({_abreviado(str(raiz), m[1])})"
    rama = git_ok(raiz, "symbolic-ref", "--quiet", "--short", "HEAD")
    return rama or f"({git_ok(raiz, 'rev-parse', '--short', 'HEAD') or tr('sin commits')})"


def _carpeta_git(raiz):
    """La carpeta .git de una carpeta, o None. En una tarea (worktree) o un submódulo, .git es un archivo que dice dónde
    está la de verdad. Puede fallar con OSError o ValueError."""
    carpeta = os.path.join(raiz, ".git")
    if not os.path.isfile(carpeta):
        return carpeta if os.path.isdir(carpeta) else None
    destino = leer_texto(carpeta, tope=4096)
    if not destino.startswith("gitdir: "):
        return None
    return os.path.join(raiz, destino.removeprefix("gitdir: ").rstrip("\n"))


def _leer_head(raiz):
    try:
        carpeta = _carpeta_git(raiz)
        if not carpeta:
            return ""
        head = os.path.join(carpeta, "HEAD")
        return "" if os.path.islink(head) else leer_texto(head, tope=4096)
    except (OSError, ValueError):
        return ""


@functools.lru_cache(maxsize=256)
def _abreviado(raiz, commit):
    """El commit en corto, como lo escribe git (en un repo grande usa más letras). Un commit no cambia: se pregunta una
    vez."""
    return git_ok(raiz, "rev-parse", "--short", commit) or commit[:7]


def salida_de(cmd):
    """Ejecuta y devuelve la salida aunque el código de salida no sea 0 (git diff --no-index da 1 si hay diferencias)."""
    try:
        return subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=60, env=entorno_git()).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def leer_estado(raiz, archivos=True):
    """Todo lo que git sabe de una carpeta con un solo git status: el commit y la rama (None si no hay), la rama remota y
    cuánto le falta o le sobra, y cada archivo con cambios (el mismo «XY» de estado_index), los nuevos y los que chocaron.
    archivos=False: solo lo de la rama. Falla con ErrorGit. Se puede llamar desde un hilo."""
    sin_seguir = "all" if archivos else "no"
    texto = git(
        raiz, "status", "--porcelain=v2", "--branch", "--ahead-behind", "-z", f"--untracked-files={sin_seguir}", "--renames"
    )
    e = {"texto": texto, "commit": None, "rama": None, "upstream": None, "atras": 0, "adelante": 0}
    e |= {"indice": {}, "nuevos": [], "conflictos": set()}
    remota, t, i = None, texto.split("\0"), 0
    while i < len(t):
        entrada = t[i]
        i += 1
        tipo, _, resto = entrada.partition(" ")
        if tipo == "#":
            clave, _, valor = resto.partition(" ")
            if clave == "branch.oid" and valor != "(initial)":
                e["commit"] = valor
            elif clave == "branch.head" and valor != "(detached)":
                e["rama"] = valor
            elif clave == "branch.upstream":
                remota = valor
            elif clave == "branch.ab":  # si la rama remota ya no existe, esta línea no viene: es como no tener
                adelante, atras = valor.split()
                e |= {"upstream": remota, "adelante": int(adelante), "atras": -int(atras)}
        elif tipo == "?":
            e["nuevos"].append(resto)
            e["indice"][resto] = "??"
        elif tipo in ("1", "2", "u"):
            partes = resto.split(" ", {"1": 7, "2": 8, "u": 9}[tipo])
            e["indice"][partes[-1]] = partes[0].replace(".", " ")
            if tipo == "2":
                i += 1  # después viene la ruta vieja
            elif tipo == "u":
                e["conflictos"].add(partes[-1])
    return e


def huella(raiz, estado, *mas):
    """Algo que cambia si cambió lo que se ve en Cambios: git status, las ramas y los tags, la configuración del repo, lo que
    quedó a medias y la fecha y el tamaño de cada archivo tocado (editar de nuevo un archivo no cambia git status). Así no
    hace falta pedir los diffs para saber que está todo igual."""

    def fecha(ruta):
        try:
            s = os.lstat(ruta)
            return s.st_mtime_ns, s.st_ctime_ns, s.st_size
        except (OSError, ValueError):
            return None

    archivos = tuple(fecha(os.path.join(raiz, ruta)) for ruta in estado["indice"])
    refs = salida_de(["git", "-C", raiz, "for-each-ref", "--format=%(objectname) %(refname)"])
    config = None
    try:
        carpeta = _carpeta_git(raiz)
        if carpeta:
            comun = os.path.join(carpeta, "commondir")  # en una tarea, la configuración está en el repo principal
            if os.path.isfile(comun):
                carpeta = os.path.join(carpeta, leer_texto(comun, tope=4096).strip())
            config = fecha(os.path.join(carpeta, "config"))
    except (OSError, ValueError):
        pass
    return estado["texto"], archivos, refs, config, *mas


def estado_index(raiz):
    """Lo que dice `git status` de cada archivo: "XY" (X = en el índice / staged, Y = en la carpeta)."""
    t = salida_de(["git", "-C", raiz, "status", "--porcelain=v1", "-z", "--untracked-files=all"]).split("\0")
    estados, i = {}, 0
    while i < len(t):
        entrada = t[i]
        i += 1
        if len(entrada) < 4:
            continue
        if entrada[0] in "RC":
            i += 1  # después viene la ruta vieja
        estados[entrada[3:]] = entrada[:2]
    return estados


def contar_lineas(ruta):
    try:
        # Sin esperar: un enlace nuevo que apunta a una tubería (FIFO) colgaría la vista Cambios
        with os.fdopen(os.open(ruta, os.O_RDONLY | os.O_NONBLOCK), "rb") as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                return "-"
            datos = f.read(2_000_000)
    except OSError:
        return "-"
    return "-" if b"\0" in datos else str(datos.count(b"\n") + (0 if datos.endswith(b"\n") or not datos else 1))


def parsear_cambios(numstat, estados, nuevos, raiz):
    """Junta git diff --numstat/--name-status (-z) y los archivos sin agregar en una lista de archivos."""
    por_ruta = {}
    t, i = estados.split("\0"), 0
    while i < len(t) and t[i]:
        if t[i][0] in "RC" and i + 2 < len(t):
            por_ruta[t[i + 2]] = ("R", t[i + 1])
            i += 3
        elif i + 1 < len(t):
            por_ruta[t[i + 1]] = (t[i][0], None)
            i += 2
        else:
            break
    archivos = {}
    t, i = numstat.split("\0"), 0
    while i < len(t) and t[i]:
        partes = t[i].split("\t")
        if len(partes) < 3:
            break
        mas, menos, ruta = partes[0], partes[1], partes[2]
        if ruta == "" and i + 2 < len(t):  # renombrado: la ruta vieja y la nueva vienen aparte
            ruta = t[i + 2]
            i += 3
        else:
            i += 1
        estado, viejo = por_ruta.get(ruta, ("M", None))
        archivos[ruta] = {"ruta": ruta, "estado": estado, "viejo": viejo, "mas": mas, "menos": menos}
    for ruta in filter(None, nuevos.split("\0")):
        archivos[ruta] = {
            "ruta": ruta,
            "estado": "?",
            "viejo": None,
            "mas": contar_lineas(os.path.join(raiz, ruta)),
            "menos": "0",
        }
    return sorted(archivos.values(), key=lambda a: a["ruta"])


# ---------------------------------------------------------------------------
# Vista "Cambios": el diff del proyecto o tarea, con comentarios por línea que
# se le mandan al agente del proyecto.
# ---------------------------------------------------------------------------

OPERACIONES = {
    "merge": (tr("Fusión"), tr("la fusión")),
    "cherry-pick": ("Cherry-pick", tr("el cherry-pick")),
    "revert": ("Revert", tr("el revert")),
    "rebase": ("Rebase", tr("el rebase")),
}
QUE_HACE = {
    "merge": tr("La fusión"),
    "cherry-pick": tr("El cherry-pick"),
    "revert": tr("El revert"),
    "stash": tr("Recuperar lo guardado"),
    "pull": tr("El pull"),
    "rebase": tr("El rebase"),
}


def operacion_git(raiz):
    """Lo que quedó a medias en el repo: "merge", "cherry-pick", "revert" o "rebase"; None si nada."""
    try:
        gitdir = _carpeta_git(raiz)
    except (OSError, ValueError):
        gitdir = None
    gitdir = gitdir or git_ok(raiz, "rev-parse", "--absolute-git-dir")
    if not gitdir:
        return None
    d = Path(gitdir)
    if (d / "rebase-merge").is_dir() or (d / "rebase-apply").is_dir():
        return "rebase"
    for archivo, op in (("MERGE_HEAD", "merge"), ("CHERRY_PICK_HEAD", "cherry-pick"), ("REVERT_HEAD", "revert")):
        if (d / archivo).exists():
            return op
    return None


def arbol_vacio(raiz):
    return git_ok(raiz, "hash-object", "-t", "tree", os.devnull) or "4b825dc642cb6eb9a060e54bf8d69288fbee4904"


def ref_sin_commitear(raiz):
    """Contra qué comparar lo que no está en un commit: HEAD, o el árbol vacío si el repo todavía no tiene commits (si
    no, git diff HEAD falla y Cambios no mostraba nada: no se podía hacer el primer commit)."""
    if git_ok(raiz, "rev-parse", "-q", "--verify", "HEAD^{commit}"):
        return "HEAD"
    return arbol_vacio(raiz)


def en_conflicto(raiz):
    """Los archivos que chocaron. Con -z: sin él, git escribe «año.txt» como "a\\303\\261o.txt" y no se lo reconoce."""
    return [r for r in (git_ok(raiz, "diff", "--name-only", "-z", "--diff-filter=U") or "").split("\0") if r]


def guardados_git(raiz):
    """Lo guardado aparte (git stash list): ref, nombre, rama y cuándo. Se puede llamar desde un hilo."""
    guardados = []
    for linea in (git_ok(raiz, "stash", "list", "--format=%gd%x1f%gs%x1f%cr") or "").splitlines():
        partes = linea.split("\x1f")
        if len(partes) < 3:
            continue
        m = re.match(r"(?:WIP on|On) ([^:]+): (.*)", partes[1])
        rama, nombre = (m.group(1), m.group(2)) if m else ("", partes[1])
        if partes[1].startswith("WIP on"):
            nombre = tr("(sin nombre) ") + nombre
        guardados.append({"ref": partes[0], "nombre": nombre, "rama": rama, "cuando": partes[2]})
    return guardados


def rama_principal(raiz):
    """La rama principal del repo (la del remoto si se sabe; si no main, master, develop…)."""
    remota = git_ok(raiz, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD")
    if remota:
        return remota
    for nombre in ("main", "master", "develop", "development"):
        if git_ok(raiz, "rev-parse", "--verify", "--quiet", f"refs/heads/{nombre}") is not None:
            return nombre
    return None


def estados_git(raiz):
    """(estado de cada archivo, rutas ignoradas, carpetas con cambios) según git status. Se puede llamar desde un hilo.
    --ignored=matching no entra en las carpetas ignoradas: con --ignored a secas, un node_modules frío tardaba 1,5 s."""
    estados, ignorados, carpetas = {}, set(), set()
    t = salida_de(["git", "-C", raiz, "status", "--porcelain=v1", "-z", "--ignored=matching"]).split("\0")
    i = 0
    while i < len(t):
        entrada = t[i]
        i += 1
        if len(entrada) < 4:
            continue
        xy, ruta = entrada[:2], entrada[3:].rstrip("/")
        if xy[0] in "RC":
            i += 1  # la ruta vieja viene en el siguiente
        if xy == "!!":
            ignorados.add(ruta)
            continue
        estados[ruta] = "?" if xy == "??" else ("U" if "U" in xy else (xy[1] if xy[1] != " " else xy[0]))
        partes = ruta.split("/")
        for k in range(1, len(partes) + (1 if entrada.endswith("/") else 0)):
            carpetas.add("/".join(partes[:k]))
    return estados, ignorados, carpetas
