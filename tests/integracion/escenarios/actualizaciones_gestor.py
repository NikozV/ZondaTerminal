"""Zonda instalada con apt: avisa que hay una versión nueva y da el comando, sin instalarla; cuando apt la cambia, ofrece
reiniciar. El repo apt es una carpeta (ZONDA_REPO_APT): nada sale a internet."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402

from zonda import actualizar, gestor  # noqa: E402
from zonda.ui.gtk import Gdk, Gtk  # noqa: E402

gestor.INSTALADO = gestor.GESTORES["apt"]
en_disco = [None]
gestor.en_disco = lambda: en_disco[0]
actualizar.instalar = lambda *_: sys.exit("no tenía que instalar nada")


def pasos(e):
    a = e.app.actualizaciones
    e.seccion("El aviso")
    e.esperar(lambda: a.barra.get_visible(), "aparece al rato de abrir", 15)
    texto = a.texto.get_text()
    e.verificar("99.0.0" in texto and "con apt" in texto and gestor.INSTALADO.comando in texto, "dice cómo actualizarla", texto)
    e.verificar(not a.b_instalar.get_visible() and a.b_copiar.get_visible(), "no ofrece instalarla: da el comando")
    a.barra.response(4)
    copiado = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text()
    e.verificar(copiado == gestor.INSTALADO.comando, "el botón copia el comando", copiado)

    e.seccion("Después de correrlo")
    en_disco[0] = "99.0.0"
    e.esperar(lambda: a.b_reiniciar.get_visible(), "apenas apt la cambia, ofrece reiniciar", 10)
    e.verificar(not a.b_copiar.get_visible() and "quedó instalada" in a.texto.get_text(), "y ya no da el comando")

    e.seccion("Con Snap")
    gestor.INSTALADO = gestor.GESTORES["snap"]
    a.barra.hide()
    a.buscar()
    e.bombear(0.5)
    e.verificar(not a.barra.get_visible() and not a.buscando, "no busca ni avisa: se actualiza sola")


sys.exit(Escenario().correr(pasos))
