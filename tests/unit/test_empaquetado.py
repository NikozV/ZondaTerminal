"""El repo apt: lo que ya se publicó no cambia."""

from pathlib import Path

import pytest

FLUJO = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "pagina.yml"


@pytest.mark.skipif(not FLUJO.exists(), reason="sin los flujos de GitHub")
def test_el_paquete_sale_del_tag_de_su_version():
    """Un push a main sin versión nueva vuelve a publicar la página: con lo de main, el .deb de la misma versión cambiaba."""
    texto = FLUJO.read_text(encoding="utf-8")
    assert 'git worktree add --detach "$RUNNER_TEMP/version" "refs/tags/$tag"' in texto
    assert '"$RUNNER_TEMP/version/empaquetado/deb.sh"' in texto and "$(empaquetado/deb.sh" not in texto
