"""El grafo del historial: carriles y líneas de cada renglón, como los dibuja la columna de git en Cambios."""

from zonda import grafo


def log(*commits):
    """commits: (hash, padres, refs, asunto) → la salida de git log --format=grafo.FORMATO."""
    return "\n".join(grafo.SEP.join([h, " ".join(p), h[:7], refs, asunto, "hace 1 día"]) for h, p, refs, asunto in commits)


def test_leer_log():
    r = grafo.leer_log(log(("a" * 40, ["b" * 40], "HEAD -> main, origin/main, tag: v1", "feat: algo")) + "\nbasura\n")
    assert len(r) == 1
    assert (r[0].corto, r[0].asunto, r[0].padres) == ("aaaaaaa", "feat: algo", ["b" * 40])
    assert r[0].refs == ["HEAD -> main", "origin/main", "tag: v1"]


def test_una_sola_rama_va_recta():
    r = grafo.historial(log(("c", ["b"], "", "3"), ("b", ["a"], "", "2"), ("a", [], "", "1")))
    assert [x.carril for x in r] == [0, 0, 0]
    assert (r[0].entran, r[0].salen) == ([], [(0, 0)])  # la punta: no le llega nada de arriba
    assert (r[1].entran, r[1].salen) == ([(0, 0)], [(0, 0)])
    assert (r[2].entran, r[2].salen) == ([(0, 0)], [])  # el primer commit: no sale nada
    assert all(x.ancho() == 1 for x in r)


def test_una_rama_que_sale_y_se_fusiona():
    # M fusiona F en main; F salió de B
    r = grafo.historial(
        log(
            ("m", ["b", "f"], "HEAD -> main", "Merge"),
            ("f", ["b"], "feature", "feat"),
            ("b", ["a"], "", "2"),
            ("a", [], "", "1"),
        )
    )
    m, f, b, a = r
    assert m.merge and not f.merge
    assert (m.carril, m.salen) == (0, [(0, 0), (1, 1)])  # sale hacia sus dos padres, la rama con otro color
    assert (f.carril, f.color, f.entran) == (1, 1, [(1, 1)])
    assert f.salen == [(1, 1)]  # F baja por su carril hasta B, de donde salió
    assert f.pasan == [(0, 0)]  # main pasa de largo por el renglón de F
    assert (b.carril, b.entran, b.pasan) == (0, [(0, 0), (1, 1)], [])  # en B se juntan las dos
    assert a.salen == []
    assert m.ancho() == f.ancho() == b.ancho() == 2 and a.ancho() == 1


def test_dos_puntas_que_salen_del_mismo_commit():
    r = grafo.historial(log(("x", ["a"], "feature", "x"), ("y", ["a"], "main", "y"), ("a", [], "", "1")))
    x, y, a = r
    assert (x.carril, y.carril) == (0, 1)
    assert y.entran == [] and y.salen == [(1, y.color)]  # la punta nueva baja por su carril hasta A
    assert y.pasan == [(0, x.color)]
    assert (a.carril, a.entran) == (0, [(0, x.color), (1, y.color)])
    assert x.color != y.color


def test_un_carril_libre_se_vuelve_a_usar():
    r = grafo.historial(
        log(
            ("m2", ["m1", "g"], "", "merge g"),
            ("g", ["m1"], "", "g"),
            ("m1", ["b", "f"], "", "merge f"),
            ("f", ["b"], "", "f"),
            ("b", [], "", "b"),
        )
    )
    assert [x.carril for x in r] == [0, 1, 0, 1, 0]  # f usa el carril que dejó g
    assert r[1].color != r[3].color  # pero es otra rama: otro color


def test_las_etiquetas_no_repiten_la_rama_principal_del_remoto():
    from zonda.ui.panel_git import markup_refs

    texto = markup_refs(["HEAD -> main", "origin/main", "origin/HEAD", "feature/HEAD", "tag: v1"], {"origin"})
    assert "origin/HEAD" not in texto  # ya está «origin/main» al lado: solo quitaría lugar al mensaje
    assert all(f" {r} " in texto for r in ("main", "origin/main", "feature/HEAD", "v1"))


def test_plural():
    from zonda.textos import plural

    assert [plural(1, "local", "locales"), plural(28, "local", "locales")] == ["1 local", "28 locales"]
    assert [plural(1, "remota"), plural(2, "remota")] == ["1 remota", "2 remotas"]
