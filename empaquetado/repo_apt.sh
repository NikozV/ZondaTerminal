#!/usr/bin/env bash
# Arma en CARPETA el repo apt de Zonda, firmado, con ese .deb. Va dentro de la página web, en apt/ (GitHub Pages).
#   empaquetado/repo_apt.sh ZONDA.deb CARPETA
# Firma con la clave privada que haya en GNUPGHOME: tiene que ser una sola, la del repo.
# Necesita:  sudo apt install apt-utils gnupg
set -euo pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
[[ $# == 2 && -f "$1" ]] || { echo "Uso: $0 ZONDA.deb CARPETA" >&2; exit 2; }
[[ -n "${GNUPGHOME:-}" ]] || { echo "Falta GNUPGHOME: la carpeta con la clave del repo (nunca la tuya de siempre)." >&2; exit 2; }
CLAVES="$(gpg --batch --list-secret-keys --with-colons | awk -F: '$1 == "sec" {sec = 1} $1 == "fpr" && sec {print $10; sec = 0}')"
[[ "$(wc -w <<<"$CLAVES")" == 1 ]] || { echo "En GNUPGHOME tiene que haber una sola clave privada." >&2; exit 1; }

DEB="$(realpath "$1")"
rm -rf "$2"
mkdir -p "$2/pool"
cd "$2"
cp "$DEB" pool/
# El paquete sirve para todas las arquitecturas: cada una tiene su lista, que es la que apt busca
ARQUITECTURAS="amd64 arm64 armhf i386 riscv64"
apt-ftparchive packages pool > lista
for a in $ARQUITECTURAS; do
    mkdir -p "dists/estable/main/binary-$a"
    cp lista "dists/estable/main/binary-$a/Packages"
    gzip -9nk "dists/estable/main/binary-$a/Packages"
done
rm lista
apt-ftparchive -o APT::FTPArchive::Release::Origin=Zonda -o APT::FTPArchive::Release::Label=Zonda \
    -o APT::FTPArchive::Release::Suite=estable -o APT::FTPArchive::Release::Codename=estable \
    -o APT::FTPArchive::Release::Architectures="$ARQUITECTURAS" -o APT::FTPArchive::Release::Components=main \
    release dists/estable > Release
mv Release dists/estable/
gpg --batch --yes --local-user "$CLAVES" --digest-algo SHA512 --clearsign -o dists/estable/InRelease dists/estable/Release
gpg --batch --yes --local-user "$CLAVES" --digest-algo SHA512 -abs -o dists/estable/Release.gpg dists/estable/Release
gpg --batch --armor --export "$CLAVES" > zonda.asc
cp "$AQUI/agregar-repo.sh" .
