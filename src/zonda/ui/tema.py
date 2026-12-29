"""Temas Rústico y Brisa: CSS, botones con ícono y estilos propios de cada widget."""

import logging
import os
import re

from zonda.colores import TEMA, tono, tono_css
from zonda.config import HOME
from zonda.plataforma import BOTONES_VENTANA, ES_MAC, FUENTE_MAC, redibujar_a_escala
from zonda.ui.gtk import Gio, GLib, GObject, Gtk

log = logging.getLogger(__name__)

# Lo que viaja al arrastrar una fila de la lista de proyectos (solo dentro de la app)
OBJETIVO_ARRASTRE = Gtk.TargetEntry.new("ZONDA_FILA", Gtk.TargetFlags.SAME_APP, 0)

CSS = b"""
.barra-proyecto { padding: 4px 8px; border-bottom: 1px solid alpha(@theme_fg_color, 0.08); }
.barra-proyecto button { padding: 2px 8px; }
.panel { border: 1px solid alpha(@theme_fg_color, 0.06); }
.panel.activo { border-color: alpha(@theme_selected_bg_color, 0.9); }
.cabecera-panel { padding: 1px 4px 1px 8px; background: alpha(@theme_fg_color, 0.05); }
.cabecera-panel label { font-size: smaller; }
.panel.activo .cabecera-panel { background: alpha(@theme_selected_bg_color, 0.25); }
.fila-proyecto { padding: 8px 10px; }
.fila-tarea { padding: 5px 10px 5px 26px; }
.fila-proyecto .ruta { font-size: smaller; opacity: 0.55; }
.fila-proyecto.arrastrando { opacity: 0.4; }
.fila-proyecto.soltar-antes { box-shadow: inset 0 3px 0 0 @theme_selected_bg_color; }
.fila-proyecto.soltar-despues { box-shadow: inset 0 -3px 0 0 @theme_selected_bg_color; }
.fila-proyecto.soltar-antes:selected { box-shadow: inset 0 3px 0 0 @theme_selected_fg_color; }
.fila-proyecto.soltar-despues:selected { box-shadow: inset 0 -3px 0 0 @theme_selected_fg_color; }
.agregar-proyecto { margin: 4px 6px; padding: 6px 10px; opacity: 0.7; }
.agregar-proyecto:hover { opacity: 1; }
.barra-sesiones { padding: 6px; border-top: 1px solid alpha(@theme_fg_color, 0.08); }
.boton-sesion { padding: 6px 8px; }
.tarjeta-sesion { padding: 7px 10px; border-radius: 10px; background: alpha(@theme_fg_color, 0.06);
                  border: 1px solid alpha(@theme_fg_color, 0.08); }
.boton-sesion:hover, .tarjeta-sesion:hover, .fila-sesion:hover { background: alpha(@theme_fg_color, 0.1); }
.fila-sesion { padding: 5px 8px; }
.nombre-sesion { font-weight: 600; }
.cantidad-sesion { font-size: smaller; }
.fila-proyecto.cerrado .nombre { opacity: 0.45; }
.info-git { font-size: smaller; opacity: 0.75; }
.estado { font-size: smaller; }
.estado-atencion { color: #ffa348; }
.estado-listo { color: #57e389; }
.estado-trabajando { color: #62a0ea; }
.estado-actividad { opacity: 0.6; }
.vacio { opacity: 0.7; }
.zona-comentarios { border-top: 1px solid alpha(@theme_fg_color, 0.12); background: alpha(#f9e2af, 0.06); }
.archivo-diff { padding: 4px 8px; }
.archivo-diff .dir { opacity: 0.5; font-size: smaller; }
.diff textview text { background: #16161c; }
.punto-color { padding: 0 3px; min-height: 0; min-width: 0; }
.punto-color label { font-size: 1.15em; }
.cabecera-panel button { padding: 0 2px; min-height: 0; min-width: 0; }
.barra-busqueda { padding: 3px 6px; background: alpha(@theme_fg_color, 0.06); border-bottom: 1px solid alpha(@theme_fg_color, 0.1); }
.barra-busqueda button { padding: 2px 6px; min-height: 0; }
.zona-commit { border-top: 1px solid alpha(@theme_fg_color, 0.12); }
.zona-commit button { padding: 2px 8px; }
.lateral-notas { border-right: 1px solid alpha(@theme_fg_color, 0.08); }
.aviso-conflicto { background: alpha(#e5534b, 0.15); border-bottom: 1px solid alpha(#e5534b, 0.4); padding: 6px 10px; }
.bloque-conflicto button { padding: 1px 10px; min-height: 0; }
.notas { background: #1b1b22; }
.visor { border-left: 1px solid alpha(@theme_fg_color, 0.1); }
.visor .cabecera-panel { padding: 3px 6px 3px 10px; }
.visor textview.numeros text { color: alpha(@theme_fg_color, 0.45); }
/* La tira de arriba, con pestanas: la elegida, del color de lo de abajo y unida a el, con una raya arriba */
.tira-proyectos { padding: 6px 8px 0 8px; background: mix(@theme_bg_color, @theme_fg_color, 0.07); }
.tira-proyectos .ficha { padding: 7px 14px 8px 9px; margin: 0 1px; border: none; border-radius: 7px 7px 0 0;
                         transition: none; }
.tira-proyectos .ficha:hover { background: alpha(@theme_fg_color, 0.05); }
.tira-proyectos .ficha .nombre { font-weight: normal; opacity: 0.75; }
.tira-proyectos .ficha.elegido { background: @theme_bg_color; box-shadow: inset 0 2px @theme_selected_bg_color; }
.tira-proyectos .ficha.elegido .nombre { font-weight: bold; opacity: 1; }
.tira-proyectos .marca-notas { opacity: 0.5; }
.tira-proyectos .agregar-proyecto { margin: 0 6px 4px 6px; padding: 3px 8px; border-radius: 6px; opacity: 0.55; }
.tira-proyectos .agregar-proyecto:hover { opacity: 1; }
.barra-iconos { padding: 6px 4px 8px 4px; border-right: 1px solid alpha(@theme_fg_color, 0.08); }
.barra-iconos button { min-width: 36px; min-height: 36px; padding: 0; margin: 1px 0; border-radius: 0; }
.barra-iconos button.activo { background: alpha(@theme_selected_bg_color, 0.2); box-shadow: inset 2px 0 0 @theme_selected_bg_color; }
.barra-iconos button.accion { color: @theme_selected_bg_color; }
.barra-iconos .glifo { font-size: 15px; }
.barra-iconos .rotulo { font-size: 8px; opacity: 0.75; }
.barra-iconos .linea { background: alpha(@theme_fg_color, 0.1); min-height: 1px; margin: 6px 8px; }
.barra-iconos button.sesion-icono { border-radius: 99px; min-width: 34px; min-height: 34px; margin: 2px 1px; }
.barra-iconos button.sesion-icono.actual { box-shadow: inset 0 0 0 2px @theme_selected_bg_color; }
.barra-iconos .insignia { min-width: 9px; min-height: 9px; border-radius: 99px; background: #57e389; }
.barra-iconos .insignia.permiso { background: #ffa348; }
/* Ajustes (ui/ajustes.py): con los colores del tema de GTK; Brisa le pone los suyos mas abajo */
.ajustes .costado { border-right: 1px solid alpha(currentColor, 0.12); }
.ajustes .costado list { background: transparent; }
.ajustes .costado row { padding: 7px 10px; margin: 1px 8px; border-radius: 8px; }
.ajustes .costado row label { font-size: 13.5px; }
.ajustes .costado entry { margin: 10px 8px 8px 8px; }
.ajustes .titulo-pagina { font-size: 22px; font-weight: 800; margin: 4px 0 2px 0; }
.ajustes .bajada-pagina { opacity: 0.6; margin-bottom: 6px; }
.ajustes .grupo-ajuste { font-weight: 700; font-size: 13px; opacity: 0.85; margin: 18px 2px 4px 2px; }
.ajustes .nota-grupo { opacity: 0.6; font-size: 12px; margin: 0 2px 8px 2px; }
.ajustes list.lista-ajustes { border: 1px solid alpha(currentColor, 0.13); border-radius: 10px; }
.ajustes list.lista-ajustes row { padding: 11px 14px; border-bottom: 1px solid alpha(currentColor, 0.08); }
.ajustes list.lista-ajustes row:last-child { border-bottom: none; }
.ajustes .titulo-ajuste { font-size: 13.5px; }
.ajustes .sub-ajuste { font-size: 12px; opacity: 0.62; }
.ajustes .comando, .ajustes .teclas { font-family: monospace; font-size: 12px; }
.ajustes .teclas { opacity: 0.75; }
.ajustes .tarjeta { padding: 6px; border-radius: 10px; border: 2px solid alpha(currentColor, 0.1); }
.ajustes .tarjeta:checked { border-color: @theme_selected_bg_color; background: alpha(@theme_selected_bg_color, 0.1); }
.ajustes .tarjeta label { font-size: 12.5px; margin-top: 4px; }
.ajustes .marca { color: @theme_selected_bg_color; font-weight: 900; }
.ajustes .glifo-agente { font-size: 17px; min-width: 26px; }
.ajustes .estado-ok { color: #2ec27e; font-size: 12px; }
.ajustes .agregar { padding: 9px; color: @theme_selected_bg_color; }
.error-ajuste { color: #e5534b; }
"""


