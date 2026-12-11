#!/usr/bin/env bash
# Instala Zonda Terminal (la app) y zt (el comando) en tu usuario. No necesita sudo.
#   el paquete   → ~/.local/share/zonda/zonda
#   los comandos → ~/.local/bin/zonda y ~/.local/bin/zt
#   el ícono y el acceso en el menú de aplicaciones
# Si tenías Orquesta (el nombre anterior), no se toca mientras esté abierta: la primera vez que abras Zonda Terminal
# se pasan tus proyectos y sesiones, y se borra la instalación vieja.
set -euo pipefail
ORIGEN="$(cd "$(dirname "$0")" && pwd)"
DESTINO="$HOME/.local/share/zonda"
ID="ar.zonda.Terminal"

# Antes de instalar, lo que Zonda necesita del sistema (src/zonda/dependencias.py). Si falta algo y estás en una
# terminal, te ofrece instalarlo con apt (te pregunta antes). Si no hay terminal (el actualizador de la app corre
# este script por su cuenta), solo avisa. Sin lo obligatorio no se instala: quedaría una Zonda que no arranca.
PYTHON=/usr/bin/python3  # el mismo con el que arranca Zonda (bin/zonda)
if [[ ! -x "$PYTHON" ]]; then
    echo "Zonda necesita Python 3 en $PYTHON. En Ubuntu o Debian: sudo apt install python3" >&2
    exit 1
fi
dependencias() { "$PYTHON" -I "$ORIGEN/src/zonda/dependencias.py" "$@"; }
paquetes="$(dependencias --apt)"
if [[ -n "$paquetes" ]]; then
    dependencias || true  # el detalle de lo que falta
    if [[ -t 0 && -t 1 ]] && command -v apt-get >/dev/null; then
        read -r -p "¿Los instalo ahora? Se usa: sudo apt install $paquetes [S/n] " respuesta || respuesta=n
        if [[ -z "$respuesta" || "$respuesta" == [sSyY]* ]]; then
            # shellcheck disable=SC2086  # separados a propósito: son nombres de paquetes de dependencias.py
            sudo apt-get install -y $paquetes || echo "No se pudieron instalar." >&2
        else
            echo "Cuando quieras: sudo apt install $paquetes"
        fi
    elif command -v apt-get >/dev/null; then
        echo "Para instalarlos: sudo apt install $paquetes"
    else
        echo "Instálalos con el gestor de paquetes de tu distribución (los nombres son los de Debian y Ubuntu)."
    fi
    if ! dependencias >/dev/null; then
        echo "Zonda no se instaló: le falta lo obligatorio de arriba." >&2
        exit 1
    fi
fi

rm -rf "$DESTINO/zonda.nuevo"
mkdir -p "$DESTINO"
cp -r "$ORIGEN/src/zonda" "$DESTINO/zonda.nuevo"
find "$DESTINO/zonda.nuevo" -name __pycache__ -prune -exec rm -rf {} +
rm -rf "$DESTINO/zonda"
mv "$DESTINO/zonda.nuevo" "$DESTINO/zonda"   # se reemplaza de una vez: los hooks nunca ven medio paquete
install -Dm755 "$ORIGEN/bin/zonda" "$HOME/.local/bin/zonda"
install -Dm755 "$ORIGEN/bin/zt" "$HOME/.local/bin/zt"

ICONOS="$HOME/.local/share/icons/hicolor"
install -Dm644 "$ORIGEN/src/zonda/icono/zonda.svg" "$ICONOS/scalable/apps/$ID.svg"
gtk-update-icon-cache -q -t "$ICONOS" 2>/dev/null || true

APPS="$HOME/.local/share/applications"
mkdir -p "$APPS"
rm -f "$APPS/orquesta.desktop" "$APPS/ar.orquesta.App.desktop"   # los accesos de Orquesta, el nombre anterior
# Exec va entre comillas (si no, se rompe con una carpeta personal con espacios). Dentro de las comillas, la
# especificación de los .desktop pide \\\\ para una barra y \\ delante de " ` $.
EXEC_ZONDA="\"$(printf '%s' "$HOME/.local/bin/zonda" | sed -e 's/\\/\\\\\\\\/g' -e 's/["`$]/\\\\&/g')\""
cat > "$APPS/$ID.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Zonda Terminal
GenericName=Terminales y agentes de código
Comment=Tus proyectos con sus terminales y su agente (Claude Code, Codex o Gemini), siempre como los dejaste
Keywords=terminal;claude;codex;gemini;agente;git;orquesta;
Exec=$EXEC_ZONDA
Icon=$ID
Terminal=false
Categories=Development;TerminalEmulator;
StartupWMClass=$ID
DESKTOP
update-desktop-database "$APPS" 2>/dev/null || true
echo "Listo: busca «Zonda Terminal» en tus aplicaciones o ejecuta: zonda"
if [ -d "$HOME/.config/orquesta" ]; then
  echo "Tenías Orquesta: ciérrala y abre Zonda Terminal; ahí se pasan tus proyectos, sesiones y conversaciones."
fi
