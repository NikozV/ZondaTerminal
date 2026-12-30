#!/usr/bin/env python3
"""Arma el manual en PDF (src/zonda/manual/manual.pdf y manual.en.pdf) desde manual.md, manual.en.md y sus capturas.

Dibuja el Markdown con el mismo motor que las notas del Vault, en WebKitGTK, y lo imprime a PDF (A4, en claro).
Corre en una pantalla invisible (Broadway): no se abre ninguna ventana. Si cambias manual.md o las capturas,
vuelve a correrlo y commitea el PDF junto con el resto.

Uso (desde la raíz del repo):  .venv/bin/python herramientas/manual/pdf.py [es|en]   (sin idioma, los dos)
"""

import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO / "src"))

MARGEN_MM = {"arriba": 16, "abajo": 16, "izquierda": 17, "derecha": 17}


def imprimir(destino, idioma):
    """Dentro de la pantalla invisible: imprime el manual dos veces. La primera, para saber en qué página cae cada
    sección; la segunda, con esos números en el índice (el índice va en la portada, así no corre las páginas).
    Después, si está Ghostscript, lo pule: letras sin repetir, números de página, índice que se puede tocar y
    marcadores para la barra lateral del visor."""
    from zonda.manual import html_manual, secciones

    with tempfile.TemporaryDirectory(prefix="zonda-pdf-") as tmp:
        tmp = Path(tmp)
        planas = capturas_planas(tmp, idioma)
        titulos = secciones(html_manual(idioma=idioma))
        borrador = tmp / "borrador.pdf"
        a_pdf(con_capturas(html_manual(idioma=idioma), planas), tmp, borrador)
        paginas = {ancla: pag for ancla, (pag, _y) in ubicar(borrador, titulos)[0].items()}
        for ancla, titulo in titulos:
            if ancla not in paginas:
                print(f"  ¡no encontré «{titulo}» en el PDF!", flush=True)
        impreso = tmp / "impreso.pdf"
        a_pdf(con_capturas(html_manual(paginas=paginas, idioma=idioma), planas), tmp, impreso)
        print(f"  índice: {len(paginas)} de {len(titulos)} secciones con su página", flush=True)
        if not pulir(impreso, destino, titulos, idioma):
            shutil.copy(impreso, destino)


def lineas_pdf(pdf):
    """Las líneas de texto de cada página, con su caja: [[(texto, x0, y0, x1, y1), …], …] (pdftotext, de poppler)."""
    salida = subprocess.run(["pdftotext", "-bbox-layout", str(pdf), "-"], capture_output=True, text=True).stdout
    paginas = []
    for pagina in salida.split("<page ")[1:]:
        lineas = []
        for caja, palabras in re.findall(r"<line ([^>]*)>(.*?)</line>", pagina, re.S):
            texto = unicodedata.normalize("NFKC", " ".join(html.unescape(w) for w in re.findall(r">([^<]*)</word>", palabras)))
            x0, y0, x1, y1 = (float(re.search(rf'{k}="([\d.]+)"', caja).group(1)) for k in ("xMin", "yMin", "xMax", "yMax"))
            lineas.append((texto.strip(), x0, y0, x1, y1))
        paginas.append(lineas)
    return paginas


def ubicar(pdf, titulos):
    """Dónde quedó cada sección ({ancla: (página, y)}) y cada renglón del índice de la portada ({ancla: caja})."""
    if not shutil.which("pdftotext"):
        print("  (sin pdftotext, de poppler-utils: el índice va sin números de página)", flush=True)
        return {}, {}
    paginas = lineas_pdf(pdf)
    secciones, indice, desde = {}, {}, 1  # la primera hoja es la portada, con el índice
    for ancla, titulo in titulos:
        for n in range(desde, len(paginas)):
            linea = next((li for li in paginas[n] if li[0] == titulo), None)
            if linea:
                secciones[ancla], desde = (n + 1, linea[2]), n
                break
        renglon = next((li for li in paginas[0] if li[0].startswith(titulo + " .")), None) if paginas else None
        if renglon:
            indice[ancla] = renglon[1:]
    return secciones, indice


def utf16(texto):
    """Un texto para pdfmark, con acentos: hexadecimal UTF-16 con su marca de orden."""
    return "<FEFF" + texto.encode("utf-16-be").hex().upper() + ">"