ETIQUETAS_COLOR = []  # (buffer, nombre, colores en oscuro): al cambiar de modo se vuelven a pintar


def etiqueta_color(buf, nombre, **props):
    """buf.create_tag con colores que siguen el modo claro/oscuro."""
    colores = {k: v for k, v in props.items() if k in ("foreground", "background", "paragraph_background")}
    ETIQUETAS_COLOR.append((buf, nombre, colores))
    return buf.create_tag(nombre, **{**props, **{k: tono(v) for k, v in colores.items()}})


def recolorear_etiquetas():
    for buf, nombre, colores in ETIQUETAS_COLOR:
        tag = buf.get_tag_table().lookup(nombre)
        if tag:
            for clave, valor in colores.items():
                tag.set_property(clave, tono(valor))


TEMA_GTK = {}  # el tema de GTK de tu escritorio, para volver a él en modo oscuro


def existe_tema_gtk(nombre):
    if nombre in ("Adwaita", "HighContrast"):
        return True
    datos = [str(HOME / ".themes"), str(HOME / ".local/share/themes")] + [
        os.path.join(d, "themes") for d in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    ]
    return any(os.path.isdir(os.path.join(d, nombre, "gtk-3.0")) for d in datos)


def acomodar_botones():
    """Cerrar, minimizar y maximizar, del lado de cada sistema. Vale para todas las ventanas, también las que se abran
    después: ninguna tiene que fijar los suyos."""
    if BOTONES_VENTANA:
        Gtk.Settings.get_default().set_property("gtk-decoration-layout", BOTONES_VENTANA)


