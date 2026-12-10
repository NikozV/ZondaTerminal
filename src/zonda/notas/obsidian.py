"""Lo que se toma de tu instalación de Obsidian: vaults y librerías (Mermaid, Prism)."""

import json
import os
import struct
from pathlib import Path

from zonda.config import HOME, leer_json
from zonda.plataforma import rutas_obsidian

# ---------------------------------------------------------------------------
# La aplicación
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Notas: tu vault de Obsidian adentro de Zonda. Se leen con formato, como en
# Obsidian, y se editan; lo que cambias se guarda solo en el mismo .md.
# ---------------------------------------------------------------------------

CACHE = Path(os.environ.get("XDG_CACHE_HOME") or HOME / ".cache") / "zonda"
OBSIDIAN_CONFIG, OBSIDIAN_ASAR = rutas_obsidian(HOME, os.environ.get("XDG_CONFIG_HOME") or HOME / ".config")


def vaults_obsidian():
    """Las bóvedas que conoce Obsidian: la abierta (o la última que usaste) primero."""
    datos = leer_json(OBSIDIAN_CONFIG / "obsidian.json", {})
    vaults = sorted(datos.get("vaults", {}).values(), key=lambda v: (not v.get("open"), -v.get("ts", 0)))
    return [v["path"] for v in vaults if os.path.isdir(v.get("path", ""))]


def bibliotecas_obsidian():
    """Mermaid (diagramas) y Prism (colores del código) vienen dentro de Obsidian: se copian una vez a ~/.cache."""
    destino = CACHE / "obsidian"
    candidatos = list(OBSIDIAN_CONFIG.glob("obsidian-*.asar")) + list(OBSIDIAN_ASAR)
    # Las actualizaciones de Obsidian no siempre traen todo (la 1.15 ya no trae mermaid aparte):
    # cada biblioteca sale del paquete más nuevo que la tenga.
    candidatos = sorted((c for c in candidatos if c.is_file()), key=lambda c: c.stat().st_mtime, reverse=True)
    hallados = {n: destino / n for n in ("mermaid.min.js", "prism.min.js") if (destino / n).exists()}
    faltan = {"mermaid.min.js", "prism.min.js"}
    for asar in candidatos:
        try:
            with open(asar, "rb") as f:
                _, tam, _, largo = struct.unpack("<4I", f.read(16))
                libs = json.loads(f.read(largo)).get("files", {}).get("lib", {}).get("files", {})
                for nombre in sorted(faltan):
                    info, archivo = libs.get(nombre), destino / nombre
                    if not info or "offset" not in info:
                        continue
                    if not archivo.exists() or archivo.stat().st_mtime < asar.stat().st_mtime:
                        f.seek(8 + tam + int(info["offset"]))
                        destino.mkdir(parents=True, exist_ok=True)
                        tmp = archivo.with_suffix(".tmp")
                        tmp.write_bytes(f.read(int(info["size"])))
                        tmp.replace(archivo)
                    hallados[nombre] = archivo
                    faltan.discard(nombre)
        except (OSError, ValueError, KeyError, struct.error):
            continue
        if not faltan:
            break
    return hallados
