"""La carpeta de datos de Zonda. Aparte de config.py para que el idioma se pueda leer antes que cualquier texto."""

import os
import sys
from pathlib import Path

from zonda import SUFIJO

HOME = Path.home()
# Las terminales de Zonda les pasan su carpeta a los hooks como ZONDA_DATOS, que solo lee el modo hook: como ZONDA_DIR,
# una Zonda abierta desde esa terminal (o la Beta desde la estable) se abría aparte sobre los mismos datos.
_DATOS_DEL_PANEL = os.environ.get("ZONDA_DATOS") if sys.argv[1:2] == ["--hook"] else None
DIR = Path(os.environ.get("ZONDA_DIR") or _DATOS_DEL_PANEL or HOME / ".config" / f"zonda{SUFIJO}")
