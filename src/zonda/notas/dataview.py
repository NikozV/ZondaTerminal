"""Un subconjunto de Dataview: TABLE, LIST y TASK."""

import datetime
import functools
import logging
import os
import re
import time
from re import _parser as _sre  # para revisar la forma de una expresión antes de usarla (ver regex_segura)
from urllib.parse import urlencode

from zonda.idioma import tr
from zonda.notas.markdown import Markdown
from zonda.notas.texto import _attr, _esc

log = logging.getLogger(__name__)

# Las expresiones regulares de una consulta (regextest, regexmatch, split) las escribe quien escribió la nota, y el re de
# Python no tiene tope de tiempo y corre con la ventana trabada: (a+)+ sobre treinta letras no termina nunca, y como la
# sesión vuelve a abrir la nota, Zonda tampoco volvía a abrir. Por eso se revisan antes de usarlas.
TOPE_PATRON = 500  # caracteres de la expresión
TOPE_REPETICIONES = 3  # repeticiones variables (*, +, ?, {1,5}…) en una expresión
TOPE_TEXTO_REGEX = (1000, 200)  # caracteres del texto donde se busca: hasta 2 repeticiones, y con 3
TOPE_SEGUNDOS_REGEX = 1.0  # entre todas las de una nota


def _repeticiones(sub, dentro=False):
    """Cuántas repeticiones variables tiene la expresión ya analizada. ValueError si tiene una forma que puede tardar
    para siempre: una repetición dentro de otra, como (a+)+, opciones dentro de una repetición, como (a|ab)+, o \\1."""
    total = 0
    for op, av in sub:
        if op in (_sre.MAX_REPEAT, _sre.MIN_REPEAT, _sre.POSSESSIVE_REPEAT):
            minimo, maximo, adentro = av
            variable = minimo != maximo
            if variable and dentro:
                raise ValueError(tr("tiene una repetición dentro de otra, como (a+)+"))
            total += variable + _repeticiones(adentro, dentro or maximo > 1)
        elif op is _sre.BRANCH:
            if dentro:
                raise ValueError(tr("tiene opciones con | dentro de una repetición, como (a|ab)+"))
            total += max(_repeticiones(rama, dentro) for rama in av[1])
        elif op is _sre.SUBPATTERN:
            total += _repeticiones(av[-1], dentro)
        elif op in (_sre.ASSERT, _sre.ASSERT_NOT):
            total += _repeticiones(av[1], dentro)
        elif op is _sre.ATOMIC_GROUP:
            total += _repeticiones(av, dentro)
        elif op in (_sre.GROUPREF, _sre.GROUPREF_EXISTS):
            raise ValueError(tr("usa referencias a grupos, como \\1"))
    return total


@functools.lru_cache(maxsize=256)
def regex_segura(patron):
    """La expresión compilada y hasta cuántos caracteres del texto mira. ErrorDataview si no sirve o puede colgar Zonda."""
    if len(patron) > TOPE_PATRON:
        raise ErrorDataview(tr("la expresión regular es muy larga (más de {tope_patron} caracteres)", tope_patron=TOPE_PATRON))
    try:
        compilada = re.compile(patron)
        repeticiones = _repeticiones(_sre.parse(patron))
    except re.error as e:
        raise ErrorDataview(tr("la expresión regular «{patron}» no es válida: {e}", patron=patron, e=e)) from None
    except (ValueError, RecursionError) as e:
        raise ErrorDataview(tr("la expresión regular «{patron}» puede tardar demasiado: {e}", patron=patron, e=e)) from None
    if repeticiones > TOPE_REPETICIONES:
        raise ErrorDataview(
            tr(
                "la expresión regular «{patron}» puede tardar demasiado: tiene más de {tope_repeticiones} repeticiones",
                patron=patron,
                tope_repeticiones=TOPE_REPETICIONES,
            )
        )
    return compilada, TOPE_TEXTO_REGEX[repeticiones > 2]


# ---------------------------------------------------------------------------
# Dataview: las consultas ```dataview (TABLE, LIST, TASK) se resuelven acá, con el índice del vault.
# Es la parte del lenguaje que usa tu vault: FROM, WHERE, SORT, GROUP BY, LIMIT, WITHOUT ID,
# this.file.link, file.*, y funciones como contains, length, link, string, filter, dateformat.
# ---------------------------------------------------------------------------


class ErrorDataview(Exception):
    pass


class Enlace:
    """Un enlace a una nota dentro de una consulta (file.link, o project: "[[…]]" en las propiedades)."""

    __slots__ = ("rel", "nombre", "texto")

    def __init__(self, rel, nombre=None, texto=None):
        self.rel = rel
        self.nombre = nombre or (os.path.basename(rel)[:-3] if rel else "")
        self.texto = texto

    def clave(self):
        return ("enlace", (self.rel or self.nombre).lower())

    def __eq__(self, otro):
        return isinstance(otro, Enlace) and self.clave() == otro.clave()

    def __hash__(self):
        return hash(self.clave())


