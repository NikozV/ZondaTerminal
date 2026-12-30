"""Markdown a HTML como lo muestra Obsidian."""

import os
import re
from html import unescape as html_unescape
from pathlib import Path
from urllib.parse import unquote, urlencode, urlsplit

from zonda.archivos import leer_texto
from zonda.config import OPCIONES
from zonda.enlaces import es_codigo, esquema, limpiar
from zonda.idioma import tr
from zonda.notas.texto import (
    ATRIBUTOS,
    CALLOUTS,
    EXT_AUDIO,
    EXT_IMAGEN,
    EXT_VIDEO,
    PERMITIDAS,
    RE_DELIM,
    RE_EMBEBIDO_SOLO,
    RE_ENLACE_MD,
    RE_HR,
    RE_ITEM,
    RE_TAG,
    RE_TITULO,
    RE_VALLA,
    _attr,
    _esc,
    _sangria,
    _slug,
    frontmatter,
    lineas_md,
    seccion,
)
from zonda.textos import URL

# Lo que se deja en un style="" escrito en una nota: colores, letra, bordes y tamaños. Sin position, transform, zoom ni
# márgenes negativos (con eso un enlace invisible tapaba la nota entera y te hacía hacer clic donde no querías), y sin
# url() ni barras invertidas (p\osition se lee position).
ESTILOS = set(
    """color background-color font-weight font-style font-size font-family font-variant text-align text-decoration
    text-decoration-line text-decoration-color text-decoration-style text-transform text-indent line-height
    letter-spacing word-spacing white-space vertical-align border border-top border-right border-bottom border-left
    border-color border-style border-width border-radius border-collapse padding padding-top padding-right
    padding-bottom padding-left margin margin-top margin-right margin-bottom margin-left width height max-width
    max-height min-width min-height display list-style-type""".split()
)

# Una dirección suelta en una nota: termina donde empieza algo ya armado (un marcador \x00N\x00), si no se lo comía
# («https://x</b>» dejaba el </b> adentro del enlace)
URL_NOTA = URL.replace(r"[^\s", r"[^\x00\s")


def estilo_seguro(estilo):
    """Las declaraciones de un style="" que no pueden tapar la nota ni cargar nada; "" si no queda ninguna."""
    quedan = []
    for declaracion in limpiar(estilo).split(";"):
        nombre, dos_puntos, valor = declaracion.partition(":")
        nombre, valor = nombre.strip().lower(), valor.strip()
        if not dos_puntos or nombre not in ESTILOS or not valor or re.search(r"[\\<>@]|url\(|expression|/\*", valor, re.I):
            continue
        if nombre.startswith("margin") and "-" in valor:
            continue
        if nombre == "display" and valor.lower() not in ("block", "inline", "inline-block", "none", "flex", "table-cell"):
            continue
        quedan.append(f"{nombre}: {valor}")
    return "; ".join(quedan)


TOPE_INCRUSTADAS = 100  # notas incrustadas (![[otra]]) en una nota, contando las de adentro
TOPE_CITAS = 30  # citas una dentro de otra


