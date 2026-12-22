"""El trackpad de Mac en la terminal. GTK cuenta los gestos en vueltas de rueda en Linux y en píxeles en Mac, y VTE toma
siempre vueltas: 100 píxeles, un gesto corto, corrían 400 líneas en vez de 6, y a Claude o a vim les llegaban 100
vueltas juntas. Los paneles con barra de GTK no lo necesitan: en Mac ya cuentan en píxeles."""

from math import ceil


def vueltas(pixeles, alto_linea, filas):
    """Cuántas vueltas de rueda son esos píxeles, para que lo que se ve siga a los dedos. VTE corre en cada una la décima
    parte de las filas; un programa que usa el mouse corre unas tres líneas, así que con él también queda parecido."""
    return pixeles / (alto_linea * max(1, ceil(filas / 10)))


def en_vueltas(ev, term):
    """El evento que hay que darle a la terminal en lugar de este, o None si es la rueda de un mouse: esa va tal cual."""
    con_pixeles, dx, dy = ev.get_scroll_deltas()
    if not con_pixeles:
        return None
    nuevo = ev.copy()
    alto, filas = term.get_char_height(), term.get_row_count()
    nuevo.scroll.delta_x, nuevo.scroll.delta_y = vueltas(dx, alto, filas), vueltas(dy, alto, filas)
    return nuevo
