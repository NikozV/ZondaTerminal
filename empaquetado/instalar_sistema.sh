#!/usr/bin/env bash
# Copia Zonda a una carpeta que hace de «/», para armar un paquete (.deb, AUR, .rpm). No es para instalarla en tu PC:
# eso lo hace instalar.sh, en tu usuario.
#
#   instalar_sistema.sh DESTINO GESTOR     GESTOR: apt, aur o dnf (src/zonda/gestor.py)
#
# GESTOR queda anotado en el paquete: con eso Zonda sabe que de actualizarla se encarga él.
set -euo pipefail
ORIGEN="$(cd "$(dirname "$0")/.." && pwd)"
if [[ $# != 2 || -z "$1" || ! "$2" =~ ^(apt|aur|dnf)$ ]]; then
    echo "Uso: $0 DESTINO apt|aur|dnf" >&2
    exit 2
fi
USR="$1/usr"
ID="ar.zonda.Terminal"
umask 022

mkdir -p "$USR/share/zonda" "$USR/bin"
cp -r "$ORIGEN/src/zonda" "$USR/share/zonda/zonda"
find "$USR/share/zonda" -name __pycache__ -prune -exec rm -rf {} +
rm -rf "$USR/share/zonda/zonda/CANAL" "$USR/share/zonda/zonda/mac"
printf '%s\n' "$2" > "$USR/share/zonda/zonda/GESTOR"
chmod -R u=rwX,go=rX "$USR/share/zonda"
for comando in zonda zt; do
    { echo '#!/usr/bin/python3'; tail -n +2 "$ORIGEN/bin/$comando"; } > "$USR/bin/$comando"
    chmod 755 "$USR/bin/$comando"
done
install -Dm644 "$ORIGEN/src/zonda/icono/zonda.svg" "$USR/share/icons/hicolor/scalable/apps/$ID.svg"
install -Dm644 "$ORIGEN/empaquetado/$ID.desktop" "$USR/share/applications/$ID.desktop"
