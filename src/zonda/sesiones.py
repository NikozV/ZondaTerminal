"""Sesiones: grupos de proyectos con nombre («Trabajo», «Personal»), cada uno con los suyos.

La lista de la izquierda muestra solo los proyectos de la sesión abierta; los de las otras siguen corriendo (sus
agentes trabajan, sus comandos siguen levantados) y, si algo de ellas te espera, se ve abajo a la derecha.

Cada proyecto dice su sesión en proyectos.json ("sesion"). La lista de sesiones, cuál está abierta y qué proyecto
tenías elegido en cada una van en sesion.json ("sesiones"). Un proyecto sin sesión (los de antes, o uno agregado
con `zt`) va a la sesión abierta.

Sin GTK: lo usan la app y las pruebas.
"""

import re

PRIMERA = "Principal"  # la que se arma sola con tus proyectos de siempre
LARGO = 30


def normalizar(nombre):
    """El nombre sin espacios de más (los del medio quedan de a uno)."""
    return re.sub(r"\s+", " ", nombre or "").strip()


def error_nombre(nombre, existentes, actual=None):
    """Qué tiene de malo ese nombre para una sesión, o None si está bien. actual: la que se renombra."""
    nombre = normalizar(nombre)
    if not nombre:
        return "Ponle un nombre."
    if len(nombre) > LARGO:
        return f"Usa un nombre más corto (hasta {LARGO} letras)."
    if any(nombre.casefold() == e.casefold() and e != actual for e in existentes):
        return f"Ya hay una sesión «{nombre}»."
    return None


def valida(nombre):
    return isinstance(nombre, str) and error_nombre(nombre, []) is None and nombre == normalizar(nombre)


def desde_guardado(guardado, de_proyectos):
    """(orden, actual, elegidos) a partir de lo guardado en sesion.json y las sesiones que dicen los proyectos.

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
    return orden, actual, elegidos


def a_guardar(orden, actual, elegidos):
    return {"orden": list(orden), "actual": actual, "elegidos": dict(elegidos)}


def pendientes(estados, actual):
    """Lo que te espera en las otras sesiones: {sesión: [(proyecto, estado), …]}, en el orden de los proyectos.

    estados: (sesión, proyecto, estado) de cada proyecto y tarea, con el estado de Proyecto.estado() ("atencion",
    "listo", "trabajando"…). Cuenta solo lo que pide que vuelvas: un permiso o un agente que terminó."""
    salida = {}
    for sesion, proyecto, estado in estados:
        if sesion != actual and estado in ("atencion", "listo"):
            salida.setdefault(sesion, []).append((proyecto, estado))
    return salida


def describir(lista):
    """«web te espera, api necesita tu permiso» para el tooltip del aviso de otra sesión."""
    return ", ".join(f"{p} necesita tu permiso" if e == "atencion" else f"{p} te espera" for p, e in lista)
