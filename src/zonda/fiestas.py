"""El ícono de las fiestas: el de siempre con un gorrito (icono/navidad/), del 8 de diciembre al 6 de enero.

Se pone y se saca solo, por la fecha: no hace falta publicar una versión para volver al original, que queda intacto.
Los dibujos los arma herramientas/icono_navidad.py."""

import logging
import os
import subprocess
from datetime import date

from zonda import ICONO, ID_APP, config
from zonda.archivos import escribir_bytes

log = logging.getLogger(__name__)
DESDE, HASTA = (12, 8), (1, 6)  # (mes, día): del armado del arbolito a Reyes, los dos incluidos
CON_GORRO = ICONO.parent / "navidad" / ICONO.name


def hoy():
    """La fecha de hoy, o la de ZONDA_HOY (AAAA-MM-DD). Con una carpeta de datos elegida a mano (las pruebas, las
    capturas del manual) y sin ZONDA_HOY, None: ahí el ícono es siempre el original, se corran el mes que se corran."""
    if os.environ.get("ZONDA_HOY"):
        return date.fromisoformat(os.environ["ZONDA_HOY"])
    return None if os.environ.get("ZONDA_DIR") else date.today()


def en_fiestas(dia):
    return dia is not None and ((dia.month, dia.day) >= DESDE or (dia.month, dia.day) <= HASTA)


def icono():
    """El ícono que toca hoy: lo usan la ventana, el Dock de Mac, los avisos, «Acerca de» y las novedades."""
    return CON_GORRO if en_fiestas(hoy()) and CON_GORRO.is_file() else ICONO


def poner_en_el_menu(destino=None):
    """Deja en el menú de aplicaciones (y el dock) el ícono que toca hoy: instalar.sh copia siempre el original.

    Solo cambia uno de los nuestros por el otro: si pusiste un ícono propio, o no está instalada, no toca nada.
    Devuelve si lo cambió."""
    if destino is None:
        if os.environ.get("ZONDA_DIR"):
            return False
        destino = config.HOME / ".local/share/icons/hicolor/scalable/apps" / f"{ID_APP}.svg"
    try:
        puesto, toca = destino.read_bytes(), icono().read_bytes()
        nuestros = [r.read_bytes() for r in (ICONO, CON_GORRO) if r.is_file()]
        if destino.is_symlink() or puesto == toca or puesto not in nuestros:
            return False
        escribir_bytes(destino, toca)
        # Sin esto, el escritorio seguiría con el que tiene en su caché
        subprocess.run(["gtk-update-icon-cache", "-q", "-t", str(destino.parents[2])], capture_output=True, timeout=20)
    except FileNotFoundError:  # no está instalada (corre desde el repo), o no hay gtk-update-icon-cache
        return False
    except (OSError, subprocess.TimeoutExpired) as e:
        log.warning("no se pudo cambiar el ícono del menú: %s", e)
        return False
    return True
