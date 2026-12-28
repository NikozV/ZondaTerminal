import os
import subprocess

import pytest

from zonda import git as g


@pytest.fixture
def con_ramas(repo):
    repo.commit("inicio", **{"a.txt": "uno\n", "b.txt": "b\n"})
    repo.git("switch", "-q", "-c", "otra")
    repo.commit("otra cambia a", **{"a.txt": "de otra\n"})
    repo.git("switch", "-q", "main")
    repo.commit("main cambia a", **{"a.txt": "de main\n"})
    return repo


def test_estados_marca_cambios_nuevos_e_ignorados(repo):
    repo.commit("inicio", **{".gitignore": "node_modules/\n", "a.txt": "a\n"})
    repo.escribir("a.txt", "cambiado\n")
    repo.escribir("src/nuevo.py", "x = 1\n")
    repo.escribir("node_modules/paquete/index.js", "")
    estados, ignorados, carpetas = g.estados_git(repo.ruta)
    assert estados["a.txt"] == "M"
    assert estados.get("src/nuevo.py", estados.get("src")) == "?"  # git agrupa la carpeta nueva
    assert "node_modules" in ignorados
    assert "src" in carpetas


def test_conflicto_de_fusion(con_ramas):
    subprocess.run(["git", "merge", "otra"], cwd=con_ramas.ruta, capture_output=True)
    assert g.operacion_git(con_ramas.ruta) == "merge"
    assert g.en_conflicto(con_ramas.ruta) == ["a.txt"]
    con_ramas.git("merge", "--abort")
    assert g.operacion_git(con_ramas.ruta) is None
    assert g.en_conflicto(con_ramas.ruta) == []


def test_conflicto_en_un_archivo_con_tildes(repo):
    """git escribe los nombres con ñ o tildes entre comillas y con escapes, salvo con -z: «año.txt» no se reconocía."""
    repo.commit("inicio", **{"año.txt": "uno\n", "con espacio.txt": "uno\n"})
    repo.git("switch", "-q", "-c", "otra")
    repo.commit("otra", **{"año.txt": "de otra\n", "con espacio.txt": "de otra\n"})
    repo.git("switch", "-q", "main")
    repo.commit("main", **{"año.txt": "de main\n", "con espacio.txt": "de main\n"})
    subprocess.run(["git", "merge", "otra"], cwd=repo.ruta, capture_output=True)
    assert sorted(g.en_conflicto(repo.ruta)) == ["año.txt", "con espacio.txt"]


def test_guardados_aparte(repo):
    repo.commit("inicio", **{"a.txt": "a\n"})
    repo.escribir("a.txt", "cambio\n")
    repo.git("stash", "push", "-m", "login a medias")
    repo.escribir("a.txt", "otro\n")
    repo.git("stash", "push")
    guardados = g.guardados_git(repo.ruta)
    assert [x["ref"] for x in guardados] == ["stash@{0}", "stash@{1}"]
    assert guardados[1]["nombre"] == "login a medias" and guardados[1]["rama"] == "main"
    assert guardados[0]["nombre"].startswith("(sin nombre)")


def test_rama_principal(repo):
    repo.commit("inicio", **{"a.txt": "a\n"})
    repo.git("switch", "-q", "-c", "feature/x")
    assert g.rama_principal(repo.ruta) == "main"


def test_parsear_cambios_incluye_nuevos_y_renombrados(repo):
    repo.commit("inicio", **{"viejo.txt": "contenido largo\n" * 5, "b.txt": "b\n"})
    repo.git("mv", "viejo.txt", "nuevo.txt")
    repo.escribir("b.txt", "b\nmás\n")
    repo.escribir("sin_seguir.txt", "x\n")
    numstat = g.git(repo.ruta, "diff", "--numstat", "-z", "-M", "HEAD")
    estados = g.git(repo.ruta, "diff", "--name-status", "-z", "-M", "HEAD")
    nuevos = g.git(repo.ruta, "ls-files", "--others", "--exclude-standard", "-z")
    por_ruta = {a["ruta"]: a for a in g.parsear_cambios(numstat, estados, nuevos, str(repo.ruta))}
    assert por_ruta["nuevo.txt"]["estado"] == "R" and por_ruta["nuevo.txt"]["viejo"] == "viejo.txt"
    assert (por_ruta["b.txt"]["estado"], por_ruta["b.txt"]["mas"]) == ("M", "1")
    assert por_ruta["sin_seguir.txt"]["estado"] == "?"