def pulir(impreso, destino, titulos, idioma):
    """Lo pasa por Ghostscript: las letras quedan una sola vez (WebKit las repite en cada hoja), números de página al
    pie (menos en la portada), el índice lleva a cada sección y el visor muestra los marcadores. Sin gs, no hace nada."""
    import zonda
    from zonda.manual import titulo as titulo_manual

    if not shutil.which("gs"):
        print("  (sin Ghostscript: el PDF queda sin números de página ni marcadores)", flush=True)
        return False
    secciones, indice = ubicar(impreso, titulos)
    alto = 842
    marcas = [
        f"[/Title {utf16(titulo_manual(idioma))} /Author {utf16(zonda.NOMBRE)} "
        f"/Subject {utf16('Manual de uso' if idioma == 'es' else 'User manual')} /DOCINFO pdfmark",
        "[/PageMode /UseOutlines /DOCVIEW pdfmark",
    ]
    for ancla, titulo in titulos:
        if ancla not in secciones:
            continue
        pagina, y = secciones[ancla]
        destino_y = round(alto - y + 14)
        marcas.append(f"[/Title {utf16(titulo)} /Page {pagina} /View [/XYZ null {destino_y} null] /OUT pdfmark")
        if ancla in indice:
            x0, y0, x1, y1 = indice[ancla]
            marcas.append(
                f"[/SrcPg 1 /Rect [{x0:.1f} {alto - y1:.1f} {x1:.1f} {alto - y0:.1f}] /Border [0 0 0] "
                f"/Page {pagina} /View [/XYZ null {destino_y} null] /Subtype /Link /ANN pdfmark"
            )
    archivo_marcas = impreso.with_suffix(".marcas.ps")
    archivo_marcas.write_text("\n".join(marcas) + "\n", encoding="ascii")
    numeros = (  # al pie de cada hoja, en gris, menos en la portada
        "<< /EndPage { exch pop 0 eq { gsave /Helvetica findfont 9 scalefont setfont 0.45 setgray "
        "currentpagedevice /PageSize get aload pop pop 2 div 22 moveto "
        "/orq_n where { pop /orq_n orq_n 1 add def } { /orq_n 1 def } ifelse "
        "orq_n 1 gt { orq_n 20 string cvs dup stringwidth pop 2 div neg 0 rmoveto show } if grestore true } "
        "{ false } ifelse } bind >> setpagedevice"
    )
    r = subprocess.run(
        ["gs", "-q", "-dBATCH", "-dNOPAUSE", "-sDEVICE=pdfwrite", "-dCompatibilityLevel=1.7",
         "-sColorConversionStrategy=RGB", "-sProcessColorModel=DeviceRGB",
         "-dDownsampleColorImages=false", "-dDownsampleGrayImages=false",
         "-dAutoFilterColorImages=false", "-sColorImageFilter=FlateEncode",
         "-dAutoFilterGrayImages=false", "-sGrayImageFilter=FlateEncode",
         f"-sOutputFile={destino}", "-c", numeros, "-f", str(impreso), str(archivo_marcas)],
        capture_output=True, text=True,
    )  # fmt: skip
    if r.returncode != 0 or not destino.is_file():
        print(f"  (Ghostscript falló, queda el PDF sin pulir: {r.stderr.strip()[-300:]})", flush=True)
        return False
    print(f"  pulido: {len(secciones)} marcadores, {len(indice)} enlaces en el índice, números de página", flush=True)
    return True


def capturas_planas(carpeta, idioma):
    """Las capturas sobre blanco, sin transparencia: en papel no hace falta y así el PDF pesa menos."""
    import cairo

    from zonda.manual import capturas

    nombres = {}
    for png in capturas(idioma):
        imagen = cairo.ImageSurface.create_from_png(str(png))
        plano = cairo.ImageSurface(cairo.FORMAT_RGB24, imagen.get_width(), imagen.get_height())
        ctx = cairo.Context(plano)
        ctx.set_source_rgb(1, 1, 1)
        ctx.paint()
        ctx.set_source_surface(imagen, 0, 0)
        ctx.paint()
        destino = carpeta / png.name
        plano.write_to_png(str(destino))
        nombres[png.as_uri()] = destino.as_uri()
    return nombres


def con_capturas(pagina, nombres):
    for original, plana in nombres.items():
        pagina = pagina.replace(f'src="{original}"', f'src="{plana}"')
    return pagina


