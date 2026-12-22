"""Lo que cambias en proyectos.json con Zonda abierta (zt agregar, zt editar) no se pierde.

Un proyecto cerrado se vuelve a armar con lo nuevo; uno abierto sigue como lo tiene Zonda, pero te avisa y deja una
copia del archivo como lo dejaste. Y un zt agregar justo antes de que Zonda guarde no se pisa.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402

from zonda import config  # noqa: E402

A, B, C, D = sys.argv[1:5]


def en_disco():
    return {d["nombre"]: d for d in json.loads(config.PROYECTOS.read_text())["proyectos"]}


def escribir(datos):
    config.PROYECTOS.write_text(json.dumps({"proyectos": list(datos.values())}))


def pasos(e):
    app = e.app
    proyecto = {p.nombre: p for p in app.proyectos}
    uno, tres = proyecto["uno"], proyecto["tres"]
    e.verificar(not tres.abierto, "«tres» empieza cerrado", tres.abierto)

    e.seccion("editar a mano un proyecto cerrado")
    datos = en_disco()
    datos["tres"]["ruta"], datos["tres"]["color"] = D, "#aa3355"
    escribir(datos)
    e.esperar(lambda: next(p for p in app.proyectos if p.nombre == "tres").ruta == D, "Zonda usa la carpeta nueva")
    tres = next(p for p in app.proyectos if p.nombre == "tres")
    e.verificar(tres.color == "#aa3355", "y el color nuevo", tres.color)
    e.verificar([p.nombre for p in app.proyectos] == ["uno", "dos", "tres"], "en el mismo lugar de la lista")
    app._guardar_proyectos()
    e.verificar(en_disco()["tres"]["ruta"] == D, "y al guardar no lo pisa", en_disco()["tres"])

    e.seccion("zt agregar justo antes de que Zonda guarde")
    datos = en_disco()
    datos["cuatro"] = {"nombre": "cuatro", "ruta": C, "paneles": [""]}
    escribir(datos)
    app._guardar_proyectos()  # antes del próximo segundo, cuando Zonda mira el archivo
    e.verificar("cuatro" in en_disco(), "el proyecto nuevo queda en el archivo", list(en_disco()))
    e.verificar(any(p.nombre == "cuatro" for p in app.proyectos), "y en la lista")

    e.seccion("quitar uno en Zonda no lo trae de vuelta")
    cuatro = next(p for p in app.proyectos if p.nombre == "cuatro")
    app.quitar_proyecto(cuatro)
    e.bombear(1.5)
    e.verificar("cuatro" not in en_disco() and all(p.nombre != "cuatro" for p in app.proyectos), "sigue quitado")

    e.seccion("editar a mano uno abierto")
    app.lista.select_row(uno.fila)
    uno.abrir()
    e.esperar(lambda: uno.abierto, "«uno» está abierto")
    copias = sorted(config.DIR.glob("proyectos.json.sin-aplicar-*"))
    datos = en_disco()
    datos["uno"]["ruta"] = D
    escribir(datos)
    e.esperar(lambda: "No apliqué lo que cambiaste en proyectos.json" in e.dialogos, "avisa que no lo aplicó")
    nuevas = sorted(config.DIR.glob("proyectos.json.sin-aplicar-*"))
    e.verificar(len(nuevas) == len(copias) + 1, "guarda una copia del archivo como lo dejaste", nuevas)
    e.verificar(json.loads(nuevas[-1].read_text())["proyectos"][0]["ruta"] == D, "con tu cambio")
    e.verificar(uno.ruta == A, "y «uno» sigue como estaba", uno.ruta)

    e.seccion("un error al guardar no apaga el autoguardado")
    guardar = app.guardar
    app.guardar = lambda **_: 1 / 0
    e.verificar(app._autoguardar() is True, "el reloj sigue andando")
    app.guardar = guardar


sys.exit(Escenario().correr(pasos))