class Markdown:
    """Pasa una nota de Obsidian a HTML: propiedades, callouts, tareas, tablas, [[enlaces]], embebidos, mermaid…"""

    def __init__(self, boveda, rel, padre=None):
        self.b, self.rel = boveda, rel
        self.prof = padre.prof + 1 if padre else 0
        self.tope = padre.tope if padre else self
        self.codigos = padre.codigos if padre else []
        self.slugs = {}
        self.usa_mermaid = self.usa_codigo = False
        self.titulos = []  # (nivel, texto, id) de los títulos de la nota, para el esquema
        self.incrustadas = 0  # en la de arriba: cuántas notas se incrustaron en total (ver _incrustar)
        self.segundos_regex = 0.0  # en la de arriba: lo que llevan las expresiones regulares de Dataview
        self.prof_cita = 0
        self.sin_remotas = False  # texto que armó una consulta de Dataview: sus imágenes de internet no se cargan

    # --- bloques ---
    def documento(self, texto):
        lineas = lineas_md(texto)
        props, inicio = frontmatter(lineas)
        return self._propiedades(props) + self.bloques(lineas[inicio:])

    def bloques(self, L):
        out, i = [], 0
        while i < len(L):
            s = L[i][1]
            t = s.strip()
            if not t:
                i += 1
                continue
            m = RE_VALLA.match(s)
            if m:
                sangria, valla, info = len(m.group(1)), m.group(2), m.group(3).strip()
                cierre = re.compile(r"^ *" + re.escape(valla[0]) + "{" + str(len(valla)) + r",} *$")
                j, cuerpo = i + 1, []
                while j < len(L) and not cierre.match(L[j][1]):
                    linea = L[j][1]
                    cuerpo.append(linea[min(sangria, _sangria(linea)) :])
                    j += 1
                out.append(self._codigo(info.split()[0] if info else "", "\n".join(cuerpo)))
                i = j + 1
                continue
            if t.startswith("%%"):
                if len(t) >= 4 and t.endswith("%%"):
                    i += 1
                    continue
                j = i + 1
                while j < len(L) and "%%" not in L[j][1]:
                    j += 1
                i = j + 1
                continue
            if t.startswith("$$"):
                j = i
                if not (len(t) > 4 and t.endswith("$$")):
                    j = i + 1
                    while j < len(L) and "$$" not in L[j][1]:
                        j += 1
                out.append('<div class="math">' + _esc("\n".join(x[1] for x in L[i : j + 1])) + "</div>")
                i = j + 1
                continue
            m = RE_TITULO.match(s)
            if m:
                out.append(self._encabezado(len(m.group(1)), m.group(2) or ""))
                i += 1
                continue
            if RE_HR.match(s):
                out.append("<hr>")
                i += 1
                continue
            if t.startswith(">"):
                j, dentro = i, []
                while j < len(L) and L[j][1].strip().startswith(">"):
                    dentro.append((L[j][0], re.sub(r"^ *> ?", "", L[j][1])))
                    j += 1
                out.append(self._cita(dentro))
                i = j
                continue
            if self._es_tabla(L, i):
                j = i + 2
                while j < len(L) and "|" in L[j][1] and L[j][1].strip():
                    j += 1
                out.append(self._tabla(L[i:j]))
                i = j
                continue
            if RE_ITEM.match(s):
                j = self._fin_lista(L, i)
                out.append(self._lista(L[i:j]))
                i = j
                continue
            m = RE_EMBEBIDO_SOLO.match(s)
            if m:
                out.append(self._incrustar(m.group(1), bloque=True))
                i += 1
                continue
            if re.match(r"^ *<(div|table|details|center|p|figure|img)\b", s, re.I):
                j = i
                while j < len(L) and L[j][1].strip():
                    j += 1
                out.append(self.inline("\n".join(x[1] for x in L[i:j])))
                i = j
                continue
            # Párrafo. Como en Obsidian, un salto de línea simple se respeta.
            j, partes, nivel = i, [], 0
            while j < len(L) and L[j][1].strip() and (j == i or not self._corta_parrafo(L, j)):
                partes.append(L[j][1].strip())
                j += 1
                if j < len(L) and re.match(r"^ {0,3}(={2,}|-{2,}) *$", L[j][1]):
                    nivel = 1 if "=" in L[j][1] else 2
                    j += 1
                    break
            if nivel:
                out.append(self._encabezado(nivel, " ".join(partes)))
            else:
                out.append("<p>" + "<br>\n".join(self.inline(p) for p in partes) + "</p>")
            i = j
        return "\n".join(out)

    @staticmethod
    def _es_tabla(L, i):
        return (
            "|" in L[i][1] and i + 1 < len(L) and "|" in L[i + 1][1] and "-" in L[i + 1][1] and bool(RE_DELIM.match(L[i + 1][1]))
        )

    def _corta_parrafo(self, L, j):
        s = L[j][1]
        if RE_VALLA.match(s) or RE_TITULO.match(s) or RE_HR.match(s) or s.strip().startswith((">", "$$", "%%")):
            return True
        m = RE_ITEM.match(s)
        if m and m.group(4).strip():
            return True
        return bool(RE_EMBEBIDO_SOLO.match(s)) or self._es_tabla(L, j)

    def _encabezado(self, nivel, texto):
        texto = re.sub(r" +\^[\w-]+$", "", texto.strip())
        base = _slug(texto) or "seccion"
        k = self.tope.slugs.get(base, 0)
        self.tope.slugs[base] = k + 1
        ident = base if not k else f"{base}-{k}"
        if self.prof == 0:
            self.titulos.append((nivel, re.sub(r"[*_`=~]|\[\[(?:[^\]|]*\|)?|\]\]", "", texto), ident))
        return f'<h{nivel} id="{_attr(ident)}">{self.inline(texto)}</h{nivel}>'

    def _codigo(self, lenguaje, codigo):
        lenguaje = lenguaje.lower()
        if lenguaje == "mermaid":
            self.tope.usa_mermaid = True
            return f'<pre class="mermaid">{_esc(codigo)}</pre>'
        if lenguaje == "dataview":
            from zonda.notas.dataview import Dataview  # acá: Dataview usa Markdown

            return Dataview(self).html(codigo)
        if lenguaje in ("dataviewjs", "tasks", "query", "base", "bases"):
            return tr(
                '<div class="consulta"><div class="nota-consulta">Consulta de {lenguaje}: el resultado se ve en '
                "Obsidian</div><pre><code>{codigo}</code></pre></div>",
                lenguaje=_esc(lenguaje),
                codigo=_esc(codigo),
            )
        self.tope.usa_codigo = True
        self.codigos.append(codigo)
        clase = f' class="language-{_attr(lenguaje)}"' if lenguaje else ""
        etiqueta = f'<span class="lang">{_esc(lenguaje)}</span>' if lenguaje else ""
        return tr(
            '<pre class="codigo">{etiqueta}<a class="copiar" '
            'href="orq:copiar?i={n}">copiar</a><code{clase}>{codigo}</code></pre>',
            etiqueta=etiqueta,
            n=len(self.codigos) - 1,
            clase=clase,
            codigo=_esc(codigo),
        )

    def _cita(self, dentro):
        if self.prof_cita >= TOPE_CITAS:  # «> > > …» cientos de veces: sin tope, Python se queda sin pila
            return "<blockquote>" + "<br>".join(_esc(x[1]) for x in dentro) + "</blockquote>"
        self.prof_cita += 1
        try:
            return self._armar_cita(dentro)
        finally:
            self.prof_cita -= 1

    def _armar_cita(self, dentro):
        m = re.match(r"^ *\[!([\w-]+)\]([+-]?) *(.*)$", dentro[0][1])
        if not m:
            return "<blockquote>" + self.bloques(dentro) + "</blockquote>"
        tipo = m.group(1).lower()
        icono, color = CALLOUTS.get(tipo, CALLOUTS["note"])
        titulo = self.inline(m.group(3).strip()) if m.group(3).strip() else _esc(tipo.capitalize())
        cuerpo = self.bloques(dentro[1:])
        r, g, b = (int(color[k : k + 2], 16) for k in (1, 3, 5))
        estilo = f"--c:{color};--cf:rgba({r},{g},{b},.09)"
        cabeza = f'<span class="ico">{icono}</span>{titulo}'
        if m.group(2):
            abierto = " open" if m.group(2) == "+" else ""
            return (
                f'<details class="callout" style="{estilo}"{abierto}><summary class="titulo">{cabeza}</summary>'
                f'<div class="cuerpo">{cuerpo}</div></details>'
            )
        return f'<div class="callout" style="{estilo}"><div class="titulo">{cabeza}</div><div class="cuerpo">{cuerpo}</div></div>'

    def _tabla(self, L):
        def celdas(s):
            s = s.strip()
            if s.startswith("|"):
                s = s[1:]
            if s.endswith("|") and not s.endswith("\\|"):
                s = s[:-1]
            return [c.strip() for c in re.split(r"(?<!\\)\|", s)]

        cabeza = celdas(L[0][1])
        alineado = []
        for d in celdas(L[1][1]):
            alineado.append(
                "center"
                if d.startswith(":") and d.endswith(":")
                else "right"
                if d.endswith(":")
                else "left"
                if d.startswith(":")
                else ""
            )

        def fila(cs, et):
            cs = (cs + [""] * len(cabeza))[: len(cabeza)]
            out = []
            for k, c in enumerate(cs):
                estilo = f' style="text-align:{alineado[k]}"' if k < len(alineado) and alineado[k] else ""
                out.append(f"<{et}{estilo}>{self.inline(c)}</{et}>")
            return "<tr>" + "".join(out) + "</tr>"

        cuerpo = "".join(fila(celdas(s), "td") for _, s in L[2:])
        return f'<div class="tabla"><table><thead>{fila(cabeza, "th")}</thead><tbody>{cuerpo}</tbody></table></div>'

    def _fin_lista(self, L, i):
        base = _sangria(L[i][1])
        ordenada = RE_ITEM.match(L[i][1]).group(2)[0].isdigit()
        j = i + 1
        while j < len(L):
            s = L[j][1]
            m = RE_ITEM.match(s)
            if m and _sangria(s) <= base + 1 and m.group(2)[0].isdigit() != ordenada:
                break  # de viñetas a números (o al revés): empieza otra lista
            if not s.strip():
                k = j + 1
                while k < len(L) and not L[k][1].strip():
                    k += 1
                if k < len(L) and (_sangria(L[k][1]) > base or (RE_ITEM.match(L[k][1]) and _sangria(L[k][1]) >= base)):
                    j = k
                    continue
                break
            if _sangria(s) > base or (RE_ITEM.match(s) and _sangria(s) >= base):
                j += 1
                continue
            if L[j - 1][1].strip() and not self._corta_parrafo(L, j):
                j += 1  # continuación "perezosa" del ítem anterior
                continue
            break
        return j

    def _lista(self, L):
        base = _sangria(L[0][1])
        primera = RE_ITEM.match(L[0][1])
        ordenada = primera.group(2)[0].isdigit()
        items = []
        for n, s in L:
            m = RE_ITEM.match(s)
            if m and _sangria(s) <= base + 1:
                espacios = len(m.group(3))
                desplaz = len(m.group(1)) + len(m.group(2)) + (espacios if 0 < espacios <= 4 else 1)
                items.append([n, m.group(4), [], desplaz])
            elif items:
                items[-1][2].append((n, s))
        suelta = any(not s.strip() for it in items for _, s in it[2])
        partes = []
        for n, texto, resto, desplaz in items:
            resto = [(k, s[min(desplaz, _sangria(s)) :]) for k, s in resto]
            # El primer párrafo del ítem va en línea; lo demás (sublistas, código…) como bloques
            cabeza = [texto]
            while resto and resto[0][1].strip() and not RE_ITEM.match(resto[0][1]) and not self._corta_parrafo(resto, 0):
                cabeza.append(resto.pop(0)[1].strip())
            clase = caja = ""
            m = re.match(r"^\[(.)\](?: +(.*))?$", cabeza[0])
            if m:
                marca = m.group(1)
                hecha = marca in "xX"
                cabeza[0] = m.group(2) or ""
                clase = ' class="tarea hecha"' if hecha else ' class="tarea"'
                href = "orq:tarea?" + urlencode({"r": self.rel, "l": n})
                simbolo = "✓" if hecha else ("" if marca == " " else _esc(marca))
                caja = tr(
                    '<a class="caja{valor}" href="{href}" title="Marcar / desmarcar">{simbolo}</a>',
                    valor=" hecha" if hecha else "",
                    href=_attr(href),
                    simbolo=simbolo,
                )
            interior = "<br>\n".join(self.inline(c) for c in cabeza)
            debajo = self.bloques(resto) if any(s.strip() for _, s in resto) else ""
            partes.append(f'<li{clase}>{caja}<span class="t">{interior}</span>{debajo}</li>')
        etiqueta = "ol" if ordenada else "ul"
        inicio = ""
        if ordenada:
            num = int(re.match(r"\d+", primera.group(2)).group())
            inicio = f' start="{num}"' if num != 1 else ""
        clase = ' class="suelta"' if suelta else ""
        return f"<{etiqueta}{inicio}{clase}>" + "\n".join(partes) + f"</{etiqueta}>"

    def _propiedades(self, props):
        if not props:
            return ""
        filas = []
        for clave, valor in props:
            valores = valor if isinstance(valor, list) else ([valor] if valor not in ("", None) else [])
            if clave.lower() in ("tags", "tag"):
                if isinstance(valor, str):
                    valores = [v for v in re.split(r"[,\s]+", valor) if v]
                celdas = " ".join(
                    f'<a class="tag" href="{_attr("orq:tag?" + urlencode({"t": v.lstrip("#")}))}">#{_esc(v.lstrip("#"))}</a>'
                    for v in valores
                )
            else:
                celdas = " ".join(f'<span class="valor">{self.inline(str(v))}</span>' for v in valores)
            celdas = celdas or '<span class="nada">—</span>'
            filas.append(f"<tr><th>{_esc(clave)}</th><td>{celdas}</td></tr>")
        return f'<table class="propiedades">{"".join(filas)}</table>'

    # --- dentro de una línea ---
    def inline(self, s):
        guardados = []

        def guardar(html):
            guardados.append(html)
            return f"\x00{len(guardados) - 1}\x00"

        def enlace(m):
            texto, url = m.group(1), plano(m.group(2), url=True)
            href = self._href(url)
            clase = ' class="wiki"' if href.startswith("orq:") else ""
            if re.fullmatch(URL, texto.strip()):
                texto = guardar(_esc(texto))
            return guardar(f'<a{clase} href="{_attr(href)}">') + texto + guardar("</a>")

        def etiqueta(m):
            html = self._etiqueta(m, plano)
            return guardar(html) if html else m.group(0)

        def plano(texto, url=False):
            """Lo guardado, como texto: dentro de un atributo no puede ir HTML (con un " adentro, `" onerror=…` o
            `" style=…` cerraban el atributo y agregaban otro). En una URL, nada de lo guardado: ni el resultado de una
            consulta, que podría llevarse el contenido de otra nota."""
            for _ in range(6):
                if "\x00" not in texto:
                    break
                texto = re.sub(
                    r"\x00(\d+)\x00",
                    lambda m: "" if url else html_unescape(re.sub(r"<[^>]*>", "", guardados[int(m.group(1))])),
                    texto,
                )
            return texto.replace("\x00", "")

        s = s.replace("\x00", "")
        s = re.sub(r" \^[A-Za-z0-9-]+$", "", s)  # ^id de bloque: Obsidian no lo muestra
        s = re.sub(r"(`+)(?!`)(.+?)(?<!`)\1(?!`)", lambda m: guardar(f"<code>{_esc(m.group(2))}</code>"), s)
        s = re.sub(r"%%.*?%%", "", s)
        # Como Obsidian: <script>, <style> e <iframe> escritos en la nota no se muestran ni se ejecutan
        s = re.sub(r"<(script|style|iframe)\b[^>]*>.*?(</\1\s*>|$)", "", s, flags=re.I | re.S)
        s = re.sub(r"!\[\[([^\[\]]+)\]\]", lambda m: guardar(self._incrustar(plano(m.group(1)))), s)
        s = re.sub(r"\[\[([^\[\]]+)\]\]", lambda m: guardar(self._wikilink(plano(m.group(1)))), s)
        s = re.sub(r"\\([\\`*_{}\[\]()#+\-.!|~=<>$%^])", lambda m: guardar(_esc(m.group(1))), s)
        s = re.sub(
            r"!\[([^\]]*)\]\(\s*<?([^()<>\s]+)>?(?:\s+\"[^\"]*\")?\s*\)",
            lambda m: guardar(self._imagen(plano(m.group(2), url=True), plano(m.group(1)))),
            s,
        )
        s = RE_ENLACE_MD.sub(enlace, s)
        s = re.sub(r"<(https?://[^>\s]+)>", lambda m: guardar(f'<a href="{_attr(m.group(1))}">{_esc(m.group(1))}</a>'), s)
        # Las etiquetas HTML antes que las direcciones sueltas: si no, la de <img src="https://…"> se volvía un enlace
        # dentro del atributo, y la imagen salía rota
        s = re.sub(r"<(/?)([A-Za-z][A-Za-z0-9]*)((?:\s[^<>]*)?)/?>", etiqueta, s)
        s = re.sub(URL_NOTA, lambda m: guardar(f'<a href="{_attr(m.group(0))}">{_esc(m.group(0))}</a>'), s)
        s = re.sub(r"\[\^([^\]\s]+)\]", lambda m: guardar(f'<sup class="pie">[{_esc(m.group(1))}]</sup>'), s)
        s = re.sub(r"&(?!#?[A-Za-z0-9]+;)", "&amp;", s).replace("<", "&lt;").replace(">", "&gt;")
        # Lo de adentro no cruza otro delimitador igual: con .+? cada ** sin cerrar recorría el resto del párrafo, y una
        # nota con muchos (100 KB) tardaba decenas de segundos con la ventana trabada.
        s = re.sub(r"\*\*\*(?=\S)((?:[^*]|\*(?!\*\*))+?)(?<=\S)\*\*\*", r"<strong><em>\1</em></strong>", s)
        s = re.sub(r"\*\*(?=\S)((?:[^*]|\*(?!\*))+?)(?<=\S)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"(?<!\w)__(?=\S)((?:[^_]|_(?!_)|(?<=\w)__(?=\w))+?)(?<=\S)__(?!\w)", r"<strong>\1</strong>", s)
        s = re.sub(r"(?<![\w*])\*(?=[^\s*])((?:[^*]|(?<=\s)\*(?=\s))+?)(?<=[^\s*])\*(?![\w*])", r"<em>\1</em>", s)
        s = re.sub(r"(?<!\w)_(?=[^\s_])((?:[^_]|(?<=\w)_(?=\w))+?)(?<=[^\s_])_(?!\w)", r"<em>\1</em>", s)
        s = re.sub(r"~~(?=\S)((?:[^~]|~(?!~))+?)(?<=\S)~~", r"<del>\1</del>", s)
        s = re.sub(r"==(?=\S)((?:[^=]|=(?!=))+?)(?<=\S)==", r"<mark>\1</mark>", s)
        s = RE_TAG.sub(lambda m: f'<a class="tag" href="{_attr("orq:tag?" + urlencode({"t": m.group(1)}))}">#{m.group(1)}</a>', s)
        for _ in range(6):
            if "\x00" not in s:
                break
            s = re.sub(r"\x00(\d+)\x00", lambda m: guardados[int(m.group(1))], s)
        return s

    def _etiqueta(self, m, plano=lambda texto, url=False: texto):
        """HTML escrito en la nota: solo pasan etiquetas inofensivas, sin scripts ni eventos."""
        cierre, nombre, atributos = m.group(1), m.group(2).lower(), m.group(3) or ""
        if nombre not in PERMITIDAS:
            return None
        if cierre:
            return f"</{nombre}>"
        partes = []
        for clave, valor in re.findall(r'([A-Za-z_:][\w:.-]*)(?:\s*=\s*("[^"]*"|\'[^\']*\'|[^\s"\'=<>`]+))?', atributos):
            clave = clave.lower()
            if clave not in ATRIBUTOS:
                continue
            valor = valor[1:-1] if valor[:1] in "\"'" and len(valor) >= 2 else valor
            valor = plano(valor, url=clave in ("href", "src"))
            if clave == "href":
                valor = self._href(valor)
            elif clave == "src":
                valor = self._src(valor)
            elif clave == "style":
                valor = estilo_seguro(valor)
                if not valor:
                    continue
            partes.append(f' {clave}="{_attr(valor)}"')
        return f"<{nombre}{''.join(partes)}>"

    def _partes_wiki(self, cuerpo):
        """[[nombre#ancla|alias]] → (nombre, ancla, alias, la nota a la que apunta o None, a dónde lleva)."""
        destino, _, alias = cuerpo.replace("\\|", "|").partition("|")
        nombre, _, ancla = destino.partition("#")
        nombre, ancla, alias = nombre.strip(), ancla.strip(), alias.strip()
        rel = self.b.i.resolver(nombre, self.rel) if nombre else self.rel
        if not nombre and self.rel == self.tope.rel:
            href = "#" + _slug(ancla)
        elif rel:
            href = "orq:nota?" + urlencode({"r": rel, "a": ancla})
        elif adjunto := self.b.i.adjunto(nombre, self.rel):
            href = Path(self.b.raiz, adjunto).as_uri()
        else:
            href = "orq:crear?" + urlencode({"n": nombre, "desde": self.rel})
        return nombre, ancla, alias, rel, href

    def _wikilink(self, cuerpo):
        nombre, ancla, alias, rel, href = self._partes_wiki(cuerpo)
        texto = alias or (f"{nombre} › {ancla.lstrip('^')}" if nombre and ancla else (ancla.lstrip("^") or nombre))
        if href.startswith("#"):
            return f'<a class="wiki" href="{_attr(href)}">{_esc(texto)}</a>'
        if rel:
            return f'<a class="wiki" href="{_attr(href)}" title="{_attr(rel[:-3])}">{_esc(texto)}</a>'
        if href.startswith("file:"):
            return f'<a class="adjunto" href="{_attr(href)}">{_esc(texto)}</a>'
        return tr(
            '<a class="wiki falta" href="{href}" title="Todavía no existe: clic para crearla">{valor}</a>',
            href=_attr(href),
            valor=_esc(texto),
        )

    def destino(self, tipo, valor):
        """A dónde lleva un enlace escrito en la nota (lo que da enlace_en), para seguirlo desde el editor: lo mismo que
        en la vista con formato. None si no lleva a ningún lado (por ejemplo, un javascript:)."""
        if tipo == "wiki":
            _nombre, ancla, _alias, _rel, href = self._partes_wiki(valor)
        else:
            ancla, href = unquote(valor.partition("#")[2]), self._href(valor)
        if href == "#":
            return None
        return "orq:nota?" + urlencode({"r": self.rel, "a": ancla}) if href.startswith("#") else href

    def _incrustar(self, cuerpo, bloque=False):
        cuerpo = cuerpo.replace("\\|", "|")
        destino, _, extra = cuerpo.partition("|")
        nombre, _, ancla = destino.partition("#")
        nombre, ancla = nombre.strip(), ancla.strip()
        adjunto = self.b.i.adjunto(nombre, self.rel) if os.path.splitext(nombre)[1] else None
        if adjunto:
            uri = _attr(Path(self.b.raiz, adjunto).as_uri())
            ext = os.path.splitext(adjunto)[1].lower()
            if ext in EXT_IMAGEN:
                m = re.match(r"^\s*(\d+)(?:x(\d+))?\s*$", extra)
                tam = (f' width="{m.group(1)}"' + (f' height="{m.group(2)}"' if m.group(2) else "")) if m else ""
                return f'<img src="{uri}" alt="{_attr(extra.strip() or os.path.basename(adjunto))}"{tam}>'
            if ext in EXT_VIDEO:
                return f'<video src="{uri}" controls></video>'
            if ext in EXT_AUDIO:
                return f'<audio src="{uri}" controls></audio>'
            return f'<a class="adjunto" href="{uri}">📎 {_esc(os.path.basename(adjunto))}</a>'
        rel = self.b.i.resolver(nombre, self.rel) if nombre else self.rel
        # Hasta dos niveles y cien en total: una nota con mil ![[otra]], que a su vez tiene mil, se dibujaba un millón
        # de veces con la ventana trabada
        if not bloque or not rel or self.prof >= 2 or rel == self.rel and not ancla or self.tope.incrustadas >= TOPE_INCRUSTADAS:
            return self._wikilink(cuerpo)
        self.tope.incrustadas += 1
        try:
            lineas = lineas_md(leer_texto(self.b.ruta(rel)))
        except OSError:
            return self._wikilink(cuerpo)
        _, inicio = frontmatter(lineas)
        sub = Markdown(self.b, rel, padre=self)
        html = sub.bloques(seccion(lineas[inicio:], ancla))
        href = "orq:nota?" + urlencode({"r": rel, "a": ancla})
        titulo = os.path.basename(rel)[:-3] + (f" › {ancla.lstrip('^')}" if ancla else "")
        return f'<div class="incrustada"><a class="wiki titulo-inc" href="{_attr(href)}">{_esc(titulo)}</a>{html}</div>'

    def _imagen(self, url, alt):
        alt, _, ancho = alt.partition("|")
        if es_remota(url) and (not OPCIONES["imagenes_remotas"] or self.sin_remotas):
            # No se carga (avisaría al autor de la nota que la abriste): queda un enlace para verla si quieres
            texto = alt.strip() or urlsplit(limpiar(url)).netloc
            return tr(
                '<a class="imagen-remota" href="{href}" title="Imagen de internet: no se carga (☰ → Ajustes → '
                'Notas y recordatorios)">🖼 {valor}</a>',
                href=_attr(self._href(url)),
                valor=_esc(texto),
            )
        tam = f' width="{ancho.strip()}"' if ancho.strip().isdigit() else ""
        return f'<img src="{_attr(self._src(url))}" alt="{_attr(alt)}"{tam}>'

    def _ruta_relativa(self, url):
        """Un enlace markdown relativo a la nota (o a la raíz del vault) → ruta dentro del vault, si existe."""
        limpio = unquote(url.split("#")[0])
        if not limpio:
            return None
        for base in (os.path.dirname(self.rel), ""):
            rel = os.path.normpath(os.path.join(base, limpio.lstrip("/") if not base else limpio))
            if not rel.startswith("..") and os.path.exists(self.b.ruta(rel)):
                return rel
        return None

    def _src(self, url):
        url = limpiar(url)
        if es_remota(url) and (not OPCIONES["imagenes_remotas"] or self.sin_remotas):
            return ""
        if re.match(r"^(https?:|data:image/)", url, re.I):
            return url
        if re.match(r"^[a-z][a-z0-9+.-]*:", url, re.I) and not url.lower().startswith("file:"):
            return ""
        rel = self._ruta_relativa(url)
        if rel:
            return Path(self.b.raiz, rel).as_uri()
        adjunto = self.b.i.adjunto(os.path.basename(unquote(url)), self.rel)
        return Path(self.b.raiz, adjunto).as_uri() if adjunto else url

    def _href(self, url):
        url = limpiar(url)  # como lo leería el navegador: "\x01javascript:" o "java\nscript:" no se escapan
        if es_codigo(url):
            return "#"
        if esquema(url) == "orq":  # los de Zonda los arma Zonda: uno escrito en la nota tildaría tareas de otra
            return "#"
        if re.match(r"^[a-z][a-z0-9+.-]*:", url, re.I) or url.startswith("#"):
            return url
        ancla = unquote(url.partition("#")[2])
        rel = self._ruta_relativa(url)
        if rel and rel.lower().endswith(".md"):
            return "orq:nota?" + urlencode({"r": rel, "a": ancla})
        if rel:
            return Path(self.b.raiz, rel).as_uri()
        # Obsidian también acepta [texto](Nota); y si la ruta quedó vieja, se prueba por el nombre del archivo
        destino = unquote(url.split("#")[0])
        nota = self.b.i.resolver(destino, self.rel) or self.b.i.resolver(os.path.basename(destino), self.rel)
        return "orq:nota?" + urlencode({"r": nota, "a": ancla}) if nota else url


def es_remota(url):
    return re.match(r"^https?:", limpiar(url), re.I) is not None


def politica_nota(nonce, remotas=True):
    """La política de seguridad (CSP) de la página de una nota. Corren solo nuestros scripts (los que llevan el
    nonce de esta página) y las bibliotecas locales (Prism, Mermaid); nada se conecta a ningún lado, y un
    javascript: que se haya colado no corre. Las imágenes son locales, y de la web si remotas (como en Obsidian)."""
    return (
        "default-src 'none'; "
        f"script-src 'nonce-{nonce}' file:; "
        "style-src 'unsafe-inline' file:; "
        f"img-src file: data:{' https: http:' if remotas else ''}; "
        "font-src file: data:; "
        "media-src file:; "  # los videos y audios incrustados (![[clase.mp4]]), que son del vault: sin esto no andaban
        "connect-src 'none'; frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'"
    )


CSS_NOTA = """
:root { --fondo:#1b1b22; --texto:#dcdde3; --tenue:#8b8d98; --borde:#30313b; --acento:#a48cf7; --enlace:#8ab4f8; --caja:#24252e; }
html { background:var(--fondo); }
body { margin:0; padding:26px 40px 90px; color:var(--texto); font:15px/1.65 "Inter","Cantarell","Noto Sans","Ubuntu",sans-serif; }
article { max-width:800px; margin:0 auto; }
::selection { background:rgba(164,140,247,.35); }
h1.titulo-nota { font-size:2em; margin:0 0 .5em; }
h1,h2,h3,h4,h5,h6 { line-height:1.3; margin:1.4em 0 .5em; font-weight:650; color:#f0f0f5; }
h1 { font-size:1.7em } h2 { font-size:1.42em } h3 { font-size:1.2em } h4 { font-size:1.06em } h5,h6 { font-size:1em; color:var(--tenue) }
p { margin:.6em 0 }
a { color:var(--enlace); text-decoration:none; } a:hover { text-decoration:underline; }
a.wiki { color:var(--acento); } a.wiki.falta { opacity:.6; text-decoration:underline dotted; }
a.tag { background:rgba(164,140,247,.14); color:var(--acento); border-radius:10px; padding:0 7px; font-size:.88em; }
a.adjunto { color:var(--enlace); }
code { font-family:"MONO",monospace; background:var(--caja); border-radius:4px; padding:1px 5px; font-size:.86em; }
pre { background:var(--caja); border-radius:6px; padding:12px 14px; overflow-x:auto; position:relative; }
pre code { background:none; padding:0; font-size:.84em; line-height:1.5; }
pre .lang { position:absolute; right:10px; top:5px; font-size:11px; color:var(--tenue); }
pre a.copiar { position:absolute; right:10px; bottom:5px; font-size:11px; opacity:0; }
pre:hover a.copiar { opacity:1; }
pre.mermaid { background:transparent; text-align:center; font-family:inherit; }
.consulta .nota-consulta { font-size:.8em; color:var(--tenue); margin-top:1em; }
.math { font-family:"MONO",monospace; color:var(--tenue); white-space:pre-wrap; margin:1em 0; }
blockquote { border-left:3px solid var(--borde); margin:1em 0; padding:.1em 1em; color:#b8bac4; }
.tabla { overflow-x:auto; margin:1em 0; width:max-content; max-width:min(calc(50vw + 360px), calc(100vw - 80px)); }
table { border-collapse:collapse; }
th,td { border:1px solid var(--borde); padding:5px 10px; vertical-align:top; }
th { background:rgba(255,255,255,.04); text-align:left; }
hr { border:none; border-top:1px solid var(--borde); margin:2em 0; }
img,video { max-width:100%; border-radius:4px; }
mark { background:rgba(227,179,65,.35); color:inherit; border-radius:2px; padding:0 2px; }
ul,ol { padding-left:1.6em; margin:.5em 0; } li { margin:.12em 0; } ul.suelta>li,ol.suelta>li { margin:.45em 0; }
li.tarea { list-style:none; position:relative; }
a.caja { position:absolute; left:-23px; top:.36em; width:13px; height:13px; border:1.5px solid var(--tenue); border-radius:4px;
         text-align:center; line-height:13px; font-size:10px; color:#16161c; text-decoration:none; font-weight:bold; }
a.caja:hover { border-color:var(--acento); text-decoration:none; }
a.caja.hecha { background:var(--acento); border-color:var(--acento); }
li.hecha>.t { color:var(--tenue); text-decoration:line-through; }
.callout { border-left:3px solid var(--c); background:var(--cf); border-radius:6px; padding:9px 14px; margin:1em 0; }
.callout>.titulo { color:var(--c); font-weight:600; cursor:default; }
details.callout>summary { cursor:pointer; list-style:none; }
details.callout>summary::-webkit-details-marker { display:none; }
details.callout>summary::after { content:" ▸"; } details.callout[open]>summary::after { content:" ▾"; }
.callout .ico { margin-right:.45em; }
.callout .cuerpo>:first-child { margin-top:.35em; } .callout .cuerpo>:last-child { margin-bottom:0; }
table.propiedades { margin:0 0 1.6em; font-size:.9em; }
table.propiedades th,table.propiedades td { border:none; background:none; padding:2px 14px 2px 0; font-weight:normal; }
table.propiedades th { color:var(--tenue); min-width:110px; }
table.propiedades .valor + .valor::before { content:", "; color:var(--tenue); }
table.propiedades .nada { color:var(--tenue); }
.incrustada { border-left:2px solid var(--acento); padding:2px 0 2px 14px; margin:1em 0; }
.incrustada>.titulo-inc { font-size:.85em; color:var(--tenue); }
sup.pie { color:var(--tenue); }
.entrantes { max-width:800px; margin:3em auto 0; border-top:1px solid var(--borde); padding-top:1em; font-size:.9em; }
.entrantes h4 { margin:0 0 .5em; color:var(--tenue); font-weight:600; }
.entrantes a { display:block; padding:2px 0; }
.entrantes .carpeta { color:var(--tenue); font-size:.85em; margin-left:.6em; }
.dv { margin:1em 0; }
.dv .dv-nulo, .dv .dv-cuenta { color:var(--tenue); }
.dv ul.dv-lista { margin:0; padding-left:1.1em; }
.dv tr.dv-grupo td { background:rgba(164,140,247,.08); font-weight:600; }
.dv .dv-titulo-grupo { font-weight:600; margin:.9em 0 .1em; }
.dv .dv-vacio { color:var(--tenue); font-style:italic; }
.dv-error { border-left:3px solid #e5534b; background:rgba(229,83,75,.08); padding:8px 12px; border-radius:6px; font-size:.9em; margin:1em 0; }
.dv-error pre { margin:.5em 0 0; }
.imagen-sola { text-align:center; } .imagen-sola img { max-height:85vh; }
.token.comment,.token.prolog,.token.doctype,.token.cdata { color:#6c7086; font-style:italic; }
.token.punctuation { color:#9399b2; }
.token.property,.token.tag,.token.constant,.token.symbol,.token.deleted { color:#f38ba8; }
.token.boolean,.token.number { color:#fab387; }
.token.selector,.token.attr-name,.token.string,.token.char,.token.builtin,.token.inserted { color:#a6e3a1; }
.token.operator,.token.entity,.token.url { color:#89dceb; }
.token.atrule,.token.attr-value,.token.keyword { color:#cba6f7; }
.token.function,.token.class-name { color:#89b4fa; }
.token.regex,.token.important,.token.variable { color:#f9e2af; }
"""

JS_NOTA = """
(function(){
var b=document.body;
var post=function(o){try{window.webkit.messageHandlers.orq.postMessage(JSON.stringify(o));}catch(e){}};
var alto=function(){return Math.max(1,document.documentElement.scrollHeight-window.innerHeight);};
var ir=function(){
  var a=b.dataset.ancla;
  if(a){var e=document.getElementById(a);if(e){e.scrollIntoView();return;}}
  var f=parseFloat(b.dataset.frac||'0');if(f>0)window.scrollTo(0,f*alto());
};
var t=null;
window.addEventListener('scroll',function(){clearTimeout(t);t=setTimeout(function(){post({t:'y',f:window.scrollY/alto()});},120);});
document.addEventListener('selectionchange',function(){post({t:'sel',s:String(window.getSelection()||'')});});
if(window.Prism){try{Prism.highlightAll();}catch(e){}}
ir();
if(window.mermaid){try{
  mermaid.initialize({startOnLoad:false,theme:document.documentElement.dataset.modo==='claro'?'default':'dark',securityLevel:'strict'});
  mermaid.run({querySelector:'pre.mermaid'}).then(function(){ir();post({t:'mermaid',ok:true});},function(){ir();post({t:'mermaid',ok:false});});
}catch(e){post({t:'mermaid',ok:false});}}
post({t:'listo'});
})();
"""