def seguir_la_pantalla():
    """En Mac, la letra nítida al pasar una ventana a una pantalla de otra resolución (ver redibujar_a_escala). También
    vale para todas: se enganchan solas al mostrarse."""
    if ES_MAC:
        GObject.add_emission_hook(Gtk.Window, "map-event", _al_mostrar_ventana)


def _al_mostrar_ventana(ventana, *_):
    if isinstance(ventana, Gtk.Window) and not hasattr(ventana, "sigue_la_pantalla"):
        ventana.sigue_la_pantalla = ventana.connect("notify::scale-factor", lambda w, _p: GLib.idle_add(_redibujar, w))
        GLib.idle_add(_redibujar, ventana)  # por si cambió de pantalla antes de este aviso, apenas se abrió
    return True  # sigue enganchado para las próximas


def _redibujar(ventana):
    if ventana.get_window():
        redibujar_a_escala(ventana.get_window())
        ventana.queue_draw()  # la imagen nueva está vacía: se dibuja entera
    return False


def poner_variante_gtk(claro):
    """El tema de GTK en su versión clara u oscura: Yaru-blue-dark ↔ Yaru-blue (si no existe, Adwaita)."""
    ajustes = Gtk.Settings.get_default()
    original = TEMA_GTK.setdefault("sistema", ajustes.get_property("gtk-theme-name") or "Adwaita")
    if claro:
        base = original[:-5] if original.lower().endswith("-dark") else original
        nombre = base if existe_tema_gtk(base) else "Adwaita"
    else:
        nombre = original
    if ajustes.get_property("gtk-theme-name") != nombre:
        ajustes.set_property("gtk-theme-name", nombre)
    ajustes.set_property("gtk-application-prefer-dark-theme", not claro)


