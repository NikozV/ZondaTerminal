"""La bandeja de agentes: qué agentes se muestran, en qué orden y qué dice cada uno. Sin interfaz."""

from typing import NamedTuple

GRUPOS = ("permiso", "termino", "trabajando", "visto")
TITULOS = {"permiso": "Piden permiso", "termino": "Terminaron", "trabajando": "Trabajando", "visto": "Ya los viste"}
QUE_HACE = {"permiso": "necesita tu permiso", "termino": "terminó", "trabajando": "trabajando", "visto": "terminó"}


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
        return "ahora"
    if minutos < 60:
        return f"{minutos} min"
    horas, minutos = divmod(minutos, 60)
    if horas < 24:
        return f"{horas} h {minutos} min" if minutos else f"{horas} h"
    dias = horas // 24
    return "1 día" if dias == 1 else f"{dias} días"


def describir(grupo, segundos):
    """«necesita tu permiso hace 3 min», «trabajando desde hace 2 h», «terminó recién»."""
    hace = cuanto(segundos)
    if hace == "ahora":
        return f"{QUE_HACE[grupo]} recién" if grupo != "trabajando" else "empezó recién"
    return f"{QUE_HACE[grupo]} {'desde hace' if grupo == 'trabajando' else 'hace'} {hace}"
