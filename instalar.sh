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
    *) echo "Uso / usage: $0 [--beta]" >&2; exit 2 ;;
esac
if [[ -n "$BETA" ]]; then
    SUFIJO="-beta"; ID="ar.zonda.Terminal.Beta"; NOMBRE="Zonda Beta"; ICONO="zonda-beta.svg"
else
    SUFIJO=""; ID="ar.zonda.Terminal"; NOMBRE="Zonda"; ICONO="zonda.svg"
fi
DESTINO="$HOME/.local/share/zonda$SUFIJO"
LANZADOR="$HOME/.local/bin/zonda$SUFIJO"

# El idioma de los mensajes, con las reglas de la app (src/zonda/idioma.py): el que elegiste en Ajustes o el de tu
# sistema, y si no es español, inglés. Se resuelve acá porque el primer mensaje puede ser que falta Python.
idioma_del_sistema() {
    local valor="${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}" preferidos
    if [[ -z "$valor" && "$(uname)" == Darwin ]]; then  # abierta desde el Dock no recibe LANG
        valor="$(defaults read -g AppleLanguages 2>/dev/null | sed -n 's/^[ "]*\([A-Za-z][A-Za-z_-]*\).*/\1/p' | head -n 1 || true)"
    elif [[ "${valor%%.*}" != C && "${valor%%.*}" != POSIX ]]; then
        preferidos="${LANGUAGE:-}"
        while [[ "$preferidos" == :* ]]; do preferidos="${preferidos#:}"; done
        valor="${preferidos:-$valor}"  # LANGUAGE es una lista: vale el primero
    fi
    case "$valor" in [eE][sS]*) echo es ;; *) echo en ;; esac
}
IDIOMA="${ZONDA_IDIOMA:-}"
if [[ "$IDIOMA" != es && "$IDIOMA" != en ]]; then
    IDIOMA="$(cat "${ZONDA_DIR:-$HOME/.config/zonda$SUFIJO}/idioma" 2>/dev/null || true)"
fi
if [[ "$IDIOMA" != es && "$IDIOMA" != en ]]; then IDIOMA="$(idioma_del_sistema)"; fi
decir() {  # decir «en español» «en inglés»
    if [[ "$IDIOMA" == es ]]; then printf '%s\n' "$1"; else printf '%s\n' "$2"; fi
}

# Antes de instalar, lo que Zonda necesita del sistema (src/zonda/dependencias.py). Si falta algo y estás en una
# terminal, te ofrece instalarlo con apt (te pregunta antes). Si no hay terminal (el actualizador de la app corre
# este script por su cuenta), solo avisa. Sin lo obligatorio no se instala: quedaría una Zonda que no arranca.
ES_MAC=""
if [[ "$(uname)" == Darwin ]]; then ES_MAC=1; fi
PYTHON=/usr/bin/python3  # el mismo con el que arranca Zonda (bin/zonda)
if [[ -n "$ES_MAC" ]]; then
    # El Python de Apple no trae GTK ni VTE: se busca uno que sí (el de Homebrew, o el de MacPorts, que no tiene un
    # python3 a secas).
    PYTHON=""
    for candidato in "$(command -v python3 || true)" /opt/homebrew/bin/python3 /usr/local/bin/python3 \
        /opt/local/bin/python3.1[1-9]; do
        if [[ -x "$candidato" ]] && "$candidato" -c \
            'import sys; assert sys.version_info >= (3, 11); import gi; gi.require_version("Gtk", "3.0"); gi.require_version("Vte", "2.91"); from gi.repository import Gtk, Vte' \
            2>/dev/null; then
            PYTHON="$candidato"
            break
        fi
    done
    if [[ -z "$PYTHON" ]]; then
        FALTAN="brew install gtk+3 vte3 pygobject3 adwaita-icon-theme librsvg"
        decir "Falta GTK 3 o VTE. Instálalos con Homebrew:  $FALTAN" \
            "GTK 3 or VTE is missing. Install them with Homebrew:  $FALTAN" >&2
        exit 1
    fi
