"""El idioma de la interfaz: cuál toca, y que en inglés no falte ningún texto."""

import ast
import json
import os
import re
import string
import subprocess
import sys

import pytest

from conftest import REPO
from zonda import idioma

PAQUETE = REPO / "src" / "zonda"
INGLES = PAQUETE / "idiomas" / "en.json"
# Todo lo que habla: el paquete y el comando zt (instalar.sh lleva sus dos idiomas adentro: ver test_instalar)
ARCHIVOS = [r for r in sorted(PAQUETE.rglob("*.py")) if r.name != "idioma.py"] + [REPO / "bin" / "zt"]


def llamadas():
    """(archivo:línea, texto, {nombres de los valores}) de cada texto que pasa por la traducción."""
    for ruta in ARCHIVOS:
        for n in ast.walk(ast.parse(ruta.read_text(encoding="utf-8"))):
            if not isinstance(n, ast.Call):
                continue
            nombre = getattr(n.func, "id", None)
            donde = f"{ruta.relative_to(REPO)}:{n.lineno}"
            valores = {k.arg for k in n.keywords}
            if nombre == "tr" and ruta.name != "textos.py":  # el de plural(): se mira en cada llamada a plural
                yield donde, n.args[0], valores
            elif nombre == "segun":
                yield donde, n.args[1], valores | {"n"}
                yield donde, n.args[2], valores | {"n"}
            elif nombre == "plural":
                yield donde, n.args[1], None
                yield donde, n.args[2] if len(n.args) > 2 else ast.Constant(n.args[1].value + "s"), None


def huecos(texto):
    return {campo for _, campo, _, _ in string.Formatter().parse(texto) if campo is not None}


def test_todos_los_textos_estan_en_ingles():
    ingles = json.loads(INGLES.read_text(encoding="utf-8"))
    usados, mal = set(), []
    for donde, nodo, valores in llamadas():
        if not (isinstance(nodo, ast.Constant) and isinstance(nodo.value, str)):
            mal.append(f"{donde}: tiene que ser un texto fijo, con los valores aparte: tr('… {{nombre}}', nombre=…)")
            continue
        texto = nodo.value
        usados.add(texto)
        if texto not in ingles:
            mal.append(f"{donde}: falta en en.json: {texto!r}")
        elif valores and not huecos(texto) | {"n"} == huecos(ingles[texto]) | {"n"} == valores | {"n"}:
            mal.append(f"{donde}: los valores no son los mismos: {texto!r} → {ingles[texto]!r}")
    assert not mal, "\n".join(mal)
    assert not set(ingles) - usados, "sobran en en.json (ya no se usan)"


# Lo que recibe un texto que se ve. Un texto suelto en español acá saldría sin traducir.
QUE_SE_VEN = {"set_tooltip_text", "set_label", "set_text", "set_title", "aviso", "confirmar", "avisar", "add_button"}
QUE_SE_VEN |= {"set_placeholder_text", "ErrorGit", "ErrorDataview", "_estado", "_fila", "_grupo", "_boton", "set_markup"}
QUE_SE_VEN |= {"print", "salir"}  # los de la terminal
CLAVES = {"label", "title", "placeholder_text", "tooltip_text", "help", "metavar", "description", "epilog"}
EN_ESPANOL = re.compile(r"[ñáéíóú¿¡«]|\b(el|la|los|las|de|del|que|un|una|no|se|tu|con|en|para|sin|al|este|esta)\b", re.I)


def sueltos(nodo):
    """Los textos fijos de una expresión que no pasan por tr()."""
    if isinstance(nodo, ast.Call) and getattr(nodo.func, "id", "") in ("tr", "segun", "plural"):
        return
    if isinstance(nodo, ast.Constant) and isinstance(nodo.value, str):
        yield nodo.value
    elif isinstance(nodo, ast.JoinedStr):
        yield "".join(v.value for v in nodo.values if isinstance(v, ast.Constant))
    elif isinstance(nodo, (ast.IfExp, ast.BinOp, ast.BoolOp)):
        for hijo in ast.iter_child_nodes(nodo):
            if not (isinstance(nodo, ast.IfExp) and hijo is nodo.test):
                yield from sueltos(hijo)


