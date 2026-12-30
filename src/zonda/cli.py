"""Punto de entrada. `zonda --hook …` lo llaman los agentes en cada evento: responde rápido, sin cargar GTK."""

import sys
from pathlib import Path

from zonda.idioma import tr


def main(argv=None):
    argv = sys.argv if argv is None else argv
    from zonda import registro

    if argv[1:2] == ["--hook"]:
        registro.preparar()
        from zonda.hooks import modo_hook

        modo_hook()
        return 0
    from zonda import config, mudanza

    config.SCRIPT = Path(argv[0]).resolve()  # los hooks y el autoarranque vuelven a llamar a este ejecutable
    try:
        mudanza_hecha = mudanza.mudar()  # antes que el registro: él crea la carpeta nueva
    except OSError as e:
        return explicar(
            tr("No se pudieron pasar tus datos de Orquesta"), tr("{e}\n\nTus datos siguen en {vieja}.", e=e, vieja=mudanza.VIEJA)
        )
    registro.preparar()
    if mudanza_hecha == "esperar":
        return explicar(
            tr("Primero cierra Orquesta"),
            tr(
                "Zonda es la nueva versión de Orquesta. Ciérrala (tus proyectos quedan guardados) y vuelve a "
                "abrir Zonda: ahí se pasan tus proyectos, sesiones y conversaciones."
            ),
        )
    from zonda.plataforma import ES_MAC

    if ES_MAC:
        from zonda import NOMBRE, unica

        if argv[1:2] == ["--ir-a"] and len(argv) > 2:  # tocaste el aviso de un proyecto (mac/avisos.m)
            unica.pedir(argv[2])
        abre = unica.entrar()
        if abre is False:
            return 0
        if abre is None:
            return explicar(
                tr("{nombre} ya está abierta", nombre=NOMBRE),
                tr("Búscala en el Dock. Si no responde, ciérrala y vuelve a abrirla."),
            )
    from zonda.app import Zonda

    return Zonda().run([argv[0]])


def explicar(titulo, texto):
    """Un aviso antes de abrir la ventana (y no se abre)."""
    from zonda.ui.gtk import Gtk

    d = Gtk.MessageDialog(message_type=Gtk.MessageType.INFO, buttons=Gtk.ButtonsType.CLOSE, text=titulo)
    d.format_secondary_text(texto)
    d.set_title("Zonda")
    d.run()
    d.destroy()
    return 1


if __name__ == "__main__":
    sys.exit(main())
