"""El árbol de divisiones de los paneles de un proyecto (al lado / abajo)."""


# --- disposición de los paneles: un árbol de divisiones, como en Terminator ---
# Una hoja es un Panel; una Division parte el espacio en dos: "h" = lado a lado, "v" = uno arriba del otro.


class Division:
    def __init__(self, orientacion, a, b, ratio=0.5):
        self.orientacion = orientacion
        self.a, self.b = a, b
        self.ratio = ratio
        self.lista = False  # ya se aplicó la posición guardada al widget


def hojas(nodo):
    if nodo is None:
        return []
    if isinstance(nodo, Division):
        return hojas(nodo.a) + hojas(nodo.b)
    return [nodo]


def reemplazar(nodo, viejo, nuevo):
    if nodo is viejo:
        return nuevo
    if isinstance(nodo, Division):
        nodo.a = reemplazar(nodo.a, viejo, nuevo)
        nodo.b = reemplazar(nodo.b, viejo, nuevo)
    return nodo


def quitar_hoja(nodo, hoja):
    """Saca un panel del árbol: su vecino ocupa el lugar de la división."""
    if nodo is hoja:
        return None
    if isinstance(nodo, Division):
        a, b = quitar_hoja(nodo.a, hoja), quitar_hoja(nodo.b, hoja)
        if a is None:
            return b
        if b is None:
            return a
        nodo.a, nodo.b = a, b
    return nodo


def lugar_de(nodo, hoja):
    """Dónde está un panel, para poder volver a ponerlo ahí: la orientación y el tamaño de su división, si es el primero
    de los dos y los ids de lo que tiene al lado. None si es el único."""
    if not isinstance(nodo, Division):
        return None
    if hoja in (nodo.a, nodo.b):
        vecino = nodo.b if hoja is nodo.a else nodo.a
        return {
            "orientacion": nodo.orientacion,
            "ratio": nodo.ratio,
            "primero": hoja is nodo.a,
            "vecinos": {p.id for p in hojas(vecino)},
        }
    return lugar_de(nodo.a, hoja) or lugar_de(nodo.b, hoja)


def poner_en(raiz, hoja, lugar):
    """Agrega un panel en el lugar que tenía (lugar_de). Si lo que estaba al lado ya no está así, a la derecha de todo."""

    def buscar(nodo):
        if {p.id for p in hojas(nodo)} == lugar["vecinos"]:
            return nodo
        return (buscar(nodo.a) or buscar(nodo.b)) if isinstance(nodo, Division) else None

    vecino = buscar(raiz) if lugar else None
    if vecino is None:
        return Division("h", raiz, hoja, 0.66)
    par = (hoja, vecino) if lugar["primero"] else (vecino, hoja)
    return reemplazar(raiz, vecino, Division(lugar["orientacion"], *par, lugar["ratio"]))


def en_fila(paneles):
    """Paneles lado a lado, todos del mismo ancho (la disposición de antes)."""
    if not paneles:
        return None
    if len(paneles) == 1:
        return paneles[0]
    return Division("h", paneles[0], en_fila(paneles[1:]), 1 / len(paneles))


def serializar(nodo):
    if nodo is None:
        return None
    if isinstance(nodo, Division):
        return {"division": nodo.orientacion, "ratio": round(nodo.ratio, 4), "a": serializar(nodo.a), "b": serializar(nodo.b)}
    return {"panel": nodo.id}


def deserializar(datos, por_id):
    """Rearma el árbol guardado. Devuelve None si no coincide con los paneles (y se usa en_fila)."""
    if not isinstance(datos, dict):
        return None
    if "panel" in datos:
        return por_id.pop(datos["panel"], None)
    if datos.get("division") in ("h", "v"):
        a, b = deserializar(datos.get("a"), por_id), deserializar(datos.get("b"), por_id)
        if a is None or b is None:
            return None
        ratio = datos.get("ratio", 0.5)
        return Division(datos["division"], a, b, min(0.95, max(0.05, ratio if isinstance(ratio, (int, float)) else 0.5)))
    return None