def palabras(texto):
    """Las de un texto, sin los nombres de los valores ni los de archivos."""
    return set(re.findall(r"[a-zñáéíóúü]{3,}", re.sub(r"\{[^}]*\}|[\w-]+\.\w+", "", texto.lower())))


def test_lo_que_se_ve_pasa_por_la_traduccion():
    ingles = json.loads(INGLES.read_text(encoding="utf-8"))
    # Las que están en los textos en español y nunca en los de inglés: «archivos», pero no «commit»
    solo_espanol = set().union(*map(palabras, ingles)) - set().union(*map(palabras, ingles.values()))
    mal = []
    for ruta in ARCHIVOS:
        for n in ast.walk(ast.parse(ruta.read_text(encoding="utf-8"))):
            if not isinstance(n, ast.Call):
                continue
            nombre = getattr(n.func, "attr", getattr(n.func, "id", ""))
            partes = [k.value for k in n.keywords if k.arg in CLAVES] + (n.args if nombre in QUE_SE_VEN else [])
            for texto in (t for p in partes for t in sueltos(p)):
                visto = re.sub(r"<[^>]*>|&\\w+;", "", texto)
                if EN_ESPANOL.search(visto) or palabras(visto) & solo_espanol:
                    mal.append(f"{ruta.relative_to(REPO)}:{n.lineno}: {texto!r}")
    assert not mal, "sin tr():\n" + "\n".join(mal)


@pytest.mark.parametrize(
    "entorno, cual",
    [
        ({"LANG": "es_AR.UTF-8"}, "es"),
        ({"LANG": "es_ES.UTF-8", "LANGUAGE": "es_ES:en"}, "es"),
        ({"LANG": "en_US.UTF-8"}, "en"),
        ({"LANG": "pt_BR.UTF-8"}, "en"),
        ({"LANG": "en_US.UTF-8", "LC_MESSAGES": "es_MX.UTF-8"}, "es"),
        ({"LANG": "es_AR.UTF-8", "LC_ALL": "en_GB.UTF-8"}, "en"),
        ({"LANG": "en_US.UTF-8", "LANGUAGE": "es"}, "es"),
        ({"LANG": "es_AR.UTF-8", "LANGUAGE": ""}, "es"),
        ({"LANG": "C.UTF-8", "LANGUAGE": "es"}, "en"),
    ],
)
def test_el_del_sistema(entorno, cual):
    assert idioma.del_sistema(entorno) == cual


def en_ingles(carpeta, codigo, **entorno):
    entorno = {k: v for k, v in os.environ.items() if k != "ZONDA_IDIOMA"} | {
        "ZONDA_DIR": str(carpeta),
        "PYTHONPATH": str(PAQUETE.parent),
        **entorno,
    }
    r = subprocess.run([sys.executable, "-c", codigo], env=entorno, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def test_elegirlo_en_ajustes_vale_mas_que_el_sistema(tmp_path):
    ver = "from zonda import idioma; print(idioma.ACTUAL, idioma.tr('Cerrar'))"
    assert en_ingles(tmp_path, ver, LC_ALL="es_AR.UTF-8") == "es Cerrar"
    assert en_ingles(tmp_path, ver, LC_ALL="fr_FR.UTF-8") == "en Close"
    en_ingles(tmp_path, "from zonda import idioma; idioma.elegir('en')")
    assert en_ingles(tmp_path, ver, LC_ALL="es_AR.UTF-8") == "en Close"
    en_ingles(tmp_path, "from zonda import idioma; idioma.elegir(None)")
    assert en_ingles(tmp_path, ver, LC_ALL="es_AR.UTF-8") == "es Cerrar"
    (tmp_path / "idioma").write_bytes(b"\xff\xfe klingon")  # editado a mano: como si no hubiera nada
    assert en_ingles(tmp_path, ver, LC_ALL="es_AR.UTF-8") == "es Cerrar"


def test_plurales_y_numeros_en_ingles(tmp_path):
    codigo = (
        "from zonda.textos import plural; from zonda.contexto import cantidad; from zonda.costo import dinero;"
        "print(plural(1, 'commit'), plural(2, 'local', 'locales'), cantidad(1_500_000), dinero(1234.5), sep='|')"
    )
    assert en_ingles(tmp_path, codigo, ZONDA_IDIOMA="en") == "1 commit|2 local|1.5 million|US$ 1,234.50"
