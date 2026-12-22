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