class PaginaDV:
    """Una nota vista como Dataview: sus propiedades y file.* (se arma recién cuando se usa)."""

    __slots__ = ("b", "rel", "_campos", "_archivo")

    def __init__(self, boveda, rel):
        self.b, self.rel, self._campos, self._archivo = boveda, rel, None, None

    def campos(self):
        if self._campos is None:
            self._campos = {}
            for clave, valor in self.b.i.notas[self.rel].get("props", []):
                self._campos[clave.lower()] = valor_dv(self.b.i, valor, self.rel)
        return self._campos

    def get(self, nombre):
        nombre = nombre.lower()
        if nombre == "file":
            return self.archivo()
        c = self.campos()
        return c[nombre] if nombre in c else c.get(nombre.replace("_", "-"))

    def archivo(self):
        if self._archivo is None:
            info, rel = self.b.i.notas[self.rel], self.rel
            mtime = datetime.datetime.fromtimestamp(info["mtime"])
            try:
                ctime = datetime.datetime.fromtimestamp(os.stat(self.b.ruta(rel)).st_ctime)
            except OSError:
                ctime = mtime
            salientes = []
            for d in info["enlaces"]:
                r = self.b.i.resolver(d, rel)
                salientes.append(Enlace(r) if r else Enlace(None, d.split("|")[0].split("#")[0].strip()))
            self._archivo = {
                "name": os.path.basename(rel)[:-3],
                "path": rel,
                "folder": os.path.dirname(rel),
                "ext": "md",
                "link": Enlace(rel),
                "tags": sorted("#" + t for t in info["tags"]),
                "etags": sorted("#" + t for t in info["tags"]),
                "tasks": [TareaDV(self, t) for t in info.get("tareas", [])],
                "outlinks": salientes,
                "inlinks": [Enlace(r) for r in sorted(self.b.i.entrantes.get(rel, ()))],
                "mtime": mtime,
                "ctime": ctime,
                "mday": mtime.date(),
                "cday": ctime.date(),
                "frontmatter": {k: v for k, v in info.get("props", [])},
            }
            self._archivo["lists"] = self._archivo["tasks"]
        return self._archivo


class TareaDV:
    """Una tarea (- [ ] …). Lo que no tiene ella (type, project…) se busca en su nota, como en Dataview."""

    __slots__ = ("pagina", "linea", "estado", "texto")

    def __init__(self, pagina, tarea):
        self.pagina = pagina
        self.linea, self.estado, self.texto = tarea

    def get(self, nombre):
        nombre = nombre.lower()
        propios = {
            "text": self.texto,
            "status": self.estado,
            "completed": self.estado in "xX",
            "fullycompleted": self.estado in "xX",
            "checked": self.estado != " ",
            "line": self.linea,
            "path": self.pagina.rel,
            "link": Enlace(self.pagina.rel),
            "task": True,
        }
        return propios[nombre] if nombre in propios else self.pagina.get(nombre)


class GrupoDV:
    """El resultado de GROUP BY: key (o su alias) y rows."""

    __slots__ = ("clave", "filas", "alias")

    def __init__(self, clave, filas, alias):
        self.clave, self.filas, self.alias = clave, filas, alias

    def get(self, nombre):
        nombre = nombre.lower()
        if nombre == "key" or (self.alias and nombre == self.alias.lower()):
            return self.clave
        return self.filas if nombre == "rows" else None


class TextoDeNota(str):
    """Un texto tal como está escrito en una nota. Lo que arma la consulta (concatenar, replace…) da un str común: ese
    no carga imágenes de internet, para que una consulta no pueda mandar a un servidor lo que leyó de otras notas."""


def valor_dv(indice, valor, desde):
    """Un valor de las propiedades → lo que entiende Dataview: enlaces, fechas, números, listas."""
    if isinstance(valor, list):
        return [valor_dv(indice, v, desde) for v in valor]
    if not isinstance(valor, str):
        return valor
    v = valor.strip()
    m = re.fullmatch(r"\[\[([^\]|#]*)(?:#[^\]|]*)?(?:\|([^\]]*))?\]\]", v)
    if m:
        rel = indice.resolver(m.group(1), desde)
        return Enlace(rel, None if rel else m.group(1), m.group(2))
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
        try:
            return datetime.date.fromisoformat(v)
        except ValueError:
            return v
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2})?", v):
        try:
            return datetime.datetime.fromisoformat(v.replace(" ", "T"))
        except ValueError:
            return v
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    if re.fullmatch(r"-?\d+\.\d+", v):
        return float(v)
    if v.lower() in ("true", "false"):
        return v.lower() == "true"
    if v.lower() in ("null", "~", ""):
        return None
    return TextoDeNota(v)


def texto_dv(v):
    """Como string() de Dataview."""
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() else str(v)
    if isinstance(v, datetime.datetime):
        return v.strftime("%Y-%m-%d %H:%M")
    if isinstance(v, datetime.date):
        return v.isoformat()
    if isinstance(v, Enlace):
        return v.texto or v.nombre
    if isinstance(v, PaginaDV):
        return os.path.basename(v.rel)[:-3]
    if isinstance(v, TareaDV):
        return v.texto
    if isinstance(v, list):
        return ", ".join(texto_dv(x) for x in v)
    return str(v)


def verdad_dv(v):
    if v is None:
        return False
    if isinstance(v, (bool, int, float)):
        return bool(v)
    if isinstance(v, (str, list, dict)):
        return len(v) > 0
    return True


def igual_dv(a, b):
    if isinstance(a, Enlace) or isinstance(b, Enlace):
        return isinstance(a, Enlace) and isinstance(b, Enlace) and a == b
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(igual_dv(x, y) for x, y in zip(a, b, strict=False))
    if isinstance(a, str) and isinstance(b, str):
        return a == b  # un TextoDeNota es un str: «"x" = campo» compara igual
    return type(a) is type(b) and a == b


