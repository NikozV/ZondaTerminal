"""Íconos de archivos: los de Material Icon Theme, que vienen con Zonda (icono/material)."""

import json
import os
import threading
from pathlib import Path

from zonda import AQUI
from zonda.colores import MODO, RAMPAS, TEMA, rampa
from zonda.notas.texto import EXT_IMAGEN
from zonda.ui.gtk import Gdk, GdkPixbuf, GLib, Gtk

# --- Íconos de archivos: los de "Material Icon Theme" (la extensión de VS Code, licencia MIT), que vienen con
# Zonda: así se ven igual en cualquier PC, tenga o no VS Code. Resuelve como VS Code: nombre exacto, extensión (la
# más larga primero), lenguaje, y carpetas por nombre (abierta / cerrada). En modo claro usa sus variantes claras. ---
TEMA_ICONOS = Path(__file__).resolve().parent.parent / "icono" / "material" / "dist" / "material-icons.json"
_MATERIAL = {}
EXT_LENGUAJE = {
    "py": "python",
    "pyw": "python",
    "js": "javascript",
    "mjs": "javascript",
    "cjs": "javascript",
    "ts": "typescript",
    "jsx": "javascriptreact",
    "tsx": "typescriptreact",
    "sh": "shellscript",
    "bash": "shellscript",
    "zsh": "shellscript",
    "yml": "yaml",
    "yaml": "yaml",
    "md": "markdown",
    "txt": "plaintext",
    "ini": "ini",
    "cfg": "ini",
    "conf": "ini",
    "xml": "xml",
    "sql": "sql",
}


_MATERIAL_LOCK = threading.Lock()


def material():
    """Los datos del tema (su material-icons.json), o None si no se pudo leer (quedan los íconos del sistema)."""
    with _MATERIAL_LOCK:
        return _cargar_material()


def _cargar_material():
    if "datos" not in _MATERIAL:
        _MATERIAL.update(datos=None, dir=None, iconos={}, entintados={})
        try:
            with open(TEMA_ICONOS, encoding="utf-8") as f:
                _MATERIAL.update(datos=json.load(f), dir=str(TEMA_ICONOS.parent))
        except (OSError, ValueError):
            pass  # una instalación a medias: quedan los íconos del sistema
    return _MATERIAL["datos"]


def icono_material(nombre, carpeta=False, abierta=False):
    """El ícono de Material para ese archivo o carpeta, o None si no se pudo leer el tema."""
    d = material()
    if not d:
        return None
    luz = d.get("light", {}) if MODO["actual"] == "claro" else {}

    def buscar(tabla, clave):
        return (luz.get(tabla) or {}).get(clave) or (d.get(tabla) or {}).get(clave)

    n = nombre.lower()
    if carpeta:
        ident = buscar("folderNamesExpanded" if abierta else "folderNames", n) or d.get("folderExpanded" if abierta else "folder")
    else:
        ident = buscar("fileNames", n)
        partes = n.split(".")
        for i in range(1, len(partes)):  # "a.test.ts": primero "test.ts", después "ts"
            if ident:
                break
            ident = buscar("fileExtensions", ".".join(partes[i:]))
        if not ident and len(partes) > 1 and partes[-1] in EXT_LENGUAJE:
            ident = buscar("languageIds", EXT_LENGUAJE[partes[-1]])
        ident = ident or d.get("file")
    if ident not in _MATERIAL["iconos"]:
        # Se dibuja una vez a imagen y se guarda: un ícono de archivo SVG GTK lo vuelve a leer en cada dibujado.
        ruta = (d.get("iconDefinitions", {}).get(ident) or {}).get("iconPath")
        ruta = os.path.normpath(os.path.join(_MATERIAL["dir"], ruta)) if ruta else None
        imagen = None
        if ruta and os.path.isfile(ruta):
            try:
                escala = _MATERIAL.get("escala") or escala_pantalla()
                imagen = GdkPixbuf.Pixbuf.new_from_file_at_size(ruta, 16 * escala, 16 * escala)
            except GLib.Error:
                imagen = None
        _MATERIAL["iconos"][ident] = imagen
    imagen = _MATERIAL["iconos"][ident]
    puntos = RAMPAS.get(TEMA["actual"], {}).get(MODO["actual"])
    if imagen is None or not puntos:
        return imagen
    clave = (ident, TEMA["actual"], MODO["actual"])
    if clave not in _MATERIAL["entintados"]:
        _MATERIAL["entintados"][clave] = entintar(imagen, puntos, MODO["actual"] == "claro")
    return _MATERIAL["entintados"][clave]


