# Zonda en los gestores de paquetes

Todos los paquetes copian lo mismo con `instalar_sistema.sh`, que deja anotado qué gestor la instaló (`GESTOR`). Con esa
marca, Zonda avisa que hay una versión nueva y dice con qué comando se actualiza, sin instalarla ella (`src/zonda/gestor.py`).

| Dónde | Qué hay | Qué falta |
|---|---|---|
| apt (Ubuntu, Debian, Mint) | `debian/`, `deb.sh`, `repo_apt.sh`; se publica con cada versión | nada: publicado desde la 0.22.0 |
| AUR (Arch, Manjaro) | `aur/PKGBUILD` | una cuenta en AUR |
| COPR (Fedora) | `fedora/zonda.spec` | una cuenta en Fedora |
| PPA de Launchpad | sirve `debian/` | una cuenta en Launchpad; el repo apt ya cubre Ubuntu, así que quizá no haga falta |
| Debian y Ubuntu, oficial | sirve `debian/` | páginas de manual de los comandos y alguien de Debian que lo revise y lo suba |
| Snap y Flathub | nada | aíslan la app, y Zonda abre tu shell, git y tus agentes: habría que adaptarla o pedir un permiso especial |

## La clave del repo apt (una sola vez)

El repo se arma y se firma en GitHub al publicar (`.github/workflows/pagina.yml`). Quien tenga la clave privada puede
mandarles programas a todos los que usan el repo: la crea y la guarda la dueña o el dueño del proyecto, nadie más.

La que está en uso es `8E34F4A9BC1F393C775DAA329827839BF6E12F05`, creada el 2026-12-30.

```bash
export GNUPGHOME="$(mktemp -d)"
gpg --batch --passphrase '' --quick-generate-key "Repo apt de Zonda" ed25519 sign never
gpg --armor --export-secret-keys > ~/zonda-apt-privada.asc
```

1. En GitHub: Settings → Environments → github-pages → Add environment secret, con el nombre `APT_CLAVE` y todo lo que
   dice ese archivo.
2. Guarda `~/zonda-apt-privada.asc` en tu gestor de contraseñas y bórralo del disco. Si se pierde, todos tienen que volver a
   agregar el repo con otra clave.

Sin ese secreto, la página se publica igual, sin el repo y sin ofrecer apt.

## Con cada versión

- **apt**: nada, sale solo con el tag.
- **AUR**: subir `pkgver` en `aur/PKGBUILD`, correr `makepkg --printsrcinfo > .SRCINFO` y subir los dos a AUR.
- **COPR**: subir `Version` en `fedora/zonda.spec` y volver a armarlo.