def test_git_ok_devuelve_none_si_falla(repo):
    assert g.git_ok(repo.ruta, "rev-parse", "--verify", "--quiet", "no-existe") is None
    with pytest.raises(g.ErrorGit):
        g.git(repo.ruta, "rev-parse", "--verify", "no-existe")


def test_las_lecturas_no_toman_el_candado_del_indice():
    assert g.entorno_git()["GIT_OPTIONAL_LOCKS"] == "0"


@pytest.fixture
def sin_lanzar_git(monkeypatch):
    """Cuenta los git que se lanzan (y los deja correr)."""
    lanzados, de_verdad = [], g.git
    monkeypatch.setattr(g, "git", lambda ruta, *a: lanzados.append(a) or de_verdad(ruta, *a))
    return lanzados


def test_la_rama_se_sabe_sin_lanzar_git(con_ramas, sin_lanzar_git):
    assert g.rama_actual(con_ramas.ruta) == "main"
    con_ramas.git("switch", "-q", "-c", "fix/año-nuevo")
    assert g.rama_actual(con_ramas.ruta) == "fix/año-nuevo"
    assert sin_lanzar_git == []


def test_la_rama_de_una_tarea(con_ramas, tmp_path, sin_lanzar_git):
    con_ramas.git("worktree", "add", "-q", str(tmp_path / "tarea"), "otra")
    assert g.rama_actual(tmp_path / "tarea") == "otra"
    assert sin_lanzar_git == []


def test_sin_rama_se_ve_el_commit(con_ramas, sin_lanzar_git):
    con_ramas.git("switch", "-q", "--detach")
    corto = con_ramas.git("rev-parse", "--short", "HEAD").strip()
    assert [g.rama_actual(con_ramas.ruta) for _ in range(3)] == [f"({corto})"] * 3
    assert len(sin_lanzar_git) == 1  # se pregunta una sola vez por commit


def test_la_rama_de_un_repo_sin_commits(repo):
    assert g.rama_actual(repo.ruta) == "main"


@pytest.mark.parametrize("head", ["ref: refs/heads/.invalid\n", "ref: refs/heads/con espacio\n", "cualquier cosa", ""])
def test_un_head_raro_se_le_pregunta_a_git(con_ramas, sin_lanzar_git, head):
    (con_ramas.ruta / ".git" / "HEAD").write_text(head)
    g.rama_actual(con_ramas.ruta)
    assert sin_lanzar_git


def test_un_head_que_es_una_tuberia_no_cuelga(tmp_path):
    (tmp_path / ".git").mkdir()
    os.mkfifo(tmp_path / ".git" / "HEAD")
    assert g._leer_head(tmp_path) == ""


# --- leer_estado y huella: lo que mira Cambios cada pocos segundos ---


def test_leer_estado_dice_lo_mismo_que_estado_index(repo):
    repo.commit("inicio", **{"a.txt": "a\n", "viejo nombre.txt": "uno\ndos\ntres\n", "borrar.txt": "x\n", "b.txt": "b\n"})
    repo.escribir("a.txt", "en la carpeta\n")
    repo.escribir("b.txt", "en el índice\n")
    repo.git("add", "b.txt")
    repo.git("mv", "viejo nombre.txt", "año nuevo.txt")
    repo.git("rm", "-q", "borrar.txt")
    repo.escribir("carpeta/un nuevo.txt", "n\n")
    e = g.leer_estado(repo.ruta)
    assert e["indice"] == g.estado_index(repo.ruta)
    assert e["indice"]["año nuevo.txt"] == "R " and e["indice"]["a.txt"] == " M"
    assert e["nuevos"] == ["carpeta/un nuevo.txt"]
    assert e["conflictos"] == set()
    assert e["rama"] == "main" and e["commit"] == repo.git("rev-parse", "HEAD")


