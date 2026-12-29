"""El pull request de una tarea: a qué página va cada remoto, qué se propone y que nada raro se cuele en la dirección."""

from urllib.parse import parse_qs, urlsplit

import pytest

from conftest import RepoDePrueba
from zonda import pull_request as pr

GITHUB = pr.Sitio("github", "GitHub", "https://github.com/ana/web")


def igual(host):
    return host


@pytest.mark.parametrize(
    ("url", "clase", "web"),
    [
        ("git@github.com:ana/web.git", "github", "https://github.com/ana/web"),
        ("https://github.com/ana/web", "github", "https://github.com/ana/web"),
        ("https://ana:clave@github.com/ana/web.git", "github", "https://github.com/ana/web"),
        ("ssh://git@ssh.github.com:443/ana/web.git", "github", "https://github.com/ana/web"),
        ("git@gitlab.empresa.com:grupo/sub/web.git", "gitlab", "https://gitlab.empresa.com/grupo/sub/web"),
        ("http://gitlab.local:8080/grupo/web.git", "gitlab", "http://gitlab.local:8080/grupo/web"),
        ("git@bitbucket.org:ana/web.git", "bitbucket", "https://bitbucket.org/ana/web"),
        ("ssh://git@codeberg.org/ana/web.git", "otro", "https://codeberg.org/ana/web"),
    ],
)
def test_la_pagina_de_cada_remoto(url, clase, web):
    s = pr.sitio(url, igual)
    assert (s.clase, s.web) == (clase, web)


def test_un_apodo_de_ssh():
    assert pr.sitio("git@github-trabajo:ana/web.git", {"github-trabajo": "github.com"}.get).web == "https://github.com/ana/web"


@pytest.mark.parametrize(
    "url",
    [
        *("", None, "/disco/web.git", "../web", "file:///disco/web.git", "ext::sh -c algo", "javascript:alert(1)"),
        *("git@-oProxyCommand=algo:ana/web", "https://github.com/", "https://github.com/../x", "https://ho st/x", "https://[x/y"),
    ],
)
def test_lo_que_no_es_una_web(url):
    def no_llamar(host):
        assert not host.startswith("-"), "a ssh no le llega una opción"
        return host

    s = pr.sitio(url, no_llamar)
    assert s is None or (s.clase == "otro" and s.web.startswith("https://")), url


def test_el_enlace_lleva_todo_escapado():
    url, entera = pr.enlace(GITHUB, "main", "feat/á&b#c", "Título & más", "- uno\n- dos?")
    p = urlsplit(url)
    assert entera and p.netloc == "github.com" and p.path == "/ana/web/compare/main...feat/%C3%A1%26b%23c"
    assert parse_qs(p.query) == {"expand": ["1"], "title": ["Título & más"], "body": ["- uno\n- dos?"]}
    gitlab = pr.Sitio("gitlab", "GitLab", "https://gitlab.com/ana/web")
    campos = parse_qs(urlsplit(pr.enlace(gitlab, "main", "x", "T", "D")[0]).query)
    assert campos["merge_request[source_branch]"] == ["x"] and campos["merge_request[target_branch]"] == ["main"]
    assert (campos["merge_request[title]"], campos["merge_request[description]"]) == (["T"], ["D"])
    assert (gitlab.que, GITHUB.que) == ("merge request", "pull request")


def test_una_descripcion_larguisima_se_corta():
    url, entera = pr.enlace(GITHUB, "main", "x", "T", "ñandú " * 5000)
    assert not entera and pr.LARGO_ENLACE - 20 < len(url) <= pr.LARGO_ENLACE
    assert parse_qs(urlsplit(url).query)["body"][0].endswith("…")


def test_la_propuesta():
    assert pr.propuesta([]) == ("", "")
    uno = ("feat: login", "Con Google.\n\nCo-Authored-By: Alguien <a@b.c>")
    assert pr.propuesta([uno]) == ("feat: login", "Con Google.")
    assert pr.propuesta([uno, ("test: login", "")]) == ("feat: login", "- feat: login\n- test: login")


def test_el_enlace_que_contesta_el_servidor():
    s = pr.Sitio("otro", "git.empresa.com", "https://git.empresa.com/ana/web")
    propio = "https://git.empresa.com/ana/web/-/merge_requests/new?merge_request%5Bsource_branch%5D=x"
    assert pr.enlace_del_push(f"remote: mira https://otro.com/a\nremote:   {propio}\nremote:", s) == propio
    assert pr.enlace_del_push("remote: https://git.empresa.com.malo.com/ana/web/x", s) is None


def test_preparar_con_un_repo_de_verdad(tmp_path):
    r = RepoDePrueba(tmp_path / "repo")
    r.commit("inicio", **{"a.txt": "a\n"})
    base = r.git("symbolic-ref", "--short", "HEAD").strip()
    with pytest.raises(pr.ErrorGit):
        pr.preparar(r.ruta, base, base)
    r.git("remote", "add", "origin", "https://github.com/ana/web.git")
    r.git("switch", "-qc", "tarea")
    r.commit("feat: uno", **{"b.txt": "b\n"})
    r.commit("feat: dos", **{"c.txt": "c\n"})
    d = pr.preparar(r.ruta, base, "tarea")
    assert (d["remoto"], d["sitio"].web, d["base_subida"]) == ("origin", "https://github.com/ana/web", False)
    assert [t for t, _ in d["commits"]] == ["feat: uno", "feat: dos"]
    r.git("update-ref", f"refs/remotes/origin/{base}", "HEAD~1")  # al sitio ya le llegó el primero
    d = pr.preparar(r.ruta, base, "tarea")
    assert d["base_subida"] and [t for t, _ in d["commits"]] == ["feat: dos"]
    assert pr.argv_push("origin", "tarea")[-3:] == ["--end-of-options", "origin", "refs/heads/tarea:refs/heads/tarea"]
