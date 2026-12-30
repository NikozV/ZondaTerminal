"""Configuración común de las pruebas.

Antes de importar nada de Zonda, la carpeta de datos apunta a una temporal: ninguna prueba puede tocar tu
~/.config/zonda real.
"""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

os.environ["ZONDA_DIR"] = tempfile.mkdtemp(prefix="zonda-pruebas-")
os.environ["ZONDA_TAREAS"] = os.path.join(os.environ["ZONDA_DIR"], "tareas")
os.environ["ZONDA_IDIOMA"] = "es"  # las pruebas miran los textos en español, sea cual sea el idioma de tu sistema
# Corriendo desde una terminal de Zonda (un agente que prueba), sus hooks apuntarían a tus datos de verdad
for variable in ("ZONDA_DATOS", "ZONDA_PANE", "ZONDA_PROYECTO"):
    os.environ.pop(variable, None)

# Ni a tu repo: si las pruebas corren desde un hook de git, GIT_DIR y compañía apuntan al de verdad, y los commits de los
# repos de mentira irían a parar ahí.
for variable in subprocess.run(["git", "rev-parse", "--local-env-vars"], capture_output=True, text=True).stdout.split():
    os.environ.pop(variable, None)

REPO = Path(__file__).resolve().parent.parent
DATOS = REPO / "tests" / "datos"


def sh(cwd, *cmd, entrada=None):
    """Corre un comando y devuelve su salida; falla la prueba si el comando falla."""
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, input=entrada)
    assert r.returncode == 0, f"{' '.join(cmd)} falló:\n{r.stdout}\n{r.stderr}"
    return r.stdout.strip()


class RepoDePrueba:
    """Un repo git chico para las pruebas, con ayudas para escribir archivos y commitear."""

    def __init__(self, ruta):
        self.ruta = Path(ruta)
        self.ruta.mkdir(parents=True, exist_ok=True)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "prueba@ejemplo.test")
        self.git("config", "user.name", "Ana Prueba")
        self.git("config", "commit.gpgsign", "false")

    def git(self, *args):
        return sh(self.ruta, "git", *args)

    def escribir(self, rel, texto):
        archivo = self.ruta / rel
        archivo.parent.mkdir(parents=True, exist_ok=True)
        archivo.write_text(texto)

    def commit(self, mensaje, **archivos):
        for rel, texto in archivos.items():
            self.escribir(rel.replace("__", "/"), texto)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", mensaje)
        return self.git("rev-parse", "--short", "HEAD")


@pytest.fixture
def repo(tmp_path):
    return RepoDePrueba(tmp_path / "repo")


@pytest.fixture
def vault(tmp_path):
    """Una copia del vault de ejemplo (las pruebas pueden modificarla)."""
    destino = tmp_path / "vault"
    shutil.copytree(DATOS / "vault", destino)
    return destino
