"""Comandos personalizados (como los de Terminator): el clic derecho en la terminal, ejecutarlos y editarlos."""

import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402

from zonda import comandos  # noqa: E402
from zonda.ui import panel as modulo_panel  # noqa: E402
from zonda.ui.comandos import ejecutar  # noqa: E402
from zonda.ui.gtk import Gtk, Vte  # noqa: E402


def con(argumentos):
    """Los procesos cuya línea de comando (con sus \\0) contiene esos bytes."""
    pids = []
    for entrada in filter(str.isdigit, os.listdir("/proc")):
        try:
            with open(f"/proc/{entrada}/cmdline", "rb") as f:
                if argumentos in f.read():
                    pids.append(int(entrada))
        except OSError:
            pass
    return pids


def texto(panel):
    return panel.term.get_text_format(Vte.Format.TEXT) or ""


def etiquetas(menu):
    return [i.get_label() if not isinstance(i, Gtk.SeparatorMenuItem) else "—" for i in menu.get_children()]


def submenu(menu, etiqueta):
    return next(i for i in menu.get_children() if i.get_label() == etiqueta).get_submenu()


def pasos(e):
    app = e.app
    p = app.proyectos[0]
    app.lista.select_row(p.fila)
    e.esperar(lambda: p.paneles and p.paneles[0].pid, "abre la terminal del proyecto")
    terminal = p.paneles[0]
    e.bombear(1)

    e.seccion("El clic derecho")
    menu = terminal.menu_contextual()
    arriba = ["Copiar   (Ctrl+Shift+C)", "Pegar   (Ctrl+Shift+V)", "—", "Comandos"]
    e.verificar(etiquetas(menu)[:4] == arriba, "copiar, pegar y comandos", etiquetas(menu))
    e.verificar(not menu.get_children()[0].get_sensitive(), "copiar está apagado si no hay nada seleccionado")
    cmds = submenu(menu, "Comandos")
    esperado = ["saludo", "deploy", "con/barra", "—", "Editar comandos…"]
    e.verificar(etiquetas(cmds) == esperado, "trae los de Terminator, con sus carpetas", etiquetas(cmds))
    e.verificar(etiquetas(submenu(cmds, "deploy")) == ["estado", "pull"], "el submenú deploy, en el orden de Terminator")
    e.verificar(comandos.ARCHIVO.exists(), "quedan guardados como tuyos (comandos.json)")

    boton = next(b for b in p.botones_barra if b._tema[0] == "Comando…")
    e.verificar(boton._tema[2] == "media-playback-start-symbolic", "el botón Comando lleva el ícono de correr", boton._tema)

    e.seccion("Ejecutar")
    next(i for i in cmds.get_children() if i.get_label() == "saludo").activate()
    e.esperar(lambda: texto(terminal).count("hola-desde-zonda") >= 2, "se escribe en la terminal, con Enter, y corre")
    antes = len(p.paneles)
    comando = p.agregar_panel("sleep 300", "h", junto_a=terminal)
    e.esperar(lambda: comando.pid, "arranca un panel con un comando")
    nueva = ejecutar(comando, comandos.nuevo("saludo", "echo hola-desde-zonda"))
    abajo = len(p.paneles) == antes + 2 and nueva.tipo == "terminal"
    e.verificar(abajo, "en un panel que no es terminal, abre una terminal abajo")
    e.esperar(lambda: "hola-desde-zonda" in texto(nueva), "y lo corre ahí")

    e.seccion("Editar")
    v = app.editar_comandos()
    e.verificar(len(v.modelo) == 5, "el editor muestra los cinco", len(v.modelo))
    v._alternar(None, "0")
    v.vista.get_selection().select_path("4")
    v._mover("principio")
    e.verificar([f[1] for f in v.modelo][:2] == ["con/barra", "saludo"], "sube al principio")
    v.d.response(Gtk.ResponseType.CANCEL)
    e.verificar(comandos.cargar()[0]["nombre"] == "saludo", "con «Cancelar» no cambia nada")
    v = app.editar_comandos()
    v._alternar(None, "0")
    v.vista.get_selection().select_path("4")
    v._mover("principio")
    v.d.response(Gtk.ResponseType.OK)
    guardados = comandos.cargar()
    orden = [c["nombre"] for c in guardados][:2] == ["con/barra", "saludo"]
    e.verificar(orden and not guardados[1]["activo"], "con «Aceptar» se guarda")
    menu = terminal.menu_contextual()  # que no se libere mientras se mira su submenú
    cmds = submenu(menu, "Comandos")
    e.verificar(
        etiquetas(cmds)[:3] == ["con/barra", "deploy", "—"], "el menú cambia al momento (saludo, apagado)", etiquetas(cmds)
    )

    e.seccion("El menú ⋮ del panel")
    terminal.boton_mas.set_active(True)  # al abrirse arma el submenú con lo que haya en ese momento
    e.bombear(0.3)
    sub = terminal.item_comandos.get_submenu()
    e.verificar(sub is not None and "con/barra" in etiquetas(sub), "también tiene «Comandos»")
    terminal.boton_mas.set_active(False)

    e.seccion("Al cerrar un panel, la caché de claves de git sigue (como en cualquier terminal)")
    socket = os.path.join(os.environ["ZONDA_DIR"], "cache-git", "socket")
    os.makedirs(os.path.dirname(socket), mode=0o700)
    clave = "protocol=https\\nhost=ejemplo.test\\nusername=prueba\\npassword=falsa\\n\\n"  # de mentira
    panel = p.agregar_panel(
        f"sleep 601 & printf '{clave}' | git credential-cache --socket {socket} --timeout 120 store; sleep 602", "h"
    )
    demonio = f"credential-cache--daemon\0{socket}\0".encode()
    e.esperar(lambda: con(demonio) and con(b"sleep\x00601\x00"), "en el panel corren la caché de git y otro programa")
    p.cerrar_panel(panel)
    e.esperar(lambda: not con(b"sleep\x00601\x00"), "al cerrar el panel, lo demás se cierra")
    e.bombear(0.5)
    e.verificar(con(demonio), "la caché de claves sigue viva: git no te la vuelve a pedir")
    subprocess.run(["git", "credential-cache", "--socket", socket, "exit"], check=False)

    e.seccion("Si no se pueden ver los procesos de un panel (un sistema sin /proc), igual se cierra: no queda un fantasma")
    original = modulo_panel.procesos_de_sesion

    def sin_proc(_sid):
        raise FileNotFoundError(2, "No such file or directory", "/proc")

    modulo_panel.procesos_de_sesion = sin_proc
    try:
        panel = p.agregar_panel("sleep 603", "h")
        e.esperar(lambda: panel.pid and con(b"sleep\x00603\x00"), "el panel arranca")
        caja = panel.caja
        p.cerrar_panel(panel)
        e.bombear(0.3)
        e.verificar(panel not in p.paneles, "el proyecto ya no lo tiene")
        e.verificar(caja.get_parent() is None, "y la terminal ya no está en la ventana")
        e.esperar(lambda: not con(b"sleep\x00603\x00"), "lo que corría en él se cierra (al menos su shell)")
    finally:
        modulo_panel.procesos_de_sesion = original


sys.exit(Escenario().correr(pasos))