def test_leer_estado_con_conflicto(con_ramas):
    subprocess.run(["git", "merge", "otra"], cwd=con_ramas.ruta, capture_output=True)
    e = g.leer_estado(con_ramas.ruta)
    assert e["conflictos"] == {"a.txt"} and e["indice"] == {"a.txt": "UU"}


def test_leer_estado_sin_commits_y_sin_rama(repo):
    repo.escribir("a.txt", "a\n")
    e = g.leer_estado(repo.ruta)
    assert e["commit"] is None and e["rama"] == "main" and e["nuevos"] == ["a.txt"]
    repo.commit("inicio")
    repo.git("switch", "-q", "--detach")
    assert g.leer_estado(repo.ruta)["rama"] is None


def test_leer_estado_y_la_rama_remota(repo, tmp_path):
    repo.commit("uno", **{"a.txt": "1\n"})
    repo.git("clone", "-q", "--bare", ".", str(tmp_path / "remoto.git"))
    assert g.leer_estado(repo.ruta)["upstream"] is None
    repo.git("remote", "add", "origin", str(tmp_path / "remoto.git"))
    repo.git("fetch", "-q")
    repo.git("branch", "-q", "-u", "origin/main")
    repo.commit("dos", **{"a.txt": "2\n"})
    repo.commit("tres", **{"a.txt": "3\n"})
    e = g.leer_estado(repo.ruta, archivos=False)
    assert (e["upstream"], e["adelante"], e["atras"]) == ("origin/main", 2, 0)
    repo.git("push", "-q")
    repo.git("reset", "-q", "--hard", "HEAD~1")
    e = g.leer_estado(repo.ruta)
    assert (e["adelante"], e["atras"]) == (0, 1)
    repo.git("update-ref", "-d", "refs/remotes/origin/main")
    assert g.leer_estado(repo.ruta)["upstream"] is None  # la rama remota ya no existe: hay que publicarla


def test_leer_estado_fuera_de_un_repo(tmp_path):
    with pytest.raises(g.ErrorGit):
        g.leer_estado(tmp_path)


def test_la_huella_cambia_solo_si_cambia_algo(repo):
    def huella():
        return g.huella(repo.ruta, g.leer_estado(repo.ruta))

    repo.commit("inicio", **{"a.txt": "a\n"})
    repo.escribir("a.txt", "uno\n")
    repo.escribir("nuevo.txt", "uno\n")
    vistas = [huella()]
    assert huella() == vistas[0]
    cambios = [
        lambda: repo.escribir("a.txt", "uno y dos\n"),  # git status dice lo mismo que antes: «M»
        lambda: repo.escribir("nuevo.txt", "uno y dos\n"),
        lambda: repo.git("add", "a.txt"),
        lambda: repo.git("tag", "v1"),
        lambda: repo.git("branch", "otra"),
        lambda: repo.git("remote", "add", "origin", "/no/existe"),
        lambda: repo.git("commit", "-q", "-m", "dos"),
    ]
    for cambiar in cambios:
        cambiar()
        vistas.append(huella())
    assert len(set(vistas)) == len(vistas)


def test_la_huella_en_una_tarea_ve_la_configuracion_del_repo(repo, tmp_path):
    repo.commit("inicio", **{"a.txt": "a\n"})
    tarea = tmp_path / "tarea"
    repo.git("worktree", "add", "-q", "-b", "tarea", str(tarea))
    antes = g.huella(tarea, g.leer_estado(tarea))
    repo.git("remote", "add", "origin", "/no/existe")
    assert g.huella(tarea, g.leer_estado(tarea)) != antes


def test_operacion_a_medias_en_una_tarea(con_ramas, tmp_path):
    tarea = tmp_path / "tarea"
    con_ramas.git("worktree", "add", "-q", "-b", "tarea", str(tarea))
    subprocess.run(["git", "merge", "otra"], cwd=tarea, capture_output=True)
    assert g.operacion_git(tarea) == "merge" and g.operacion_git(con_ramas.ruta) is None
