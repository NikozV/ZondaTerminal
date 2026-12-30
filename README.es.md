# Zonda

[English](README.md) · **Español**

<img src="src/zonda/icono/zonda.svg" width="96" alt="El ícono de Zonda">

[![Controles](https://github.com/NikozV/ZondaTerminal/actions/workflows/controles.yml/badge.svg?branch=develop)](https://github.com/NikozV/ZondaTerminal/actions/workflows/controles.yml)

Tus proyectos, cada uno con sus terminales y su agente de código (Claude Code, Codex, Gemini CLI u OpenCode), en una
sola ventana. La sesión se guarda sola: al volver a abrir, aunque hayas apagado la PC, cada proyecto vuelve con sus
paneles, cada agente retoma su conversación y cada terminal vuelve a su carpeta con lo que tenía en pantalla.

Es una app de escritorio para Linux (GTK 3), hecha en Python. Se llamó Orquesta y después Zonda Terminal; el zonda es
el viento de la cordillera.

**La app y su manual están en español y en inglés** (☰ → **Ajustes** → General → Idioma).

**Página web:** https://nikozv.github.io/ZondaTerminal/ (qué es, cómo se ve y cómo instalarla).

![Zonda con un proyecto abierto: sus terminales, su agente y sus archivos](src/zonda/manual/img/ventana.png)

## Qué hace

- **Proyectos y tareas.** Cada proyecto tiene sus paneles (terminales, agentes o comandos como `npm run dev`),
  divididos al lado o abajo. En un repo git, cada *tarea* es un `git worktree` con su propia rama, su agente y su
  terminal: varios agentes trabajan a la vez sin pisarse, y al terminar se fusiona y se borra, o se abre su pull request
  en GitHub o GitLab con el título y la descripción ya escritos.
- **Sesiones.** Grupos de proyectos con nombre («Trabajo», «Personal»): la lista muestra los de la sesión abierta,
  lo de las otras sigue corriendo y, si algo te espera ahí, se ve al pie de la lista. Cada una con su color o su imagen.
- **Agentes.** Claude Code, Codex CLI, Gemini CLI u OpenCode, a elección por proyecto. Zonda sabe si cada uno
  está trabajando, terminó o te pide permiso (y te avisa), y al reabrir retoma su conversación.
- **Varias cuentas.** Si tienes más de una de Claude, Codex o Gemini (la del trabajo, la personal), cada proyecto
  usa la suya: aparecen debajo de su agente («Claude - Personal», «Codex - Trabajo»). Se configuran en `cuentas.json`.
- **Cambios.** El diff del proyecto con comentarios por línea que se le mandan al agente; commit (con mensaje escrito
  por el agente si quieres), push, pull y fetch.
- **Git con grafo.** En Cambios, a la derecha, las ramas y el historial como grafo, cada rama en su color.
  Detalle de cada commit, cherry-pick, revert, tags, reset, ramas (crear, fusionar, comparar, renombrar, borrar),
  guardar aparte (stash) y resolver conflictos parte por parte, o pedírselo al agente. «Explícame este commit / esta
  rama» con el agente.
- **Un buscador para ir a cualquier parte** (`Ctrl+Shift+P`): proyectos, archivos, notas y acciones. Y otro para buscar
  un texto en todo el proyecto (`Ctrl+Shift+G`), sin lo que ignora git.
- **Una bandeja de agentes** (`Ctrl+Shift+J`): quién terminó, quién pide permiso y hace cuánto, de todas las sesiones.
- **Explorador** de archivos con los colores de git y los íconos de Material Icon Theme (vienen con Zonda),
  y un **visor** al costado de las terminales: código con colores, Markdown con formato e imágenes.
- **Vault** de Obsidian para leer y editar: Markdown como lo muestra Obsidian, Dataview (TABLE, LIST, TASK), enlaces,
  renombrar y mover arreglando los enlaces, buscar.
- **Notas adhesivas** de colores en una columna a la derecha, del proyecto o generales, con recordatorios que avisan
  en el escritorio, con una campanita y un zumbido como el del viejo Messenger (se apagan en ☰ → **Ajustes**).
- **Comandos personalizados**, como los de Terminator (y se traen los que tengas ahí): clic derecho en una
  terminal y se escriben solos, agrupados en submenús.
- **Pedidos guardados** para los agentes («revisa mis cambios», «escribe pruebas»): se eligen y les llegan escritos.
- **El uso de tu plan de Claude**, arriba, como `/usage`: la sesión de 5 horas y la semana, con cuándo se reinicia
  y de cada cuenta. Con una clave de API, en cambio, lo de hoy a precio de la API.
- **El contexto de cada agente**, en un anillo junto a la lupa del panel, como en Claude desktop.
- **Se actualiza**: avisa cuando hay una versión nueva en GitHub y la instala con un clic. Al volver a abrirse, te
  cuenta qué cambió ([novedades](src/zonda/novedades.md)).
- **Temas** Rústico y Brisa, y cuatro retro: Solaris (CDE), Fósforo, Ámbar y Turbo (DOS). Todos en claro y oscuro.

El [manual de uso](src/zonda/manual/manual.md), con capturas, se abre en PDF desde la app: ☰ → **Manual de uso**
(o <kbd>F1</kbd>). **Acerca de Zonda**, en el mismo menú, muestra la versión.

## Requisitos

- Linux con Python 3.11 o más nuevo y git.
- **Mac: en prueba**, con GTK y VTE de Homebrew (ver [MAC.md](MAC.md)).
- GTK 3, VTE 2.91 y, para ver las notas con formato, WebKitGTK 4.1 (sin WebKitGTK las notas se abren para editar).
  Para ver el código con colores en el visor, Pygments (sin él, se ve sin colores).
  En Ubuntu o Debian:

  ```bash
  sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-vte-2.91 gir1.2-webkit2-4.1 python3-pygments python3-configobj
  ```

  No hace falta que lo recuerdes: las dos formas de instalar se ocupan (ver abajo).

- Cualquier escritorio: GNOME (Ubuntu), KDE Plasma (Kubuntu), XFCE (Xubuntu)… Zonda es una app GTK, pero no
  necesita un escritorio GTK: en KDE se ve con su tema GTK (Breeze). Los temas de Zonda se ven igual en todos.
  Está probada en Ubuntu con GNOME.
- Opcional: [Claude Code](https://claude.com/claude-code), [Codex CLI](https://developers.openai.com/codex/cli),
  [Gemini CLI](https://geminicli.com) u [OpenCode](https://opencode.ai). Si eliges uno que no está instalado, Zonda te
  dice cómo instalarlo.

## Instalar

### Ubuntu 24.04, Debian 12, Mint 22 o más nuevos

```bash
wget -qO- https://nikozv.github.io/ZondaTerminal/apt/agregar-repo.sh | sudo sh
sudo apt install zonda
```

Agrega el repo de Zonda, firmado, e instala todo lo que necesita. Desde ahí, apt la actualiza con el resto del sistema.
En la [web](https://nikozv.github.io/ZondaTerminal/#instalar) están los mismos pasos a mano.

### Fedora 44 o más nuevo

```bash
sudo dnf copr enable elaltillo/zonda
sudo dnf install zonda
```

Agrega el repo de Zonda en [COPR](https://copr.fedorainfracloud.org/coprs/elaltillo/zonda/), el servicio de Fedora para
paquetes de la comunidad. Desde ahí, dnf la actualiza con el resto del sistema.

### Cualquier otro Linux

```bash
git clone https://github.com/NikozV/ZondaTerminal.git zonda
cd zonda && ./instalar.sh
```

Copia el paquete a `~/.local/share/zonda` y los comandos `zonda` (la app) y `zt` (manejar proyectos desde la
terminal) a `~/.local/bin`, más el ícono y el acceso en el menú de aplicaciones. Para actualizar, vuelve a correrlo y
reinicia la app (o deja que Zonda se actualice sola: ☰ → **Buscar actualizaciones**).

Antes de instalar revisa lo que Zonda necesita del sistema. Si falta algo, te dice qué es y para qué sirve, y en
los sistemas con apt te ofrece instalarlo con `sudo apt install` (te pregunta antes; es lo único que usa `sudo`). Sin lo obligatorio (GTK,
VTE, PyGObject, git) no instala, porque Zonda no arrancaría; lo recomendado (WebKitGTK, Pygments, configobj) solo
te lo avisa.

Los paquetes para apt, AUR y Fedora se arman con lo que hay en [`empaquetado/`](empaquetado/LEEME.md). En una Zonda
instalada así, las actualizaciones quedan a cargo del gestor de paquetes: Zonda avisa y dice con qué comando.

### La Beta: probar lo nuevo antes de que salga

```bash
./instalar.sh --beta     # desde develop
```

Instala **Zonda Beta** al lado de la estable, sin tocarla: lo último de `develop`, con el ícono con la
etiqueta BETA, el comando `zonda-beta` y todo lo suyo aparte (`~/.local/share/zonda-beta`, `~/.config/zonda-beta`,
`~/zonda-tareas-beta`). Las dos pueden estar abiertas a la vez. La primera vez te ofrece traer tus proyectos de la
estable (sin sus tareas; su agente empieza una conversación nueva para no mezclarse con la de la estable). Después
se actualiza sola: cuando hay commits nuevos en `develop`, te avisa como la estable con una versión nueva.

Si usabas Orquesta (el nombre anterior), ciérrala y abre Zonda: la primera vez se pasan solos tus proyectos,
sesiones y conversaciones de `~/.config/orquesta` a `~/.config/zonda`, y se borra la instalación vieja. Si Orquesta
sigue abierta, Zonda te pide que la cierres primero y no toca nada.

## Dónde guarda las cosas

En `~/.config/zonda/` (o `$ZONDA_DIR`):

| Archivo | Qué es |
|---|---|
| `proyectos.json` | Tus proyectos y tareas (compartido con `zt`). |
| `comandos.json` | Tus comandos personalizados. |
| `pedidos.json` | Tus pedidos guardados para los agentes. |
| `adhesivas.json` | Tus notas adhesivas y sus recordatorios. |
| `cuentas.json` | Tus cuentas de Claude Code, Codex o Gemini, si tienes más de una (opcional). |
| `sesion.json` | Lo que tenías abierto: paneles, carpetas, conversaciones, tema, tus sesiones. |
| `sesiones/` | Las imágenes que elegiste para tus sesiones. |
| `novedades.json` | Qué versión abriste la última vez y qué novedades ya viste. |
| `scroll/` | Lo que había en pantalla en cada terminal (se puede apagar en ☰ → **Ajustes** → Terminales). |
| `eventos/` | Lo que reporta cada agente (trabajando, te espera, pide permiso). |
| `zonda.log` | Errores que no cortan la app pero conviene poder ver. |

Las carpetas de las tareas van en `~/zonda-tareas/<proyecto>/<tarea>` (o `$ZONDA_TAREAS`). La Beta usa
`~/.config/zonda-beta/` y `~/zonda-tareas-beta/`.

## Cómo está armado

```
bin/zonda             lanzador: busca el paquete (en el repo o instalado) y arranca
bin/zt                el comando para manejar proyectos desde la terminal
src/zonda/
  cli.py              punto de entrada; con --hook responde a los agentes sin cargar GTK
  mudanza.py          la mudanza desde Orquesta, el nombre anterior
  config.py           rutas y JSON
  sistema.py          el entorno de tus terminales, procesos de cada panel, avisos del escritorio
  avisos_mac.py       los avisos en Mac: los manda una app aparte (mac/avisos.m), que compila instalar.sh
  dependencias.py     lo que Zonda necesita del sistema y en qué paquete viene (lo revisa instalar.sh)
  sesiones.py         las sesiones: grupos de proyectos, lo guardado y lo que te espera en las otras
  agentes.py          Claude Code, Codex, Gemini CLI y OpenCode: cómo se abren, retoman y avisan
  opencode.py         OpenCode: cómo se carga el plugin que le avisa a Zonda (plugin_opencode/) y sus pedidos
  cuentas.py          las cuentas de cada agente (cuentas.json): qué carpeta usa cada proyecto
  uso.py              cuánto llevas de tu plan de Claude (como /usage), con el login de cada cuenta
  avisos_plan.py      cuándo avisar que te queda poco del plan (al 80 % y al 95 %)
  adhesivas.py        las notas adhesivas y sus recordatorios (adhesivas.json)
  novedades.py        qué contarte al abrir después de actualizar (sale de novedades.md)
  fiestas.py          el ícono con gorrito, del 8 de diciembre al 6 de enero
  hooks.py            lo que ejecutan los agentes en cada evento
  git.py              comandos de git y lectura de su estado (se puede usar desde hilos)
  grafo.py            los carriles del historial: dónde va cada commit y qué líneas lo cruzan
  conflictos.py       partir y unir las marcas de conflicto
  colores.py          paletas y modo claro
  divisiones.py       el árbol de paneles (al lado / abajo)
  revision.py         comentarios de revisión → mensaje para el agente
  registro.py         el log
  notas/              el vault, Markdown y Dataview (sin interfaz)
  ui/                 la interfaz GTK: tema, íconos, panel, proyecto, revisor (Cambios),
                      explorador, panel_git (ramas e historial en Cambios), notas (Vault),
                      detalle de commit, acciones de git, orden (el mouse en la lista de proyectos),
                      adhesivas (la columna de notas), zumbido (la ventana que tiembla y el ícono del dock)
  app.py              la ventana principal, la sesión y los atajos
  icono/              el ícono (SVG)
  sonidos/            la campanita de los recordatorios (la arma herramientas/sonido.py)
  manual/             el manual de uso: manual.md (manual.en.md en inglés), sus capturas y los PDF
herramientas/manual/  genera las capturas (con datos de demo) y el PDF del manual
tests/
  unit/               la lógica, sin pantalla
  integracion/        escenarios que abren la app de verdad y la manejan
  datos/              un vault de ejemplo
```

La lógica (git, agentes, notas) no depende de la interfaz, así se prueba sola. La interfaz importa GTK desde un
único lugar (`ui/gtk.py`), que es donde se eligen las versiones.

## Desarrollo

```bash
python3 -m venv --system-site-packages .venv      # --system-site-packages: usa el GTK del sistema
.venv/bin/pip install ruff pytest
git config core.hooksPath .githooks               # el control antes de cada push (una vez por clon)
bin/zonda                                          # corre la app desde el repo
```

Pruebas:

```bash
.venv/bin/pytest                    # todas
.venv/bin/pytest -m "not gui"       # solo las rápidas, sin abrir la app
```

Las pruebas nunca tocan tu configuración ni tus proyectos: usan una carpeta de datos temporal, repos y un vault de
ejemplo, y agentes y avisos falsos (`tests/integracion/falsos/`). Cada escenario deja su informe en `tests/salida/`.
Los escenarios de interfaz abren la app de verdad, pero en una pantalla invisible (`broadwayd`, del paquete
`libgtk-3-bin`): puedes seguir trabajando mientras corren. Para verlos en tu pantalla:
`ZONDA_PRUEBAS_VISIBLES=1 .venv/bin/pytest`.

El manual se escribe en `src/zonda/manual/manual.md` (español) y `manual.en.md` (inglés); la app abre `manual.pdf` o
`manual.en.pdf`, que salen de ese Markdown. Después de cambiar el texto en los dos, rehaz los PDF y commitea todo (una
prueba avisa si algo no coincide):

```bash
.venv/bin/python herramientas/manual/pdf.py
```

Lo dibuja con el mismo motor que las notas del Vault (WebKitGTK) en una pantalla invisible y lo imprime en A4. Si
están Ghostscript (`gs`) y `pdftotext` (poppler-utils), además lo deja liviano, con números de página, el índice con
enlaces y marcadores.

Cuando cambie la interfaz, rehaz también las capturas (al terminar rehace el PDF solo):

```bash
.venv/bin/python herramientas/manual/capturas.py                     # las de siempre
ZONDA_IDIOMA=en .venv/bin/python herramientas/manual/capturas.py     # las del manual en inglés
```

Arma en una carpeta temporal una usuaria de demo con sus proyectos, repos, tareas y notas, abre Zonda en una
pantalla invisible, la maneja y guarda las capturas en `src/zonda/manual/img/` (`img/en/`). No usa ni muestra nada tuyo, y no
molesta a la Zonda que tengas abierta.

Estilo:

```bash
.venv/bin/ruff check src tests herramientas
.venv/bin/ruff format src tests herramientas
```

Antes de cada push corre [`.githooks/pre-push`](.githooks/pre-push) (si no sale bien, el push no sale):

1. Que ningún commit diga que lo coescribió una IA ([`herramientas/autoria.py`](herramientas/autoria.py)).
2. [gitleaks](https://github.com/gitleaks/gitleaks) revisa que los commits que subes no tengan claves, tokens ni
   contraseñas.
3. ruff revisa el estilo y los errores típicos, incluidas sus reglas de seguridad (`S`, las de bandit).
4. Las pruebas unitarias. Con `ZONDA_PREPUSH_COMPLETO=1 git push`, todas.

En GitHub, [los mismos controles](.github/workflows/controles.yml) corren en cada push a `main` o `develop`. Las
pruebas de la app de verdad (`tests/integracion`) corren en tu máquina: `ZONDA_PREPUSH_COMPLETO=1 git push`.

Commits con [Conventional Commits](https://www.conventionalcommits.org/es/) en español (`feat:`, `fix:`,
`refactor:`…), y **sin líneas de coautoría de IA** (`Co-Authored-By: Claude …`, `🤖 Generated with …`): los
commits son de personas. Si usas un agente, configúralo para que no las agregue; en los pull requests, un control
de GitHub las frena.

Ramas:

- **`develop`** es donde se trabaja. Cada cambio va en su rama `feature/…` (o `fix/…`), que sale de `develop` y
  vuelve a ella con `git merge --no-ff`.
- **`main`** es siempre la última versión publicada. Cuando `develop` está bien, se fusiona en `main` y se marca
  con un tag de versión (`vX.Y.Z`, que es el `__version__` de `src/zonda/__init__.py`).
- Lo que llega a `develop` lo recibe primero la **Beta** (`instalar.sh --beta`). Se publica en `main` cuando ya se
  probó ahí.

El ícono de la Beta se arma desde el de siempre con `herramientas/icono_beta.py`, y los de las fiestas (con gorrito),
desde esos dos con `herramientas/icono_navidad.py`.

## Apoyar el proyecto

Zonda es gratis y de código abierto. Si te sirve, puedes [invitarme un cafecito](https://cafecito.app/elaltillo) ☕.

## Licencia

[MIT](LICENSE) © 2026 Vassallo Nicolás.

Los íconos de archivos son los de [Material Icon Theme](https://github.com/material-extensions/vscode-material-icon-theme)
(MIT © Material Extensions), incluidos sin cambios en `src/zonda/icono/material/` con su licencia.
