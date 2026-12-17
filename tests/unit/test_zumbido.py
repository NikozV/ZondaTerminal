"""El zumbido: cuánto se corre la ventana en cada momento."""

from zonda.ui.zumbido import DURA, FUERZA, corrimiento


def test_va_y_viene_y_se_apaga():
    xs = [corrimiento(i / 1000)[0] for i in range(int(DURA * 1000))]
    assert max(xs) > FUERZA / 2 and min(xs) < -FUERZA / 2  # a los dos lados
    assert max(map(abs, xs)) <= FUERZA
    mitad = len(xs) // 2
    assert max(map(abs, xs[mitad:])) < max(map(abs, xs[:mitad]))


def test_empieza_y_termina_en_su_lugar():
    assert corrimiento(0) == corrimiento(DURA) == corrimiento(DURA + 5) == (0, 0)
