"""Comandos personalizados, como los de Terminator: atajos a lo que escribes seguido (conectar la VPN, hacer un deploy,
un git pull…). Se eligen con clic derecho en una terminal y se escriben en ella, con Enter.

Se guardan en comandos.json, en el orden en que aparecen. Un nombre con «/» arma submenús: «deploy/producción» va
dentro de «deploy». La primera vez, si usabas Terminator, se traen los comandos de su plugin «Custom Commands».
"""

import logging
import os
from pathlib import Path

from zonda import config

log = logging.getLogger(__name__)

ARCHIVO = config.DIR / "comandos.json"
TERMINATOR = Path(
    os.environ.get("ZONDA_TERMINATOR")
    or Path(os.environ.get("XDG_CONFIG_HOME") or config.HOME / ".config") / "terminator" / "config"
)


def nuevo(nombre, comando, activo=True, carpetas=True):
    """Un comando. carpetas: si la «/» del nombre arma submenús (en Terminator, «name_parse»)."""
    return {"nombre": nombre.strip(), "comando": comando, "activo": bool(activo), "carpetas": bool(carpetas)}


def cargar():
    """Tus comandos. Si todavía no hay archivo, se arma con los de Terminator (si los hay)."""
    datos = config.leer_json(ARCHIVO, None)
    if not isinstance(datos, dict) and ARCHIVO.exists():
        # Con un error (editado a mano): se usa vacío pero no se pisa, y queda una copia. Antes se reescribía con los de
        # Terminator (o ninguno) y tus comandos se perdían.
        _respaldar_roto()
        return []
    if not isinstance(datos, dict):
        lista = de_terminator()
        guardar(lista)
        if lista:
            log.info("traídos %d comandos personalizados de Terminator", len(lista))
        return lista
    return [
        nuevo(c["nombre"], c["comando"], c.get("activo", True), c.get("carpetas", True))
        for c in datos.get("comandos", [])
        if isinstance(c, dict) and str(c.get("nombre", "")).strip() and c.get("comando")
    ]


_respaldado = None  # la fecha del comandos.json roto del que ya hay copia


def _respaldar_roto():
    global _respaldado
    try:
        mtime = ARCHIVO.stat().st_mtime
    except OSError:
        return
    if mtime != _respaldado:
        _respaldado = mtime
        log.warning("comandos.json no se pudo leer; copia en %s", config.respaldar(ARCHIVO))


def guardar(lista):
    config.escribir_json(ARCHIVO, {"version": 1, "comandos": lista})


def _si(valor, defecto=True):
    if valor is None:
        return defecto
    if isinstance(valor, bool):
        return valor
    return str(valor).strip().lower() in ("true", "1", "yes", "on", "sí", "si")


def de_terminator(ruta=None):
    """Los comandos del plugin «Custom Commands» de Terminator, en su orden. [] si no hay o no se pueden leer.

    Su configuración es un ConfigObj (la librería viene con Terminator):
        [plugins]
          [[CustomCommandsMenu]]
            [[[deploy/pull]]]
              command = git pull
              enabled = True
              name = deploy/pull
              name_parse = True
              position = 1
    """
    ruta = Path(ruta or TERMINATOR)
    if not ruta.is_file():
        return []
    try:
        from configobj import ConfigObj, ConfigObjError
    except ImportError:
        log.info("hay configuración de Terminator pero no está configobj (viene con Terminator): no se importa")
        return []
    try:
        secciones = ConfigObj(str(ruta), encoding="utf-8", interpolation=False).get("plugins", {}).get("CustomCommandsMenu", {})
    except (ConfigObjError, OSError, UnicodeDecodeError):
        log.warning("no pude leer los comandos de %s", ruta, exc_info=True)
        return []
    encontrados = []
    for i, s in enumerate(secciones.values()):
        if not isinstance(s, dict) or "name" not in s or "command" not in s:
            continue
        comando = s["command"]
        if isinstance(comando, list):  # ConfigObj parte en lista lo que tiene comas sin comillas
            comando = ", ".join(comando)
        nombre = s["name"] if isinstance(s["name"], str) else ", ".join(s["name"])
        try:
            orden = int(s.get("position", 10**6))
        except (TypeError, ValueError):
            orden = 10**6
        encontrados.append((orden, i, nuevo(nombre, str(comando), _si(s.get("enabled")), _si(s.get("name_parse")))))
    return [c for _, _, c in sorted(encontrados, key=lambda t: (t[0], t[1])) if c["nombre"] and c["comando"]]


def importar_de_terminator(lista, ruta=None):
    """Suma a tu lista los comandos de Terminator que todavía no tengas (mismo nombre y comando). Devuelve cuántos."""
    ya = {(c["nombre"], c["comando"]) for c in lista}
    nuevos = [c for c in de_terminator(ruta) if (c["nombre"], c["comando"]) not in ya]
    lista.extend(nuevos)
    return len(nuevos)


def arbol(lista):
    """Los comandos (o los pedidos: pedidos.py) activos como árbol de menú: [("carpeta", nombre, hijos) | ("comando",
    etiqueta, comando)], en el orden en que aparece cada uno."""
    raiz = []
    for c in lista:
        if not c["activo"]:
            continue
        partes = [p.strip() for p in c["nombre"].split("/")] if c.get("carpetas", True) else [c["nombre"]]
        partes = [p for p in partes if p] or [c["nombre"]]
        nivel = raiz
        for carpeta in partes[:-1]:
            hijo = next((x for x in nivel if x[0] == "carpeta" and x[1] == carpeta), None)
            if hijo is None:
                hijo = ("carpeta", carpeta, [])
                nivel.append(hijo)
            nivel = hijo[2]
        nivel.append(("comando", partes[-1], c))
    return raiz


def para_escribir(comando):
    """Lo que se escribe en la terminal: el comando y un Enter (como Terminator)."""
    return comando if comando.endswith("\n") else comando + "\n"
