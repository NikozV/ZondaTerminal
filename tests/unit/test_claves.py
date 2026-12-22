"""Lo que guarda tus claves (la caché de git, ssh-agent, gpg-agent) sigue vivo cuando Zonda cierra un panel."""

import subprocess
import sys

import pytest

from zonda.sistema import es_guardian_de_claves, guarda_claves


@pytest.mark.parametrize(
    "argumentos",
    [
        [b"/usr/lib/git-core/git", b"credential-cache--daemon", b"/home/ana/.cache/git/credential/socket"],
        [b"git", b"credential-cache--daemon", b"/tmp/socket"],
        [b"/usr/lib/git-core/git-credential-cache--daemon", b"/tmp/socket"],
        [b"ssh-agent", b"-s"],
        [b"/usr/bin/gpg-agent", b"--daemon"],
    ],
)
def test_sobreviven(argumentos):
    assert es_guardian_de_claves(argumentos)


@pytest.mark.parametrize(
    "argumentos",
    [
        [b"git", b"push"],
        [b"git", b"credential-cache", b"store"],  # el que habla con la caché: termina solo
        [b"man", b"ssh-agent"],
        [b"bash", b"-ic", b"git credential-cache--daemon"],
        [b"sleep", b"300"],
        [],
    ],
)
def test_no_sobreviven(argumentos):
    assert not es_guardian_de_claves(argumentos)


def test_un_proceso_de_verdad(tmp_path):
    socket = tmp_path / "cache" / "socket"
    socket.parent.mkdir(mode=0o700)
    datos = "protocol=https\nhost=ejemplo.test\nusername=prueba\npassword=falsa\n\n"
    subprocess.run(
        ["git", "credential-cache", "--socket", str(socket), "--timeout", "60", "store"], input=datos, text=True, check=True
    )
    try:
        demonios = [
            int(linea.split()[0])
            for linea in subprocess.run(
                ["pgrep", "-fl" if sys.platform == "darwin" else "-af", "credential-cache--daemon"],
                capture_output=True,
                text=True,
            ).stdout.splitlines()
            if str(socket) in linea
        ]
        assert demonios and guarda_claves(demonios[0])
        with subprocess.Popen(["sleep", "30"]) as otro:
            assert not guarda_claves(otro.pid)
            otro.kill()
    finally:
        subprocess.run(["git", "credential-cache", "--socket", str(socket), "exit"], check=False)
    assert not guarda_claves(999_999_999)  # uno que ya no existe
