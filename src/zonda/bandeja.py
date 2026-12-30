"""La bandeja de agentes: qué agentes se muestran, en qué orden y qué dice cada uno. Sin interfaz."""

from typing import NamedTuple

from zonda.idioma import tr

GRUPOS = ("permiso", "termino", "trabajando", "visto")
TITULOS = {
    "permiso": tr("Piden permiso"),
    "termino": tr("Terminaron"),
    "trabajando": tr("Trabajando"),
    "visto": tr("Ya los viste"),
}


class Agente(NamedTuple):
    grupo: str
    desde: float  # cuándo pasó a ese estado (time.time())
    panel: object


def grupo_de(estado, por_ver):
    """En qué grupo va un agente según su estado, o None si no está haciendo nada."""
    if estado == "listo":
        return "termino" if por_ver else "visto"
    return {"atencion": "permiso", "trabajando": "trabajando"}.get(estado)


def ordenar(agentes):
    """Primero lo que te espera, y en cada grupo el que hace más que espera; los que ya viste, del último al primero."""
    return sorted(agentes, key=lambda a: (GRUPOS.index(a.grupo), -a.desde if a.grupo == "visto" else a.desde))


def te_esperan(agentes):
    return sum(a.grupo in ("permiso", "termino") for a in agentes)


def cuanto(segundos):
    """«ahora», «3 min», «2 h 5 min», «1 día»."""
    minutos = max(0, int(segundos // 60))  # el reloj de la PC pudo volver atrás
    if not minutos:
        return tr("ahora")
    if minutos < 60:
        return f"{minutos} min"
    horas, minutos = divmod(minutos, 60)
    if horas < 24:
        return f"{horas} h {minutos} min" if minutos else f"{horas} h"
    dias = horas // 24
    return tr("1 día") if dias == 1 else tr("{dias} días", dias=dias)


def describir(grupo, segundos):
    """«necesita tu permiso hace 3 min», «trabajando desde hace 2 h», «terminó recién»."""
    hace = cuanto(segundos)
    if hace == tr("ahora"):
        return {"permiso": tr("necesita tu permiso recién"), "trabajando": tr("empezó recién")}.get(grupo, tr("terminó recién"))
    if grupo == "permiso":
        return tr("necesita tu permiso hace {hace}", hace=hace)
    if grupo == "trabajando":
        return tr("trabajando desde hace {hace}", hace=hace)
    return tr("terminó hace {hace}", hace=hace)
