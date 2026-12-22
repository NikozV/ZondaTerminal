"""Temas retro: Solaris (el escritorio CDE de las estaciones Sun), Fósforo y Ámbar (los monitores monocromos de las
terminales de los 80) y Turbo (el azul de los programas de DOS).

Los cuatro usan el mismo CSS con sus propios colores, en claro y en oscuro. Solaris va en relieve (botones que salen,
paneles que se hunden); los monocromos son planos, con letra de máquina y un leve brillo de fósforo; Turbo tiene
marcos dobles y botones verdes con sombra. Los botones conservan su texto, como en Rústico.
"""

from string import Template

SANS_CDE = '"Nimbus Sans", "Helvetica", "Liberation Sans", sans-serif'
MONO = '"DejaVu Sans Mono", "Liberation Mono", "Noto Mono", monospace'

CSS = Template("""
/* Tema $nombre ($modo) */
window.background, dialog.background, messagedialog.background, window.retro { background-color: $fondo; color: $texto; }
decoration, window.csd > decoration { border-radius: 0; }
label, button, entry, menuitem, treeview, tooltip { font-family: $fuente; }
.monospace, entry.monospace { font-family: monospace; }
label { text-shadow: $brillo; }
*:link, label:link { color: $acento; }

headerbar, headerbar.titlebar, .titlebar { background: $titulo; background-image: none; color: $titulo_texto;
  border-style: solid; border-width: 0 0 $bw 0; border-color: $sombra; border-radius: 0; box-shadow: none;
  min-height: 38px; padding: 0 6px; }
headerbar .title, headerbar .subtitle, headerbar > label { color: $titulo_texto; }
headerbar .title { font-weight: bold; }
headerbar .subtitle { opacity: 0.8; }
headerbar button { background: $titulo; color: $titulo_texto; border-color: $titulo_relieve; box-shadow: none; }
headerbar button:hover { background: $titulo_hover; color: $titulo_hover_texto; }
headerbar button:active, headerbar button:checked { background: $titulo_marcado; color: $titulo_marcado_texto;
  border-color: $titulo_hundido; }
headerbar button label { text-shadow: none; }
/* Los botones planos de la barra de título (Sesión, ☰, ☀) van con el color de la barra, no con el de los botones planos
   de la ventana: en Turbo claro quedaban negros sobre azul */
headerbar button.flat { color: $titulo_texto; }
headerbar .info-git { color: alpha($titulo_texto, 0.8); }

button { background: $boton; background-image: none; color: $boton_texto; border-style: solid; border-width: $bw;
  border-color: $relieve; border-radius: 0; box-shadow: $sombra_boton; text-shadow: none; -gtk-icon-shadow: none;
  outline-color: alpha($boton_texto, 0.6); outline-style: dotted; outline-offset: -4px; outline-width: 1px; }
button label { text-shadow: none; }
button:hover { background: $boton_hover; }
button:active, button:checked { background: $marcado; color: $marcado_texto; border-color: $hundido; box-shadow: none; }
button:disabled, button:disabled label { background: $boton; color: alpha($boton_texto, 0.45); box-shadow: none; }
button.flat, button.flat:disabled { background: transparent; color: $plano_texto; border-color: transparent; box-shadow: none; }
button.flat:disabled label { color: alpha($plano_texto, 0.45); }
button.flat:hover { background: $boton_hover; color: $boton_texto; border-color: $relieve; }
button.flat:active, button.flat:checked { background: $marcado; color: $marcado_texto; border-color: $hundido; }
button.suggested-action { background: $principal; color: $principal_texto; border-color: $principal_relieve; font-weight: bold; }
button.suggested-action:hover { background: $principal_hover; }
button.suggested-action label { color: $principal_texto; }
button.suggested-action:disabled, button.suggested-action:disabled label { background: $boton; color: alpha($boton_texto, 0.45);
  border-color: $relieve; }
button.destructive-action, button.destructive-action label { color: $peligro; }
.linked > button, .linked > button:first-child, .linked > button:last-child, .linked > button:only-child { border-radius: 0; }
stackswitcher > button { padding: 3px 12px; }

check, radio { background: $entrada; background-image: none; color: $entrada_texto; border-style: solid; border-width: $bw;
  border-color: $hundido; box-shadow: none; -gtk-icon-shadow: none; }
check { border-radius: 0; }
check:checked, radio:checked, check:indeterminate { background: $sel; color: $sel_texto; }
menuitem check, menuitem radio { background: transparent; border-color: $menu_texto; color: $menu_texto; }
menuitem:hover check, menuitem:hover radio { border-color: $menu_sel_texto; color: $menu_sel_texto; }

entry { background: $entrada; background-image: none; color: $entrada_texto; border-style: solid; border-width: $bw;
  border-color: $hundido; border-radius: 0; box-shadow: none; caret-color: $cursor; }
entry:focus { border-color: $foco; }
entry image { color: $tenue; }
entry selection, label selection, textview text selection, treeview.view selection { background: $sel; color: $sel_texto; }

list, .barra-lateral, .barra-lateral list, .barra-lateral viewport { background: $lista; color: $lista_texto; }
.barra-lateral { border-style: solid; border-width: $bw; border-color: $hundido; }
list row { color: $lista_texto; }
list row:hover { background: $fila_hover; }
list row:selected, list row:selected:hover, list row:selected:focus { background: $sel; color: $sel_texto; }
list row:selected label { color: $sel_texto; text-shadow: none; }
.fila-proyecto .ruta { opacity: 0.65; }
.fila-proyecto.soltar-antes { box-shadow: inset 0 3px 0 0 $acento; }
.fila-proyecto.soltar-despues { box-shadow: inset 0 -3px 0 0 $acento; }
.fila-proyecto.soltar-antes:selected { box-shadow: inset 0 3px 0 0 $sel_texto; }
.fila-proyecto.soltar-despues:selected { box-shadow: inset 0 -3px 0 0 $sel_texto; }
.agregar-proyecto { color: $lista_texto; }
treeview.view { background: $lista; color: $lista_texto; }
treeview.view:hover { background: $fila_hover; }
treeview.view:selected, treeview.view:selected:focus { background: $sel; color: $sel_texto; }
treeview.view header button { background: $boton; color: $boton_texto; border-color: $relieve; font-weight: bold; }

paned > separator { background: $fondo; background-image: none; border: none; min-width: 5px; min-height: 5px; }
.panel { background: $panel; border-style: $panel_estilo; border-width: $panel_ancho; border-color: $panel_borde;
  border-radius: 0; margin: 2px; padding: 0 2px 2px 2px; }
.panel.activo { border-color: $panel_activo_borde; }
.cabecera-panel { background: $cabecera; color: $cabecera_texto; border-radius: 0; margin: 0 -2px 2px -2px;
  padding: 2px 4px 2px 8px; }
.cabecera-panel label, .cabecera-panel button.flat { color: $cabecera_texto; }
.panel.activo .cabecera-panel { background: $activo; }
.panel.activo .cabecera-panel label, .panel.activo .cabecera-panel button.flat { color: $activo_texto; }
.panel.activo .cabecera-panel label { font-weight: bold; }
.cabecera-panel button.flat:hover, .panel.activo .cabecera-panel button.flat:hover { color: $boton_texto; }

.barra-proyecto { background: $fondo; border-style: solid; border-width: 0 0 $bw 0; border-color: $sombra; padding: 4px 8px; }
.info-git { color: $tenue; opacity: 1; }
.estado-trabajando { color: $acento; }
.barra-busqueda { background: $cabecera; border-style: solid; border-width: 0 0 $bw 0; border-color: $sombra; }
.zona-commit { background: $fondo; border-style: solid; border-width: $bw 0 0 0; border-color: $sombra; }
.zona-comentarios { background: $cabecera; border-style: solid; border-width: $bw 0 0 0; border-color: $sombra; }
.lateral-notas { background: $lista; border-style: solid; border-width: 0 $bw 0 0; border-color: $sombra; }
.notas { background: $terminal; }
textview text, .diff textview text { background-color: $terminal; color: $terminal_texto; }
textview border { background-color: $terminal; }

scrollbar { background: $canal; background-image: none; border: none; }
scrollbar slider { background: $deslizador; border-style: solid; border-width: $bw; border-color: $deslizador_relieve;
  border-radius: 0; min-width: 8px; min-height: 8px; }
scrollbar slider:hover { background: $deslizador_hover; }
scrollbar.overlay-indicator:not(.dragging):not(.hovering) { background: transparent; }
scrollbar.overlay-indicator:not(.dragging):not(.hovering) slider { min-width: 4px; min-height: 4px; border-width: 0; }
separator { background: $borde; min-width: 1px; min-height: 1px; }

menu, .menu, .context-menu { background: $menu; color: $menu_texto; border-style: solid; border-width: $bw;
  border-color: $menu_borde; border-radius: 0; padding: 2px; box-shadow: none; }
menuitem { color: $menu_texto; padding: 4px 12px; border-radius: 0; }
menuitem label { color: $menu_texto; }
menuitem:hover { background: $menu_sel; color: $menu_sel_texto; }
menuitem:hover label, menuitem:hover arrow { color: $menu_sel_texto; text-shadow: none; }
menuitem:disabled label { color: alpha($menu_texto, 0.45); }
menu separator { background: $borde; margin: 3px 4px; min-height: 1px; }
menuitem accelerator { color: alpha($menu_texto, 0.6); }
popover.background { background: $menu; color: $menu_texto; border-style: solid; border-width: $bw; border-color: $menu_borde;
  border-radius: 0; box-shadow: none; }
popover modelbutton:hover { background: $menu_sel; color: $menu_sel_texto; }
infobar, infobar > revealer > box { background: $aviso; background-image: none; color: $aviso_texto; border: none;
  border-bottom: $bw solid $sombra; box-shadow: none; }
infobar .texto-aviso, infobar button.close { color: $aviso_texto; text-shadow: none; }
infobar button label { color: $boton_texto; }  /* el tema de GTK pinta las etiquetas de la barra: se repite el color */
infobar button.suggested-action label { color: $principal_texto; }
tooltip.background, tooltip { background: $tooltip; border: 1px solid $tooltip_borde; border-radius: 0; box-shadow: none; }
tooltip label { color: $tooltip_texto; text-shadow: none; }
.tira-proyectos { background: mix($fondo, $texto, 0.1); border: none; padding: 4px 6px 0 6px; }
.tira-proyectos .ficha, .tira-proyectos .ficha:hover { border-width: 0; }
.tira-proyectos .ficha.elegido, .tira-proyectos .ficha.elegido:hover { background: $fondo; border-color: transparent;
  box-shadow: inset 0 2px $acento; }
.tira-proyectos .ficha.elegido .nombre { color: $texto; }
.barra-iconos { background: $fondo; border-style: solid; border-width: 0 $bw 0 0; border-color: $sombra; }
.barra-iconos button.activo, .barra-iconos button.activo:hover { background: $marcado; color: $marcado_texto;
  border-color: $hundido; box-shadow: none; }
.barra-iconos button.accion { color: $acento; }
.barra-iconos .linea { background: $borde; }
.barra-iconos button.sesion-icono.actual, .barra-iconos button.sesion-icono.actual:hover { border-color: $acento; }
""")


