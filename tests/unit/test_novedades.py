"""Las novedades: leer novedades.md y decidir qué contarte al abrir Zonda después de actualizarla."""

from zonda import __version__, novedades

TEXTO = """# Novedades

<!-- esto no se lee
## 9.9.9
- tampoco esto
-->

## Sin publicar

### Nuevo

- Algo de develop que
  sigue en el renglón de abajo.

## 0.3.0 · 2026-12-11

### Nuevo

- Lo nuevo de la **0.3.0**, con `código`.

### Arreglos

- Un arreglo de la 0.3.0.

## Otra cosa

- se salta

## 0.2.0 · 2026-01-05

- Sin grupo.

## 0.1.5

### Mejoras

## 0.1.0 · 2025-12-01

### Mejoras

- La primera.
"""


def secciones():
    return novedades.leer(TEXTO)


def test_leer():
    s = secciones()
    assert [x.version for x in s] == [None, "0.3.0", "0.2.0", "0.1.0"]  # la 0.1.5 quedó vacía: no cuenta
    assert s[0].grupos == [("Nuevo", ["Algo de develop que sigue en el renglón de abajo."])]
    assert s[1].fecha == "11 de diciembre de 2026"
    assert s[1].grupos == [("Nuevo", ["Lo nuevo de la **0.3.0**, con `código`."]), ("Arreglos", ["Un arreglo de la 0.3.0."])]
    assert s[2].grupos == [("Cambios", ["Sin grupo."])]
    assert s[2].fecha == "5 de enero de 2026"


def test_el_archivo_del_paquete_tiene_la_version_actual():
    """Al publicar, «Sin publicar» pasa a ser la sección de la versión: si no, esta prueba lo recuerda."""
    s = novedades.leer_fuente()
    assert __version__ in [x.version for x in s], f"novedades.md no tiene la sección de la {__version__}"
    assert all(linea.strip() for x in s for linea in x.lineas())


def test_recien_instalada_no_cuenta_nada():
    contar, guardado = novedades.pendientes(secciones(), None, "0.3.0")
    assert contar == []
    assert guardado["version"] == "0.3.0" and len(guardado["vistas"]) == 4


def test_desde_una_version_de_antes_del_cartel_cuenta_la_actual():
    contar, _ = novedades.pendientes(secciones(), None, "0.3.0", habia_datos=True)
    assert [x.version for x in contar] == ["0.3.0"]
    contar, _ = novedades.pendientes(secciones(), {}, "0.3.0", beta=True, habia_datos=True)
    assert [x.version for x in contar] == [None]  # la Beta: lo de develop


def test_cuenta_las_versiones_que_no_tenias():
    contar, guardado = novedades.pendientes(secciones(), {"version": "0.1.0"}, "0.3.0")
    assert [x.version for x in contar] == ["0.3.0", "0.2.0"]
    assert guardado["version"] == "0.3.0"
    assert novedades.pendientes(secciones(), guardado, "0.3.0")[0] == []  # la segunda vez, nada
    # Lo que no tienes (una versión más nueva que la tuya, lo de develop en la estable) no se cuenta
    assert [x.version for x in novedades.pendientes(secciones(), {"version": "0.1.0"}, "0.2.0")[0]] == ["0.2.0"]
    # Volver a una versión vieja no cuenta nada
    assert novedades.pendientes(secciones(), {"version": "0.3.0"}, "0.2.0")[0] == []


def test_la_beta_cuenta_las_lineas_nuevas_de_develop():
    _, guardado = novedades.pendientes(secciones(), None, "0.3.0", beta=True, commit="a" * 40)
    assert guardado["commit"] == "a" * 40
    assert novedades.pendientes(secciones(), guardado, "0.3.0", beta=True)[0] == []
    # Un push con una línea más en «Sin publicar»: se cuenta solo esa
    mas = TEXTO.replace("## Sin publicar\n", "## Sin publicar\n\n### Arreglos\n\n- Un arreglo en develop.\n")
    contar, guardado = novedades.pendientes(novedades.leer(mas), guardado, "0.3.0", beta=True)
    assert [(x.version, x.grupos) for x in contar] == [(None, [("Arreglos", ["Un arreglo en develop."])])]
    # Al publicarse, «Sin publicar» pasa a ser la 0.4.0: ya las viste en la Beta, no se repiten
    publicada = mas.replace("## Sin publicar", "## 0.4.0 · 2026-12-20")
    assert novedades.pendientes(novedades.leer(publicada), guardado, "0.4.0", beta=True)[0] == []


def test_un_guardado_roto_cuenta_como_ninguno():
    for roto in ("texto", [], {"version": 3}, {"version": "x"}, {"version": "0.1.0", "vistas": "nada"}):
        contar, guardado = novedades.pendientes(secciones(), roto, "0.3.0", beta=True)
        assert guardado["version"] == "0.3.0"
    assert [x.version for x in novedades.pendientes(secciones(), {"version": "0.1.0", "vistas": 5}, "0.3.0", beta=True)[0]] == [
        None,
        "0.3.0",
        "0.2.0",
    ]


def test_markup():
    assert novedades.markup("Lo **nuevo** con `<b>` & más") == "Lo <b>nuevo</b> con <tt>&lt;b&gt;</tt> &amp; más"