def orden_dv(v):
    """Una clave para ordenar valores de cualquier tipo."""
    if isinstance(v, bool):
        return (0, int(v))
    if isinstance(v, (int, float)):
        return (1, v)
    if isinstance(v, datetime.datetime):
        return (2, v.timetuple()[:6])
    if isinstance(v, datetime.date):
        return (2, (v.year, v.month, v.day, 0, 0, 0))
    if isinstance(v, Enlace):
        return (4, (v.texto or v.nombre).lower())
    if isinstance(v, list):
        return (5, tuple(orden_dv(x) for x in v))
    return (3, texto_dv(v))


def clave_grupo(v):
    if isinstance(v, list):
        return tuple(clave_grupo(x) for x in v)
    if isinstance(v, Enlace):
        return v.clave()
    if isinstance(v, (PaginaDV, TareaDV, GrupoDV, dict)):
        return id(v)
    return ("str" if isinstance(v, str) else type(v).__name__, v)


def formato_luxon(fecha, formato):
    """dateformat(fecha, "yyyy-MM-dd"): los formatos de Luxon que usa Dataview."""
    tokens = {
        "yyyy": "%Y",
        "yy": "%y",
        "MMMM": "%B",
        "MMM": "%b",
        "MM": "%m",
        "dd": "%d",
        "EEEE": "%A",
        "EEE": "%a",
        "HH": "%H",
        "hh": "%I",
        "mm": "%M",
        "ss": "%S",
        "a": "%p",
    }
    salida = []
    for p in re.split(r"(yyyy|yy|MMMM|MMM|MM|M|dd|d|EEEE|EEE|HH|H|hh|mm|ss|a|'[^']*')", formato):
        if p in tokens:
            salida.append(fecha.strftime(tokens[p]))
        elif p == "M":
            salida.append(str(fecha.month))
        elif p == "d":
            salida.append(str(fecha.day))
        elif p == "H":
            salida.append(str(getattr(fecha, "hour", 0)))
        elif p.startswith("'"):
            salida.append(p.strip("'"))
        else:
            salida.append(p)
    return "".join(salida)


RE_TOKEN_DV = re.compile(
    r"""
    (?P<espacio>\s+)
  | (?P<cadena>"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')
  | (?P<enlace>\[\[[^\]]*\]\])
  | (?P<num>\d+(?:\.\d+)?)
  | (?P<op>=>|!=|<=|>=|&&|\|\||[=<>!+\-*/%(),.\[\]])
  | (?P<etiqueta>\#[\w/\-]+)
  | (?P<id>[^\W\d][\w\-]*)
""",
    re.X,
)
CLAUSULAS_DV = {"FROM", "WHERE", "SORT", "GROUP", "LIMIT", "FLATTEN"}