fi
if [[ ! -x "$PYTHON" ]]; then
    decir "Zonda necesita Python 3 en $PYTHON. En Ubuntu o Debian: sudo apt install python3" \
        "Zonda needs Python 3 at $PYTHON. On Ubuntu or Debian: sudo apt install python3" >&2
    exit 1
fi
dependencias() { ZONDA_IDIOMA="$IDIOMA" "$PYTHON" -I "$ORIGEN/src/zonda/dependencias.py" "$@"; }
paquetes=""
if [[ -z "$ES_MAC" ]]; then paquetes="$(dependencias --apt)"; fi  # en Mac ya se miró al buscar el Python
if [[ -n "$paquetes" ]]; then
    dependencias || true  # el detalle de lo que falta
    if [[ -t 0 && -t 1 ]] && command -v apt-get >/dev/null; then
        read -r -p "$(decir "¿Los instalo ahora? Se usa: sudo apt install $paquetes [S/n]" \
            "Install them now? This runs: sudo apt install $paquetes [Y/n]") " respuesta || respuesta=n
        if [[ -z "$respuesta" || "$respuesta" == [sSyY]* ]]; then
            # shellcheck disable=SC2086  # separados a propósito: son nombres de paquetes de dependencias.py
            sudo apt-get install -y $paquetes || decir "No se pudieron instalar." "Could not install them." >&2
        else
            decir "Cuando quieras: sudo apt install $paquetes" "Whenever you like: sudo apt install $paquetes"
        fi
    elif command -v apt-get >/dev/null; then
        decir "Para instalarlos: sudo apt install $paquetes" "To install them: sudo apt install $paquetes"
    else
        decir "Instálalos con el gestor de paquetes de tu distribución (los nombres son los de Debian y Ubuntu)." \
            "Install them with your distribution's package manager (the names are the Debian and Ubuntu ones)."
    fi
    if ! dependencias >/dev/null; then
        decir "Zonda no se instaló: le falta lo obligatorio de arriba." \
            "Zonda was not installed: the required items above are missing." >&2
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
if [[ -n "$ES_MAC" ]]; then
  # --- Mac (en prueba): los comandos con el Python que se encontró y «Zonda.app» en tus Aplicaciones ---
  mkdir -p "$HOME/.local/bin"
  lanzador() {  # el mismo programa, con la primera línea apuntando a ese Python
    { printf '#!%s\n' "$PYTHON"; tail -n +2 "$ORIGEN/bin/$1"; } > "$2"
    chmod 755 "$2"
  }
  lanzador zonda "$LANZADOR"
  if [[ -z "$BETA" ]]; then
    lanzador zt "$HOME/.local/bin/zt"
  fi
  APP="$HOME/Applications/$NOMBRE.app"
  VERSION="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$ORIGEN/src/zonda/__init__.py")"
  rm -rf "$APP"
  mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
  printf '#!/bin/bash\nexec %q "$@"\n' "$LANZADOR" > "$APP/Contents/MacOS/zonda"
  chmod 755 "$APP/Contents/MacOS/zonda"
  cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>$NOMBRE</string>
  <key>CFBundleDisplayName</key><string>$NOMBRE</string>
  <key>CFBundleIdentifier</key><string>$ID</string>
  <key>CFBundleExecutable</key><string>zonda</string>
  <key>CFBundleIconFile</key><string>zonda</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>$VERSION</string>
  <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
