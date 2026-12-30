"""La Zonda Beta: se instala al lado de la estable sin tocarla, se sabe Beta (nombre, datos aparte), se actualiza desde
develop y la primera vez trae tus proyectos de la estable. Todo con un HOME de mentira: nunca toca tu instalación."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import RepoDePrueba
from zonda import actualizar, config, leer_canal

REPO = Path(__file__).resolve().parents[2]
SOLO_LINUX = pytest.mark.skipif(sys.platform == "darwin", reason="los accesos .desktop son de Linux: en Mac, test_instalar_mac")
COMMIT = "0123456789abcdef0123456789abcdef01234567"


# --- la marca del paquete ---
@pytest.mark.parametrize(
    ("contenido", "esperado"),
    [
        (None, ("estable", "")),  # desde el repo, o la estable instalada: no hay marca
        (f"beta\n{COMMIT}\n", ("beta", COMMIT)),
        ("beta\n", ("beta", "")),  # instalada desde una carpeta que no era un clon
        ("beta\n$(rm -rf ~)\n", ("beta", "")),  # lo que no es un commit no se usa
        ("estable\n", ("estable", "")),
        ("", ("estable", "")),
    ],
)
def test_la_marca_dice_si_es_la_beta(tmp_path, contenido, esperado):
    marca = tmp_path / "CANAL"
    if contenido is not None:
        marca.write_text(contenido)
    assert leer_canal(marca) == esperado


def test_desde_el_repo_es_la_estable():
    import zonda

    assert (zonda.CANAL, zonda.BETA, zonda.NOMBRE, zonda.ID_APP) == ("estable", False, "Zonda", "ar.zonda.Terminal")
    assert not (REPO / "src" / "zonda" / "CANAL").exists()  # la marca solo la deja instalar.sh --beta


# --- instalar las dos ---
@pytest.fixture
def casa(tmp_path):
    casa = tmp_path / "casa"
    casa.mkdir()
    return casa


def entorno_de(casa):
    """Tu entorno con el HOME de mentira y sin las carpetas de las pruebas: así cada Zonda elige las suyas."""
    entorno = {k: v for k, v in os.environ.items() if k not in ("ZONDA_DIR", "ZONDA_DATOS", "ZONDA_TAREAS", "XDG_CONFIG_HOME")}
    return entorno | {"HOME": str(casa), "XDG_DATA_HOME": str(casa / ".local" / "share"), "XDG_CACHE_HOME": str(casa / ".cache")}


def instalar(casa, *args):
    r = subprocess.run(
        ["bash", str(REPO / "instalar.sh"), *args], env=entorno_de(casa), capture_output=True, text=True, timeout=60
    )
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


def acceso(casa, id_app):
    texto = (casa / ".local/share/applications" / f"{id_app}.desktop").read_text()
    return dict(linea.split("=", 1) for linea in texto.splitlines() if "=" in linea)


@SOLO_LINUX
def test_al_actualizar_el_acceso_de_inicio_de_sesion_toma_el_nombre_nuevo(casa):
    """Hasta la 0.17 la app se llamaba Zonda Terminal, y ese acceso lo escribe la app: el instalador lo pone al día."""
    inicio = casa / ".config" / "autostart"
    inicio.mkdir(parents=True)
    for nombre, archivo in (("Zonda Terminal", "zonda.desktop"), ("Zonda Terminal Beta", "zonda-beta.desktop")):
        (inicio / archivo).write_text(f"[Desktop Entry]\nName={nombre}\nExec=zonda\n")
    instalar(casa)
    assert (inicio / "zonda.desktop").read_text() == "[Desktop Entry]\nName=Zonda\nExec=zonda\n"
    assert "Name=Zonda Terminal Beta\n" in (inicio / "zonda-beta.desktop").read_text()  # cada una, la suya
    instalar(casa, "--beta")
    assert "Name=Zonda Beta\n" in (inicio / "zonda-beta.desktop").read_text()


@SOLO_LINUX
def test_la_beta_se_instala_al_lado_de_la_estable(casa):
    salida_estable = instalar(casa)
    salida_beta = instalar(casa, "--beta")
    assert "busca «Zonda» en tus aplicaciones o ejecuta: zonda\n" in salida_estable
    assert "busca «Zonda Beta» en tus aplicaciones o ejecuta: zonda-beta" in salida_beta

    compartida = casa / ".local/share"
    assert (compartida / "zonda/zonda/__init__.py").is_file() and (compartida / "zonda-beta/zonda/__init__.py").is_file()
    assert not (compartida / "zonda/zonda/CANAL").exists()
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    assert (compartida / "zonda-beta/zonda/CANAL").read_text() == f"beta\n{head}\n"  # de qué commit salió

    estable, beta = acceso(casa, "ar.zonda.Terminal"), acceso(casa, "ar.zonda.Terminal.Beta")
    assert (estable["Name"], estable["Icon"], estable["StartupWMClass"]) == (
        "Zonda",
        "ar.zonda.Terminal",
        "ar.zonda.Terminal",
    )
    assert (beta["Name"], beta["Icon"], beta["StartupWMClass"]) == (
        "Zonda Beta",
        "ar.zonda.Terminal.Beta",
        "ar.zonda.Terminal.Beta",
    )
    assert estable["Exec"].endswith('/.local/bin/zonda"') and beta["Exec"].endswith('/.local/bin/zonda-beta"')

    iconos = compartida / "icons/hicolor/scalable/apps"
    assert (iconos / "ar.zonda.Terminal.svg").read_text() == (REPO / "src/zonda/icono/zonda.svg").read_text()
    assert (iconos / "ar.zonda.Terminal.Beta.svg").read_text() == (REPO / "src/zonda/icono/zonda-beta.svg").read_text()


def test_la_beta_sola_no_instala_zt_ni_toca_la_estable(casa):
    instalar(casa, "--beta")
    assert (casa / ".local/bin/zonda-beta").is_file()
    assert not (casa / ".local/bin/zonda").exists() and not (casa / ".local/bin/zt").exists()
    assert not (casa / ".local/share/zonda").exists()


def test_una_opcion_que_no_existe_no_instala_nada(casa):
    r = subprocess.run(["bash", str(REPO / "instalar.sh"), "--otra"], env=entorno_de(casa), capture_output=True, text=True)
    assert r.returncode == 2 and "Uso / usage:" in r.stderr
    assert not (casa / ".local").exists()


def test_cada_lanzador_abre_su_zonda(casa):
    """zonda-beta carga el paquete de la Beta (y guarda en ~/.config/zonda-beta); zonda, el de la estable."""
    instalar(casa)
    instalar(casa, "--beta")
    for lanzador, carpeta in (("zonda-beta", "zonda-beta"), ("zonda", "zonda")):
        # --hook sin panel no hace nada, pero antes prepara el registro en la carpeta de datos de esa Zonda
        r = subprocess.run([str(casa / ".local/bin" / lanzador), "--hook"], env=entorno_de(casa), input="", timeout=30)
        assert r.returncode == 0
        assert (casa / ".config" / carpeta / "zonda.log").exists(), lanzador
    assert sorted(p.name for p in (casa / ".config").iterdir()) == ["zonda", "zonda-beta"]


def test_la_beta_instalada_usa_lo_suyo(casa):
    instalar(casa, "--beta")
    paquete = casa / ".local/share/zonda-beta"
    codigo = (
        "import sys; sys.path.insert(0, sys.argv[1])\n"
        "import zonda\n"
        "from zonda import actualizar, config\n"
        "print(zonda.NOMBRE, zonda.ID_APP, zonda.ICONO.name, zonda.VERSION_VISIBLE.split(' · ')[1][:4], sep='|')\n"
        "print(config.DIR, config.TAREAS, config.AUTOSTART.name, sep='|')\n"
        "print(actualizar.INSTALADA_EN, actualizar.LANZADOR, actualizar.CADA, actualizar.carpeta_descarga(), sep='|')\n"
    )
    r = subprocess.run([sys.executable, "-I", "-c", codigo, str(paquete)], env=entorno_de(casa), capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    app, datos, act = r.stdout.splitlines()
    assert app == "Zonda Beta|ar.zonda.Terminal.Beta|zonda-beta.svg|Beta"
    inicio = "ar.zonda.Terminal.Beta.plist" if sys.platform == "darwin" else "zonda-beta.desktop"
    assert datos == f"{casa}/.config/zonda-beta|{casa}/zonda-tareas-beta|{inicio}"
    assert act == f"{paquete}|zonda-beta|3600|{casa}/.cache/zonda-beta/actualizacion"


# --- traer los proyectos de la estable ---
def test_trae_los_proyectos_de_la_estable_sin_sus_tareas(tmp_path):
    estable = tmp_path / "estable"
    config.escribir_json(
        estable / "proyectos.json",
        {
            "proyectos": [
                {"nombre": "web", "ruta": "/src/web", "paneles": ["claude"], "color": "#ff0000", "tareas": [{"nombre": "x"}]},
                {"nombre": "api", "ruta": "/src/api", "paneles": ["claude", "npm run dev"], "cuenta": "trabajo"},
                {"nombre": 3, "ruta": "/raro"},  # no válido: se saltea
                "basura",
            ]
        },
    )
    assert config.proyectos_de_la_estable(estable) == [
        {"nombre": "web", "ruta": "/src/web", "paneles": ["claude"], "color": "#ff0000"},
        {"nombre": "api", "ruta": "/src/api", "paneles": ["claude", "npm run dev"], "cuenta": "trabajo"},
    ]
    assert config.proyectos_de_la_estable(tmp_path / "no-existe") == []


def test_en_las_pruebas_no_se_miran_tus_proyectos(monkeypatch, tmp_path):
    monkeypatch.delenv("ZONDA_ESTABLE_DIR", raising=False)
    assert config.carpeta_estable() is None  # con ZONDA_DIR puesto, nunca ~/.config/zonda
    assert config.proyectos_de_la_estable() == []
    monkeypatch.setenv("ZONDA_ESTABLE_DIR", str(tmp_path))
    assert config.carpeta_estable() == tmp_path


# --- actualizarse desde develop ---
@pytest.fixture
def develop(tmp_path, monkeypatch):
    """Un «GitHub» local con main y develop; el instalar.sh de develop anota con qué opciones lo corrieron."""
    r = RepoDePrueba(tmp_path / "zonda-remoto")
    r.escribir("src/zonda/__init__.py", '__version__ = "1.0.0"\n')
    r.escribir("instalar.sh", 'echo "main $*" > "$MARCA"\n')
    r.commit("inicio")
    r.git("switch", "-q", "-c", "develop")
    r.escribir("instalar.sh", 'echo "develop $*" > "$MARCA"\n')
    r.commit("feat: algo nuevo")
    monkeypatch.setattr(actualizar, "REPO", str(r.ruta))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    return r


def test_el_ultimo_commit_de_develop(develop):
    assert actualizar.buscar_beta() == develop.git("rev-parse", "develop")
    salida = f"{COMMIT}\trefs/heads/develop\n{'f' * 40}\trefs/heads/develop-viejo\n"
    assert actualizar.ultimo_commit(salida) == COMMIT
    assert actualizar.ultimo_commit("") is None
    assert actualizar.ultimo_commit("nada\trefs/heads/develop\n") is None


def test_hay_algo_nuevo_si_develop_cambio_de_commit():
    assert actualizar.commit_nuevo(COMMIT, actual="f" * 40)
    assert not actualizar.commit_nuevo(COMMIT, actual=COMMIT)
    assert actualizar.commit_nuevo(COMMIT, actual="")  # una Beta que no sabe de qué commit salió
    assert not actualizar.commit_nuevo(None, actual="")


def test_instalar_beta_baja_develop_y_corre_su_instalador_beta(develop, tmp_path):
    marca = tmp_path / "marca"
    ok, _mensaje, commit = actualizar.instalar_beta(entorno={"MARCA": str(marca), "PATH": "/usr/bin:/bin"})
    assert ok and commit == develop.git("rev-parse", "develop")
    assert marca.read_text().strip() == "develop --beta"


def test_sin_develop_no_instala_nada(develop, tmp_path):
    develop.git("switch", "-q", "main")
    develop.git("branch", "-q", "-D", "develop")
    ok, mensaje, commit = actualizar.instalar_beta(entorno={"MARCA": str(tmp_path / "m"), "PATH": "/usr/bin:/bin"})
    assert (ok, commit) == (False, None) and "No se pudo bajar develop" in mensaje
    assert not (tmp_path / "m").exists()


def test_al_instalar_la_beta_el_menu_vuelve_al_icono_del_dia(develop, tmp_path, monkeypatch):
    """Cada push a develop actualiza la Beta: sin esto, en las fiestas el gorrito se iba del menú hasta reabrirla."""
    puestos = []
    monkeypatch.setattr(actualizar.fiestas, "poner_en_el_menu", lambda: puestos.append(True))
    ok, mensaje, _commit = actualizar.instalar_beta(entorno={"MARCA": str(tmp_path / "m"), "PATH": "/usr/bin:/bin"})
    assert ok, mensaje
    assert puestos == [True]