def a_pdf(pagina_html, base, destino):
    """Carga la página en un WebView y la imprime al archivo PDF (A4) con la impresora «a un archivo» de GTK."""
    from zonda.ui.gtk import Gdk, GLib, Gtk, WebKit2

    Gdk.Screen.get_default().set_resolution(96.0)  # Broadway no la informa y WebKit dibujaría diminuto
    web = WebKit2.WebView()
    ventana = Gtk.OffscreenWindow()
    ventana.set_default_size(900, 1200)
    ventana.add(web)
    ventana.show_all()
    estado = {"cargado": False, "fin": None}
    web.connect("load-changed", lambda _w, ev: ev == WebKit2.LoadEvent.FINISHED and estado.update(cargado=True))
    web.load_html(pagina_html, base.as_uri() + "/")

    def bombear(condicion, tope):
        fin = time.time() + tope
        while not condicion() and time.time() < fin:
            while Gtk.events_pending():
                Gtk.main_iteration_do(False)
            time.sleep(0.02)
        return condicion()

    if not bombear(lambda: estado["cargado"], 30):
        sys.exit("El manual no terminó de cargar.")
    bombear(lambda: False, 1.5)  # que terminen de llegar las imágenes

    ajustes = Gtk.PrintSettings()
    ajustes.set_printer("Print to File")  # la impresora «a un archivo» de GTK (en inglés: el proceso corre con LC_ALL=C)
    ajustes.set(Gtk.PRINT_SETTINGS_OUTPUT_FILE_FORMAT, "pdf")
    ajustes.set(Gtk.PRINT_SETTINGS_OUTPUT_URI, destino.as_uri())
    hoja = Gtk.PageSetup()
    hoja.set_paper_size(Gtk.PaperSize.new(Gtk.PAPER_NAME_A4))
    hoja.set_top_margin(MARGEN_MM["arriba"], Gtk.Unit.MM)
    hoja.set_bottom_margin(MARGEN_MM["abajo"], Gtk.Unit.MM)
    hoja.set_left_margin(MARGEN_MM["izquierda"], Gtk.Unit.MM)
    hoja.set_right_margin(MARGEN_MM["derecha"], Gtk.Unit.MM)

    impresion = WebKit2.PrintOperation.new(web)
    impresion.set_print_settings(ajustes)
    impresion.set_page_setup(hoja)
    impresion.connect("finished", lambda *_: estado.update(fin="ok"))
    impresion.connect("failed", lambda _i, error: estado.update(fin=f"falló: {error}"))
    impresion.print_()
    if not bombear(lambda: estado["fin"], 120):
        sys.exit("La impresión no terminó.")
    GLib.usleep(200_000)
    ventana.destroy()
    if estado["fin"] != "ok" or not destino.is_file() or destino.stat().st_size < 10_000:
        sys.exit(f"No se pudo armar el PDF ({estado['fin']}).")


def main():
    if sys.argv[1:2] == ["--imprimir"]:
        from pantalla import correr_y_terminar

        return correr_y_terminar(imprimir, Path(sys.argv[2]), sys.argv[3])
    from zonda.manual import IDIOMAS

    pedidos = sys.argv[1:] or IDIOMAS
    if not set(pedidos) <= set(IDIOMAS):
        sys.exit(__doc__)
    if not shutil.which("broadwayd"):
        sys.exit("Hace falta broadwayd (viene con GTK 3: paquete libgtk-3-bin).")
    for idioma in pedidos:
        armar(idioma)


def armar(idioma):
    from zonda.manual import archivo_huella, huella, pdf

    with tempfile.TemporaryDirectory(prefix="zonda-pdf-") as tmp:
        nuevo = Path(tmp) / "manual.pdf"
        for n in range(70, 99):  # un número de pantalla libre
            broadway = subprocess.Popen(["broadwayd", f":{n}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(0.4)
            if broadway.poll() is None:
                break
        entorno = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")}
        entorno.update(
            GDK_BACKEND="broadway",
            BROADWAY_DISPLAY=f":{n}",
            NO_AT_BRIDGE="1",
            LC_ALL="C.UTF-8",
            LANGUAGE="C",
            ZONDA_IDIOMA=idioma,
        )
        entorno["ZONDA_BROADWAYD_PID"] = str(broadway.pid)  # la app lo cierra antes de irse: ver pantalla.py
        try:
            r = subprocess.run([sys.executable, __file__, "--imprimir", str(nuevo), idioma], env=entorno, timeout=300)
        finally:
            broadway.terminate()
        if r.returncode != 0 or not nuevo.is_file():
            sys.exit("No se pudo armar el PDF.")
        shutil.move(nuevo, pdf(idioma))
    archivo_huella(idioma).write_text(huella(idioma) + "\n")
    print(f"Listo: {pdf(idioma).relative_to(REPO)} ({pdf(idioma).stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
