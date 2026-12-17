"""Las pruebas no tocan el repo de verdad, aunque corran desde un hook de git."""

import os
import subprocess
import sys

from conftest import REPO, sh


def test_desde_un_hook_los_repos_de_mentira_no_tocan_el_de_verdad(repo, tmp_path):
    """git corre los hooks de un worktree con GIT_DIR puesto: sin sacarlo, esto commitearía en `repo`."""
    antes = repo.commit("el de verdad", a="a\n")
    config = (repo.ruta / ".git" / "config").read_text()
    codigo = (
        "import sys; sys.path.insert(0, sys.argv[1]); from conftest import RepoDePrueba\n"
        "RepoDePrueba(sys.argv[2]).commit('de mentira', b='b')"
    )
    entorno = os.environ | {"GIT_DIR": str(repo.ruta / ".git"), "GIT_INDEX_FILE": str(repo.ruta / ".git" / "index")}
    argumentos = [sys.executable, "-c", codigo, str(REPO / "tests"), str(tmp_path / "mentira")]
    subprocess.run(argumentos, env=entorno, cwd=tmp_path, check=True)
    assert repo.git("rev-parse", "--short", "HEAD") == antes
    assert (repo.ruta / ".git" / "config").read_text() == config
    assert sh(tmp_path / "mentira", "git", "log", "--format=%s") == "de mentira"
