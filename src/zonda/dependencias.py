"""Lo que Zonda necesita del sistema y en qué paquete viene. Lo corre instalar.sh antes de instalar:

    python3 dependencias.py          lo que falta, explicado (sale con 1 si falta algo obligatorio)
    python3 dependencias.py --apt    los paquetes de apt de todo lo que falta, separados por espacios

No importa nada de Zonda: tiene que andar antes de que Zonda esté instalada (y aunque falte GTK).
ZONDA_SIMULAR_FALTAN (paquetes separados por comas) hace de cuenta que esos faltan: lo usan las pruebas.
"""

import os
import shutil
import sys


def _python():
    return sys.version_info >= (3, 11)


def _gi(espacio=None, version=None):
    """Que esté PyGObject y, si se pide, esa biblioteca (solo se busca su descripción: no se abre nada)."""
    try:
        import gi

        if espacio:
            gi.require_version(espacio, version)
    except (ImportError, ValueError):
        return False
    return True


def _webkit():
    return _gi("WebKit2", "4.1") or _gi("WebKit2", "4.0")


def _modulo(nombre):
    try:
        __import__(nombre)
    except ImportError:
        return False
    return True


# (qué es, para qué la usa Zonda, obligatoria, paquete de apt, cómo saber si está)
DEPENDENCIAS = [
    ("Python 3.11 o más nuevo", "todo Zonda", True, "python3", _python),
    ("PyGObject", "la ventana (GTK desde Python)", True, "python3-gi", _gi),
    ("GTK 3", "la ventana", True, "gir1.2-gtk-3.0", lambda: _gi("Gtk", "3.0")),
    ("VTE 2.91", "las terminales", True, "gir1.2-vte-2.91", lambda: _gi("Vte", "2.91")),
    ("git", "las ramas, los cambios y las tareas", True, "git", lambda: bool(shutil.which("git"))),
    ("WebKitGTK", "ver el Markdown y las notas con formato", False, "gir1.2-webkit2-4.1", _webkit),
    ("Pygments", "ver el código con colores en el visor", False, "python3-pygments", lambda: _modulo("pygments")),
    ("configobj", "traer los comandos de Terminator", False, "python3-configobj", lambda: _modulo("configobj")),
]


def faltan():
    """Las dependencias que no están, en el orden de la lista."""
    simuladas = {p.strip() for p in os.environ.get("ZONDA_SIMULAR_FALTAN", "").split(",") if p.strip()}
    return [d for d in DEPENDENCIAS if d[3] in simuladas or not d[4]()]


def informe(lista):
    """El texto para quien instala: qué falta y para qué sirve."""
    lineas = []
    for titulo, obligatorias in (("Zonda necesita (sin esto no arranca):", True), ("Recomendado:", False)):
        grupo = [d for d in lista if d[2] == obligatorias]
        if grupo:
            lineas.append(titulo)
            lineas += [f"  · {nombre}: {para} (paquete {paquete})" for nombre, para, _, paquete, _ in grupo]
    return "\n".join(lineas)


def main(argumentos):
    lista = faltan()
    if "--apt" in argumentos:
        print(" ".join(d[3] for d in lista))
        return 0
    if lista:
        print(informe(lista))
    return 1 if any(d[2] for d in lista) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