CSS_BRISA = b"""
window.brisa { background-color: #121218; color: #e7e5f0; }
window.brisa label, window.brisa button, window.brisa entry, window.brisa menuitem { font-family: "Ubuntu Sans", "Noto Sans", "Cantarell", sans-serif; }
window.brisa headerbar { background: #121218; background-image: none; border: none; box-shadow: none; min-height: 46px; padding: 0 10px; }
window.brisa headerbar .title { font-weight: 700; }
window.brisa headerbar .subtitle { color: #8f8ba0; }
window.brisa button { background: transparent; background-image: none; border: none; box-shadow: none; text-shadow: none;
                      -gtk-icon-shadow: none; border-radius: 0; padding: 5px 10px; color: #d9d6e6; }
window.brisa button:hover { background: alpha(#a78bfa, 0.13); }
window.brisa button:active, window.brisa button:checked { background: alpha(#a78bfa, 0.25); color: #e6dcff; }
window.brisa button:disabled { color: alpha(#d9d6e6, 0.35); background: transparent; }
window.brisa button.solo-icono { padding: 6px 8px; }
window.brisa button.tarjeta-sesion { background: alpha(#a78bfa, 0.08); border: 1px solid alpha(#a78bfa, 0.18); border-radius: 10px; }
window.brisa button.tarjeta-sesion:hover { background: alpha(#a78bfa, 0.16); }
window.brisa button.solo-icono label { font-size: 1.15em; }
window.brisa button.suggested-action { background: #a78bfa; color: #19142b; border-radius: 0; padding: 5px 14px; font-weight: 700; }
window.brisa button.suggested-action:hover { background: #baa4fc; }
window.brisa button.suggested-action:disabled { background: alpha(#a78bfa, 0.3); color: alpha(#19142b, 0.6); }
window.brisa button.destructive-action { background: alpha(#f38ba8, 0.16); color: #f5a3b9; border-radius: 0; }
window.brisa .linked > button { border-radius: 0; background: #1f1f29; }
window.brisa .linked > button:first-child { border-radius: 0; }
window.brisa .linked > button:last-child { border-radius: 0; }
window.brisa .linked > button:only-child { border-radius: 0; }
window.brisa .linked > button:hover { background: #2a2836; }
window.brisa .linked > button:checked { background: alpha(#a78bfa, 0.3); color: #ece4ff; }
window.brisa .linked > button.suggested-action { background: #a78bfa; color: #19142b; }
window.brisa .linked > button.suggested-action:hover { background: #baa4fc; }
window.brisa .linked > button.suggested-action:disabled { background: alpha(#a78bfa, 0.22); color: alpha(#e7e5f0, 0.45); }
window.brisa list { background: #17171e; }
window.brisa .zona-commit textview text { background: #1f1f29; color: #e7e5f0; }
window.brisa stackswitcher > button { padding: 5px 12px; }
window.brisa entry { background: #1f1f29; background-image: none; border: 1px solid #2b2b37; border-radius: 0; box-shadow: none;
                     color: #e7e5f0; padding: 4px 10px; min-height: 30px; }
window.brisa entry:focus { border-color: #a78bfa; box-shadow: 0 0 0 1px alpha(#a78bfa, 0.35); }
window.brisa .barra-lateral, window.brisa .barra-lateral list { background: #17171e; }
window.brisa .barra-lateral list row { margin: 2px 8px; border-radius: 0; }
window.brisa .barra-lateral list row:first-child { margin-top: 8px; }
window.brisa .fila-proyecto { padding: 8px 10px; border: none; }
window.brisa .fila-proyecto.fila-tarea { padding: 5px 10px 5px 26px; }
window.brisa list row:hover { background: alpha(#ffffff, 0.045); }
window.brisa list row:selected { background: alpha(#a78bfa, 0.2); color: #e7e5f0; }
window.brisa list row:selected .nombre { color: #e2d7ff; }
window.brisa .fila-proyecto .ruta { opacity: 0.5; }
window.brisa .fila-proyecto.soltar-antes { box-shadow: inset 0 3px 0 0 #a78bfa; }
window.brisa .fila-proyecto.soltar-despues { box-shadow: inset 0 -3px 0 0 #a78bfa; }
window.brisa paned > separator { background: #121218; background-image: none; border: none; min-width: 6px; min-height: 6px; }
window.brisa .panel { border: 1px solid #262631; border-radius: 0; margin: 2px; padding: 0 3px 6px 3px; background: #15151c; }
window.brisa .panel.activo { border-color: alpha(#a78bfa, 0.75); }
window.brisa .cabecera-panel { background: #1b1b24; border-radius: 0; margin: 0 -3px 0 -3px; padding: 3px 6px 3px 12px; }
window.brisa .panel.activo .cabecera-panel { background: alpha(#a78bfa, 0.15); }
window.brisa .barra-proyecto { background: #121218; border: none; padding: 8px 10px 6px 10px; }
window.brisa .info-git { color: #9894ab; opacity: 1; }
window.brisa .estado-trabajando { color: #a78bfa; }
window.brisa .zona-commit { background: #17171e; border: none; border-radius: 0; margin: 6px; }
window.brisa .zona-comentarios { background: alpha(#f9e2af, 0.05); border: none; }
window.brisa .barra-busqueda { background: #1b1b24; border: none; }
window.brisa treeview.view { background: #17171e; color: #dcd9e8; }
window.brisa treeview.view:selected { background: alpha(#a78bfa, 0.24); color: #f2edff; }
window.brisa .lateral-notas { background: #17171e; border: none; }
window.brisa .notas { background: #15151c; }
window.brisa .visor { border: 1px solid #262631; margin: 2px; background: #15151c; }
window.brisa scrollbar { background: transparent; border: none; }
window.brisa scrollbar slider { background: alpha(#ffffff, 0.16); border: none; border-radius: 0; min-width: 6px; min-height: 6px; }
window.brisa scrollbar slider:hover { background: alpha(#ffffff, 0.3); }
window.brisa separator { background: alpha(#ffffff, 0.06); }
window.brisa infobar, window.brisa infobar > revealer > box { background: #1f1f29; background-image: none; border: none;
                      border-bottom: 1px solid alpha(#a78bfa, 0.45); box-shadow: none; }
window.brisa infobar .texto-aviso { color: #e7e5f0; }
window.brisa infobar button label { color: #d9d6e6; }
window.brisa infobar button.suggested-action label { color: #19142b; }
window.brisa .tira-proyectos { background: #0d0d12; border: none; padding: 7px 10px 0 10px; }
window.brisa .tira-proyectos .ficha { padding: 8px 16px 9px 10px; margin: 0 1px; border-radius: 8px 8px 0 0; background: transparent;
                                      box-shadow: none; }
window.brisa .tira-proyectos .ficha:hover { background: alpha(#ffffff, 0.035); }
window.brisa .tira-proyectos .ficha .nombre { color: #9894ab; opacity: 1; }
window.brisa .tira-proyectos .ficha.elegido { background: #121218; box-shadow: inset 0 2px #a78bfa; }
window.brisa .tira-proyectos .ficha.elegido .nombre { color: #e7e5f0; }
window.brisa .tira-proyectos .agregar-proyecto { margin: 0 6px 5px 6px; padding: 4px 8px; border-radius: 6px; color: #9894ab; }
window.brisa .tira-proyectos .agregar-proyecto:hover { background: alpha(#ffffff, 0.06); color: #e7e5f0; }
window.brisa .barra-iconos { background: #121218; border-right: 1px solid #262631; padding: 8px 7px 12px 7px; }
window.brisa .barra-iconos button { min-width: 38px; min-height: 38px; padding: 0; margin: 2px 0; color: #9894ab; }
window.brisa .barra-iconos button:hover { background: alpha(#ffffff, 0.06); color: #e7e5f0; }
window.brisa .barra-iconos button.activo { background: alpha(#a78bfa, 0.16); color: #e2d7ff; box-shadow: inset 2px 0 0 #a78bfa; }
window.brisa .barra-iconos button.accion { color: #a78bfa; }
window.brisa .barra-iconos button.accion:hover { background: alpha(#a78bfa, 0.16); color: #baa4fc; }
window.brisa .barra-iconos .rotulo { color: #9894ab; opacity: 1; }
window.brisa .barra-iconos .linea { background: #262631; margin: 8px 8px; }
window.brisa .barra-iconos button.sesion-icono { border-radius: 99px; min-width: 34px; min-height: 34px; margin: 2px; }
window.brisa .barra-iconos button.sesion-icono.actual { box-shadow: inset 0 0 0 2px #a78bfa; }
window.brisa .barra-iconos .insignia { box-shadow: 0 0 0 2px #121218; }
popover.background { background: #1e1e27; border: 1px solid #30303c; border-radius: 0; box-shadow: 0 6px 20px alpha(black, 0.45); }
popover.background button { border-radius: 0; }
menu, .menu, .context-menu { background: #1e1e27; padding: 6px; border-radius: 0; border: 1px solid #30303c; }
menuitem { padding: 6px 12px; border-radius: 0; color: #e7e5f0; }
menuitem:hover { background: alpha(#a78bfa, 0.2); }
menuitem:disabled, menuitem:disabled label { color: alpha(#e7e5f0, 0.38); }
tooltip.background { background: #2a2a36; border-radius: 0; border: none; }
tooltip label { color: #ece9f5; }
messagedialog.background, dialog.background { background: #1b1b23; }
messagedialog button, dialog button, dialog entry, dialog combobox button { border-radius: 0; }
messagedialog button.suggested-action, dialog button.suggested-action { background: #a78bfa; background-image: none; color: #19142b; border: none; }
window.brisa.ajustes { background: #121218; }
window.brisa.ajustes .costado { background: #101016; border-right: 1px solid #262631; }
window.brisa.ajustes .costado row:selected { background: alpha(#a78bfa, 0.2); color: #e2d7ff; }
window.brisa.ajustes .costado row:hover:not(:selected) { background: alpha(#ffffff, 0.04); }
window.brisa.ajustes .costado entry { background: #17171e; border: 1px solid #262631; border-radius: 8px; color: #e7e5f0; box-shadow: none; }
window.brisa.ajustes list.lista-ajustes { background: #17171e; border: 1px solid #262631; }
window.brisa.ajustes list.lista-ajustes row { border-bottom: 1px solid #1f1f29; background: transparent; }
window.brisa.ajustes button.tarjeta { background: #17171e; border: 2px solid #262631; border-radius: 10px; padding: 6px; }
window.brisa.ajustes button.tarjeta:hover { border-color: #30303c; }
window.brisa.ajustes button.tarjeta:checked { border-color: #a78bfa; background: alpha(#a78bfa, 0.1); color: #e7e5f0; }
window.brisa.ajustes .marca, window.brisa.ajustes .agregar { color: #a78bfa; }
window.brisa.ajustes switch { background: #30303c; border: none; border-radius: 99px; min-height: 22px; }
window.brisa.ajustes switch:checked { background: #a78bfa; }
window.brisa.ajustes switch slider { background: #e7e5f0; border: none; border-radius: 99px; min-width: 20px; min-height: 20px; margin: 2px; box-shadow: none; }
window.brisa.ajustes .linked button { background: #17171e; border: 1px solid #262631; padding: 6px 16px; border-radius: 0; }
window.brisa.ajustes .linked button:first-child { border-radius: 8px 0 0 8px; }
window.brisa.ajustes .linked button:last-child { border-radius: 0 8px 8px 0; }
window.brisa.ajustes .linked button:checked { background: alpha(#a78bfa, 0.25); border-color: #a78bfa; color: #e2d7ff; }
window.brisa.ajustes button.boton-ajuste { background: #1f1f29; border: 1px solid #30303c; padding: 5px 14px; border-radius: 7px; }
window.brisa.ajustes button.boton-ajuste:hover { background: #262631; }
window.brisa.ajustes button.icono-ajuste { padding: 5px; border-radius: 7px; color: #9894ab; }
window.brisa.ajustes radio { background: #1f1f29; background-image: none; border: 1px solid #30303c; color: transparent; min-width: 16px; min-height: 16px; }
window.brisa.ajustes radio:checked { background: #a78bfa; border-color: #a78bfa; color: #19142b; }
"""
BOTONES_TEMA = []  # botones que en Brisa muestran un ícono en vez de su texto