class ParserDV:
    """Lee el texto de una consulta de Dataview y lo deja como un árbol."""

    def __init__(self, texto):
        self.texto = texto
        self.t = []
        pos = 0
        while pos < len(texto):
            m = RE_TOKEN_DV.match(texto, pos)
            if not m:
                raise ErrorDataview(tr("no entiendo «{valor}»", valor=texto[pos : pos + 12]))
            if m.lastgroup != "espacio":
                self.t.append((m.lastgroup, m.group(), m.start(), m.end()))
            pos = m.end()
        self.i = 0

    def ver(self, k=0):
        return self.t[self.i + k] if self.i + k < len(self.t) else ("fin", "", len(self.texto), len(self.texto))

    def es(self, tipo, valor=None, k=0):
        tok = self.ver(k)
        if tok[0] != tipo:
            return False
        return valor is None or (tok[1].upper() == valor.upper() if tipo == "id" else tok[1] == valor)

    def fin(self):
        return self.i >= len(self.t)

    def tomar(self, tipo, valor=None):
        if not self.es(tipo, valor):
            raise ErrorDataview(
                tr("esperaba {valor} y encontré «{valor2}»", valor=valor or tipo, valor2=self.ver()[1] or tr("el final"))
            )
        self.i += 1
        return self.t[self.i - 1]

    def es_clausula(self):
        return self.es("id") and self.ver()[1].upper() in CLAUSULAS_DV

    # --- la consulta ---
    def consulta(self):
        tipo = self.tomar("id")[1].upper()
        if tipo not in ("TABLE", "LIST", "TASK"):
            raise ErrorDataview(tr("las consultas {tipo} todavía no se pueden ver acá (sí en Obsidian)", tipo=tipo))
        q = {"tipo": tipo, "sin_id": False, "cols": [], "valor": None, "desde": None, "pasos": []}
        if self.es("id", "WITHOUT") and self.es("id", "ID", 1):
            self.i += 2
            q["sin_id"] = True
        if tipo == "TABLE":
            while not self.fin() and not self.es_clausula():
                inicio = self.ver()[2]
                e = self.expr()
                nombre = self.texto[inicio : self.t[self.i - 1][3]].strip()
                if self.es("id", "AS"):
                    self.i += 1
                    tok = self.ver()
                    self.i += 1
                    nombre = tok[1][1:-1] if tok[0] == "cadena" else tok[1]
                q["cols"].append((nombre, e))
                if not self.es("op", ","):
                    break
                self.i += 1
        elif tipo == "LIST" and not self.fin() and not self.es_clausula():
            q["valor"] = self.expr()
        while not self.fin():
            palabra = self.tomar("id")[1].upper() if self.es("id") else self.ver()[1]
            if palabra == "FROM":
                q["desde"] = self.fuente()
            elif palabra == "WHERE":
                q["pasos"].append(("where", self.expr()))
            elif palabra == "SORT":
                claves = []
                while True:
                    e = self.expr()
                    desc = False
                    if self.es("id") and self.ver()[1].upper() in ("ASC", "DESC", "ASCENDING", "DESCENDING"):
                        desc = self.ver()[1].upper().startswith("DESC")
                        self.i += 1
                    claves.append((e, desc))
                    if not self.es("op", ","):
                        break
                    self.i += 1
                q["pasos"].append(("sort", claves))
            elif palabra == "GROUP":
                self.tomar("id", "BY")
                e = self.expr()
                alias = None
                if self.es("id", "AS"):
                    self.i += 1
                    alias = self.tomar("id")[1]
                q["pasos"].append(("group", e, alias))
            elif palabra == "LIMIT":
                q["pasos"].append(("limit", int(float(self.tomar("num")[1]))))
            elif palabra == "FLATTEN":
                raise ErrorDataview(tr("FLATTEN todavía no se puede ver acá (sí en Obsidian)"))
            else:
                raise ErrorDataview(tr("no entiendo «{palabra}»", palabra=palabra))
        return q

    def fuente(self):
        a = self.fuente_y()
        while self.es("id", "OR") or self.es("op", "||"):
            self.i += 1
            a = ("o", a, self.fuente_y())
        return a

    def fuente_y(self):
        a = self.fuente_atomo()
        while self.es("id", "AND") or self.es("op", "&&"):
            self.i += 1
            a = ("y", a, self.fuente_atomo())
        return a

    def fuente_atomo(self):
        tok = self.ver()
        if tok[0] == "op" and tok[1] in ("-", "!"):
            self.i += 1
            return ("no", self.fuente_atomo())
        if tok[0] == "op" and tok[1] == "(":
            self.i += 1
            a = self.fuente()
            self.tomar("op", ")")
            return a
        self.i += 1
        if tok[0] == "cadena":
            return ("carpeta", tok[1][1:-1])
        if tok[0] == "etiqueta":
            return ("tag", tok[1][1:])
        if tok[0] == "enlace":
            return ("enlace", tok[1][2:-2])
        if tok[0] == "id" and tok[1].lower() == "outgoing":
            self.tomar("op", "(")
            destino = self.tomar("enlace")[1][2:-2]
            self.tomar("op", ")")
            return ("salientes", destino)
        raise ErrorDataview(tr("no entiendo el FROM «{tok}»", tok=tok[1]))

    # --- expresiones ---
    def expr(self):
        a = self.y()
        while self.es("id", "OR") or self.es("op", "||"):
            self.i += 1
            a = ("o", a, self.y())
        return a

    def y(self):
        a = self.comparacion()
        while self.es("id", "AND") or self.es("op", "&&"):
            self.i += 1
            a = ("y", a, self.comparacion())
        return a

    def comparacion(self):
        a = self.suma()
        if self.es("op") and self.ver()[1] in ("=", "!=", "<", ">", "<=", ">="):
            op = self.ver()[1]
            self.i += 1
            return ("cmp", op, a, self.suma())
        return a

    def suma(self):
        a = self.producto()
        while self.es("op") and self.ver()[1] in ("+", "-"):
            op = self.ver()[1]
            self.i += 1
            a = ("op", op, a, self.producto())
        return a

    def producto(self):
        a = self.unario()
        while self.es("op") and self.ver()[1] in ("*", "/", "%"):
            op = self.ver()[1]
            self.i += 1
            a = ("op", op, a, self.unario())
        return a

    def unario(self):
        if self.es("op", "!"):
            self.i += 1
            return ("no", self.unario())
        if self.es("op", "-"):
            self.i += 1
            return ("neg", self.unario())
        return self.postfijo()

    def postfijo(self):
        a = self.primario()
        while True:
            if self.es("op", "."):
                self.i += 1
                a = ("campo", a, self.tomar("id")[1])
            elif self.es("op", "["):
                self.i += 1
                indice = self.expr()
                self.tomar("op", "]")
                a = ("indice", a, indice)
            elif self.es("op", "(") and a[0] == "var":
                self.i += 1
                args = []
                while not self.es("op", ")"):
                    args.append(self.expr())
                    if not self.es("op", ","):
                        break
                    self.i += 1
                self.tomar("op", ")")
                a = ("fn", a[1].lower(), args)
            else:
                return a

    def _es_lambda(self):
        k = 1
        while self.es("id", k=k) or self.es("op", ",", k=k):
            k += 1
        return self.es("op", ")", k=k) and self.es("op", "=>", k=k + 1)

    def primario(self):
        tok = self.ver()
        if tok[0] == "cadena":
            self.i += 1
            return ("lit", re.sub(r"\\(.)", r"\1", tok[1][1:-1]))
        if tok[0] == "num":
            self.i += 1
            return ("lit", float(tok[1]) if "." in tok[1] else int(tok[1]))
        if tok[0] == "enlace":
            self.i += 1
            return ("enlace", tok[1][2:-2])
        if tok[0] == "op" and tok[1] == "(":
            if self._es_lambda():
                self.i += 1
                params = []
                while self.es("id"):
                    params.append(self.tomar("id")[1])
                    if self.es("op", ","):
                        self.i += 1
                self.tomar("op", ")")
                self.tomar("op", "=>")
                return ("lambda", params, self.expr())
            self.i += 1
            e = self.expr()
            self.tomar("op", ")")
            return e
        if tok[0] == "op" and tok[1] == "[":
            self.i += 1
            elementos = []
            while not self.es("op", "]"):
                elementos.append(self.expr())
                if not self.es("op", ","):
                    break
                self.i += 1
            self.tomar("op", "]")
            return ("lista", elementos)
        if tok[0] == "id":
            self.i += 1
            nombre = tok[1]
            if nombre.lower() in ("true", "false"):
                return ("lit", nombre.lower() == "true")
            if nombre.lower() == "null":
                return ("lit", None)
            return ("var", nombre)
        if tok[0] == "fin":
            raise ErrorDataview(tr("la consulta se corta antes de tiempo: falta algo al final"))
        raise ErrorDataview(tr("no entiendo «{tok}»", tok=tok[1]))


