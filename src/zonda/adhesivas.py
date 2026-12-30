"""Notas adhesivas: papelitos de colores con recordatorios, de un proyecto o generales (adhesivas.json).

Sin GTK: lo usan la columna de notas (ui/adhesivas.py) y las pruebas. Las horas son las de tu reloj, sin zona: «mañana
a las 9:00» son las 9 de donde estés.
"""

import json
import logging
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta

from zonda.archivos import escribir_texto
from zonda.config import DIR
from zonda.idioma import tr

log = logging.getLogger(__name__)

ARCHIVO = DIR / "adhesivas.json"
COLORES = {  # el primero es el de una nota nueva
    "amarillo": "#ffe27a",
    "rosa": "#ffb3cb",
    "verde": "#a9e3b4",
    "celeste": "#a8d8ff",
    "lila": "#d9c2ff",
}
DIAS = (tr("lun"), tr("mar"), tr("mié"), tr("jue"), tr("vie"), tr("sáb"), tr("dom"))
MESES = tr("ene feb mar abr may jun jul ago sep oct nov dic").split()


@dataclass
class Nota:
    texto: str = ""
    color: str = "amarillo"
    proyecto: str | None = None  # el nombre del proyecto donde está pegada; None: general, se ve en todos
    cuando: datetime | None = None  # el recordatorio
    avisada: bool = False  # el aviso del escritorio ya salió (el papelito sigue marcado hasta que lo resuelvas)
    id: str = field(default_factory=lambda: uuid.uuid4().hex)

    def recordar(self, cuando):
        """Pone el recordatorio para esa hora, o lo saca (None)."""
        self.cuando, self.avisada = cuando, False

    def vencida(self, ahora):
        return self.cuando is not None and self.cuando <= ahora


def _leida(datos):
    """Una Nota a partir de lo guardado, o None si no se entiende. Lo que está mal se descarta, pero el texto queda."""
    if not isinstance(datos, dict) or not isinstance(datos.get("texto"), str):
        return None
    nota = Nota(texto=datos["texto"])
    if datos.get("color") in COLORES:
        nota.color = datos["color"]
    if isinstance(datos.get("proyecto"), str) and datos["proyecto"]:
        nota.proyecto = datos["proyecto"]
    if isinstance(datos.get("id"), str) and datos["id"]:
        nota.id = datos["id"]
    try:
        nota.cuando = datetime.fromisoformat(datos["cuando"]).replace(tzinfo=None) if datos.get("cuando") else None
    except (TypeError, ValueError):
        nota.cuando = None
    nota.avisada = nota.cuando is not None and datos.get("avisada") is True
    return nota


class Tablero:
    """Todas tus notas, la más nueva primero."""

    def __init__(self, ruta=ARCHIVO):
        self.ruta = ruta
        self.notas = []
        self.apartado = None  # si el archivo estaba dañado, adónde fue a parar
        self._leer()

    def _leer(self):
        try:
            datos = json.loads(self.ruta.read_text(encoding="utf-8"))
            notas = datos["notas"] if isinstance(datos, dict) else None
            if not isinstance(notas, list):
                raise ValueError(tr("no tiene la lista de notas"))
        except FileNotFoundError:
            return
        except (OSError, ValueError, KeyError):
            # Se aparta en lugar de empezar de cero encima: al guardar se perderían tus notas
            apartado = self.ruta.with_name(f"adhesivas-copia-rota-{datetime.now():%Y%m%d-%H%M%S}.json")
            log.exception("no pude leer las notas adhesivas: quedan en %s", apartado)
            try:
                self.ruta.rename(apartado)
                self.apartado = apartado
            except OSError:
                log.exception("tampoco pude apartarlas")
            return
        self.notas = [n for n in map(_leida, notas) if n]

    def guardar(self):
        """Las vacías no se guardan: son un «+» del que te arrepentiste."""
        notas = []
        for n in self.notas:
            if n.texto.strip() or n.cuando:
                notas.append(asdict(n) | {"cuando": n.cuando.isoformat(timespec="minutes") if n.cuando else None})
        escribir_texto(self.ruta, json.dumps({"version": 1, "notas": notas}, indent=2, ensure_ascii=False) + "\n", privado=True)

    def crear(self, proyecto=None):
        nota = Nota(proyecto=proyecto)
        self.notas.insert(0, nota)
        return nota

    def borrar(self, nota):
        """La saca y devuelve dónde estaba, para poder reponerla."""
        indice = self.notas.index(nota)
        self.notas.pop(indice)
        return indice

    def reponer(self, nota, indice):
        self.notas.insert(min(indice, len(self.notas)), nota)

    def en_proyecto(self, nombre):
        return [n for n in self.notas if n.proyecto == nombre]

    def generales(self, proyectos):
        """Las generales y las de un proyecto que ya no está en Zonda: si no, no se verían en ningún lado."""
        return [n for n in self.notas if n.proyecto not in proyectos]

    def vencidas(self, ahora):
        return [n for n in self.notas if n.vencida(ahora)]

    def por_avisar(self, ahora):
        """Las que llegaron a su hora y todavía no se avisaron. Las deja avisadas: cada una avisa una sola vez."""
        nuevas = [n for n in self.vencidas(ahora) if not n.avisada]
        for n in nuevas:
            n.avisada = True
        return nuevas


# ------------------------------------------------------------------ las horas, en palabras
def _a_las(dia, hora):
    return dia.replace(hour=hora, minute=0, second=0, microsecond=0)


def opciones(ahora):
    """Lo que ofrece la campanita: [(texto, hora), …]."""
    ahora = ahora.replace(second=0, microsecond=0)
    salida = [(tr("En 30 minutos"), ahora + timedelta(minutes=30)), (tr("En 1 hora"), ahora + timedelta(hours=1))]
    if ahora < _a_las(ahora, 17):
        salida.append((tr("Hoy a las 18:00"), _a_las(ahora, 18)))
    salida.append((tr("Mañana a las 9:00"), _a_las(ahora + timedelta(days=1), 9)))
    hasta_el_lunes = 7 - ahora.weekday()
    if hasta_el_lunes > 1:  # un domingo, el lunes es mañana
        salida.append((tr("El lunes a las 9:00"), _a_las(ahora + timedelta(days=hasta_el_lunes), 9)))
    return salida


def describir(cuando, ahora):
    """Corto, para el pie de la nota: «hoy 18:00», «mañana 9:00», «vie 9:00», «24 dic 9:00»; si ya pasó, «hace 5 min»."""
    hora = f"{cuando.hour}:{cuando.minute:02}"
    fecha = f"{cuando.day} {MESES[cuando.month - 1]}" + (f" {cuando.year}" if cuando.year != ahora.year else "")
    dias = (cuando.date() - ahora.date()).days
    if cuando <= ahora:
        minutos = int((ahora - cuando).total_seconds() // 60)
        if minutos < 60:
            return tr("hace {minutos} min", minutos=minutos) if minutos else tr("ahora")
        if dias == 0:
            return tr("hace {minutos} h", minutos=minutos // 60)
        return tr("ayer {hora}", hora=hora) if dias == -1 else f"{fecha} {hora}"
    if dias < 2:
        return f"{tr('mañana') if dias else tr('hoy')} {hora}"
    return f"{DIAS[cuando.weekday()] if dias < 7 else fecha} {hora}"