def entintar(imagen, puntos, claro):
    """El ícono en un monitor monocromo: cada pixel del color de la rampa según su brillo, con su transparencia.
    En oscuro van de un tono medio a uno brillante; en claro (papel), de la tinta a un tono medio, para que se lean."""
    if not imagen.get_has_alpha():
        imagen = imagen.add_alpha(False, 0, 0, 0)
    ancho, alto, fila, n = imagen.get_width(), imagen.get_height(), imagen.get_rowstride(), imagen.get_n_channels()
    datos = bytearray(imagen.get_pixels())
    for y in range(alto):
        for x in range(ancho):
            i = y * fila + x * n
            if not datos[i + 3]:
                continue
            brillo = (0.2126 * datos[i] + 0.7152 * datos[i + 1] + 0.0722 * datos[i + 2]) / 255
            nivel = 0.15 + 0.45 * (1 - brillo) if claro else 0.45 + 0.5 * brillo
            gris = round(nivel**2.2 * 255)  # el gris con ese brillo percibido: la rampa lo lleva a su color
            color = rampa(f"#{gris:02x}{gris:02x}{gris:02x}", puntos)
            datos[i : i + 3] = bytes.fromhex(color[1:])
    return GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(datos)), GdkPixbuf.Colorspace.RGB, True, 8, ancho, alto, fila)


def escala_pantalla():
    pantalla = Gdk.Display.get_default()
    return pantalla.get_monitor(0).get_scale_factor() if pantalla and pantalla.get_n_monitors() else 1


def registrar_iconos():
    """Los íconos simbólicos propios de Zonda (icono/simbolicos/*-symbolic.svg), para usarlos por su nombre como los
    del tema: GTK los pinta del color de la letra, como a los demás."""
    Gtk.IconTheme.get_default().append_search_path(str(AQUI / "icono" / "simbolicos"))


def precargar_iconos():
    """Al arrancar, en un hilo: lee el tema y deja listos los íconos más comunes. Pasar cada SVG a imagen tarda
    unos 3 ms la primera vez; así no se espera eso al elegir un proyecto o abrir una carpeta."""
    _MATERIAL["escala"] = escala_pantalla()  # esto toca la pantalla: en el hilo principal

    def trabajo():
        if not material():
            return
        for nombre in (
            ".gitignore",
            ".env",
            "dockerfile",
            "docker-compose.yml",
            "package.json",
            "package-lock.json",
            "pnpm-lock.yaml",
            "readme.md",
            "claude.md",
            "license",
            "makefile",
            "requirements.txt",
            "pyproject.toml",
            "tsconfig.json",
            "x.py",
            "x.js",
            "x.ts",
            "x.tsx",
            "x.jsx",
            "x.json",
            "x.md",
            "x.yml",
            "x.yaml",
            "x.toml",
            "x.txt",
            "x.lock",
            "x.sh",
            "x.html",
            "x.css",
            "x.scss",
            "x.sql",
            "x.php",
            "x.ini",
            "x.xml",
            "x.svg",
            "x.png",
            "x.jpg",
            "x.pdf",
            "x.log",
            "x.pyc",
            "x.vue",
            "x.go",
        ):
            icono_material(nombre)
        for carpeta in (
            "x",
            "src",
            "tests",
            "test",
            "docs",
            "scripts",
            "node_modules",
            ".git",
            ".github",
            ".vscode",
            ".venv",
            "venv",
            "__pycache__",
            "dist",
            "build",
            "public",
            "assets",
            "components",
            "config",
            "core",
            "api",
            "app",
            "lib",
            "utils",
            ".claude",
            "templates",
            "migrations",
            "routes",
            "services",
            "models",
            "views",
            "static",
            "images",
            ".next",
            "styles",
            "hooks",
            "pages",
        ):
            icono_material(carpeta, True)
            icono_material(carpeta, True, True)

    threading.Thread(target=trabajo, daemon=True).start()


def imagen_archivo(nombre, carpeta=False):
    """Un Gtk.Image con el ícono Material del archivo (para listas), o None si el tema no está."""
    icono = icono_material(nombre, carpeta)
    return Gtk.Image.new_from_gicon(icono, Gtk.IconSize.MENU) if icono else None


def icono_archivo(rel):
    ext = os.path.splitext(rel)[1].lower()
    if ext == ".md":
        return "text-x-generic-symbolic"
    if ext in EXT_IMAGEN:
        return "image-x-generic-symbolic"
    if ext == ".canvas":
        return "x-office-drawing-symbolic"
    return "x-office-document-symbolic"
