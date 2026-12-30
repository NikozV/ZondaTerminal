"""Sesiones: grupos de proyectos con nombre («Trabajo», «Personal»), cada uno con los suyos.

La lista de la izquierda muestra solo los proyectos de la sesión abierta; los de las otras siguen corriendo (sus
agentes trabajan, sus comandos siguen levantados) y, si algo de ellas te espera, se ve al pie de la lista.

Cada proyecto dice su sesión en proyectos.json ("sesion"). La lista de sesiones, cuál está abierta, qué proyecto
tenías elegido en cada una y el color o la imagen de cada una van en sesion.json ("sesiones"). Un proyecto sin
sesión (los de antes, o uno agregado con `zt`) va a la sesión abierta.

Sin GTK: lo usan la app y las pruebas.
"""

import re

from zonda.idioma import tr

PRIMERA = tr("Principal")  # la que se arma sola con tus proyectos de siempre
LARGO = 30
# Los colores de los proyectos, en el orden en que se reparten entre las sesiones (el violeta de Zonda primero)
COLORES = ["#986ee2", "#39c5cf", "#f0883e", "#57ab5a", "#e275ad", "#539bf5", "#e3b341", "#e5534b", "#a0785a", "#8b949e"]
RE_COLOR = re.compile(r"#[0-9a-fA-F]{6}")
RE_IMAGEN = re.compile(r"[0-9a-f]{32}\.png")  # la copia que guarda Zonda: nunca una ruta (que no salga de su carpeta)


def normalizar(nombre):
    """El nombre sin espacios de más (los del medio quedan de a uno)."""
    return re.sub(r"\s+", " ", nombre or "").strip()


def error_nombre(nombre, existentes, actual=None):
    """Qué tiene de malo ese nombre para una sesión, o None si está bien. actual: la que se renombra."""
    nombre = normalizar(nombre)
    if not nombre:
        return tr("Ponle un nombre.")
    if len(nombre) > LARGO:
        return tr("Usa un nombre más corto (hasta {largo} letras).", largo=LARGO)
    if any(nombre.casefold() == e.casefold() and e != actual for e in existentes):
        return tr("Ya hay una sesión «{nombre}».", nombre=nombre)
    return None


def valida(nombre):
    return isinstance(nombre, str) and error_nombre(nombre, []) is None and nombre == normalizar(nombre)


def desde_guardado(guardado, de_proyectos):
    """(orden, actual, elegidos, estilos) a partir de lo guardado en sesion.json y las sesiones de los proyectos.

    Lo que no cierra se arregla sin preguntar: una sesión que nombra un proyecto y no está en la lista se suma, una
    abierta que ya no existe pasa a la primera, y sin nada guardado queda una sola: «Principal»."""
    guardado = guardado if isinstance(guardado, dict) else {}
    orden = []
    for nombre in [*(guardado.get("orden") if isinstance(guardado.get("orden"), list) else []), *de_proyectos]:
        if valida(nombre) and nombre not in orden:
            orden.append(nombre)
    if not orden:
        orden = [PRIMERA]
    actual = guardado.get("actual") if guardado.get("actual") in orden else orden[0]
    elegidos = guardado.get("elegidos") if isinstance(guardado.get("elegidos"), dict) else {}
    elegidos = {s: c for s, c in elegidos.items() if s in orden and isinstance(c, str)}
    return orden, actual, elegidos, estilos_validos(guardado.get("estilos"), orden)


def estilos_validos(guardado, orden):
    """{sesión: {"color": "#rrggbb", "imagen": "….png"}} con solo lo que está bien (lo demás se descarta)."""
    salida = {}
    for nombre, estilo in (guardado if isinstance(guardado, dict) else {}).items():
        if nombre not in orden or not isinstance(estilo, dict):
            continue
        limpio = {}
        if isinstance(estilo.get("color"), str) and RE_COLOR.fullmatch(estilo["color"]):
            limpio["color"] = estilo["color"].lower()
        if isinstance(estilo.get("imagen"), str) and RE_IMAGEN.fullmatch(estilo["imagen"]):
            limpio["imagen"] = estilo["imagen"]
        if limpio:
            salida[nombre] = limpio
    return salida


def a_guardar(orden, actual, elegidos, estilos=None):
    return {
        "orden": list(orden),
        "actual": actual,
        "elegidos": dict(elegidos),
        "estilos": {s: dict(e) for s, e in (estilos or {}).items() if s in orden and e},
    }


def color_de(nombre, orden, estilos):
    """El color de la sesión: el que le pusiste o, si no, uno según su lugar en la lista."""
    elegido = (estilos.get(nombre) or {}).get("color")
    if elegido:
        return elegido
    return COLORES[(orden.index(nombre) if nombre in orden else 0) % len(COLORES)]


def color_libre(usados):
    """Para una sesión nueva: el primer color que no tiene ninguna otra."""
    usados = {u.lower() for u in usados}
    return next((c for c in COLORES if c not in usados), COLORES[len(usados) % len(COLORES)])


def inicial(nombre):
    """La letra del círculo de la sesión: la primera letra o número de su nombre."""
    return next((c.upper() for c in nombre if c.isalnum()), "·")


def pendientes(estados, actual):
    """Lo que te espera en las otras sesiones: {sesión: [(proyecto, estado), …]}, en el orden de los proyectos.

    estados: (sesión, proyecto, estado) de cada proyecto y tarea, con el estado de Proyecto.estado() ("atencion",
    "listo", "trabajando"…). Cuenta solo lo que pide que vuelvas: un permiso o un agente que terminó."""
    salida = {}
    for sesion, proyecto, estado in estados:
        if sesion != actual and estado in ("atencion", "listo"):
            salida.setdefault(sesion, []).append((proyecto, estado))
    return salida


def resumen(lista):
    """Lo que dice la tarjeta de otra sesión, corto: «te espera», «necesita tu permiso», «3 te esperan»."""
    if len(lista) > 1:
        return tr("{n} te esperan", n=len(lista))
    return tr("necesita tu permiso") if lista and lista[0][1] == "atencion" else tr("te espera")


def describir(lista):
    """«web te espera, api necesita tu permiso» para el tooltip del aviso de otra sesión."""
    return ", ".join(tr("{p} necesita tu permiso", p=p) if e == "atencion" else tr("{p} te espera", p=p) for p, e in lista)
