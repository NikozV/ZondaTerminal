"""Zonda: tus proyectos, cada uno con sus terminales y su agente de código (Claude Code,
Codex, Gemini CLI u OpenCode), en una sola ventana. Antes se llamó Orquesta y Zonda Terminal.

La sesión se guarda sola. Al volver a abrir (aunque hayas apagado la PC), cada proyecto
vuelve con sus paneles, cada agente retoma su conversación y cada terminal vuelve a su
carpeta con lo que tenía en pantalla.

Tareas: en un proyecto git, cada tarea es un `git worktree` con su propia rama, su agente
y su terminal. Así varios agentes trabajan a la vez sin pisarse. Cuando una tarea está
lista, se fusiona en la rama base y se borra.

Datos en ~/.config/zonda/ (o $ZONDA_DIR):
  proyectos.json   proyectos y sus tareas (compartido con el comando `zt`)
  sesion.json      lo que tenías abierto: paneles, carpetas, conversaciones de los agentes
  scroll/          lo que había en pantalla en cada terminal
  eventos/         lo que reporta cada agente (trabajando, te espera, pide permiso)
Las carpetas de las tareas van en ~/zonda-tareas/<proyecto>/<tarea> (o $ZONDA_TAREAS).

La Zonda Beta (`instalar.sh --beta`) es esta misma app con lo último de develop, para probarlo antes de publicarlo:
se llama «Zonda Beta», tiene el ícono con la etiqueta BETA y todo lo suyo aparte (~/.config/zonda-beta,
~/zonda-tareas-beta, el comando zonda-beta), así convive con la estable sin tocarla.
"""

import re
from pathlib import Path

AQUI = Path(__file__).resolve().parent


def leer_canal(marca):
    """("beta", commit) si instalar.sh --beta dejó su marca en el paquete; ("estable", "") si no (también desde el repo)."""
    try:
        partes = Path(marca).read_text(encoding="utf-8").split()
    except (OSError, UnicodeDecodeError):
        return "estable", ""
    if partes[:1] != ["beta"]:
        return "estable", ""
    commit = partes[1] if len(partes) > 1 and re.fullmatch(r"[0-9a-f]{7,40}", partes[1]) else ""
    return "beta", commit


CANAL, COMMIT = leer_canal(AQUI / "CANAL")  # COMMIT: de qué commit de develop salió la Beta instalada
BETA = CANAL == "beta"
SUFIJO = "-beta" if BETA else ""  # el de sus carpetas y su comando: ~/.config/zonda-beta, zonda-beta
NOMBRE = "Zonda Beta" if BETA else "Zonda"
# El de GTK, el del acceso en el menú de aplicaciones y el del ícono. Distinto en la Beta: con el mismo, abrirla
# solo traería al frente la ventana de la estable (GTK deja una sola app por id).
ID_APP = "ar.zonda.Terminal.Beta" if BETA else "ar.zonda.Terminal"
ICONO = AQUI / "icono" / ("zonda-beta.svg" if BETA else "zonda.svg")
CAFECITO = "https://cafecito.app/elaltillo"  # para apoyar el proyecto: en «Acerca de», la web, el README y .github/FUNDING.yml
__version__ = "0.23.1"
VERSION_VISIBLE = f"{__version__} · Beta {COMMIT[:7]}".strip() if BETA else __version__
