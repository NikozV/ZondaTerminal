#!/bin/bash
# Un GNOME aparte y sin pantalla (Wayland), para probar Zonda con un mouse de verdad (ver raton.py): casa,
# configuración, bus y portapapeles propios. No toca tu sesión ni tu portapapeles, y no se ve en tu pantalla.
#
#   herramientas/escritorio/escritorio.sh .venv/bin/python mi_prueba.py
#
# Corre lo que le pases adentro, con WAYLAND_DISPLAY apuntando a ese GNOME y BASE con la carpeta de esta corrida
# (se borra al final si todo salió bien; ESCRITORIO_GUARDAR=1 la deja).
#
# Si gnome-shell se cae, Ubuntu muestra «error interno» (apport), aunque después se borre el informe de
# /var/crash y aunque el límite de core sea 0. Por eso se revisa todo antes de lanzarlo, y si algo no está bien
# se corta acá con un mensaje. Ya pasó: con una carpeta relativa, XDG_RUNTIME_DIR quedaba inválido y gnome-shell
# abortaba al crear su socket.
set -u

B=""
falla() {
    echo "escritorio.sh: $*" >&2
    [ -n "$B" ] && rm -rf "$B"
    exit 1
}

command -v gnome-shell > /dev/null || falla "no está gnome-shell"
command -v dbus-run-session > /dev/null || falla "no está dbus-run-session"
TEMPORAL=$(cd "${TMPDIR:-/tmp}" 2> /dev/null && pwd) || falla "no existe la carpeta temporal ${TMPDIR:-/tmp}"
B=$(mktemp -d "$TEMPORAL/zonda-escritorio.XXXX") || falla "no se pudo crear la carpeta de la corrida"
case "$B" in
    /*) ;;
    *) falla "la carpeta de la corrida no es absoluta: $B" ;;
esac
SOCKET=zprueba
# Un socket de Unix no puede tener una ruta de más de 107 caracteres: gnome-shell no podría crear el suyo
[ ${#B} -lt 90 ] || falla "la carpeta de la corrida tiene una ruta muy larga: $B"
mkdir -p "$B/home" "$B/rt" || falla "no se pudo preparar $B"
chmod 700 "$B/rt"
export BASE=$B

unset DISPLAY WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS XAUTHORITY GNOME_SETUP_DISPLAY DESKTOP_STARTUP_ID
export HOME=$B/home XDG_RUNTIME_DIR=$B/rt
export XDG_CONFIG_HOME=$B/home/.config XDG_DATA_HOME=$B/home/.local/share XDG_CACHE_HOME=$B/home/.cache
export XDG_STATE_HOME=$B/home/.state GSETTINGS_BACKEND=memory XDG_SESSION_TYPE=wayland LIBGL_ALWAYS_SOFTWARE=1

# Lo que gnome-shell necesita para su socket, revisado antes de lanzarlo
case "$XDG_RUNTIME_DIR" in
    /*) ;;
    *) falla "XDG_RUNTIME_DIR no es absoluto: $XDG_RUNTIME_DIR" ;;
esac
[ -d "$XDG_RUNTIME_DIR" ] && [ -O "$XDG_RUNTIME_DIR" ] || falla "XDG_RUNTIME_DIR no existe o no es tuyo: $XDG_RUNTIME_DIR"
[ "$(stat -c %a "$XDG_RUNTIME_DIR")" = 700 ] || falla "XDG_RUNTIME_DIR no es 0700: $XDG_RUNTIME_DIR"
[ ! -e "$XDG_RUNTIME_DIR/$SOCKET" ] || falla "ya hay un socket $SOCKET en $XDG_RUNTIME_DIR"
[ "${ESCRITORIO_SOLO_REVISAR:-}" = 1 ] && { echo "escritorio.sh: todo en orden ($B)"; rm -rf "$B"; exit 0; }

dbus-run-session -- bash -c '
gnome-shell --headless --no-x11 --unsafe-mode --virtual-monitor 1300x850 --wayland-display '"$SOCKET"' \
    > "$BASE/shell.log" 2>&1 &
G=$!
for _ in $(seq 100); do
    [ -S "$XDG_RUNTIME_DIR/'"$SOCKET"'" ] && break
    kill -0 $G 2> /dev/null || break
    sleep 0.2
done
if ! [ -S "$XDG_RUNTIME_DIR/'"$SOCKET"'" ]; then
    echo "escritorio.sh: gnome-shell no arrancó (mira $BASE/shell.log)" >&2
    kill $G 2> /dev/null
    exit 1
fi
sleep 3
export WAYLAND_DISPLAY='"$SOCKET"' GDK_BACKEND=wayland
"$@"
R=$?
kill $G
wait $G 2> /dev/null
exit $R' _ "$@"
R=$?
if [ $R = 0 ] && [ "${ESCRITORIO_GUARDAR:-}" != 1 ]; then
    rm -rf "$B"
else
    echo "escritorio.sh: los datos de esta corrida quedaron en $B" >&2
fi
exit $R
