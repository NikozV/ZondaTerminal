#!/bin/sh
# Agrega el repo apt de Zonda a tu sistema. Después: sudo apt install zonda
# Solo deja dos archivos: la clave con la que se comprueban los paquetes y la dirección del repo. Para quitarlo:
#   sudo rm /etc/apt/keyrings/zonda.asc /etc/apt/sources.list.d/zonda.list
set -eu

principal() {
    repo="${ZONDA_REPO_APT:-https://nikozv.github.io/ZondaTerminal/apt}"
    if [ "$(id -u)" != 0 ]; then
        echo "Hace falta sudo: escribe en /etc/apt." >&2
        exit 1
    fi
    if ! command -v apt-get >/dev/null; then
        echo "Este repo es para Ubuntu, Debian, Mint y otros con apt." >&2
        exit 1
    fi
    nueva="$(mktemp)"
    trap 'rm -f "$nueva"' EXIT
    if command -v wget >/dev/null; then
        wget -qO "$nueva" "$repo/zonda.asc"
    else
        curl -fsSL -o "$nueva" "$repo/zonda.asc"
    fi
    grep -q "BEGIN PGP PUBLIC KEY BLOCK" "$nueva" || { echo "No se pudo bajar la clave del repo." >&2; exit 1; }
    install -d -m 755 /etc/apt/keyrings
    install -m 644 "$nueva" /etc/apt/keyrings/zonda.asc
    echo "deb [signed-by=/etc/apt/keyrings/zonda.asc] $repo estable main" > /etc/apt/sources.list.d/zonda.list
    chmod 644 /etc/apt/sources.list.d/zonda.list
    apt-get update
    echo "Listo. Ahora: sudo apt install zonda"
}

principal  # al final: si la bajada se corta, no corre a medias