def relieve(luz, sombra):
    """Borde de algo que sobresale: luz arriba y a la izquierda, sombra abajo y a la derecha."""
    return f"{luz} {sombra} {sombra} {luz}"


def hundido(luz, sombra):
    return f"{sombra} {luz} {luz} {sombra}"


def _sombreado(color, luzf, sombraf):
    return relieve(f"shade({color}, {luzf})", f"shade({color}, {sombraf})"), hundido(
        f"shade({color}, {luzf})", f"shade({color}, {sombraf})"
    )


def _cde(**v):
    """Solaris: todo en relieve, con bordes de 2 px."""
    v.update(fuente=SANS_CDE, bw="2px", panel_ancho="2px")
    v["titulo_relieve"], v["titulo_hundido"] = _sombreado(v["titulo"], 1.35, 0.6)
    v["principal_relieve"] = _sombreado(v["principal"], 1.35, 0.6)[0]
    v["panel_borde"] = v["panel_activo_borde"] = relieve(v["luz"], v["sombra"])
    v["deslizador_relieve"] = relieve(v["luz"], v["sombra"])
    v.setdefault("titulo_hover", f"shade({v['titulo']}, 1.08)")
    v.setdefault("titulo_marcado", f"shade({v['titulo']}, 0.85)")
    return v


