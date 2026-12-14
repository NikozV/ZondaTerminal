"""El grafo del historial: en qué carril va cada commit y qué líneas pasan por su renglón (sin GTK).

`git log --graph` dibuja con caracteres (| / \\) que se ven cortados. Acá se calcula lo mismo como datos, para
dibujarlo con líneas continuas y curvas (ui/panel_git.py): cada renglón dice dónde va el punto del commit, qué
carriles lo cruzan de arriba abajo, cuáles entran al punto desde arriba y a cuáles sale hacia abajo (sus padres).

Un carril espera un commit (el próximo de esa rama); dos carriles pueden esperar el mismo, y ahí se juntan. Los
carriles no se corren de lugar: así las líneas que pasan son rectas, y solo se curvan donde una rama sale o se junta.
"""

from dataclasses import dataclass, field

SEP = "\x1f"
FORMATO = "%H%x1f%P%x1f%h%x1f%D%x1f%s%x1f%ar"  # para git log --format


@dataclass
class Renglon:
    hash: str
    corto: str
    refs: list  # «HEAD -> main», «origin/main», «tag: v1»…
    asunto: str
    cuando: str
    carril: int = 0  # dónde va el punto
    color: int = 0  # índice de color del carril del punto
    merge: bool = False
    pasan: list = field(default_factory=list)  # [(carril, color)]: de arriba abajo, sin tocar el punto
    entran: list = field(default_factory=list)  # [(carril, color)]: desde arriba hasta el punto
    salen: list = field(default_factory=list)  # [(carril, color)]: desde el punto hasta abajo

    def ancho(self):
        """Cuántos carriles ocupa el renglón."""
        usados = [self.carril] + [c for c, _ in self.pasan + self.entran + self.salen]
        return max(usados) + 1


def leer_log(salida):
    """Los renglones de `git log --format=FORMATO`, sin carriles todavía."""
    renglones = []
    for linea in (salida or "").splitlines():
        partes = linea.split(SEP)
        if len(partes) < 6 or not partes[0]:
            continue
        refs = [r for r in partes[3].split(", ") if r]
        renglon = Renglon(partes[0], partes[2], refs, partes[4], partes[5])
        renglon.padres = partes[1].split()
        renglones.append(renglon)
    return renglones


def _libre(carriles, desde=0):
    """El primer carril vacío desde `desde`, o uno nuevo al final."""
    for i in range(desde, len(carriles)):
        if carriles[i] is None:
            return i
    carriles.append(None)
    return len(carriles) - 1


def ubicar(renglones):
    """Les pone carril, color y líneas a los renglones (en el orden de git log: del más nuevo al más viejo)."""
    carriles, colores = [], []  # qué commit espera cada carril y de qué color es
    proximo_color = 0
    for r in renglones:
        antes = list(carriles)
        colores_antes = list(colores)
        llegan = [i for i, h in enumerate(antes) if h == r.hash]
        if llegan:
            r.carril = llegan[0]
        else:  # la punta de una rama: nadie la esperaba
            r.carril = _libre(carriles)
            if r.carril >= len(colores):
                colores.append(0)
            colores[r.carril] = proximo_color
            proximo_color += 1
        r.color = colores[r.carril]
        r.merge = len(r.padres) > 1
        r.entran = [(i, colores_antes[i]) for i in llegan]
        for i in llegan:
            carriles[i] = None
        # El primer padre sigue en el carril del punto; los otros (un merge) van donde ya los esperan o a uno libre
        # El primer padre sigue en el carril del punto aunque otra rama ya lo espere: cada rama baja por su carril
        # hasta el commit del que salió, y ahí se juntan. Los otros padres (un merge) van a donde ya los esperan o a
        # un carril libre, del color de la rama que llega.
        destinos = {}
        for n, padre in enumerate(r.padres):
            if n == 0:
                carriles[r.carril] = padre
                destinos[r.carril] = r.color
            elif padre in carriles:
                i = carriles.index(padre)
                destinos.setdefault(i, colores[i])
            else:
                i = _libre(carriles, r.carril + 1)
                while len(colores) <= i:
                    colores.append(0)
                carriles[i] = padre
                colores[i] = proximo_color
                proximo_color += 1
                destinos[i] = colores[i]
        r.salen = list(destinos.items())
        r.pasan = [
            (i, colores_antes[i])
            for i, h in enumerate(antes)
            if h is not None and h != r.hash and i < len(carriles) and carriles[i] == h
        ]
        while carriles and carriles[-1] is None:  # los vacíos del final no ocupan lugar
            carriles.pop()
            colores.pop()
    return renglones


def historial(salida):
    return ubicar(leer_log(salida))
