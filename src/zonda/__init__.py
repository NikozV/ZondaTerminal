"""Zonda Terminal: tus proyectos, cada uno con sus terminales y su agente de código (Claude Code,
Codex o Gemini CLI), en una sola ventana. Antes se llamaba Orquesta.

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
"""

from pathlib import Path

NOMBRE = "Zonda Terminal"
ID_APP = "ar.zonda.Terminal"  # el de GTK, el del acceso en el menú de aplicaciones y el del ícono
ICONO = Path(__file__).resolve().parent / "icono" / "zonda.svg"
__version__ = "0.14.0"
