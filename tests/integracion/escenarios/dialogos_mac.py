"""Elegir una carpeta o una imagen en un Mac: en toda la app se abre el diálogo del Finder, parado donde corresponde.
Se mira y se cancela por dentro de AppKit: no hace falta tocar nada. Aceptar no se puede desde afuera (macOS dibuja el
diálogo en otro proceso), así que lo que pasa al elegir se prueba con una respuesta puesta a mano."""

import ctypes
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402
from teclado_mac import app, mandar  # noqa: E402

from zonda.ui import ajustes, notas  # noqa: E402
from zonda.ui.gtk import GLib, Gtk  # noqa: E402
from zonda.ui.sesiones import ElegirApariencia  # noqa: E402

VAULT, OTRA = sys.argv[1], sys.argv[2]


def texto(cadena):
    return (mandar(cadena, "UTF8String", ctypes.c_char_p) or b"").decode() if cadena else ""


def del_finder():
    """El diálogo del Finder que está a la vista, o None."""
    ventanas = mandar(app(), "windows")
    for i in range(mandar(ventanas, "count", ctypes.c_ulong)):
        v = mandar(ventanas, "objectAtIndex:", ctypes.c_void_p, ctypes.c_ulong(i))
        if "OpenPanel" in texto(mandar(v, "className")) and mandar(v, "isVisible", ctypes.c_bool):
            return v
    return None


def pasos(e):
    def abrir(funcion):
        """Llama a la función, que se queda esperando al diálogo, cuenta qué se abrió y lo cancela."""
        visto = {"cual": "ninguno"}
        vueltas = iter(range(40))

        def mirar():
            for v in Gtk.Window.list_toplevels():
                if isinstance(v, Gtk.FileChooserDialog) and v.get_visible():
                    visto["cual"] = "gtk"
                    v.response(Gtk.ResponseType.CANCEL)
                    return False
            panel = del_finder()
            if not panel:
                return next(vueltas, None) is not None
            if visto["cual"] == "ninguno":
                visto["cual"] = "finder"
                visto["boton"] = texto(mandar(panel, "prompt"))
                visto["carpetas"] = mandar(panel, "canChooseDirectories", ctypes.c_bool)
                visto["ocultas"] = mandar(panel, "showsHiddenFiles", ctypes.c_bool)
                visto["donde"] = texto(mandar(mandar(panel, "directoryURL"), "path"))
                return True  # una vuelta más, para que termine de abrirse
            mandar(panel, "cancel:", None, ctypes.c_void_p(None))
            return False

        GLib.timeout_add(700, mirar)
        funcion()
        e.bombear(0.5)
        return visto

    def eligiendo(modulo, funcion):
        """Llama a la función como si en el diálogo eligieras OTRA."""
        original, modulo.elegir_carpeta = modulo.elegir_carpeta, lambda *_, **__: OTRA
        funcion()
        modulo.elegir_carpeta = original

    def misma(a, b):
        return os.path.realpath(a) == os.path.realpath(b)

    vault = e.app.notas
    e.seccion("La carpeta de notas")
    vault.poner_modo("completo")
    e.esperar(lambda: vault.boveda and not vault.escaneando, "lee el vault")
    visto = abrir(vault.elegir_vault)
    e.verificar(visto["cual"] == "finder", "se abre el del Finder", visto)
    e.verificar(visto.get("carpetas") and visto.get("boton") == "Usar esta carpeta", "deja elegir carpetas", visto)
    e.verificar(misma(visto.get("donde", ""), VAULT), "empieza en la carpeta que ya usas", visto)
    e.verificar(visto.get("ocultas") is False, "sin las ocultas", visto)
    e.verificar(misma(vault.boveda.raiz, VAULT), "si cancelas, no cambia nada", vault.boveda.raiz)
    eligiendo(notas, vault.elegir_vault)
    e.verificar(misma(vault.boveda.raiz, OTRA), "si eliges otra, el Vault pasa a esa", vault.boveda.raiz)

    e.seccion("La imagen de una sesión")
    apariencia = ElegirApariencia(e.app.win, "Trabajo", "#3584e4", None, Gtk.Label())
    visto = abrir(apariencia.elegir_imagen)
    e.verificar(visto["cual"] == "finder", "se abre el del Finder", visto)
    e.verificar(not visto.get("carpetas", True) and visto.get("boton") == "Elegir", "deja elegir archivos", visto)
    e.verificar(apariencia.imagen is None and not apariencia.cambio_imagen, "si cancelas, queda sin imagen")

    e.seccion("La carpeta de una cuenta")
    e.app.abrir_ajustes()
    e.esperar(lambda: e.app.ajustes and e.app.ajustes.win.get_mapped(), "abre Ajustes")
    cuenta = e.app.ajustes.editar_cuenta()
    e.bombear(0.5)
    sugerida = cuenta.carpeta.get_text()
    visto = abrir(cuenta._elegir_carpeta)
    e.verificar(visto["cual"] == "finder", "se abre el del Finder", visto)
    e.verificar(visto.get("carpetas") and visto.get("boton") == "Usar esta carpeta", "deja elegir carpetas", visto)
    e.verificar(visto.get("ocultas"), "con las ocultas a la vista", visto)
    e.verificar(misma(visto.get("donde", ""), os.path.expanduser("~")), "empieza en tu carpeta personal", visto)
    e.verificar(cuenta.carpeta.get_text() == sugerida, "si cancelas, queda la que estaba", cuenta.carpeta.get_text())
    eligiendo(ajustes, cuenta._elegir_carpeta)
    escrita = os.path.expanduser(cuenta.carpeta.get_text())
    e.verificar(misma(escrita, OTRA), "la elegida queda escrita", escrita)
    cuenta.d.response(Gtk.ResponseType.CANCEL)


sys.exit(Escenario().correr(pasos))