def _monitor(**v):
    """Fósforo y Ámbar: planos, con bordes de 1 px del color del monitor y letra de máquina."""
    v.update(fuente=MONO, bw="1px", panel_ancho="1px", luz=v["borde"], sombra=v["borde"])
    v["titulo_relieve"] = v["titulo_hundido"] = v["principal_relieve"] = v["deslizador_relieve"] = v["borde"]
    v["panel_borde"] = v["borde"]
    v["panel_activo_borde"] = v["acento"]
    v.setdefault("titulo_hover", v["boton_hover"])
    v.setdefault("titulo_marcado", v["marcado"])
    v.setdefault("titulo_marcado_texto", v["marcado_texto"])
    return v


def _turbo(**v):
    """Turbo: marcos dobles (más claros en el panel activo), botones verdes con sombra negra, barra de menú gris."""
    v.update(fuente=MONO, bw="1px", panel_ancho="3px", panel_estilo="double", luz=v["borde"], sombra=v["borde"])
    v["titulo_relieve"] = v["titulo_hundido"] = v["titulo"]
    v["principal_relieve"] = v["principal"]
    v["deslizador_relieve"] = v["deslizador"]
    v.setdefault("sombra_boton", "2px 2px 0 #000000")
    return v


TEMAS_RETRO = {
    "solaris": {
        "claro": _cde(
            fondo="#aeb2c3",
            texto="#000000",
            tenue="#3d4150",
            lista="#c2c5d3",
            panel="#aeb2c3",
            cabecera="#aeb2c3",
            activo="#5d7098",
            activo_texto="#ffffff",
            titulo="#5d7098",
            titulo_texto="#ffffff",
            borde="#7d8194",
            luz="#e6e8f0",
            sombra="#4f5363",
            sel="#c9b497",
            sel_texto="#000000",
            boton_hover="#b9bdcc",
            marcado="#9a9eb0",
            entrada="#c2c5d3",
            principal="#5d7098",
            principal_texto="#ffffff",
            peligro="#9b1c1c",
            terminal="#f0f0e6",
            terminal_texto="#000000",
            tooltip="#fbf7d5",
            tooltip_texto="#000000",
            tooltip_borde="#000000",
            acento="#3f5a8f",
            fila_hover="#cbcedb",
            canal="#9a9eb0",
            deslizador="#aeb2c3",
        ),
        "oscuro": _cde(  # la variante nocturna
            fondo="#3b4050",
            texto="#e6e8ef",
            tenue="#b0b5c4",
            lista="#2f3341",
            panel="#3b4050",
            cabecera="#3b4050",
            activo="#56688f",
            activo_texto="#ffffff",
            titulo="#4a5a7e",
            titulo_texto="#ffffff",
            borde="#23262f",
            luz="#5f6578",
            sombra="#1d2029",
            sel="#b39d78",
            sel_texto="#000000",
            boton_hover="#454b5d",
            marcado="#30343f",
            entrada="#2a2e3a",
            principal="#56688f",
            principal_texto="#ffffff",
            peligro="#ff9a9a",
            terminal="#1c1f27",
            terminal_texto="#dcdcd2",
            tooltip="#2a2e3a",
            tooltip_texto="#e6e8ef",
            tooltip_borde="#000000",
            acento="#9bb0dc",
            fila_hover="#383d4c",
            canal="#2a2e3a",
            deslizador="#3b4050",
        ),
    },
    "fosforo": {
        "oscuro": _monitor(
            fondo="#050a05",
            texto="#33ff66",
            tenue="#1fa84a",
            lista="#071107",
            panel="#050a05",
            cabecera="#0a170c",
            cabecera_texto="#1fb84a",
            activo="#0f2b15",
            activo_texto="#66ff8c",
            titulo="#050a05",
            titulo_texto="#33ff66",
            borde="#1d6b34",
            sel="#1d6b34",
            sel_texto="#ccffd9",
            boton="#071107",
            boton_hover="#0f2b15",
            marcado="#33ff66",
            marcado_texto="#031203",
            entrada="#020502",
            principal="#33ff66",
            principal_texto="#031203",
            peligro="#ccffd9",
            terminal="#050a05",
            terminal_texto="#33ff66",
            tooltip="#050a05",
            tooltip_texto="#33ff66",
            tooltip_borde="#33ff66",
            acento="#33ff66",
            fila_hover="#0b1d0e",
            canal="#050a05",
            deslizador="#1d6b34",
            brillo="0 0 4px alpha(#33ff66, 0.45)",
        ),
        "claro": _monitor(  # papel continuo de impresora
            fondo="#e4eedf",
            texto="#0b3d1a",
            tenue="#3f6b4b",
            lista="#eef5ea",
            panel="#e4eedf",
            cabecera="#d6e6cf",
            cabecera_texto="#1d5c2e",
            activo="#0b3d1a",
            activo_texto="#f2f8ee",
            titulo="#e4eedf",
            titulo_texto="#0b3d1a",
            borde="#8fb89a",
            sel="#bcd8c0",
            sel_texto="#06290f",
            boton="#eef5ea",
            boton_hover="#d6e6cf",
            marcado="#0b3d1a",
            marcado_texto="#f2f8ee",
            entrada="#f7fbf5",
            principal="#0b3d1a",
            principal_texto="#f2f8ee",
            peligro="#0b3d1a",
            terminal="#f2f8ee",
            terminal_texto="#0b3d1a",
            tooltip="#f2f8ee",
            tooltip_texto="#0b3d1a",
            tooltip_borde="#0b3d1a",
            acento="#0b3d1a",
            fila_hover="#e1ecdb",
            canal="#e4eedf",
            deslizador="#8fb89a",
        ),
    },
    "ambar": {
        "oscuro": _monitor(
            fondo="#0d0800",
            texto="#ffb000",
            tenue="#b37a00",
            lista="#120b00",
            panel="#0d0800",
            cabecera="#1a1000",
            cabecera_texto="#cc8c00",
            activo="#2e1d00",
            activo_texto="#ffc640",
            titulo="#0d0800",
            titulo_texto="#ffb000",
            borde="#7a5400",
            sel="#7a5400",
            sel_texto="#ffe6b3",
            boton="#120b00",
            boton_hover="#2e1d00",
            marcado="#ffb000",
            marcado_texto="#1a0f00",
            entrada="#080500",
            principal="#ffb000",
            principal_texto="#1a0f00",
            peligro="#ffe6b3",
            terminal="#0d0800",
            terminal_texto="#ffb000",
            tooltip="#0d0800",
            tooltip_texto="#ffb000",
            tooltip_borde="#ffb000",
            acento="#ffb000",
            fila_hover="#1f1400",
            canal="#0d0800",
            deslizador="#7a5400",
            brillo="0 0 4px alpha(#ffb000, 0.4)",
        ),
        "claro": _monitor(  # papel de color crema
            fondo="#f3e6cc",
            texto="#4a2c00",
            tenue="#7a5719",
            lista="#f8eedb",
            panel="#f3e6cc",
            cabecera="#ead8b4",
            cabecera_texto="#6b4200",
            activo="#4a2c00",
            activo_texto="#fbf3e2",
            titulo="#f3e6cc",
            titulo_texto="#4a2c00",
            borde="#c9a467",
            sel="#e8cf9c",
            sel_texto="#2e1b00",
            boton="#f8eedb",
            boton_hover="#ead8b4",
            marcado="#4a2c00",
            marcado_texto="#fbf3e2",
            entrada="#fdf8ee",
            principal="#4a2c00",
            principal_texto="#fbf3e2",
            peligro="#4a2c00",
            terminal="#fbf3e2",
            terminal_texto="#4a2c00",
            tooltip="#fbf3e2",
            tooltip_texto="#4a2c00",
            tooltip_borde="#4a2c00",
            acento="#4a2c00",
            fila_hover="#efe1c4",
            canal="#f3e6cc",
            deslizador="#c9a467",
        ),
    },
    "turbo": {
        "oscuro": _turbo(
            fondo="#0000aa",
            texto="#ffffff",
            tenue="#55ffff",
            lista="#0000aa",
            lista_texto="#ffff55",
            panel="#0000aa",
            cabecera="#0000aa",
            cabecera_texto="#aaaaaa",
            activo="#0000aa",
            activo_texto="#ffffff",
            titulo="#aaaaaa",
            titulo_texto="#000000",
            titulo_hover="#00aa00",
            titulo_hover_texto="#000000",
            titulo_marcado="#00aa00",
            titulo_marcado_texto="#000000",
            borde="#aaaaaa",
            panel_borde="#aaaaaa",
            panel_activo_borde="#ffffff",
            sel="#00aaaa",
            sel_texto="#000000",
            boton="#00aa00",
            boton_texto="#000000",
            plano_texto="#ffffff",
            boton_hover="#00c800",
            marcado="#00aaaa",
            marcado_texto="#000000",
            entrada="#000077",
            entrada_texto="#ffffff",
            foco="#55ffff",
            menu="#aaaaaa",
            menu_texto="#000000",
            menu_borde="#000000",
            menu_sel="#00aa00",
            menu_sel_texto="#000000",
            principal="#55ff55",
            principal_texto="#000000",
            peligro="#aa0000",
            terminal="#0000aa",
            terminal_texto="#ffff55",
            tooltip="#00aaaa",
            tooltip_texto="#000000",
            tooltip_borde="#000000",
            acento="#ffffff",
            fila_hover="#0000cc",
            canal="#0000aa",
            deslizador="#00aaaa",
            aviso="#00aaaa",
            aviso_texto="#000000",
        ),
        "claro": _turbo(  # los cuadros de diálogo grises
            fondo="#aaaaaa",
            texto="#000000",
            tenue="#262626",
            lista="#00aaaa",
            lista_texto="#000000",
            panel="#aaaaaa",
            cabecera="#aaaaaa",
            cabecera_texto="#333333",
            activo="#aaaaaa",
            activo_texto="#000000",
            titulo="#0000aa",
            titulo_texto="#ffffff",
            titulo_hover="#00aa00",
            titulo_hover_texto="#000000",
            titulo_marcado="#00aa00",
            titulo_marcado_texto="#000000",
            borde="#555555",
            panel_borde="#555555",
            panel_activo_borde="#ffffff",
            sel="#0000aa",
            sel_texto="#ffffff",
            boton="#00aa00",
            boton_texto="#000000",
            plano_texto="#000000",
            boton_hover="#00c800",
            marcado="#00aaaa",
            marcado_texto="#000000",
            entrada="#0000aa",
            entrada_texto="#ffffff",
            foco="#ffffff",
            menu="#aaaaaa",
            menu_texto="#000000",
            menu_borde="#000000",
            menu_sel="#00aa00",
            menu_sel_texto="#000000",
            principal="#55ff55",
            principal_texto="#000000",
            peligro="#aa0000",
            terminal="#c0c0c0",
            terminal_texto="#000000",
            tooltip="#00aaaa",
            tooltip_texto="#000000",
            tooltip_borde="#000000",
            acento="#0000aa",
            fila_hover="#3fc4c4",
            canal="#00aaaa",
            deslizador="#0000aa",
            aviso="#00aaaa",
            aviso_texto="#000000",
        ),
    },
}


