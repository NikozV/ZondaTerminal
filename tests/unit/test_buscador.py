"""El buscador rápido: qué encuentra y en qué orden."""

from zonda import buscador as b


def nombres(consulta, *rutas):
    return [h.valor for h in b.buscar([b.de_ruta("archivo", r) for r in rutas], consulta)]


def test_todas_las_palabras_en_cualquier_orden_y_sin_tildes():
    rutas = ("src/ui/panel.py", "src/ui/panel_git.py", "src/panel.md", "docs/Canción.md")
    assert nombres("panel ui", *rutas) == ["src/ui/panel.py", "src/ui/panel_git.py"]
    assert nombres("CANCION", *rutas) == ["docs/Canción.md"]
    assert nombres("canción", *rutas) == ["docs/Canción.md"]
    assert nombres("nada", *rutas) == []
    assert nombres("  ", *rutas) == []


def test_primero_lo_mas_parecido():
    assert nombres("app", "app/otro.txt", "src/miapp.py", "src/la_app.py", "src/app.py", "app") == [
        "app",
        "src/app.py",
        "src/la_app.py",
        "src/miapp.py",
        "app/otro.txt",
    ]


def test_a_igual_parecido_el_proyecto_va_antes_que_el_archivo():
    h = [b.de_ruta("archivo", "web"), b.hallable("accion", "Web", "", None), b.hallable("proyecto", "web", "~/web", 1)]
    assert [x.tipo for x in b.buscar(h, "web")] == ["proyecto", "accion", "archivo"]


def test_con_letras_salteadas_si_no_alcanza():
    assert nombres("revgit", "revisor_git.py", "otro.py", "regivt.py") == ["revisor_git.py"]
    assert nombres("rg", "revisor_git.py") == []  # con dos letras saldría cualquier cosa


def test_las_claves_encuentran_y_no_se_ven():
    h = [b.hallable("accion", "Dividir al lado", "Ctrl+Shift+E", None, "split partir")]
    assert b.buscar(h, "split") == h and "split" not in h[0].nombre + h[0].detalle


def test_archivo_y_linea():
    assert b.separar_linea("app.py:120") == ("app.py", 120)
    assert b.separar_linea("app.py") == ("app.py", None)
    assert b.separar_linea("app.py:") == ("app.py:", None)
    assert b.separar_linea(":12") == (":12", None)


def test_los_archivos_de_un_repo(repo):
    repo.commit("inicio", **{".gitignore": "nada/\n", "a.txt": "a\n", "sub/año nuevo.txt": "b\n"})
    repo.escribir("sin agregar.txt", "x")
    repo.escribir("nada/ignorado.txt", "x")
    assert sorted(b.archivos(repo.ruta, True)) == [".gitignore", "a.txt", "sin agregar.txt", "sub/año nuevo.txt"]
    assert b.archivos(repo.ruta / "sub", True) == ["año nuevo.txt"]  # el proyecto puede ser una subcarpeta del repo


def test_los_archivos_de_una_carpeta_sin_git(tmp_path, monkeypatch):
    for r in ("b.txt", "sub/c.md", "node_modules/x/y.js", ".oculta/z.txt"):
        (tmp_path / r).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / r).write_text("x")
    assert b.archivos(tmp_path, False) == ["b.txt", "sub/c.md"]
    assert b.recorrer(tmp_path, ".md") == ["sub/c.md"]
    monkeypatch.setattr(b, "MAX_ARCHIVOS", 1)
    assert b.archivos(tmp_path, False) == ["b.txt"]


def test_las_notas_que_son_enlaces_afuera_del_vault_no_salen(tmp_path):
    """Un vault ajeno podría traer uno a ~/.ssh/id_rsa: igual que al escanear el vault, no se muestra."""
    vault = tmp_path / "vault"
    vault.mkdir()
    (tmp_path / "secreto").write_text("clave")
    (vault / "nota.md").write_text("hola")
    (vault / "secreto.md").symlink_to(tmp_path / "secreto")
    (vault / "otra.md").symlink_to(vault / "nota.md")  # adentro del vault: sigue andando
    assert b.notas(vault) == ["nota.md", "otra.md"]
    (tmp_path / "atajo").symlink_to(vault)  # el vault mismo, abierto por un enlace
    assert b.notas(tmp_path / "atajo") == ["nota.md", "otra.md"]