def iniciales(nombre):
    partes = [p for p in re.split(r"[-_ .]+", nombre) if p]
    return (partes[0][0] + partes[1][0]).upper() if len(partes) > 1 else nombre[:2].upper()


def tematizar(boton, icono=None, glifo=None, solo_compacto=False):
    """En Brisa el botón muestra solo un ícono (o un símbolo) y su texto pasa al tooltip; en Rústico, como siempre.
    Si la barra no entra, también en Rústico pasa a ícono. solo_compacto: en Brisa conserva su texto (botón principal)."""
    boton._solo_compacto = solo_compacto
    imagen = boton.get_image() if hasattr(boton, "get_image") else None
    icono_rustico = None
    if isinstance(imagen, Gtk.Image) and imagen.get_storage_type() == Gtk.ImageType.ICON_NAME:
        icono_rustico = imagen.get_icon_name()[0]
    boton._tema = (boton.get_label() or "", icono_rustico, icono, glifo)
    if not boton.get_tooltip_text():
        boton.set_tooltip_text(boton.get_label())
    BOTONES_TEMA.append(boton)
    boton.connect("destroy", lambda b: b in BOTONES_TEMA and BOTONES_TEMA.remove(b))
    vestir_boton(boton)
    return boton


def vestir_boton(b):
    texto, icono_rustico, icono, glifo = b._tema
    ctx = b.get_style_context()
    if (TEMA["actual"] == "brisa" and not getattr(b, "_solo_compacto", False)) or getattr(b, "_compacto", False):
        if hasattr(b, "set_image"):
            b.set_image(None)
        hijo = b.get_child()
        if hijo:
            b.remove(hijo)
        nuevo = Gtk.Label(label=glifo) if glifo else Gtk.Image.new_from_icon_name(icono, Gtk.IconSize.BUTTON)
        b.add(nuevo)
        nuevo.show()
        ctx.add_class("solo-icono")
    else:
        hijo = b.get_child()
        if hijo and not isinstance(hijo, Gtk.Label):
            b.remove(hijo)
        b.set_label(texto)
        if icono_rustico:
            b.set_image(Gtk.Image.new_from_icon_name(icono_rustico, Gtk.IconSize.BUTTON))
            b.set_always_show_image(True)
        if b.get_child():
            b.get_child().show_all()
        ctx.remove_class("solo-icono")


def fuente_monoespaciada():
    if ES_MAC:
        return FUENTE_MAC
    try:
        if Gio.SettingsSchemaSource.get_default().lookup("org.gnome.desktop.interface", True):
            return Gio.Settings.new("org.gnome.desktop.interface").get_string("monospace-font-name")
    except (GLib.Error, TypeError):
        log.debug("no pude leer la fuente monoespaciada del escritorio", exc_info=True)
    return "Monospace 11"


def pintar(widget, css, prioridad=1):
    """Le da a un widget su propio estilo (por ejemplo, el color de su proyecto). css=None lo quita. Con prioridad=2 le
    gana también al CSS de Brisa y de los temas retro, que van con prioridad 1."""
    ctx = widget.get_style_context()
    anterior = getattr(widget, "_estilo_propio", None)
    if anterior:
        ctx.remove_provider(anterior)
    widget._estilo_propio = None
    if css:
        estilo = Gtk.CssProvider()
        estilo.load_from_data(tono_css(css).encode())
        ctx.add_provider(estilo, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + prioridad)
        widget._estilo_propio = estilo
