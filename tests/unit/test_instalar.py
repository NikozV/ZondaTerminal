"""instalar.sh revisa lo que Zonda necesita del sistema: avisa, ofrece instalarlo con apt (preguntando) y no instala
una Zonda que no arrancaría. Corre con un HOME de mentira y un sudo falso: nunca instala nada de verdad."""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
FALSOS = """#!/bin/sh
echo "$(basename "$0") $*" >> "$REGISTRO_FALSOS"
"""


pytestmark = pytest.mark.skipif(sys.platform == "darwin", reason="lo que falta se instala con apt: en Mac, test_instalar_mac")


@pytest.fixture
def instalar(tmp_path):
    """Corre instalar.sh: (código de salida, lo que imprimió, llamadas a sudo, ¿quedó instalada?)."""
    casa = tmp_path / "casa"
    casa.mkdir()
    falsos = tmp_path / "falsos"
    falsos.mkdir()
    for nombre in ("sudo", "apt-get"):  # primeros en el PATH: nada llega al sudo de verdad
        (falsos / nombre).write_text(FALSOS)
        (falsos / nombre).chmod(0o755)
    registro = tmp_path / "falsos.log"

    def correr(faltan="", respuesta=None, **idioma):
        entorno = {
            "HOME": str(casa),
            "PATH": f"{falsos}:{os.environ['PATH']}",
            "XDG_DATA_HOME": str(casa / ".local" / "share"),
            "REGISTRO_FALSOS": str(registro),
            "ZONDA_SIMULAR_FALTAN": faltan,
            **(idioma or {"ZONDA_IDIOMA": "es"}),
        }
        comando = ["bash", str(REPO / "instalar.sh")]
        if respuesta is not None:  # con una terminal de mentira, como cuando lo corres a mano
            comando = ["script", "-qec", " ".join(comando), "/dev/null"]
        r = subprocess.run(comando, env=entorno, input=f"{respuesta or ''}\n", capture_output=True, text=True, timeout=60)
        llamadas = registro.read_text().splitlines() if registro.exists() else []
        instalada = (casa / ".local/share/zonda/zonda/__init__.py").exists()
        return r.returncode, r.stdout + r.stderr, llamadas, instalada

    return correr


def test_con_todo_instalado_no_pregunta_nada(instalar):
    codigo, salida, llamadas, instalada = instalar()
    assert (codigo, llamadas, instalada) == (0, [], True)
    assert "apt install" not in salida


def test_sin_terminal_falta_algo_obligatorio_no_instala(instalar):
    codigo, salida, llamadas, instalada = instalar(faltan="gir1.2-vte-2.91")
    assert (codigo, llamadas, instalada) == (1, [], False)
    assert "VTE 2.91" in salida and "sudo apt install gir1.2-vte-2.91" in salida
    assert "Zonda no se instaló" in salida


def test_sin_terminal_falta_algo_recomendado_instala_y_avisa(instalar):
    codigo, salida, llamadas, instalada = instalar(faltan="python3-pygments")
    assert (codigo, llamadas, instalada) == (0, [], True)
    assert "Pygments" in salida and "sudo apt install python3-pygments" in salida


@pytest.mark.skipif(not shutil.which("script"), reason="falta script (util-linux)")
def test_en_una_terminal_pregunta_y_si_dices_que_no_no_toca_nada(instalar):
    codigo, salida, llamadas, instalada = instalar(faltan="python3-pygments", respuesta="n")
    assert "¿Los instalo ahora?" in salida
    assert (codigo, llamadas, instalada) == (0, [], True)
    assert "Cuando quieras: sudo apt install python3-pygments" in salida


@pytest.mark.skipif(not shutil.which("script"), reason="falta script (util-linux)")
def test_en_una_terminal_si_dices_que_si_lo_instala_con_apt(instalar):
    codigo, _salida, llamadas, instalada = instalar(faltan="python3-pygments,python3-configobj", respuesta="")
    assert llamadas == ["sudo apt-get install -y python3-pygments python3-configobj"]
    assert (codigo, instalada) == (0, True)


def test_en_ingles_no_queda_nada_en_espanol(instalar):
    codigo, salida, _llamadas, instalada = instalar(faltan="gir1.2-vte-2.91,python3-pygments", LANG="fr_FR.UTF-8")
    assert (codigo, instalada) == (1, False)
    assert "Zonda needs (it won't start without this):" in salida and "VTE 2.91: the terminals (package" in salida
    assert "To install them: sudo apt install" in salida and "Zonda was not installed" in salida
    assert not re.search("[áéíóúñ¿¡«]|paquete|instal[aóe]", salida), salida


@pytest.mark.parametrize(
    ("variables", "guardado", "esperado"),
    [
        ({"LANG": "es_AR.UTF-8"}, None, "es"),
        ({"LANG": "en_US.UTF-8"}, None, "en"),
        ({"LANG": "en_US.UTF-8", "LANGUAGE": ":es:en"}, None, "es"),
        ({"LANG": "C.UTF-8", "LANGUAGE": "es"}, None, "en"),
        ({"LC_ALL": "en_GB.UTF-8", "LANG": "es_AR.UTF-8"}, None, "en"),
        ({"LANG": ""}, None, "en"),
        ({"LANG": "en_US.UTF-8"}, "es", "es"),  # manda el que elegiste en Ajustes
        ({"LANG": "es_AR.UTF-8"}, "en", "en"),
    ],
)
def test_elige_el_idioma_como_la_app(instalar, tmp_path, variables, guardado, esperado):
    """instalar.sh lo decide en bash, sin Python: tiene que dar lo mismo que idioma.py."""
    if guardado:
        datos = tmp_path / "casa/.config/zonda"
        datos.mkdir(parents=True)
        (datos / "idioma").write_text(guardado + "\n")
    else:
        from zonda.idioma import del_sistema

        assert del_sistema(variables) == esperado
    codigo, salida, _llamadas, _instalada = instalar(**variables)
    assert codigo == 0 and {"es": "Listo: busca «Zonda»", "en": "Done: look for “Zonda”"}[esperado] in salida


def test_cada_mensaje_lleva_sus_dos_idiomas():
    """Lo que dicen los scripts pasa por decir "español" "inglés": un echo suelto saldría en un solo idioma."""
    for nombre in ("instalar.sh", "empaquetado/agregar-repo.sh"):
        texto = (REPO / nombre).read_text(encoding="utf-8").replace("\\\n", " ")
        cuerpo = [x.split("#")[0] if x.lstrip().startswith("#") else x for x in texto.splitlines()]
        sueltos = [x for x in cuerpo if re.search(r'echo "[^"]*[a-z]{3,} [a-z]', x) and "usage" not in x and "> /etc" not in x]
        assert sueltos == [], nombre
        llamadas = [x for x in cuerpo if re.search(r"\bdecir \"", x)]
        assert llamadas and all(re.search(r'decir "[^"]+"\s+"[^"]+"', x) for x in llamadas), nombre
