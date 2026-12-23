"""La función perdida: un ahorcado con el nombre de una función. Las letras se adivinan sin importar mayúsculas; los
guiones bajos y los números se ven desde el principio."""

ERRORES = 6  # cabeza, cuerpo, dos brazos y dos piernas


class Ahorcado:
    def __init__(self, pregunta):
        self.pregunta = pregunta
        self.probadas = []  # en el orden en que las probaste, en minúscula
        self.errores = 0
        self.arriesgada = None  # la palabra entera que arriesgaste, si fue así

    @property
    def nombre(self):
        return self.pregunta.nombre

    def _faltan(self):
        return {c.lower() for c in self.nombre if c.isalpha()} - set(self.probadas)

    def probar(self, letra):
        """True si está en el nombre. Una letra repetida o que no es letra no cuenta; terminado, tampoco."""
        letra = (letra or "").lower()
        if self.terminado or len(letra) != 1 or not letra.isalpha() or letra in self.probadas:
            return False
        self.probadas.append(letra)
        if letra in self.nombre.lower():
            return True
        self.errores += 1
        return False

    def arriesgar(self, palabra):
        """Arriesgar el nombre entero: si acierta, gana; si no, pierde de una."""
        if self.terminado:
            return False
        self.arriesgada = palabra.strip()
        if self.arriesgada.lower() == self.nombre.lower():
            self.probadas.extend(sorted(self._faltan()))
            return True
        self.errores = ERRORES
        return False

    def casilleros(self):
        """Cada carácter del nombre, o None en las letras que faltan. Un «_» del nombre se ve: no es una que falta."""
        return [c if not c.isalpha() or c.lower() in self.probadas else None for c in self.nombre]

    def mostrar(self):
        """El nombre en texto, con «·» en cada letra que falta."""
        return "".join(c or "·" for c in self.casilleros())

    @property
    def ganada(self):
        return not self._faltan()

    @property
    def perdida(self):
        return self.errores >= ERRORES and not self.ganada

    @property
    def terminado(self):
        return self.ganada or self.perdida