def variables(nombre, modo):
    """Los colores de un tema retro en un modo, con lo que no dice completado a partir del resto."""
    v = dict(TEMAS_RETRO[nombre][modo])
    v.setdefault("lista_texto", v["texto"])
    v.setdefault("cabecera_texto", v["texto"])
    v.setdefault("boton", v["fondo"])
    v.setdefault("boton_texto", v["texto"])
    v.setdefault("plano_texto", v["boton_texto"])
    v.setdefault("marcado_texto", v["boton_texto"])
    v.setdefault("entrada_texto", v["texto"])
    v.setdefault("menu", v["fondo"])
    v.setdefault("menu_texto", v["texto"])
    v.setdefault("menu_borde", relieve(v["luz"], v["sombra"]) if v["bw"] == "2px" else v["borde"])
    v.setdefault("menu_sel", v["sel"])
    v.setdefault("menu_sel_texto", v["sel_texto"])
    v.setdefault("titulo_marcado_texto", v["titulo_texto"])
    v.setdefault("titulo_hover_texto", v["titulo_texto"])
    v.setdefault("aviso", v["activo"])  # la barra de avisos (versión nueva): como la cabecera del panel activo
    v.setdefault("aviso_texto", v["activo_texto"])
    v.setdefault("principal_hover", f"shade({v['principal']}, 1.08)")
    v.setdefault("deslizador_hover", f"shade({v['deslizador']}, 1.1)")
    v.setdefault("foco", v["acento"])
    v.setdefault("cursor", v["texto"])
    v.setdefault("brillo", "none")
    v.setdefault("sombra_boton", "none")
    v.setdefault("panel_estilo", "solid")
    v["relieve"] = relieve(v["luz"], v["sombra"])
    v["hundido"] = hundido(v["luz"], v["sombra"])
    v.update(nombre=nombre, modo=modo)
    return v


def css_retro(nombre, modo):
    """El CSS del tema retro `nombre` en `modo` ("claro" u "oscuro"), listo para un Gtk.CssProvider."""
    return CSS.substitute(variables(nombre, modo)).encode()
