"""Que ningún commit diga que lo coescribió una IA (Claude, Copilot, ChatGPT, Gemini, Cursor…).

En este repo los commits son de personas: nada de «Co-Authored-By: Claude …» ni de «🤖 Generated with …». Las
coautorías de personas siguen valiendo. Lo usan el pre-push (los commits que vas a subir) y GitHub en cada pull
request (los commits del PR).

    python3 herramientas/autoria.py <commits en la forma de git log>     p. ej. develop..HEAD
"""

import re
import subprocess
import sys

# Los nombres que delatan a una herramienta de IA en una coautoría o en una firma al pie
NOMBRES_IA = re.compile(
    r"claude|anthropic|openai|chatgpt|\bgpt|copilot|gemini|cursor|codeium|windsurf|devin|aider|codex|\bllm\b|\bai\b|\bia\b",
    re.IGNORECASE,
)
COAUTOR = re.compile(r"^\s*co-authored-by\s*:(.*)$", re.IGNORECASE)
# La firma que agregan algunas herramientas al final («🤖 Generated with [Claude Code](…)»). Solo al principio de la
# línea: un commit que cuenta que algo «lo genera Claude» (el mensaje de commit de Zonda) no es una firma.
FIRMA = re.compile(r"^\W*generated (with|by)\b", re.IGNORECASE)


def lineas_de_ia(mensaje):
    """Las líneas de un mensaje de commit que nombran a una IA como coautora o como quien lo generó."""
    malas = []
    for linea in mensaje.splitlines():
        coautor = COAUTOR.match(linea)
        if (coautor and NOMBRES_IA.search(coautor.group(1))) or (FIRMA.match(linea) and NOMBRES_IA.search(linea)):
            malas.append(linea.strip())
    return malas


def commits_con_ia(*commits, cwd=None):
    """[(sha, autor, asunto, líneas de IA)] de los commits que se pasan (como a git log)."""
    salida = subprocess.run(
        ["git", "log", "--format=%H%x00%an%x00%s%x00%B%x01", *commits],  # noqa: S607 (git del PATH, como en todo Zonda)
        cwd=cwd,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    malos = []
    for registro in salida.split("\x01"):
        partes = registro.strip("\n").split("\x00")
        if len(partes) == 4 and (lineas := lineas_de_ia(partes[3])):
            malos.append((partes[0], partes[1], partes[2], lineas))
    return malos


def main(argumentos):
    if not argumentos:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    malos = commits_con_ia(*argumentos)
    if not malos:
        return 0
    print("✘ Estos commits dicen que los coescribió una IA (en este repo los commits son de personas):", file=sys.stderr)
    for sha, autor, asunto, lineas in malos:
        print(f"  {sha[:10]}  {asunto}  ({autor})", file=sys.stderr)
        for linea in lineas:
            print(f"      {linea}", file=sys.stderr)
    print(
        "  Saca esas líneas del mensaje (el último commit: git commit --amend; varios: git rebase -i, «reword») y\n"
        "  configura tu herramienta para que no las agregue.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
