"""Comentarios de revisión del diff y el mensaje que se le manda al agente."""

from zonda.idioma import tr


def referencia(c):
    if c.get("nuevos"):
        a, b = min(c["nuevos"]), max(c["nuevos"])
        return f"{c['archivo']}:{a}" if a == b else f"{c['archivo']}:{a}-{b}"
    a, b = min(c["viejos"]), max(c["viejos"])
    return tr("{archivo} (líneas borradas; antes eran la {a}", archivo=c["archivo"], a=a) + ("" if a == b else f" a la {b}") + ")"


def mensaje_revision(comentarios):
    partes = [tr("Revisé los cambios y te dejo estos comentarios. Atiéndelos uno por uno:"), ""]
    for i, c in enumerate(comentarios, 1):
        partes.append(f"{i}. {referencia(c)}")
        if c.get("codigo"):
            partes += ["   ```"] + [f"   {linea}" for linea in c["codigo"]] + ["   ```"]
        for j, linea in enumerate(c["texto"].splitlines()):
            partes.append(f"   → {linea}" if j == 0 else f"     {linea}")
        partes.append("")
    return "\n".join(partes).rstrip()
