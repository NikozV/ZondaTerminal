"""Lo que Zonda corre aparte (push, pull, fetch, fusionar) no se queda esperando una clave en una terminal que no ves:
si abriste Zonda desde una terminal, ssh preguntaba ahí y el push no terminaba nunca."""

import os
import pty
import select
import shutil
import subprocess
import time

import pytest

from zonda import sistema


def test_git_y_ssh_no_preguntan_por_la_terminal(monkeypatch):
    monkeypatch.setattr(sistema, "_ENTORNO", {"PATH": "/usr/bin"})
    entorno = sistema.entorno_sin_preguntas({"GIT_SSH_COMMAND": "ssh -o BatchMode=yes"})
    assert entorno["GIT_TERMINAL_PROMPT"] == "0"
    assert entorno["SSH_ASKPASS_REQUIRE"] == "force"
    assert entorno["GIT_SSH_COMMAND"] == "ssh -o BatchMode=yes"  # lo que pide quien llama, manda
    assert "SSH_ASKPASS_REQUIRE" not in sistema._ENTORNO  # no se toca el de tus terminales


def test_si_elegiste_otra_cosa_manda_lo_tuyo(monkeypatch):
    monkeypatch.setattr(sistema, "_ENTORNO", {"SSH_ASKPASS_REQUIRE": "prefer"})
    assert sistema.entorno_sin_preguntas()["SSH_ASKPASS_REQUIRE"] == "prefer"


def en_una_terminal(argv, entorno, tope):
    """Corre argv con una terminal de verdad (como una Zonda abierta desde una). Devuelve (terminó, lo que mostró)."""
    madre, hija = pty.openpty()
    # setsid -c: su propia sesión, con la terminal falsa como terminal de control (de ahí lee ssh la contraseña)
    proceso = subprocess.Popen(["setsid", "-c", *argv], stdin=hija, stdout=hija, stderr=hija, env=entorno)
    os.close(hija)
    salida, limite = b"", time.monotonic() + tope
    try:
        while time.monotonic() < limite:
            listo, _, _ = select.select([madre], [], [], 0.1)
            if listo:
                try:
                    salida += os.read(madre, 4096)
                except OSError:  # el programa cerró la terminal
                    pass
            if proceso.poll() is not None:
                return True, salida.decode(errors="replace")
        proceso.kill()
        proceso.wait()
        return False, salida.decode(errors="replace")
    finally:
        os.close(madre)


@pytest.mark.skipif(not (shutil.which("ssh-keygen") and shutil.which("setsid")), reason="sin OpenSSH o sin setsid")
def test_una_clave_con_contrasena_no_se_queda_esperando(tmp_path, monkeypatch):
    clave = tmp_path / "clave"
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "secreta", "-C", "prueba", "-f", str(clave)], check=True)
    # Un «programa de claves» que no da ninguna (sin esto, en una máquina con ssh-askpass se abriría su ventana)
    base = {"PATH": os.environ["PATH"], "HOME": str(tmp_path), "SSH_ASKPASS": shutil.which("false")}
    argv = ["ssh-keygen", "-y", "-f", str(clave)]  # pide la contraseña igual que ssh antes de un push

    termino, salida = en_una_terminal(argv, base, tope=1.5)
    assert not termino and "passphrase" in salida.lower(), "sin nada, se queda preguntando (la prueba sirve)"

    monkeypatch.setattr(sistema, "_ENTORNO", base)
    termino, salida = en_una_terminal(argv, sistema.entorno_sin_preguntas(), tope=10)
    assert termino, f"con el entorno de Zonda termina enseguida, sin clave: {salida!r}"
    assert "Enter passphrase" not in salida
