"""La app en inglés: lo que se ve (la ventana, los menús, Ajustes, Cambios) no tiene palabras en español, y el idioma se
cambia en ☰ → Ajustes → General."""

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cairo  # noqa: E402
from apoyo import REPO, Escenario  # noqa: E402

from zonda import comandos, idioma  # noqa: E402
from zonda.manual import pdf  # noqa: E402
from zonda.ui import novedades as ui_novedades  # noqa: E402
from zonda.ui.gtk import Gtk  # noqa: E402

INGLES = json.loads((REPO / "src" / "zonda" / "idiomas" / "en.json").read_text(encoding="utf-8"))
DE_LA_PRUEBA = {"rústico", "brisa", "fósforo", "ámbar", "español"}  # los temas se llaman igual, y el idioma, en su idioma


def palabras(texto):
    return set(re.findall(r"[a-zñáéíóúü]{3,}", re.sub(r"\{[^}]*\}|[\w-]+\.\w+", "", texto.lower())))


SOLO_ESPANOL = set().union(*map(palabras, INGLES)) - set().union(*map(palabras, INGLES.values())) - DE_LA_PRUEBA


def textos(e, raiz):
    for w in e.widgets(raiz, Gtk.Widget):
        yield w.get_tooltip_text()
        if isinstance(w, Gtk.Label):
            yield w.get_text()
        elif isinstance(w, Gtk.Entry):
            yield w.get_placeholder_text()


def en_ingles(e, raiz, que):
    propios = {x for c in comandos.cargar() for x in (c["nombre"], c["comando"])}  # los comandos de la prueba, en español
    vistos = {re.sub(r"/\S+", "", t) for t in textos(e, raiz) if t and t not in propios}
    mal = sorted(t for t in vistos if palabras(t) & SOLO_ESPANOL)
    e.verificar(len(vistos) > 3 and not mal, f"{que}: {len(vistos)} textos, ninguno en español", mal)


def pasos(e):
    app = e.app
    p = app.proyectos[0]
    app.lista.select_row(p.fila)
    e.esperar(lambda: p.paneles and p.paneles[0].pid, "abre el proyecto")
    panel = p.paneles[0]
    e.verificar(idioma.ACTUAL == "en", "está en inglés, como dice la configuración")

    e.seccion("Lo que se ve, en inglés")
    en_ingles(e, app.win, "la ventana")
    en_ingles(e, panel.menu_contextual(), "el menú de una terminal")
    p.mostrar_vista("cambios")
    e.esperar(lambda: p.revisor and p.revisor.firma is not None and p.revisor.panel_git.renglones, "se abre Cambios")
    e.esperar_git()
    en_ingles(e, p.revisor.caja, "Cambios")
    fechas = [t for t in textos(e, p.revisor.panel_git.caja) if t and "ago" in t.split()]
    e.verificar(fechas, "las fechas de git también", list(textos(e, p.revisor.panel_git.caja))[:30])
    p.mostrar_vista("terminales")

    e.seccion("Ajustes")
    ajustes = app.abrir_ajustes()
    for seccion in ("apariencia", "agentes", "terminales", "notas", "general", "atajos"):
        ajustes.ir(seccion)
        e.bombear(0.2)
        en_ingles(e, ajustes.pila.get_child_by_name(seccion), seccion)

    e.seccion("El manual y las novedades")
    abiertos = []
    app.abrir_con_el_sistema = abiertos.append  # no se abre tu visor de PDF: se anota qué abriría
    app.abrir_manual()
    e.verificar(abiertos == [pdf("en")] and pdf("en").is_file(), "se abre el manual en inglés", abiertos)
    v = ui_novedades.todas(app)
    e.bombear(0.5)
    vistos = [w.get_text() for w in e.widgets(v.d, Gtk.Label)]
    e.verificar(any(t.startswith("A search to go anywhere") for t in vistos), "las novedades, también", vistos[:12])
    v.d.destroy()

    e.seccion("Cambiar el idioma")
    ajustes.ir("general")
    e.verificar(ajustes.idioma.get_active_id() == "en", "muestra el que elegiste")
    e.bombear(0.3)
    sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, ajustes.win.get_allocated_width(), ajustes.win.get_allocated_height())
    ajustes.win.draw(cairo.Context(sup))
    sup.write_to_png(str(REPO / "tests" / "salida" / "idioma.png"))  # para mirarla
    antes = len(e.dialogos)
    e.respuestas = [Gtk.ResponseType.CANCEL]
    ajustes.idioma.set_active_id("es")
    e.bombear(0.5)
    e.verificar(e.dialogos_desde(antes) == ["Restart Zonda?"], "ofrece reiniciar", e.dialogos_desde(antes))
    e.verificar(idioma.elegido() == "es", "y aunque no reinicies queda guardado para la próxima")
    antes = len(e.dialogos)
    ajustes.idioma.set_active_id("en")
    e.bombear(0.5)
    e.verificar(not e.dialogos_desde(antes) and idioma.elegido() == "en", "volver al que está en uso no pregunta nada")
    ajustes.cerrar()


if __name__ == "__main__":
    sys.exit(Escenario().correr(pasos))
