"""Crear el pull request de una tarea: qué título y descripción proponer, y la página del sitio (GitHub, GitLab…) donde
queda armado para que lo revises y lo envíes.

Zonda no lo crea ella: así no te pide ni guarda ninguna clave, y nada se publica sin que lo veas antes en el sitio."""

import re
import subprocess
from dataclasses import dataclass
from urllib.parse import quote, urlencode, urlsplit

from zonda.git import ErrorGit, git, git_ok
from zonda.idioma import tr

LARGO_ENLACE = 7000  # GitHub rechaza las direcciones de más de unos 8 KB
_HOST = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?")
_FIRMAS = re.compile(r"(?i)(co-authored-by|signed-off-by|change-id|reviewed-by):\s")
# Los servidores de ssh que no se llaman como la página (los que atienden en el puerto 443)
_WEB_DE = {"ssh.github.com": "github.com", "altssh.gitlab.com": "gitlab.com", "altssh.bitbucket.org": "bitbucket.org"}


@dataclass
class Sitio:
    clase: str  # github, gitlab, bitbucket u "otro"
    nombre: str
    web: str  # la página del repo

    @property
    def que(self):
        return "merge request" if self.clase == "gitlab" else "pull request"

    @property
    def recibe_texto(self):
        """¿Su página acepta el título y la descripción en la dirección?"""
        return self.clase in ("github", "gitlab")


