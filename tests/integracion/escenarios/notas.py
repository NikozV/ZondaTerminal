"""El Vault: leer con Dataview, tildar tareas, renombrar con enlaces, buscar y editar con guardado automático."""

import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apoyo import Escenario  # noqa: E402

VAULT = sys.argv[1]
DV = """JSON.stringify([...document.querySelectorAll('.dv, .dv-error')].map(d => d.classList.contains('dv-error') ? 'ERROR' :
  [...d.querySelectorAll('tr, .dv-titulo-grupo, li')].map(x => (x.tagName === 'TR' ? [...x.children].map(c => c.textContent.trim()).join(' ')
                                                                    : x.textContent).replace(/\\s+/g, ' ').trim()).join(' | ')))"""


def leer(rel):
    with open(os.path.join(VAULT, rel)) as f:
        return f.read()


def pasos(e):
    app = e.app
    n = app.notas

    def js(codigo):
        r = {}
        n.web.evaluate_javascript(
            codigo, -1, None, None, None, lambda w, res, *_: r.__setitem__("v", w.evaluate_javascript_finish(res).to_string())
        )
        e.esperar(lambda: "v" in r, "responde la página", 8)
        return r.get("v")

    def abrir(rel, titulo):
        """Abre la nota y espera a que la página muestre ESA nota (no la anterior): arriba va el nombre del archivo."""
        n.abrir(rel)
        visto = {}

        def listo():
            visto["h1"] = js("document.querySelector('h1') ? document.querySelector('h1').textContent.trim() : ''")
            return visto["h1"] == titulo

        if not e.esperar(listo, f"se ve «{titulo}»"):
            print("     el título que se ve es:", repr(visto.get("h1")), flush=True)

    n.poner_modo("completo")
    e.esperar(lambda: n.boveda and getattr(n.boveda, "i", None) and n.filas and not n.escaneando, "lee el vault")

    e.seccion("Leer con Dataview")
    abrir("proyectos/alfa/alfa.md", "alfa")
    tabla, tareas, lista = json.loads(js(DV))
    e.verificar("TD-001 alta pendiente" in tabla and "TD-002 media resuelta TD-001" in tabla, "TABLE con this.file.link", tabla)
    e.verificar("sacar la key del log" in tareas, "TASK agrupado", tareas)
    e.verificar(lista == "TD-001 | TD-002", "LIST FROM [[alfa]]", lista)

    e.seccion("Tildar una tarea desde la lista TASK")
    hechas = leer("proyectos/alfa/td/TD-001.md").count("- [x]")
    href = js("document.querySelector('.dv a.caja').getAttribute('href')")
    n.seguir_enlace(href)
    e.esperar(lambda: leer("proyectos/alfa/td/TD-001.md").count("- [x]") == hechas + 1, "se escribe en la nota de la tarea")

    e.seccion("Errores de Dataview")
    abrir("dashboards/panel.md", "panel")
    e.verificar("ERROR" in json.loads(js(DV)), "una consulta rota se explica en vez de romper la nota")

    e.seccion("Renombrar y mover arregla los enlaces")
    problema = n.renombrar("proyectos/alfa/td/TD-002.md", "proyectos/alfa/td/resueltas/TD-002")
    e.verificar(problema is None, "renombra", problema)
    e.esperar(lambda: os.path.exists(os.path.join(VAULT, "proyectos/alfa/td/resueltas/TD-002.md")), "el archivo se movió")
    e.esperar(lambda: n.boveda.i.resolver("TD-002") == "proyectos/alfa/td/resueltas/TD-002.md", "el índice lo encuentra")
    with open(os.path.join(VAULT, "ideas.md"), "w") as f:
        f.write("las de ideas\n")
    with open(os.path.join(VAULT, "Ideas.md"), "w") as f:
        f.write("las de Ideas\n")
    n.boveda.i = n.boveda.escanear()
    problema = n.renombrar("ideas.md", "Ideas")
    e.verificar(
        problema == "Ya hay una nota con ese nombre en esa carpeta.", "cambiar solo mayúsculas no pisa otra nota", problema
    )
    e.verificar(leer("Ideas.md") == "las de Ideas\n" and leer("ideas.md") == "las de ideas\n", "las dos siguen como estaban")
    os.remove(os.path.join(VAULT, "Ideas.md"))
    e.verificar(n.renombrar("ideas.md", "Ideas") is None, "si no hay otra, se renombra")
    e.esperar(lambda: os.path.exists(os.path.join(VAULT, "Ideas.md")), "el archivo cambió de nombre")

    e.seccion("Una nota que no está en UTF-8 no se reescribe")
    latin = os.path.join(VAULT, "latin.md")
    original = "# Latin\n\n- [ ] acción pendiente\n".encode("latin-1")
    with open(latin, "wb") as f:
        f.write(original)
    with open(os.path.join(VAULT, os.fsdecode(b"caf\xe9.md")), "w") as f:
        f.write("un nombre que no es UTF-8\n")
    n.boveda.i = n.boveda.escanear()
    e.verificar("latin.md" in n.boveda.i.notas, "se lee", list(n.boveda.i.notas)[:5])
    e.verificar(all("\udce9" not in r for r in n.boveda.i.notas), "y el nombre que GTK no puede mostrar se saltea")
    abrir("latin.md", "latin")
    n_dialogos = len(e.dialogos)
    n.poner_edicion(True)
    e.verificar(not n.editando, "no se abre para editar")
    n.marcar_tarea("latin.md", 2)
    e.bombear(0.3)
    avisos = e.dialogos_desde(n_dialogos)
    e.verificar(avisos == ["Esta nota no se puede editar acá", "No se puede tildar acá"], "y lo explica", avisos)
    with open(latin, "rb") as f:
        e.verificar(f.read() == original, "el archivo queda como estaba")
    os.remove(os.path.join(VAULT, os.fsdecode(b"caf\xe9.md")))

    e.seccion("Buscar en todo el vault")
    n.buscar.set_text("timeout")
    e.esperar(
        lambda: any((getattr(f, "rel", None) or "").endswith("TD-002.md") for f in n.resultados.get_children()),
        "encuentra la nota por su contenido",
    )
    n.buscar.set_text("")

    e.seccion("Una nota no puede ejecutar nada ni salir del vault")
    abrir("Inicio.md", "Inicio")
    js("document.title='nota'; 1")
    # Lo que haría un enlace colado: javascript: al hacer clic. La política de la página (CSP) no lo deja correr.
    js(
        "var a=document.createElement('a'); a.href='javascript:document.title=\"PWN\"'; a.textContent='x';"
        "document.body.appendChild(a); a.click(); 1"
    )
    e.bombear(0.5)
    e.verificar(js("document.title") == "nota", "un javascript: no corre")
    js("var s=document.createElement('script'); s.textContent='document.title=\"PWN2\"'; document.body.appendChild(s); 1")
    e.bombear(0.3)
    e.verificar(js("document.title") == "nota", "un script colado tampoco")
    uri = "file://" + os.path.join(VAULT, "Diario.md")
    js(f"window.leido='?'; fetch('{uri}').then(r=>r.text()).then(t=>window.leido='LEYÓ', e=>window.leido='no'); 1")
    e.esperar(lambda: js("window.leido") != "?", "responde el fetch", 5)
    e.verificar(js("window.leido") == "no", "ni puede leer archivos", js("window.leido"))
    fuera = os.path.join(os.path.dirname(VAULT), "fuera.md")
    with open(fuera, "w") as f:
        f.write("- [ ] no es del vault\n")
    n.seguir_enlace("orq:tarea?r=../fuera.md&l=0")
    e.bombear(0.3)
    with open(fuera) as f:
        e.verificar(f.read() == "- [ ] no es del vault\n", "un enlace con ../ no toca archivos de afuera")

    e.seccion("Editar y guardar solo")
    abrir("Lista.md", "Lista")
    n.poner_edicion(True)
    buf = n.texto.get_buffer()
    buf.insert(buf.get_end_iter(), "\n- agregado desde Zonda\n")
    fin = time.time() + 6
    while time.time() < fin and "agregado desde Zonda" not in leer("Lista.md"):
        e.bombear(0.2)
    e.verificar("agregado desde Zonda" in leer("Lista.md"), "se guarda solo al rato de escribir")


sys.exit(Escenario().correr(pasos))
