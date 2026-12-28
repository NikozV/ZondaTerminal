"""Comandos de git y lectura de su estado (sin interfaz: se puede usar desde hilos)."""

import functools
import os
import re
import stat
import subprocess
from pathlib import Path

from zonda.archivos import leer_texto

NOMBRES_ESTADO = {"M": "modificado", "A": "nuevo", "?": "nuevo (sin agregar a git)", "D": "borrado", "R": "renombrado"}


# --- git ---


class ErrorGit(Exception):
    pass


def entorno_git():
    """Para las lecturas de Zonda: git status no toma el candado opcional del índice (index.lock). Así un refresco en
    segundo plano nunca hace fallar un merge o un commit con «Another git process seems to be running»."""
    return dict(os.environ, GIT_OPTIONAL_LOCKS="0")


def git(ruta, *args):
    try:
        # errors="replace": un nombre de archivo que no es UTF-8 (git -z lo da tal cual) hacía fallar todo con UnicodeDecodeError
        r = subprocess.run(
            ["git", "-C", str(ruta), *args], capture_output=True, text=True, errors="replace", timeout=300, env=entorno_git()
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ErrorGit(str(e)) from e
    if r.returncode:
        raise ErrorGit((r.stderr or r.stdout).strip() or f"git {args[0]} falló")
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
    return rama or f"({git_ok(raiz, 'rev-parse', '--short', 'HEAD') or 'sin commits'})"


def _leer_head(raiz):
    carpeta = os.path.join(raiz, ".git")
    try:
        if os.path.isfile(carpeta):  # una tarea (worktree) o un submódulo: dice dónde está la carpeta de verdad
            destino = leer_texto(carpeta, tope=4096)
            if not destino.startswith("gitdir: "):
                return ""
            carpeta = os.path.join(raiz, destino.removeprefix("gitdir: ").rstrip("\n"))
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
    "merge": ("Fusión", "la fusión"),
    "cherry-pick": ("Cherry-pick", "el cherry-pick"),
    "revert": ("Revert", "el revert"),
    "rebase": ("Rebase", "el rebase"),
}
QUE_HACE = {
    "merge": "La fusión",
    "cherry-pick": "El cherry-pick",
    "revert": "El revert",
    "stash": "Recuperar lo guardado",
    "pull": "El pull",
    "rebase": "El rebase",
}


def operacion_git(raiz):
    """Lo que quedó a medias en el repo: "merge", "cherry-pick", "revert" o "rebase"; None si nada."""
    gitdir = git_ok(raiz, "rev-parse", "--absolute-git-dir")
    if not gitdir:
        return None
    d = Path(gitdir)
    if (d / "rebase-merge").is_dir() or (d / "rebase-apply").is_dir():
        return "rebase"
    for archivo, op in (("MERGE_HEAD", "merge"), ("CHERRY_PICK_HEAD", "cherry-pick"), ("REVERT_HEAD", "revert")):
        if (d / archivo).exists():
            return op
    return None


def ref_sin_commitear(raiz):
    """Contra qué comparar lo que no está en un commit: HEAD, o el árbol vacío si el repo todavía no tiene commits (si
    no, git diff HEAD falla y Cambios no mostraba nada: no se podía hacer el primer commit)."""
    if git_ok(raiz, "rev-parse", "-q", "--verify", "HEAD^{commit}"):
        return "HEAD"
    return git_ok(raiz, "hash-object", "-t", "tree", os.devnull) or "4b825dc642cb6eb9a060e54bf8d69288fbee4904"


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
            nombre = "(sin nombre) " + nombre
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