def usa_variable(nodo, nombre):
    if isinstance(nodo, tuple):
        if nodo[:2] == ("var", nombre):
            return True
        return any(usa_variable(x, nombre) for x in nodo[1:])
    if isinstance(nodo, list):
        return any(usa_variable(x, nombre) for x in nodo)
    return False


class Dataview:
    """Ejecuta una consulta sobre el índice del vault y la devuelve como HTML (dentro de la nota)."""

    def __init__(self, md):
        self.md, self.b, self.i = md, md.b, md.b.i
        if not hasattr(self.i, "paginas_dv"):
            self.i.paginas_dv = {}

    def pagina(self, rel):
        p = self.i.paginas_dv.get(rel)
        if p is None:
            p = self.i.paginas_dv[rel] = PaginaDV(self.b, rel)
        return p

    def html(self, codigo):
        try:
            q = ParserDV(codigo).consulta()
            filas, agrupado = self.ejecutar(q)
            cuerpo = {"TABLE": self._tabla, "LIST": self._lista, "TASK": self._tareas}[q["tipo"]](q, filas, agrupado)
            return f'<div class="dv">{cuerpo}</div>'
        except ErrorDataview as e:
            problema = str(e)
        except RecursionError:
            problema = tr("la consulta es demasiado anidada")
        except Exception as e:  # una consulta rara no tiene que romper la nota
            log.debug("consulta de Dataview que no se pudo resolver", exc_info=True)
            problema = tr("no pude resolverla ({name}: {e})", name=type(e).__name__, e=e)
        return f'<div class="dv-error"><b>Dataview:</b> {_esc(problema)}<pre><code>{_esc(codigo)}</code></pre></div>'

    # --- ejecutar ---
    def _fuente(self, f):
        tipo = f[0]
        if tipo == "carpeta":
            carpeta = f[1].strip("/")
            if not carpeta:
                return set(self.i.notas)
            bajo = carpeta.lower()
            return {r for r in self.i.notas if r.lower().startswith(bajo + "/") or r.lower() in (bajo, bajo + ".md")}
        if tipo == "tag":
            return set(self.i.con_etiqueta(f[1]))
        if tipo == "enlace":
            destino = self.i.resolver(f[1], self.md.tope.rel)
            return set(self.i.entrantes.get(destino, ())) if destino else set()
        if tipo == "salientes":
            origen = self.i.resolver(f[1], self.md.tope.rel)
            if not origen:
                return set()
            return {d for d in (self.i.resolver(x, origen) for x in self.i.notas[origen]["enlaces"]) if d}
        if tipo == "o":
            return self._fuente(f[1]) | self._fuente(f[2])
        if tipo == "y":
            return self._fuente(f[1]) & self._fuente(f[2])
        if tipo == "no":
            return set(self.i.notas) - self._fuente(f[1])
        return set()

    def ejecutar(self, q):
        rels = self._fuente(q["desde"]) if q["desde"] else set(self.i.notas)
        paginas = [self.pagina(r) for r in sorted(rels, key=str.lower)]
        if q["tipo"] == "TASK":
            filas = [t for p in paginas for t in p.archivo()["tasks"]]
        else:
            filas = paginas
        agrupado = False
        for paso in q["pasos"]:
            if paso[0] == "where":
                filas = [f for f in filas if verdad_dv(self.eval(paso[1], f))]
            elif paso[0] == "sort":
                if agrupado and all(self.eval(e, g) is None for g in filas for e, _ in paso[1]):
                    for g in filas:  # SORT de un campo de las notas después de GROUP BY: ordena dentro de cada grupo
                        g.filas = self._ordenar(g.filas, paso[1])
                else:
                    filas = self._ordenar(filas, paso[1])
            elif paso[0] == "group":
                grupos = {}
                for f in filas:
                    clave = self.eval(paso[1], f)
                    grupos.setdefault(clave_grupo(clave), [clave, []])[1].append(f)
                filas = [GrupoDV(c, fs, paso[2]) for c, fs in sorted(grupos.values(), key=lambda g: orden_dv(g[0]))]
                agrupado = True
            elif paso[0] == "limit":
                filas = filas[: paso[1]]
        return filas, agrupado

    def _ordenar(self, filas, claves):
        def comparar(a, b):
            for (_e, desc), va, vb in zip(claves, a[1], b[1], strict=False):
                if va is None or vb is None:
                    if va is None and vb is None:
                        continue
                    return 1 if va is None else -1  # lo vacío siempre al final
                oa, ob = orden_dv(va), orden_dv(vb)
                c = (oa > ob) - (oa < ob)
                if c:
                    return -c if desc else c
            return 0

        con_claves = [(f, [self.eval(e, f) for e, _ in claves]) for f in filas]
        con_claves.sort(key=functools.cmp_to_key(comparar))
        return [f for f, _ in con_claves]

    def _campo(self, obj, nombre):
        if isinstance(obj, (PaginaDV, TareaDV, GrupoDV)):
            return obj.get(nombre)
        if isinstance(obj, dict):
            bajo = nombre.lower()
            return obj[bajo] if bajo in obj else next((v for k, v in obj.items() if k.lower() == bajo), None)
        if isinstance(obj, Enlace):
            return self.pagina(obj.rel).get(nombre) if obj.rel in self.i.notas else None
        if isinstance(obj, list):
            return [self._campo(x, nombre) for x in obj]
        if isinstance(obj, datetime.date):
            return {"year": obj.year, "month": obj.month, "day": obj.day, "weekday": obj.isoweekday()}.get(nombre.lower())
        return None

    def eval(self, n, fila, local=None):
        tipo = n[0]
        if tipo == "lit":
            return n[1]
        if tipo == "var":
            if local and n[1] in local:
                return local[n[1]]
            if n[1].lower() == "this":
                return self.pagina(self.md.tope.rel) if self.md.tope.rel in self.i.notas else None
            return self._campo(fila, n[1])
        if tipo == "campo":
            return self._campo(self.eval(n[1], fila, local), n[2])
        if tipo == "indice":
            base, k = self.eval(n[1], fila, local), self.eval(n[2], fila, local)
            if isinstance(base, list) and isinstance(k, int):
                return base[k] if -len(base) <= k < len(base) else None
            return self._campo(base, str(k)) if k is not None else None
        if tipo == "enlace":
            rel = self.i.resolver(n[1], self.md.tope.rel)
            return Enlace(rel, None if rel else n[1])
        if tipo == "lista":
            return [self.eval(x, fila, local) for x in n[1]]
        if tipo == "y":
            return verdad_dv(self.eval(n[1], fila, local)) and verdad_dv(self.eval(n[2], fila, local))
        if tipo == "o":
            return verdad_dv(self.eval(n[1], fila, local)) or verdad_dv(self.eval(n[2], fila, local))
        if tipo == "no":
            return not verdad_dv(self.eval(n[1], fila, local))
        if tipo == "neg":
            v = self.eval(n[1], fila, local)
            return -v if isinstance(v, (int, float)) else None
        if tipo == "cmp":
            a, b = self.eval(n[2], fila, local), self.eval(n[3], fila, local)
            if n[1] == "=":
                return igual_dv(a, b)
            if n[1] == "!=":
                return not igual_dv(a, b)
            if a is None or b is None:
                return False
            oa, ob = orden_dv(a), orden_dv(b)
            return {"<": oa < ob, ">": oa > ob, "<=": oa <= ob, ">=": oa >= ob}[n[1]]
        if tipo == "op":
            a, b = self.eval(n[2], fila, local), self.eval(n[3], fila, local)
            if n[1] == "+":
                if isinstance(a, list) and isinstance(b, list):
                    return a + b
                if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
                    return a + b
                return texto_dv(a) + texto_dv(b)
            if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
                return None
            if n[1] == "-":
                return a - b
            if n[1] == "*":
                return a * b
            if b == 0:
                return None
            return a / b if n[1] == "/" else a % b
        if tipo == "fn":
            return self._funcion(n[1], n[2], fila, local)
        if tipo == "lambda":
            raise ErrorDataview(tr("una función (x) => … solo va dentro de filter, map, any o all"))
        raise ErrorDataview(tr("no sé resolver {tipo}", tipo=tipo))

    def _funcion(self, nombre, args, fila, local):
        if nombre in ("filter", "map", "any", "all", "none"):
            if len(args) != 2 or args[1][0] != "lambda":
                raise ErrorDataview(tr("{nombre}(lista, (x) => …)", nombre=nombre))
            lista = self.eval(args[0], fila, local)
            lista = lista if isinstance(lista, list) else ([] if lista is None else [lista])
            params, cuerpo = args[1][1], args[1][2]

            def aplicar(x):
                return self.eval(cuerpo, fila, {**(local or {}), **({params[0]: x} if params else {})})

            if nombre == "filter":
                return [x for x in lista if verdad_dv(aplicar(x))]
            if nombre == "map":
                return [aplicar(x) for x in lista]
            if nombre == "any":
                return any(verdad_dv(aplicar(x)) for x in lista)
            if nombre == "all":
                return all(verdad_dv(aplicar(x)) for x in lista)
            return not any(verdad_dv(aplicar(x)) for x in lista)
        v = [self.eval(a, fila, local) for a in args]

        def lista(x):
            return x if isinstance(x, list) else ([] if x is None else [x])

        if nombre in ("contains", "icontains", "econtains"):
            if len(v) != 2:
                raise ErrorDataview(tr("{nombre}(dónde, qué)", nombre=nombre))
            donde, que = v
            if isinstance(donde, Enlace):
                donde = donde.rel or donde.nombre
            if isinstance(donde, str):
                if nombre == "icontains":
                    return texto_dv(que).lower() in donde.lower()
                return texto_dv(que) in donde
            if isinstance(donde, list):
                if nombre == "econtains" or not isinstance(que, str):
                    return any(igual_dv(x, que) for x in donde)
                return any(
                    igual_dv(x, que) or (isinstance(x, str) and (que.lower() in x.lower() if nombre == "icontains" else que in x))
                    for x in donde
                )
            if isinstance(donde, dict):
                return texto_dv(que) in donde
            return False
        if nombre == "length":
            x = v[0] if v else None
            return len(x) if isinstance(x, (list, str, dict)) else 0
        if nombre in ("list", "array"):
            return list(v)
        if nombre == "link":
            destino = v[0] if v else None
            texto = texto_dv(v[1]) if len(v) > 1 and v[1] is not None else None
            if isinstance(destino, Enlace):
                return Enlace(destino.rel, destino.nombre, texto)
            rel = self.i.resolver(texto_dv(destino), self.md.tope.rel)
            return Enlace(rel, None if rel else texto_dv(destino), texto)
        if nombre == "string":
            return texto_dv(v[0] if v else None)
        if nombre == "number":
            m = re.search(r"-?\d+(\.\d+)?", texto_dv(v[0] if v else None))
            return (float(m.group()) if m.group(1) else int(m.group())) if m else None
        if nombre in ("lower", "upper"):
            s = texto_dv(v[0] if v else None)
            return s.lower() if nombre == "lower" else s.upper()
        if nombre == "default":
            return v[1] if v and v[0] is None and len(v) > 1 else (v[0] if v else None)
        if nombre == "choice":
            return v[1] if verdad_dv(v[0]) else v[2]
        if nombre == "date":
            x = v[0] if v else None
            hoy = datetime.date.today()
            especiales = {
                "today": hoy,
                "now": datetime.datetime.now(),
                "yesterday": hoy - datetime.timedelta(days=1),
                "tomorrow": hoy + datetime.timedelta(days=1),
            }
            if isinstance(x, (datetime.date, datetime.datetime)):
                return x
            if isinstance(x, str) and x.lower() in especiales:
                return especiales[x.lower()]
            convertido = valor_dv(self.i, texto_dv(x), self.md.tope.rel)
            return convertido if isinstance(convertido, (datetime.date, datetime.datetime)) else None
        if nombre == "dateformat":
            if not isinstance(v[0], (datetime.date, datetime.datetime)):
                return None
            return formato_luxon(v[0], texto_dv(v[1]) if len(v) > 1 else "yyyy-MM-dd")
        if nombre in ("startswith", "endswith"):
            s, p = texto_dv(v[0]), texto_dv(v[1])
            return s.startswith(p) if nombre == "startswith" else s.endswith(p)
        if nombre == "replace":
            return texto_dv(v[0]).replace(texto_dv(v[1]), texto_dv(v[2]))
        if nombre == "split":
            return self._regex("split", texto_dv(v[1]), texto_dv(v[0]))
        if nombre == "join":
            return (texto_dv(v[1]) if len(v) > 1 else ", ").join(texto_dv(x) for x in lista(v[0]))
        if nombre in ("regextest", "regexmatch"):
            return self._regex(nombre, texto_dv(v[0]), texto_dv(v[1]))
        if nombre in ("sum", "min", "max", "average"):
            numeros = [x for x in lista(v[0] if len(v) == 1 else v) if isinstance(x, (int, float))]
            if not numeros:
                return None
            return {"sum": sum(numeros), "min": min(numeros), "max": max(numeros), "average": sum(numeros) / len(numeros)}[nombre]
        if nombre == "round":
            return round(v[0], int(v[1]) if len(v) > 1 else 0) if isinstance(v[0], (int, float)) else None
        if nombre == "nonnull":
            return [x for x in lista(v[0]) if x is not None]
        if nombre == "flat":
            return [y for x in lista(v[0]) for y in lista(x)]
        if nombre in ("sort", "reverse"):
            xs = sorted(lista(v[0]), key=orden_dv) if nombre == "sort" else list(reversed(lista(v[0])))
            return xs
        if nombre == "typeof":
            x = v[0] if v else None
            return (
                "null"
                if x is None
                else "boolean"
                if isinstance(x, bool)
                else "number"
                if isinstance(x, (int, float))
                else "link"
                if isinstance(x, Enlace)
                else "date"
                if isinstance(x, datetime.date)
                else "array"
                if isinstance(x, list)
                else "string"
            )
        raise ErrorDataview(tr("la función {nombre}() todavía no se puede ver acá (sí en Obsidian)", nombre=nombre))

    # --- mostrar ---
    def _regex(self, nombre, patron, texto):
        """regextest, regexmatch o split, con la expresión revisada (regex_segura) y un tope de tiempo por nota."""
        compilada, tope = regex_segura(patron)
        nota = self.md.tope
        if nota.segundos_regex > TOPE_SEGUNDOS_REGEX:
            raise ErrorDataview(tr("las expresiones regulares de esta nota ya tardaron demasiado"))
        texto = texto[:tope]
        inicio = time.monotonic()
        try:
            if nombre == "split":
                return compilada.split(texto)
            return (compilada.search if nombre == "regextest" else compilada.fullmatch)(texto) is not None
        finally:
            nota.segundos_regex += time.monotonic() - inicio

    def valor_html(self, v, desde=None):
        if v is None:
            return '<span class="dv-nulo">-</span>'
        if isinstance(v, Enlace):
            texto = v.texto or v.nombre
            if v.rel:
                href = "orq:nota?" + urlencode({"r": v.rel})
                return f'<a class="wiki" href="{_attr(href)}" title="{_attr(v.rel[:-3])}">{_esc(texto)}</a>'
            href = "orq:crear?" + urlencode({"n": v.nombre, "desde": self.md.tope.rel})
            return f'<a class="wiki falta" href="{_attr(href)}">{_esc(texto)}</a>'
        if isinstance(v, PaginaDV):
            return self.valor_html(Enlace(v.rel))
        if isinstance(v, list):
            if not v:
                return '<span class="dv-nulo">-</span>'
            if len(v) == 1:
                return self.valor_html(v[0], desde)
            return '<ul class="dv-lista">' + "".join(f"<li>{self.valor_html(x, desde)}</li>" for x in v) + "</ul>"
        if isinstance(v, str):
            return self._inline(v, desde, remotas=isinstance(v, TextoDeNota))
        if isinstance(v, TareaDV):
            return self._inline(v.texto, v.pagina.rel)
        if isinstance(v, dict):
            return "<br>".join(f"<b>{_esc(str(k))}</b>: {self.valor_html(x, desde)}" for k, x in v.items())
        return _esc(texto_dv(v))

    def _inline(self, texto, desde=None, remotas=True):
        if (not desde or desde == self.md.rel) and remotas:
            return self.md.inline(texto)
        md = Markdown(self.b, desde or self.md.rel, padre=self.md)
        md.sin_remotas = not remotas or self.md.sin_remotas
        return md.inline(texto)

    def _tabla(self, q, filas, agrupado):
        cols = q["cols"]
        cabeza = [] if q["sin_id"] else [(tr("Grupo") if agrupado else tr("Nota")) + f" ({len(filas)})"]
        cabeza += [nombre for nombre, _ in cols]
        th = "".join(f"<th>{_esc(c)}</th>" for c in cabeza)
        filas_html = []

        def fila_html(f, id_html):
            celdas = [] if q["sin_id"] else [id_html]
            desde = f.rel if isinstance(f, PaginaDV) else None
            celdas += [self.valor_html(self.eval(e, f), desde) for _, e in cols]
            return "<tr>" + "".join(f"<td>{c}</td>" for c in celdas) + "</tr>"

        if agrupado and not any(usa_variable(e, "rows") for _, e in cols):
            # Cada grupo con su título y sus notas abajo
            for g in filas:
                filas_html.append(
                    f'<tr class="dv-grupo"><td colspan="{len(cabeza)}">{self.valor_html(g.clave)} '
                    f'<span class="dv-cuenta">({len(g.filas)})</span></td></tr>'
                )
                filas_html += [fila_html(f, self.valor_html(self._id(f))) for f in g.filas]
        else:
            for f in filas:
                filas_html.append(fila_html(f, self.valor_html(f.clave if isinstance(f, GrupoDV) else self._id(f))))
        if not filas:
            return tr('<div class="dv-vacio">Sin resultados para esta tabla.</div>')
        return f'<div class="tabla"><table><thead><tr>{th}</tr></thead><tbody>{"".join(filas_html)}</tbody></table></div>'

    @staticmethod
    def _id(f):
        if isinstance(f, PaginaDV):
            return Enlace(f.rel)
        if isinstance(f, TareaDV):
            return Enlace(f.pagina.rel)
        return None

    def _lista(self, q, filas, agrupado):
        def item(f):
            if q["valor"] is None:
                return self.valor_html(self._id(f))
            valor = self.valor_html(self.eval(q["valor"], f), getattr(f, "rel", None))
            return valor if q["sin_id"] else f"{self.valor_html(self._id(f))}: {valor}"

        if not filas:
            return tr('<div class="dv-vacio">Sin resultados para esta lista.</div>')
        if agrupado:
            return (
                "<ul>"
                + "".join(
                    f"<li>{self.valor_html(g.clave)}<ul>" + "".join(f"<li>{item(f)}</li>" for f in g.filas) + "</ul></li>"
                    for g in filas
                )
                + "</ul>"
            )
        return "<ul>" + "".join(f"<li>{item(f)}</li>" for f in filas) + "</ul>"

    def _tareas(self, q, filas, agrupado):
        if agrupado:
            grupos = [(self.valor_html(g.clave), g.filas) for g in filas]
        else:
            # Sin GROUP BY, Dataview las muestra agrupadas por nota
            por_nota = {}
            for t in filas:
                por_nota.setdefault(t.pagina.rel, []).append(t)
            grupos = [(self.valor_html(Enlace(rel)), ts) for rel, ts in por_nota.items()]
        if not grupos:
            return tr('<div class="dv-vacio">Sin tareas para mostrar.</div>')
        partes = []
        for titulo, tareas in grupos:
            items = []
            for t in tareas:
                if not isinstance(t, TareaDV):
                    continue
                hecha = t.estado in "xX"
                href = "orq:tarea?" + urlencode({"r": t.pagina.rel, "l": t.linea})
                simbolo = "✓" if hecha else ("" if t.estado == " " else _esc(t.estado))
                items.append(
                    tr(
                        '<li class="tarea{valor}"><a class="caja{valor}" href="{href}" title="Marcar / '
                        'desmarcar">{simbolo}</a><span class="t">{inline}</span></li>',
                        valor=" hecha" if hecha else "",
                        href=_attr(href),
                        simbolo=simbolo,
                        inline=self._inline(t.texto, t.pagina.rel),
                    )
                )
            partes.append(
                f'<div class="dv-titulo-grupo">{titulo} <span class="dv-cuenta">({len(items)})</span></div>'
                f"<ul>{''.join(items)}</ul>"
            )
        return "".join(partes)
