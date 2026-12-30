# Zonda

**English** · [Español](README.es.md)

<img src="src/zonda/icono/zonda.svg" width="96" alt="The Zonda icon">

[![Checks](https://github.com/NikozV/ZondaTerminal/actions/workflows/controles.yml/badge.svg?branch=develop)](https://github.com/NikozV/ZondaTerminal/actions/workflows/controles.yml)

Your projects, each with its terminals and its AI coding agent (Claude Code, Codex, Gemini CLI or OpenCode), in a
single window. The session saves itself: when you open it again, even after shutting down, each project comes back with
its panes, each agent picks up its conversation and each terminal returns to its folder with what it had on screen.

It is a desktop app for Linux (GTK 3), written in Python. It used to be called Orquesta and then Zonda Terminal; the
zonda is a wind that blows down from the Andes.

**The app and its manual are in English and Spanish** (☰ → **Settings** → General → Language). The agents answer in
whatever language you use.

**Website:** https://nikozv.github.io/ZondaTerminal/en/ (what it is, what it looks like and how to install it).

![Zonda with a project open: its terminals, its agent and its files](src/zonda/manual/img/en/ventana.png)

## What it does

- **Projects and tasks.** Each project has its panes (terminals, agents or commands like `npm run dev`), split side by
  side or stacked. In a git repo, each *task* is a `git worktree` with its own branch, agent and terminal: several agents
  work at once without stepping on each other. When a task is done, you merge it and delete it, or open its pull request
  on GitHub or GitLab with the title and description already written.
- **Sessions.** Named groups of projects ("Work", "Personal"): the list shows the ones in the open session, the others
  keep running and, if something is waiting for you there, you see it at the bottom of the list. Each has its own color or
  image.
- **Agents.** Claude Code, Codex CLI, Gemini CLI or OpenCode, chosen per project. Zonda knows whether each one is
  working, has finished or is asking for permission (and notifies you), and resumes its conversation when you reopen.
- **Multiple accounts.** If you have more than one for Claude, Codex or Gemini (work, personal), each project uses its
  own: they appear under their agent ("Claude - Personal", "Codex - Work"). They are set up in `cuentas.json`.
- **Changes.** The project's diff, with line comments that are sent to the agent; commit (with a message written by the
  agent if you like), push, pull and fetch.
- **Git with a graph.** In Changes, on the right, branches and history as a graph, each branch in its own color. Commit
  details, cherry-pick, revert, tags, reset, branches (create, merge, compare, rename, delete), stash, and conflicts
  resolved piece by piece or handed to the agent. "Explain this commit / this branch" with the agent.
- **One search box to go anywhere** (`Ctrl+Shift+P`): projects, files, notes and actions. And another to find text across
  the whole project (`Ctrl+Shift+G`), skipping what git ignores.
- **An agent inbox** (`Ctrl+Shift+J`): who finished, who is asking for permission and since when, across all sessions.
- **File explorer** with git colors and Material Icon Theme icons (bundled with Zonda), and a **viewer** next to the
  terminals: highlighted code, formatted Markdown and images.
- **Obsidian vault**, to read and edit: Markdown the way Obsidian shows it, Dataview (TABLE, LIST, TASK), links, renaming
  and moving notes with their links fixed, and search.
- **Sticky notes** in colors, in a column on the right, per project or general, with reminders that notify you on the
  desktop with a bell and a shake like the old Messenger (you can turn them off in ☰ → **Settings**).
- **Custom commands**, like Terminator's (and yours are imported from there): right-click a terminal and they type
  themselves, grouped in submenus.
- **Saved prompts** for the agents ("review my changes", "write tests"): pick one and it reaches them already written.
- **Your Claude plan usage**, at the top, like `/usage`: the 5-hour session and the week, with when each resets, for each
  account. With an API key, today's usage at API prices instead.
- **Each agent's context**, as a ring next to the pane's magnifying glass, like in Claude desktop.
- **It updates itself**: it tells you when there is a new version on GitHub and installs it in one click. When it reopens,
  it tells you what changed ([release notes](src/zonda/novedades.en.md)).
- **Themes**: Rústico and Brisa, plus four retro ones: Solaris (CDE), Fósforo, Ámbar and Turbo (DOS). All in light and
  dark.

The [user manual](src/zonda/manual/manual.en.md), with screenshots, opens as a PDF from the app: ☰ → **User
manual** (or <kbd>F1</kbd>). **About Zonda**, in the same menu, shows the version.

## Requirements

- Linux with Python 3.11 or newer and git.
- **Mac: in testing**, with GTK and VTE from Homebrew (see [MAC.md](MAC.md), in Spanish).
- GTK 3, VTE 2.91 and, to see notes with formatting, WebKitGTK 4.1 (without WebKitGTK, notes open for editing). For
  highlighted code in the viewer, Pygments (without it, code has no colors). On Ubuntu or Debian:

  ```bash
  sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-vte-2.91 gir1.2-webkit2-4.1 python3-pygments python3-configobj
  ```

  You don't need to remember this: both ways of installing take care of it (see below).

- Any desktop: GNOME (Ubuntu), KDE Plasma (Kubuntu), XFCE (Xubuntu)… Zonda is a GTK app but doesn't need a GTK desktop:
  on KDE it uses its GTK theme (Breeze). Zonda's own themes look the same everywhere. It is tested on Ubuntu with GNOME.
- Optional: [Claude Code](https://claude.com/claude-code), [Codex CLI](https://developers.openai.com/codex/cli),
  [Gemini CLI](https://geminicli.com) or [OpenCode](https://opencode.ai). If you pick one that isn't installed, Zonda tells
  you how to install it.

## Install

### Ubuntu 24.04, Debian 12, Mint 22 or newer

```bash
wget -qO- https://nikozv.github.io/ZondaTerminal/apt/agregar-repo.sh | sudo sh
sudo apt install zonda
```

It adds Zonda's signed repository and installs everything it needs. From then on, apt updates it along with the rest of
your system. The [website](https://nikozv.github.io/ZondaTerminal/en/#instalar) has the same steps by hand.

### Fedora 44 or newer

```bash
sudo dnf copr enable elaltillo/zonda
sudo dnf install zonda
```

It adds Zonda's repository on [COPR](https://copr.fedorainfracloud.org/coprs/elaltillo/zonda/), Fedora's service for
community packages. From then on, dnf updates it along with the rest of your system.

### Any other Linux

```bash
git clone https://github.com/NikozV/ZondaTerminal.git zonda
cd zonda && ./instalar.sh
```

It copies the package to `~/.local/share/zonda` and the commands `zonda` (the app) and `zt` (manage projects from the
terminal) to `~/.local/bin`, plus the icon and the entry in the applications menu. To update, run it again and restart the
app (or let Zonda update itself: ☰ → **Check for updates**).

Before installing, it checks what Zonda needs from the system. If something is missing, it tells you what it is and what
it is for, and on systems with apt it offers to install it with `sudo apt install` (it asks first; that is the only thing
it uses `sudo` for). Without the required parts (GTK, VTE, PyGObject, git) it doesn't install, because Zonda wouldn't
start; for the recommended ones (WebKitGTK, Pygments, configobj) it only tells you.

The packages for apt, AUR and Fedora are built from [`empaquetado/`](empaquetado/LEEME.md). When Zonda is installed that
way, the package manager handles updates: Zonda tells you there is one and which command to run.

### The Beta: try what's new before it's released

```bash
./instalar.sh --beta     # from develop
```

It installs **Zonda Beta** next to the stable one, without touching it: the latest from `develop`, with a BETA label on
its icon, the command `zonda-beta` and everything of its own (`~/.local/share/zonda-beta`, `~/.config/zonda-beta`,
`~/zonda-tareas-beta`). Both can be open at the same time. The first time, it offers to bring your projects over from the
stable one (without their tasks; their agent starts a new conversation so it doesn't mix with the stable one's). After
that it updates itself: when there are new commits in `develop`, it tells you, as the stable one does with a new version.

If you used Orquesta (the former name), close it and open Zonda: the first time, your projects, sessions and
conversations move by themselves from `~/.config/orquesta` to `~/.config/zonda`, and the old installation is removed. If
Orquesta is still open, Zonda asks you to close it first and doesn't touch anything.

## Where it keeps things

In `~/.config/zonda/` (or `$ZONDA_DIR`):

| File | What it is |
|---|---|
| `proyectos.json` | Your projects and tasks (shared with `zt`). |
| `comandos.json` | Your custom commands. |
| `pedidos.json` | Your saved prompts for the agents. |
| `adhesivas.json` | Your sticky notes and their reminders. |
| `cuentas.json` | Your Claude Code, Codex or Gemini accounts, if you have more than one (optional). |
| `sesion.json` | What you had open: panes, folders, conversations, theme, your sessions. |
| `sesiones/` | The images you chose for your sessions. |
| `novedades.json` | Which version you last opened and which release notes you have seen. |
| `scroll/` | What was on screen in each terminal (can be turned off in ☰ → **Settings** → Terminals). |
| `eventos/` | What each agent reports (working, waiting for you, asking for permission). |
| `zonda.log` | Errors that don't stop the app but are worth being able to see. |

Task folders go in `~/zonda-tareas/<project>/<task>` (or `$ZONDA_TAREAS`). The Beta uses `~/.config/zonda-beta/` and
`~/zonda-tareas-beta/`.

## How it is built

The code, its comments and the commits are in Spanish.

```
bin/zonda             launcher: finds the package (in the repo or installed) and starts it
bin/zt                the command to manage projects from the terminal
src/zonda/
  cli.py              entry point; with --hook it answers the agents without loading GTK
  mudanza.py          the move from Orquesta, the former name
  config.py           paths and JSON
  sistema.py          your terminals' environment, each pane's processes, desktop notifications
  avisos_mac.py       notifications on Mac: sent by a separate app (mac/avisos.m), compiled by instalar.sh
  dependencias.py     what Zonda needs from the system and which package has it (checked by instalar.sh)
  sesiones.py         sessions: groups of projects, what is saved and what awaits you in the others
  agentes.py          Claude Code, Codex, Gemini CLI and OpenCode: how they open, resume and notify
  opencode.py         OpenCode: how the plugin that notifies Zonda is loaded (plugin_opencode/), and its requests
  cuentas.py          each agent's accounts (cuentas.json): which folder each project uses
  uso.py              how much of your Claude plan you have used (like /usage), with each account's login
  avisos_plan.py      when to warn that little of the plan is left (at 80% and at 95%)
  adhesivas.py        sticky notes and their reminders (adhesivas.json)
  novedades.py        what to tell you on opening after an update (from novedades.md)
  fiestas.py          the icon with a Christmas hat, from December 8 to January 6
  hooks.py            what the agents run on each event
  git.py              git commands and reading its state (usable from threads)
  grafo.py            the history's lanes: where each commit goes and which lines cross it
  conflictos.py       splitting and joining conflict markers
  colores.py          palettes and light mode
  divisiones.py       the tree of panes (side by side / stacked)
  revision.py         review comments → message for the agent
  registro.py         the log
  notas/              the vault, Markdown and Dataview (no interface)
  ui/                 the GTK interface: theme, icons, pane, project, reviewer (Changes),
                      explorer, panel_git (branches and history in Changes), notes (Vault),
                      commit details, git actions, orden (the mouse in the project list),
                      adhesivas (the notes column), zumbido (the shaking window and the dock icon)
  app.py              the main window, the session and the shortcuts
  icono/              the icon (SVG)
  sonidos/            the reminders' bell (made by herramientas/sonido.py)
  manual/             the user manual: manual.en.md (manual.md in Spanish), its screenshots and the PDFs
herramientas/manual/  generates the manual's screenshots (with demo data) and PDF
tests/
  unit/               the logic, without a screen
  integracion/        scenarios that open the real app and drive it
  datos/              a sample vault
```

The logic (git, agents, notes) doesn't depend on the interface, so it is tested on its own. The interface imports GTK
from a single place (`ui/gtk.py`), which is where the versions are chosen.

## Development

```bash
python3 -m venv --system-site-packages .venv      # --system-site-packages: uses the system's GTK
.venv/bin/pip install ruff pytest
git config core.hooksPath .githooks               # the check before each push (once per clone)
bin/zonda                                         # runs the app from the repo
```

Tests:

```bash
.venv/bin/pytest                    # all of them
.venv/bin/pytest -m "not gui"       # only the fast ones, without opening the app
```

The tests never touch your settings or your projects: they use a temporary data folder, sample repos and a sample vault,
and fake agents and notifications (`tests/integracion/falsos/`). Each scenario leaves its report in `tests/salida/`. The
interface scenarios open the real app, but on an invisible screen (`broadwayd`, from the `libgtk-3-bin` package), so you
can keep working while they run. To see them on your screen: `ZONDA_PRUEBAS_VISIBLES=1 .venv/bin/pytest`.

The manual is written in `src/zonda/manual/manual.md` (Spanish) and `manual.en.md` (English); the app opens `manual.pdf` or
`manual.en.pdf`, made from that Markdown. After changing the text in both, rebuild the PDFs and commit everything (a test
tells you if something doesn't match):

```bash
.venv/bin/python herramientas/manual/pdf.py
```

It is drawn with the same engine as the Vault notes (WebKitGTK) on an invisible screen and printed as A4. With
Ghostscript (`gs`) and `pdftotext` (poppler-utils) installed, it also comes out lighter, with page numbers, a linked table
of contents and bookmarks.

When the interface changes, redo the screenshots too (it rebuilds the PDF at the end):

```bash
.venv/bin/python herramientas/manual/capturas.py                     # the Spanish ones
ZONDA_IDIOMA=en .venv/bin/python herramientas/manual/capturas.py     # the English ones
```

It sets up a demo user in a temporary folder with projects, repos, tasks and notes, opens Zonda on an invisible screen,
drives it and saves the screenshots in `src/zonda/manual/img/` (`img/en/`). It doesn't use or show anything of yours, and doesn't
disturb a Zonda you have open.

Style:

```bash
.venv/bin/ruff check src tests herramientas
.venv/bin/ruff format src tests herramientas
```

Before each push, [`.githooks/pre-push`](.githooks/pre-push) runs (if it fails, the push doesn't go out):

1. No commit may say it was co-written by an AI ([`herramientas/autoria.py`](herramientas/autoria.py)).
2. [gitleaks](https://github.com/gitleaks/gitleaks) checks that the commits you push contain no keys, tokens or passwords.
3. ruff checks style and common mistakes, including its security rules (`S`, from bandit).
4. The unit tests. With `ZONDA_PREPUSH_COMPLETO=1 git push`, all of them.

On GitHub, [the same checks](.github/workflows/controles.yml) run on each push to `main` or `develop`. The tests that open
the real app (`tests/integracion`) run on your machine: `ZONDA_PREPUSH_COMPLETO=1 git push`.

Commits follow [Conventional Commits](https://www.conventionalcommits.org/en/), in Spanish (`feat:`, `fix:`,
`refactor:`…), **without AI co-author lines** (`Co-Authored-By: Claude …`, `🤖 Generated with …`): commits belong to
people. If you use an agent, set it up not to add them; on pull requests, a GitHub check stops them.

Branches:

- **`develop`** is where work happens. Each change goes in its own `feature/…` (or `fix/…`) branch, which starts from
  `develop` and returns to it with `git merge --no-ff`.
- **`main`** is always the latest released version. When `develop` is good, it is merged into `main` and marked with a
  version tag (`vX.Y.Z`, matching `__version__` in `src/zonda/__init__.py`).
- What reaches `develop` goes to the **Beta** first (`instalar.sh --beta`). It is released to `main` once it has been
  tried there.

The Beta icon is made from the regular one with `herramientas/icono_beta.py`, and the holiday ones (with a hat) from those
two with `herramientas/icono_navidad.py`.

## Support the project

Zonda is free and open source. If it is useful to you, you can [buy me a coffee](https://cafecito.app/elaltillo) ☕.

## License

[MIT](LICENSE) © 2026 Vassallo Nicolás.

The file icons are from [Material Icon Theme](https://github.com/material-extensions/vscode-material-icon-theme)
(MIT © Material Extensions), included unchanged in `src/zonda/icono/material/` with their license.
