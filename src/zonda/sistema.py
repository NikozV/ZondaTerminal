"""El entorno de tus terminales, los procesos de cada panel y los avisos del escritorio."""

import os
import subprocess
import threading

from zonda import ICONO, ID_APP, NOMBRE, config

SHELL = os.environ.get("SHELL") or "/bin/bash"
MARCA_PATH = "__ZONDA_PATH__"  # antes del PATH, para encontrarlo entre lo que imprima tu .bashrc


def valor_exec(ruta):
    """El programa para la línea Exec= de un .desktop, entre comillas: así anda aunque la ruta tenga espacios.
    Dentro de las comillas, \\, ", ` y $ van escapados, y la barra se duplica otra vez porque el archivo ya trata
    las barras como escape (lo pide así la especificación de los .desktop)."""
    texto = str(ruta).replace("\\", "\\\\\\\\")
    for c in '"`$':
        texto = texto.replace(c, "\\\\" + c)
    return f'"{texto}"'


def escribir_autoarranque():
    """El acceso que abre la app al iniciar sesión (☰ → Abrir … al iniciar sesión)."""
    config.AUTOSTART.parent.mkdir(parents=True, exist_ok=True)
    config.AUTOSTART.write_text(
        f"[Desktop Entry]\nType=Application\nName={NOMBRE}\nExec={valor_exec(config.SCRIPT)}\nIcon={ID_APP}\n"
        "X-GNOME-Autostart-enabled=true\n",
        encoding="utf-8",
    )


_ULTIMO_AVISO = {}  # grupo → id del último aviso de ese grupo en el escritorio (para reemplazarlo)


def argumentos_aviso(titulo, texto, reemplaza=None):
    """Lo que se le pasa a notify-send. Con desktop-entry, GNOME y KDE saben que el aviso es de Zonda: le ponen su
    ícono y los juntan bajo su nombre (sin eso, cada aviso queda suelto, con un engranaje). El título es el nombre
    de un proyecto: va después de «--» para que uno que empiece con «-» no se lea como una opción."""
    argumentos = ["notify-send", "-a", NOMBRE, "-i", str(ICONO), "-h", f"string:desktop-entry:{ID_APP}", "-p"]
    if reemplaza:
        argumentos += ["-r", str(reemplaza)]
    return [*argumentos, "--", titulo, texto]


def avisar(titulo, texto, grupo=None):
    """Un aviso del escritorio. Los del mismo `grupo` (un proyecto) se reemplazan: si te vas un rato, al volver
    encuentras uno por proyecto, no una pila. Devuelve el hilo que espera a notify-send (las pruebas lo esperan).

    Con ZONDA_DIR puesto (las pruebas, las capturas del manual) nunca llega a tu escritorio: se anota en el archivo
    de ZONDA_AVISOS, si lo hay."""
    if os.environ.get("ZONDA_DIR"):
        destino = os.environ.get("ZONDA_AVISOS")
        if destino:
            with open(destino, "a", encoding="utf-8") as f:
                f.write(f"{titulo} | {texto}\n")
        return None
    try:
        proceso = subprocess.Popen(
            argumentos_aviso(titulo, texto, _ULTIMO_AVISO.get(grupo)),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        )
    except OSError:
        return None
    hilo = threading.Thread(target=_anotar_aviso, args=(proceso, grupo), daemon=True)
    hilo.start()
    return hilo


def _anotar_aviso(proceso, grupo):
    """Espera a notify-send (así no queda colgado) y guarda el id que le dio el escritorio al aviso."""
    try:
        salida, _ = proceso.communicate(timeout=30)
    except subprocess.TimeoutExpired:
        proceso.kill()
        proceso.communicate()
        return
    if grupo is not None and salida.strip().isdigit():
        _ULTIMO_AVISO[grupo] = int(salida.strip())


def limpiar_entorno():
    """Si Zonda se abrió desde dentro de otro Claude Code, no hay que pasarles sus variables a los paneles."""
    if "CLAUDECODE" not in os.environ:
        return
    for clave in list(os.environ):
        if clave == "CLAUDE_CONFIG_DIR":
            continue  # es tu configuración (dónde guarda Claude sus datos), no de la sesión de afuera
        if clave == "CLAUDECODE" or clave.startswith(("CLAUDE_", "MCP_")) or clave == "ANTHROPIC_BASE_URL":
            del os.environ[clave]


def procesos_de_sesion(sid):
    """Todos los procesos que arrancaron en la terminal de un panel (VTE le da su propia sesión)."""
    pids = []
    for entrada in os.listdir("/proc"):
        if not entrada.isdigit():
            continue
        try:
            with open(f"/proc/{entrada}/stat") as f:
                stat = f.read()
            if int(stat[stat.rfind(")") + 2 :].split()[3]) == sid:
                pids.append(int(entrada))
        except (OSError, ValueError, IndexError):
            pass
    return pids


_ENTORNO = None


def entorno_interactivo():
    """El entorno de tus terminales (PATH con nvm, ~/.local/bin, etc.) para git y claude lanzados desde la app.
    Así funcionan los hooks de git (husky, npx) igual que en una terminal."""
    global _ENTORNO
    if _ENTORNO is None:
        entorno = dict(os.environ)
        try:
            r = subprocess.run(
                [SHELL, "-ic", f'printf "\\n{MARCA_PATH}%s\\n" "$PATH"'],
                capture_output=True,
                text=True,
                timeout=20,
                stdin=subprocess.DEVNULL,
            )
            for linea in r.stdout.splitlines():
                if linea.startswith(MARCA_PATH) and len(linea) > len(MARCA_PATH):
                    entorno["PATH"] = linea[len(MARCA_PATH) :]
        except (OSError, subprocess.TimeoutExpired):
            pass
        _ENTORNO = entorno
    return _ENTORNO
