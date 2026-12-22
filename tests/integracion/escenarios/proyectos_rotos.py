"""Un proyectos.json roto no puede dejarte sin Zonda ni hacerte perder proyectos.

modo «entrada»: una entrada sin ruta entre dos buenas. Zonda abre igual, con las buenas y lo que tenían guardado.
modo «roto»: el archivo entero no se puede leer. Zonda abre vacía, no pierde lo guardado de cada proyecto y, cuando lo
arreglas, vuelven como estaban.
En los dos: avisa, guarda una copia del archivo como estaba, y si se rompe con la app abierta no saca nada de la lista.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402

from zonda import config  # noqa: E402

MODO, A, B = sys.argv[1:4]
GUARDADOS = [{"cmd": "", "cwd": B}, {"cmd": "", "cwd": B}]
BUENOS = [{"nombre": "uno", "ruta": A, "paneles": [""]}, {"nombre": "dos", "ruta": B, "paneles": [""]}]


def nombres(app):
    return [p.clave for p in app.todos()]


def copias():
    return sorted(config.DIR.glob("proyectos.json.roto-*"))


def pasos(e):
    app = e.app
    e.seccion(f"abrir con un proyectos.json {'con una entrada sin ruta' if MODO == 'entrada' else 'roto'}")
    e.verificar(app.win.get_visible(), "la ventana se abre")
    e.esperar(lambda: "No pude leer todos tus proyectos" in e.dialogos, "avisa que no pudo leerlos todos")
    e.verificar(len(copias()) == 1, "guarda una copia del archivo como estaba", copias())
    if MODO == "entrada":
        e.verificar(nombres(app) == ["uno", "dos"], "abren los que se pueden leer", nombres(app))
        dos = next(p for p in app.todos() if p.clave == "dos")
        e.verificar(dos.guardados == GUARDADOS, "con lo que tenían guardado", dos.guardados)
    else:
        e.verificar(nombres(app) == [], "no hay proyectos para mostrar", nombres(app))
        app.guardar()
        guardados = config.leer_json(config.SESION, {}).get("proyectos", {})
        e.verificar(guardados.get("dos", {}).get("paneles") == GUARDADOS, "lo guardado de cada uno no se pierde", guardados)
        e.seccion("arreglar el archivo con la app abierta")
        config.PROYECTOS.write_text(json.dumps({"proyectos": BUENOS}))
        e.esperar(lambda: nombres(app) == ["uno", "dos"], "aparecen los proyectos")
        dos = next(p for p in app.todos() if p.clave == "dos")
        e.verificar(dos.guardados == GUARDADOS, "y vuelven como estaban", dos.guardados)

    e.seccion("se rompe con la app abierta")
    config.PROYECTOS.write_text('{"proyectos": [{"nombre": "uno", "ru')
    e.bombear(2.5)
    e.verificar(nombres(app) == ["uno", "dos"], "no se saca ningún proyecto de la lista", nombres(app))
    antes = len(copias())
    app._guardar_proyectos()  # lo que hace, por ejemplo, cambiar un proyecto de lugar
    e.verificar(len(copias()) == antes + 1, "al reescribirlo guarda antes una copia de lo roto", copias())
    e.verificar(copias()[-1].read_text().endswith('"ru'), "con lo que tenía")
    lista, completo = config.leer_proyectos()
    e.verificar(completo and [d["nombre"] for d in lista] == ["uno", "dos"], "y el archivo queda bien", lista)


sys.exit(Escenario().correr(pasos))