def host_de_ssh(host):
    """A qué servidor va ese nombre: en ~/.ssh/config puede ser un apodo («github-trabajo»). ssh -G solo lee la
    configuración, no se conecta."""
    try:
        r = subprocess.run(["ssh", "-G", "--", host], capture_output=True, text=True, timeout=3, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return host
    m = re.search(r"(?m)^hostname (\S+)$", r.stdout)
    return m[1] if m and not r.returncode else host


def sitio(url, resolver=host_de_ssh):
    """El Sitio de un remoto por su dirección, o None si no es una web (una carpeta, un disco). La dirección la escribe
    quien arma el repo: solo se usan el servidor y la ruta, nunca el usuario ni la clave que pueda traer."""
    url = (url or "").strip()
    puerto = ""
    if "://" in url:
        try:
            p = urlsplit(url)
            esquema, host, ruta = p.scheme.lower(), p.hostname or "", p.path
            if esquema in ("http", "https"):
                puerto = f":{p.port}" if p.port else ""
        except ValueError:
            return None
        if esquema not in ("http", "https", "ssh", "git+ssh", "git"):
            return None
    else:
        m = re.fullmatch(r"(?:[^@/:]+@)?([^@/:]+):(.+)", url)  # usuario@servidor:ruta
        if not m:
            return None
        esquema, host, ruta = "ssh", m[1], m[2]
    if not _HOST.fullmatch(host):
        return None
    if "ssh" in esquema:
        host = resolver(host)
        if not _HOST.fullmatch(host):
            return None
    host = _WEB_DE.get(host.lower(), host.lower())
    ruta = ruta.strip("/").removesuffix(".git").strip("/")
    if not ruta or any(parte in ("", ".", "..") for parte in ruta.split("/")):
        return None
    web = f"{'http' if esquema == 'http' else 'https'}://{host}{puerto}/{quote(ruta, safe='/~')}"
    for clase, nombre in (("github", "GitHub"), ("gitlab", "GitLab"), ("bitbucket", "Bitbucket")):
        if clase in host:
            return Sitio(clase, nombre, web)
    return Sitio("otro", host, web)


def _pagina(s, base, rama, titulo, descripcion):
    if s.clase == "gitlab":
        campos = {"source_branch": rama, "target_branch": base, "title": titulo, "description": descripcion}
        return f"{s.web}/-/merge_requests/new?" + urlencode(
            {f"merge_request[{k}]": v for k, v in campos.items()}, quote_via=quote
        )
    if s.clase == "bitbucket":
        return f"{s.web}/pull-requests/new?" + urlencode({"source": rama, "dest": base}, quote_via=quote)
    comparar = f"{s.web}/compare/{quote(base)}...{quote(rama)}"
    if s.clase == "github":
        return f"{comparar}?" + urlencode({"expand": 1, "title": titulo, "body": descripcion}, quote_via=quote)
    return comparar  # Gitea, Forgejo (Codeberg)…


def enlace(s, base, rama, titulo, descripcion):
    """(la página con el pull request armado, ¿entró la descripción entera?)."""
    entera = _pagina(s, base, rama, titulo, descripcion)
    if len(entera) <= LARGO_ENLACE or not s.recibe_texto:
        return entera, True
    desde, hasta = 0, len(descripcion)
    while desde < hasta:  # lo más largo que entra: cada letra con tilde ocupa seis, no se puede calcular de una
        medio = (desde + hasta + 1) // 2
        if len(_pagina(s, base, rama, titulo, descripcion[:medio] + "…")) <= LARGO_ENLACE:
            desde = medio
        else:
            hasta = medio - 1
    return _pagina(s, base, rama, titulo, descripcion[:desde] + "…"), False


def enlace_del_push(salida, s):
    """La página para crearlo que algunos servidores contestan al subir una rama (un GitLab con otro nombre), o None. Solo
    si es del mismo sitio: lo que se muestra ahí lo escribe el servidor."""
    for url in re.findall(r"https?://[^\s\x00-\x1f\x7f]+", salida or ""):
        if url.startswith(s.web + "/"):
            return url
    return None


def commits(raiz, base, rama):
    """Los commits de la rama que no están en la base, del más viejo al más nuevo: [(título, cuerpo)]. base: una ref entera."""
    salida = git(
        raiz, "log", "--reverse", "--no-merges", "--format=%s%x1f%b%x1e", "--end-of-options", f"{base}..refs/heads/{rama}"
    )
    pares = (c.strip("\n").partition("\x1f") for c in salida.split("\x1e") if c.strip())
    return [(titulo.strip(), cuerpo.strip()) for titulo, _, cuerpo in pares]


def sin_firmas(cuerpo):
    """El cuerpo de un commit sin las líneas de autoría del final (Co-Authored-By, Signed-off-by…)."""
    return "\n".join(linea for linea in cuerpo.splitlines() if not _FIRMAS.match(linea)).strip()


def propuesta(lista):
    """(título, descripción) a partir de los commits. Con uno solo, los suyos; con varios, el primero, que suele ser el que
    dice de qué se trata, y la lista de todos."""
    if not lista:
        return "", ""
    if len(lista) == 1:
        return lista[0][0], sin_firmas(lista[0][1])
    return lista[0][0], "\n".join(f"- {titulo}" for titulo, _ in lista)


def remoto_de(raiz, rama):
    """A qué remoto va la rama: al que ya está vinculada; si no, a origin o al primero. None si no hay."""
    remotos = (git_ok(raiz, "remote") or "").split()
    vinculado = git_ok(raiz, "config", "--get", f"branch.{rama}.remote")
    if vinculado in remotos:
        return vinculado
    return "origin" if "origin" in remotos else next(iter(remotos), None)


def preparar(raiz, base, rama):
    """Lo que hace falta para crearlo: {"remoto", "sitio", "commits", "base_subida"}. ErrorGit si algo no se puede leer."""
    remoto = remoto_de(raiz, rama)
    if not remoto:
        raise ErrorGit(tr("Este repositorio no tiene remoto. Agrégalo con: git remote add origin <url>"))
    en_remoto = f"refs/remotes/{remoto}/{base}"
    subida = git_ok(raiz, "rev-parse", "--verify", "--quiet", "--end-of-options", en_remoto) is not None
    return {
        "remoto": remoto,
        "sitio": sitio(git(raiz, "remote", "get-url", "--push", "--", remoto)),
        # Contra la base del remoto, que es con la que compara el sitio
        "commits": commits(raiz, en_remoto if subida else f"refs/heads/{base}", rama),
        "base_subida": subida,
    }


def argv_push(remoto, rama):
    """Sube la rama con su mismo nombre y la deja vinculada (si ya estaba al día, no hace nada)."""
    return ["git", "push", "-u", "--end-of-options", remoto, f"refs/heads/{rama}:refs/heads/{rama}"]
