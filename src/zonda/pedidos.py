"""Pedidos guardados: lo que les pides seguido a los agentes («revisa los cambios», «escribe pruebas»), para elegirlo en
vez de volver a escribirlo.

Se guardan en pedidos.json, en el orden en que aparecen. Como en los comandos (comandos.py), un nombre con «/» arma
submenús. Mientras no guardes los tuyos hay algunos de ejemplo."""

import logging

from zonda import config
from zonda.idioma import tr

log = logging.getLogger(__name__)

ARCHIVO = config.DIR / "pedidos.json"


def nuevo(nombre, texto, activo=True, enviar=True):
    """Un pedido. enviar: se envía al elegirlo; si no, queda escrito en el agente para que lo completes."""
    return {"nombre": nombre.strip(), "texto": texto.strip(), "activo": bool(activo), "enviar": bool(enviar)}


DE_EJEMPLO = [
    nuevo(
        tr("Revisar mis cambios"),
        tr("Revisa los cambios sin commitear: busca errores y casos que falten. No modifiques nada todavía."),
    ),
    nuevo(
        tr("Escribir pruebas"), tr("Escribe pruebas para los cambios sin commitear, con el estilo de las que ya hay, y córrelas.")
    ),
    nuevo(tr("Explicar el proyecto"), tr("Explícame cómo está organizado este proyecto y por dónde conviene empezar a leerlo.")),
    nuevo(tr("Arreglar un error…"), tr("Encuentra la causa de este error y arréglala:"), enviar=False),
]


def cargar():
    """Tus pedidos, o los de ejemplo si todavía no guardaste ninguno."""
    datos = config.leer_json(ARCHIVO, None)
    if not isinstance(datos, dict):
        if ARCHIVO.exists():  # con un error (editado a mano): vacío, sin hacerlos pasar por los de ejemplo
            log.warning("pedidos.json no se pudo leer")
            return []
        return [dict(p) for p in DE_EJEMPLO]
    lista = datos.get("pedidos")
    return [
        nuevo(p["nombre"], p["texto"], p.get("activo", True), p.get("enviar", True))
        for p in (lista if isinstance(lista, list) else [])
        if isinstance(p, dict) and all(isinstance(p.get(k), str) and p[k].strip() for k in ("nombre", "texto"))
    ]


def guardar(lista):
    if ARCHIVO.exists() and not isinstance(config.leer_json(ARCHIVO, None), dict):
        config.respaldar(ARCHIVO)  # el que tenía un error no se pierde
    config.escribir_json(ARCHIVO, {"version": 1, "pedidos": lista})
