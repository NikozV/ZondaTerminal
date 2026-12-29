#!/usr/bin/env bash
# Arma el .deb de Zonda (lo que está en el último commit, no lo que tengas sin guardar) y lo deja en CARPETA.
#   empaquetado/deb.sh CARPETA
# Necesita:  sudo apt install build-essential debhelper dh-python
set -euo pipefail
ORIGEN="$(cd "$(dirname "$0")/.." && pwd)"
[[ $# == 1 ]] || { echo "Uso: $0 CARPETA" >&2; exit 2; }
mkdir -p "$1"
SALIDA="$(cd "$1" && pwd)"
TRABAJO="$(mktemp -d)"
trap 'rm -rf "$TRABAJO"' EXIT
ARBOL="$TRABAJO/zonda"
mkdir "$ARBOL"
git -C "$ORIGEN" archive HEAD src bin empaquetado LICENSE README.md | tar -x -C "$ARBOL"
mv "$ARBOL/empaquetado/debian" "$ARBOL/debian"
VERSION="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$ARBOL/src/zonda/__init__.py")"
# La fecha del último cambio de lo que va en el paquete: el mismo código da siempre el mismo .deb
export SOURCE_DATE_EPOCH="$(git -C "$ORIGEN" log -1 --format=%ct -- src bin empaquetado LICENSE)"
cat > "$ARBOL/debian/changelog" <<CAMBIOS
zonda ($VERSION) unstable; urgency=medium

  * Zonda $VERSION: https://github.com/NikozV/ZondaTerminal/blob/v$VERSION/src/zonda/novedades.md

 -- NikozV <42422704+NikozV@users.noreply.github.com>  $(LC_ALL=C date -u -R -d "@$SOURCE_DATE_EPOCH")
CAMBIOS
(cd "$ARBOL" && dpkg-buildpackage -b -us -uc -tc >&2)
cp "$TRABAJO/zonda_${VERSION}_all.deb" "$SALIDA/"
echo "$SALIDA/zonda_${VERSION}_all.deb"