PLIST
  # El ícono: del SVG a .icns, si están rsvg-convert (librsvg) e iconutil (viene con macOS). Al actualizarse, una Zonda
  # abierta desde el Dock o Spotlight corre esto sin las carpetas de Homebrew y MacPorts en el PATH.
  PATH="$PATH:/opt/homebrew/bin:/usr/local/bin:/opt/local/bin"
  if command -v rsvg-convert >/dev/null && command -v iconutil >/dev/null; then
    {
      SET="$(mktemp -d)/zonda.iconset"
      mkdir -p "$SET"
      for t in 16 32 128 256 512; do
        rsvg-convert -w "$t" -h "$t" "$ORIGEN/src/zonda/icono/$ICONO" -o "$SET/icon_${t}x${t}.png"
        rsvg-convert -w $((t * 2)) -h $((t * 2)) "$ORIGEN/src/zonda/icono/$ICONO" -o "$SET/icon_${t}x${t}@2x.png"
      done
      iconutil -c icns "$SET" -o "$APP/Contents/Resources/zonda.icns"
    } || decir "(no se pudo armar el ícono: la app anda igual)" "(could not build the icon: the app works all the same)"
  else
    decir "(falta rsvg-convert, de librsvg: la app queda sin su ícono, pero anda igual)" \
      "(rsvg-convert, from librsvg, is missing: the app has no icon, but works all the same)"
  fi
  # Quien manda los avisos: una app chica adentro de esta, para que salgan con el nombre y el ícono de Zonda y al tocarlos
  # la abran (src/zonda/mac/avisos.m). Se compila acá con las herramientas de Apple, que Homebrew y MacPorts ya piden. Se
  # mira antes con xcode-select: si no están, llamar a clang abre un cartel de macOS para instalarlas.
  AVISOS="$APP/Contents/Helpers/$NOMBRE.app"
  armar_avisos() {
    mkdir -p "$AVISOS/Contents/MacOS" "$AVISOS/Contents/Resources" &&
      /usr/bin/clang -fobjc-arc -Os -mmacosx-version-min=11.0 -framework AppKit -framework UserNotifications \
        "$ORIGEN/src/zonda/mac/avisos.m" -o "$AVISOS/Contents/MacOS/avisos" &&
      cat > "$AVISOS/Contents/Info.plist" <<PLIST &&
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>$NOMBRE</string>
  <key>CFBundleDisplayName</key><string>$NOMBRE</string>
  <key>CFBundleIdentifier</key><string>$ID.Avisos</string>
  <key>CFBundleExecutable</key><string>avisos</string>
  <key>CFBundleIconFile</key><string>zonda</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>$VERSION</string>
  <key>LSUIElement</key><true/>
</dict>
</plist>
PLIST
      { [[ ! -f "$APP/Contents/Resources/zonda.icns" ]] || cp "$APP/Contents/Resources/zonda.icns" "$AVISOS/Contents/Resources/"; } &&
      /usr/bin/codesign --force --sign - "$AVISOS" 2>/dev/null
  }
  if ! xcode-select -p >/dev/null 2>&1 || ! armar_avisos; then
    rm -rf "$APP/Contents/Helpers"
    decir "(no se pudo armar la app de los avisos: llegan igual, pero con el ícono del Editor de Scripts)" \
      "(could not build the notifications app: they still arrive, but with the Script Editor icon)"
  fi
  touch "$APP"
  # Con llaves: el bash de macOS (3.2) toma la » como parte del nombre de la variable
  decir "Listo: abre «${NOMBRE}» desde tus Aplicaciones (o con Spotlight), o ejecuta: zonda$SUFIJO" \
    "Done: open “${NOMBRE}” from your Applications (or with Spotlight), or run: zonda$SUFIJO"
  exit 0
fi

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
GenericName=Terminals and coding agents
GenericName[es]=Terminales y agentes de código
Comment=Your projects with their terminals and their agent (Claude Code, Codex, Gemini or OpenCode), always as you left them
Comment[es]=Tus proyectos con sus terminales y su agente (Claude Code, Codex, Gemini u OpenCode), siempre como los dejaste
Keywords=terminal;claude;codex;gemini;opencode;agente;agent;git;orquesta;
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
decir "Listo: busca «${NOMBRE}» en tus aplicaciones o ejecuta: zonda$SUFIJO" \
    "Done: look for “${NOMBRE}” in your applications or run: zonda$SUFIJO"
if [[ -z "$BETA" && -d "$HOME/.config/orquesta" ]]; then
  decir "Tenías Orquesta: ciérrala y abre Zonda; ahí se pasan tus proyectos, sesiones y conversaciones." \
    "You had Orquesta: close it and open Zonda; your projects, sessions and conversations are moved then."
fi
