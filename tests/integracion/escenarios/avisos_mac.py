"""El permiso para los avisos de Mac (la barra y ☰ → Ajustes) y tocar el aviso de un proyecto. macOS es de mentira, así que
corre también en Linux y no llega ningún aviso."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402

from zonda import avisos_mac, unica  # noqa: E402
from zonda.ui import permiso_avisos  # noqa: E402
from zonda.ui.ajustes import normal  # noqa: E402
from zonda.ui.permiso_avisos import ABRIR_AJUSTES, PEDIR  # noqa: E402

macos = {"estado": avisos_mac.SIN_PEDIR, "pedidos": 0, "ajustes": 0, "preguntas": 0, "contestaste": None}


class Pedido:
    def poll(self):
        return macos["contestaste"]

    def terminate(self):
        macos["terminado"] = True


def pedir():
    macos.update(pedidos=macos["pedidos"] + 1, estado=avisos_mac.SIN_PERMISO)  # sin contestar, dice que no
    return Pedido()


def estado():
    macos["preguntas"] += 1
    return macos["estado"]


avisos_mac.programa = lambda: "/de/mentira"
avisos_mac.estado = estado
avisos_mac.pedir_permiso = pedir
avisos_mac.abrir_ajustes = lambda: macos.update(ajustes=macos["ajustes"] + 1)
permiso_avisos.AL_ABRIR = permiso_avisos.CADA = 1


def pasos(e):
    app, permiso = e.app, e.app.permiso_avisos

    e.seccion("La barra explica antes de que macOS pregunte")
    e.esperar(permiso.barra.get_visible, "aparece al rato de abrir")
    e.verificar(permiso.b_pedir.get_visible() and not permiso.b_ajustes.get_visible(), "ofrece pedir el permiso")
    e.verificar(macos["pedidos"] == 0, "y todavía no se pidió nada")
    permiso.barra.response(PEDIR)
    e.verificar(macos["pedidos"] == 1, "al aceptar, pregunta macOS")
    e.verificar("Permitir" in permiso.texto.get_text(), "y la barra dice dónde mirar", permiso.texto.get_text())
    permiso.barra.response(ABRIR_AJUSTES)
    e.verificar(macos["ajustes"] == 1, "si se fue el pedido, lleva a los Ajustes de macOS")
    permiso.pedir()
    e.verificar(macos["pedidos"] == 1, "no pregunta dos veces a la vez")
    macos["estado"] = avisos_mac.PERMITIDO
    e.esperar(lambda: "Listo" in permiso.texto.get_text(), "se entera cuando lo permites, también desde los Ajustes de macOS")
    e.verificar(macos.get("terminado") and not permiso.esperando, "y deja de esperar")

    e.seccion("Si eliges «No permitir»")
    macos.update(estado=avisos_mac.SIN_PEDIR, terminado=False)
    permiso.pedir()
    macos["estado"] = avisos_mac.APAGADO
    e.esperar(lambda: "No te van a llegar" in permiso.texto.get_text(), "la barra lo dice, y dónde se cambia")
    e.verificar(not permiso.esperando, "y no sigue esperando que lo permitas")

    e.seccion("Si tardas mucho en contestar")
    permiso_avisos.TOPE, permiso_avisos.DESPUES = 2, 3
    macos.update(estado=avisos_mac.SIN_PEDIR, terminado=False)
    permiso.pedir()
    e.bombear(4)
    antes = macos["preguntas"]
    e.bombear(6.5)
    e.verificar(1 <= macos["preguntas"] - antes <= 3, "pasado el tope le pregunta menos a macOS", macos["preguntas"] - antes)
    e.verificar(permiso.esperando and not macos["terminado"], "pero sigue esperando tu respuesta")
    macos["estado"] = avisos_mac.PERMITIDO
    e.esperar(lambda: "Listo" in permiso.texto.get_text() and not permiso.esperando, "se entera si lo permites en los Ajustes")
    macos["estado"] = avisos_mac.SIN_PEDIR
    permiso.pedir()
    e.bombear(4)
    macos.update(estado=avisos_mac.APAGADO, contestaste=0)
    e.esperar(lambda: "No te van a llegar" in permiso.texto.get_text() and not permiso.esperando, "y si contestas que no")

    e.seccion("Pedirlo otra vez mientras espera")
    macos.update(estado=avisos_mac.SIN_PEDIR, contestaste=None, terminado=False)
    permiso.pedir()
    antes = macos["pedidos"]
    permiso.barra.hide()
    permiso.pedir()
    e.bombear(0.5)
    e.verificar(
        macos["pedidos"] == antes and permiso.barra.get_visible(), "si el pedido sigue ahí, solo vuelve a mostrar la barra"
    )
    macos["estado"] = avisos_mac.SIN_PEDIR  # borraste los avisos de Zonda en los Ajustes de macOS
    permiso.pedir()
    e.esperar(lambda: macos["pedidos"] == antes + 1 and macos["terminado"], "si macOS se olvidó, vuelve a preguntar")
    macos["estado"] = avisos_mac.PERMITIDO
    e.esperar(lambda: "Listo" in permiso.texto.get_text() and not permiso.esperando, "y espera esa respuesta")

    e.seccion("☰ → Ajustes")
    for estado, dice in (
        (avisos_mac.PERMITIDO, "Permitidos"),
        (avisos_mac.SIN_PERMISO, "Falta permitirlos"),
        (avisos_mac.APAGADO, "Los apagaste"),
        (avisos_mac.SIN_PEDIR, "todavía no te preguntó"),
    ):
        macos["estado"] = estado
        app.abrir_ajustes("general")
        ajustes = app.ajustes
        e.esperar(lambda a=ajustes, d=normal(dice): d in a.grupo_avisos.filas[0][1], dice)
        ajustes.cerrar()
        e.bombear(0.2)

    e.seccion("Tocar el aviso de un proyecto")
    uno, dos = app.proyectos
    app.ir_a(uno)
    unica.pedir(dos.clave)
    app._ir_al_pedido()
    e.verificar(app.seleccionado() is dos, "va a ese proyecto, aunque esté en otra sesión", app.seleccionado().clave)
    app.ir_a(uno)
    app._ir_al_pedido()
    e.verificar(app.seleccionado() is uno, "una sola vez")
    unica.pedir("ya no está")
    app._ir_al_pedido()
    e.verificar(app.seleccionado() is uno, "si el proyecto ya no está, se queda donde estabas")


sys.exit(Escenario().correr(pasos))
