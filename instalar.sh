#!/usr/bin/env bash
# Instala Zonda (la app) y zt (el comando) en tu usuario. No necesita sudo.
#   el paquete   → ~/.local/share/zonda/zonda
#   los comandos → ~/.local/bin/zonda y ~/.local/bin/zt
#   el ícono y el acceso en el menú de aplicaciones
# Si tenías Orquesta (el nombre anterior), no se toca mientras esté abierta: la primera vez que abras Zonda
# se pasan tus proyectos y sesiones, y se borra la instalación vieja.
#
# Con --beta instala la Zonda Beta (lo que hay en esta carpeta, normalmente develop), al lado de la estable y sin
# tocarla: ~/.local/share/zonda-beta, el comando zonda-beta, su ícono con la etiqueta BETA y su acceso en el menú.
# Guarda sus datos aparte (~/.config/zonda-beta) y se actualiza sola desde develop.
set -euo pipefail
ORIGEN="$(cd "$(dirname "$0")" && pwd)"
case "${1:-}" in
    "") BETA="" ;;
    --beta) BETA=1 ;;
    *) echo "Uso: $0 [--beta]" >&2; exit 2 ;;
esac
if [[ -n "$BETA" ]]; then
    SUFIJO="-beta"; ID="ar.zonda.Terminal.Beta"; NOMBRE="Zonda Beta"; ICONO="zonda-beta.svg"
else
    SUFIJO=""; ID="ar.zonda.Terminal"; NOMBRE="Zonda"; ICONO="zonda.svg"
fi
DESTINO="$HOME/.local/share/zonda$SUFIJO"
LANZADOR="$HOME/.local/bin/zonda$SUFIJO"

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
rm -f "$DESTINO/zonda.nuevo/CANAL"
if [[ -n "$BETA" ]]; then
    # La marca de la Beta: el paquete se sabe Beta (nombre, datos aparte) y de qué commit salió (para actualizarse)
    commit=""
    if [[ -e "$ORIGEN/.git" ]]; then  # un clon (el actualizador baja uno); si no, la Beta no sabe de qué commit salió
        commit="$(git -C "$ORIGEN" rev-parse --verify --quiet HEAD 2>/dev/null || true)"
    fi
    printf 'beta\n%s\n' "$commit" > "$DESTINO/zonda.nuevo/CANAL"
fi
rm -rf "$DESTINO/zonda"
mv "$DESTINO/zonda.nuevo" "$DESTINO/zonda"   # se reemplaza de una vez: los hooks nunca ven medio paquete
install -Dm755 "$ORIGEN/bin/zonda" "$LANZADOR"
if [[ -z "$BETA" ]]; then
    install -Dm755 "$ORIGEN/bin/zt" "$HOME/.local/bin/zt"
fi

ICONOS="$HOME/.local/share/icons/hicolor"
install -Dm644 "$ORIGEN/src/zonda/icono/$ICONO" "$ICONOS/scalable/apps/$ID.svg"
gtk-update-icon-cache -q -t "$ICONOS" 2>/dev/null || true

APPS="$HOME/.local/share/applications"
mkdir -p "$APPS"
if [[ -z "$BETA" ]]; then
    rm -f "$APPS/orquesta.desktop" "$APPS/ar.orquesta.App.desktop"   # los accesos de Orquesta, el nombre anterior
fi
# Exec va entre comillas (si no, se rompe con una carpeta personal con espacios). Dentro de las comillas, la
# especificación de los .desktop pide \\\\ para una barra y \\ delante de " ` $.
EXEC_ZONDA="\"$(printf '%s' "$LANZADOR" | sed -e 's/\\/\\\\\\\\/g' -e 's/["`$]/\\\\&/g')\""
cat > "$APPS/$ID.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=$NOMBRE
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
# Si la abres al iniciar sesión, ese acceso tiene su propio nombre: hasta la 0.17 decía «Zonda Terminal»
AUTOARRANQUE="${XDG_CONFIG_HOME:-$HOME/.config}/autostart/zonda$SUFIJO.desktop"
if [[ -f "$AUTOARRANQUE" ]]; then
    sed -i "s/^Name=Zonda Terminal.*/Name=$NOMBRE/" "$AUTOARRANQUE"
fi
echo "Listo: busca «$NOMBRE» en tus aplicaciones o ejecuta: zonda$SUFIJO"
if [[ -z "$BETA" && -d "$HOME/.config/orquesta" ]]; then
  echo "Tenías Orquesta: ciérrala y abre Zonda; ahí se pasan tus proyectos, sesiones y conversaciones."
fi
