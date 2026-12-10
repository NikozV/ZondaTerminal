#!/bin/bash
# Prueba Zonda Terminal en un Mac y arma un informe para mandar de vuelta.
#
# No toca tu configuración, tus proyectos ni tus agentes: usa una carpeta de datos temporal con un proyecto de
# prueba, y no instala nada fuera de una carpeta temporal. Al final deja en el Escritorio:
#   zonda-mac-informe.tar.gz   (versiones, resultados de las pruebas, el registro de Zonda y una foto de su ventana)
#
# Uso, desde la carpeta del repo:   bash herramientas/mac/probar.sh
set -u
cd "$(dirname "$0")/../.." || exit 1
REPO="$(pwd)"
INFORME="$HOME/Desktop/zonda-mac-informe"
TMP="$(mktemp -d)"
rm -rf "$INFORME"
mkdir -p "$INFORME"
paso() { printf '\n→ %s\n' "$1"; }
anotar() { printf '\n== %s\n' "$1" >> "$INFORME/sistema.txt"; }

paso "1/4 Qué hay instalado"
{
  echo "== Sistema"
  sw_vers
  uname -m
  echo
  echo "== Homebrew"
  brew --version 2>&1 | head -1
  brew list --versions gtk+3 vte3 pygobject3 adwaita-icon-theme librsvg 2>&1
  echo
  echo "== Rama de Zonda"
  git -C "$REPO" log --oneline -1 2>&1
} > "$INFORME/sistema.txt" 2>&1

PY=""
for candidato in "$(command -v python3 || true)" /opt/homebrew/bin/python3 /usr/local/bin/python3; do
  if [ -n "$candidato" ] && [ -x "$candidato" ] && "$candidato" -c \
    'import gi; gi.require_version("Gtk", "3.0"); gi.require_version("Vte", "2.91"); from gi.repository import Gtk, Vte' \
    2>/dev/null; then
    PY="$candidato"
    break
  fi
done
anotar "Python con GTK y VTE"
if [ -z "$PY" ]; then
  echo "NINGUNO: falta brew install gtk+3 vte3 pygobject3 adwaita-icon-theme librsvg" | tee -a "$INFORME/sistema.txt"
  echo "Instálalo con Homebrew y vuelve a correr este script." >&2
  exit 1
fi
"$PY" -c 'import sys, gi
gi.require_version("Gtk", "3.0")
gi.require_version("Vte", "2.91")
from gi.repository import GLib, Gtk, Vte
print("Python", sys.version.split()[0], sys.executable)
print("GTK", Gtk.get_major_version(), Gtk.get_minor_version(), Gtk.get_micro_version())
print("VTE", Vte.get_major_version(), Vte.get_minor_version(), Vte.get_micro_version())
print("GLib", GLib.MAJOR_VERSION, GLib.MINOR_VERSION, GLib.MICRO_VERSION)
try:
    gi.require_version("WebKit2", "4.1")
    print("WebKitGTK: sí")
except ValueError:
    print("WebKitGTK: no (las notas se abren para editar)")' >> "$INFORME/sistema.txt" 2>&1

paso "2/4 Pruebas automáticas (tardan un minuto)"
"$PY" -m venv --system-site-packages "$TMP/venv" > /dev/null 2>&1
"$TMP/venv/bin/pip" install -q pytest > /dev/null 2>&1
"$TMP/venv/bin/python" -m pytest -q -p no:cacheprovider tests/unit > "$INFORME/pruebas.txt" 2>&1
tail -1 "$INFORME/pruebas.txt"

paso "3/4 Lo propio de Mac: procesos, carpeta de una terminal, avisos"
"$PY" - > "$INFORME/mac.txt" 2>&1 <<'PRUEBA'
import os, subprocess, sys, time
sys.path.insert(0, "src")
from zonda import plataforma as p
print("ES_MAC:", p.ES_MAC)
hijo = subprocess.Popen(["sleep", "5"], cwd="/tmp", start_new_session=True)
time.sleep(0.3)
print("carpeta de un proceso (tiene que ser /tmp o /private/tmp):", p.carpeta_de(hijo.pid))
print("   por libproc:", p._carpeta_libproc(hijo.pid), "| por lsof:", p._carpeta_lsof(hijo.pid))
print("comando de un proceso (tiene que empezar con sleep):", p.comando_de(hijo.pid))
print("¿lo encuentra entre los de su sesión?", hijo.pid in p.procesos_de_sesion(os.getsid(hijo.pid)))
hijo.kill()
r = subprocess.run(p.comando_aviso("Zonda Terminal", "Prueba de aviso: si ves esto, los avisos andan", "Zonda", "x"),
                   capture_output=True, text=True)
print("aviso del escritorio:", "enviado" if r.returncode == 0 else f"falló: {r.stderr.strip()}")
print("atajo de ejemplo:", p.teclas("Ctrl+Shift+T"))
PRUEBA
cat "$INFORME/mac.txt"

paso "4/4 Zonda de verdad, con un proyecto de prueba (se abre una ventana unos 25 segundos: no la cierres)"
DATOS="$TMP/datos"
PROYECTO="$TMP/proyecto-prueba"
mkdir -p "$DATOS" "$PROYECTO"
echo "Hola desde Zonda en Mac" > "$PROYECTO/LEEME.txt"
cat > "$DATOS/proyectos.json" <<JSON
{"proyectos": [{"nombre": "proyecto-prueba", "ruta": "$PROYECTO", "paneles": ["", "echo hola-desde-zonda; sw_vers -productVersion; ls"]}]}
JSON
cat > "$DATOS/sesion.json" <<JSON
{"version": 1, "ventana": {"ancho": 1200, "alto": 760}, "seleccionado": "proyecto-prueba"}
JSON
ZONDA_DIR="$DATOS" ZONDA_TAREAS="$TMP/tareas" ZONDA_CAPTURA="$INFORME/ventana.png" ZONDA_CAPTURA_SEG=12 \
  "$PY" bin/zonda > "$INFORME/zonda-salida.txt" 2>&1 &
ZONDA=$!
sleep 25
kill "$ZONDA" 2> /dev/null
sleep 3
kill -9 "$ZONDA" 2> /dev/null
cp "$DATOS/zonda.log" "$INFORME/" 2> /dev/null
[ -f "$INFORME/ventana.png" ] && echo "foto de la ventana: sí" || echo "foto de la ventana: no (mira zonda-salida.txt)"

tar -czf "$HOME/Desktop/zonda-mac-informe.tar.gz" -C "$HOME/Desktop" zonda-mac-informe
rm -rf "$TMP"
printf '\nListo. Mándale a quien te pasó Zonda este archivo:\n   %s\n' "$HOME/Desktop/zonda-mac-informe.tar.gz"
printf 'Lleva versiones, resultados y una foto de la ventana de prueba; nada de tus proyectos ni tu configuración.\n'
