<img src="../icono/zonda.svg" width="96" alt="The Zonda icon">

# Zonda manual

Zonda brings your projects together in one window, each with its terminals and its coding agent (Claude Code, Codex, Gemini CLI or OpenCode). While an agent works in one project, you carry on in another: Zonda tells you when one finishes or needs permission. Close it, or even shut down the computer, and everything comes back as you left it.

![The Zonda window](img/en/ventana.png)
*On the left, your projects; in the middle, the files; on the right, the agent and a terminal.*

**In this manual**

- [Getting started](#getting-started)
- [The window](#the-window)
- [Searching](#searching)
- [Sessions](#sessions)
- [Panes](#panes)
- [Custom commands](#custom-commands)
- [Agents](#agents)
- [Notices](#notices)
- [Tasks](#tasks)
- [Changes and commit](#changes-and-commit)
- [The explorer](#the-explorer)
- [Branches, commits and stashes](#branches-commits-and-stashes)
- [Conflicts](#conflicts)
- [Vault](#vault)
- [Sticky notes and reminders](#sticky-notes-and-reminders)
- [Appearance](#appearance)
- [Settings](#settings)
- [Keyboard shortcuts](#keyboard-shortcuts)
- [Where your data is](#where-your-data-is)
- [Updates](#updates)
- [About and troubleshooting](#about-and-troubleshooting)

## Getting started

1. Press **+ Add project**, below the last project in the list (or <kbd>Ctrl+Shift+N</kbd>).
2. Choose the project's **folder**. The name is taken from the folder; you can change it.
3. Choose which panes you want when it opens: **an agent** (Claude Code, Codex, Gemini or OpenCode), **a terminal beside it** and, if you like, an **extra command** that keeps running, such as `npm run dev`.

![Adding a project](img/en/agregar-proyecto.png)

That's it: the project appears in the list with its panes open. There is nothing to save: the session saves itself. When you open Zonda again, each project comes back with its panes, each agent picks up its conversation and each terminal returns to its folder with what it had on screen.

> [!info] Open Zonda when you turn on the computer
> In ☰ → **Settings** → General, turn on **Open Zonda when I log in**.

## The window

**The project list** (left). Each project has its initials in a colored square, its folder and, below, its status (see [Notices](#notices)). A project's tasks appear below it, with ↳.

- Click to go to a project. <kbd>Alt+1</kbd> … <kbd>Alt+9</kbd> go straight to item N in the list, and <kbd>Ctrl+PgUp</kbd> / <kbd>Ctrl+PgDn</kbd> to the previous or next one.
- Drag a project to move it: a line shows where it will land and, in a long list, it scrolls by itself when you reach an edge. A task moves the same way, within its project. With the keyboard: <kbd>Ctrl+Shift+PgUp</kbd> / <kbd>Ctrl+Shift+PgDn</kbd>.
- **Right-click** a project: choose its color, move it up or down, move it to another session, open or close it, create a task, remove it from the list.
- **At the bottom of the list**, the session you are in (see [Sessions](#sessions)).

If you prefer your projects in a strip at the top, like tabs, see [Projects at the top](#projects-at-the-top).

**The top bar.** The three buttons on the left show or hide the file **explorer**, the notes **Vault** and the [sticky notes](#sticky-notes-and-reminders). If any agent is doing something, the [bell](#notices) appears next to them with how many are waiting for you. On the right are the dark or light mode button (☀) and the ☰ menu.

**How much of your plan you have used.** If you use Claude Code with a plan (Pro, Max…) or Codex with a ChatGPT one (Plus, Pro…), **Session** appears at the top right with a small bar and a percentage: how much of the 5-hour session you have used, the same as `/usage` shows in Claude Code or `/status` in Codex. A click shows each period (the session, the week and, if your plan has it, the Opus one) and when it resets. The white mark shows how much of each period has passed: if the bar is behind it, you have room to spare. At the top you see the one for the agent and account of the selected project; in the details, all of them. When you reach 80% and 95% of a period you get a desktop notification, once per period.

![Claude plan usage, with each period](img/en/uso-plan.png)

For Claude, Zonda asks Anthropic every 5 minutes with the login Claude Code keeps for each account, as `/usage` does. That login only travels to Anthropic: Zonda doesn't save it or write it down anywhere. If it expired, Zonda doesn't renew it: it waits for Claude Code to do so the next time you use it.

For Codex, nobody is asked: Codex writes it in your folder with each response, and Zonda reads the latest. That is why it dates from your last use of Codex (the details say how long ago); what is known is when each period resets, and once that time passes it goes back to zero.

**If you use an API key** (with no plan), **Today US$ …** appears instead: what your conversations today (the ones in Zonda and outside) would add up to at API prices, with details by model. It comes from what Claude Code saves on your computer, without looking anything up on the internet. You can hide both in ☰ → **Settings** → Agents.

![Today in Claude Code, with its details](img/en/costo-hoy.png)

**The project bar**, from left to right:

| Button | What it does |
|---|---|
| Terminals / Changes | Switches from the panes to the project's diff and back (<kbd>Ctrl+Shift+D</kbd>). |
| ⎇ main | The current branch. Click to switch branches. |
| ✳ and its arrow | Opens a pane with the agent. The arrow chooses whether it opens beside or below, and which agent this project uses. |
| Terminal and its arrow | Opens a new terminal, beside or below (<kbd>Ctrl+Shift+T</kbd>). |
| ▶ Command… | A pane that runs something and keeps it running, for example `npm run dev`. |
| + New task | A branch with its own folder, agent and terminal (see [Tasks](#tasks)). |
| Folder | Opens the project's folder. |
| Power | Closes the project: stops its processes. When you open it again, everything comes back as it was. |
| Bin | Removes the project from the list. The folder is not touched. |

## Searching

**Go anywhere** (<kbd>Ctrl+Shift+P</kbd>, or ☰ → **Search…**). Type part of the name and press <kbd>Enter</kbd>. It finds:

- the **projects and tasks** in every session, and the sessions;
- the **files** in the project you are in (except the ones git ignores), which open in the viewer;
- the **notes** in the Vault;
- Zonda's **actions**: split, new task, settings, light mode…

![The search](img/en/buscador.png)

Words can go in any order, regardless of capitals or accents: “cart comp” finds `components/Cart.tsx`. With `Cart.tsx:12` you open it at line 12. <kbd>↑</kbd> and <kbd>↓</kbd> choose and <kbd>Esc</kbd> closes.

**Text in the files** (<kbd>Ctrl+Shift+G</kbd>, or ☰ → **Search in the project…**). It searches as you type in all the project's files, except the ones git ignores and binary ones. <kbd>Enter</kbd> or a click opens the file at that line. When you open it again it is as you left it, so you can go on to the next result. **Aa** matches case and **.\*** accepts regular expressions.

![Finding text in the project](img/en/busqueda.png)

To search what a terminal has shown, <kbd>Ctrl+Shift+F</kbd>.

## Sessions

A session is a named group of projects, for example **Work** and **Personal**. The list on the left shows only the projects of the session you are in. At the bottom of the list is the session: its circle (with its initial and color, or an image), its name and how many projects it has.

![The session menu, at the bottom of the list](img/en/sesiones.png)

- **Switch sessions**: click the session, at the bottom of the list, and choose another. <kbd>Ctrl+Shift+S</kbd> goes to the next one.
- **The other sessions keep running**: their agents go on working and their commands stay up. Switching sessions doesn't close anything.
- **If something is waiting for you in another session** (an agent finished or is asking for permission), a card appears above the session: **Personal waiting**, in green, or **needs your permission**, in orange. A click takes you there. Desktop notifications also say which session the project is in.
- **Create, edit or delete** a session: in the same menu. When you create or edit it you choose its name, its color and, if you like, an image for the circle (Zonda keeps a copy, cropped to a circle). When you delete a session that has projects, it asks what to do with them: **remove them too** (their terminals and agents are closed; the folders are not touched) or **move them** to another session as they are, without closing anything.
- **Move a project** to another session: right-click it → **Move to session**. Its tasks go with it.
- **Adding a project** puts it in the session you are in. Each session remembers which project you had selected.

At first, all your projects are in a single session, **Main**: nothing changes until you create another.

## Panes

Each project has its panes: terminals, agents or commands. You split them beside or below as you like, and drag the edge between two panes to resize them.

- <kbd>Ctrl+Shift+E</kbd> opens a terminal beside the active pane; <kbd>Ctrl+Shift+O</kbd>, below.
- <kbd>Alt+arrows</kbd> goes to the pane on the left, right, above or below.
- <kbd>Ctrl+Shift+X</kbd> maximizes the pane (the others keep running) and puts it back in its place.
- <kbd>Ctrl+Shift+F</kbd> (or the pane's magnifying glass) searches what the terminal has shown. <kbd>Enter</kbd> goes to the previous match and <kbd>Shift+Enter</kbd> to the next.
- <kbd>Ctrl+Shift+W</kbd> closes the pane. If an agent is working, it asks you first.
- <kbd>Ctrl+Shift+R</kbd> reopens the last pane you closed, in its place: a terminal, in its folder and with what it was showing; an agent, with its conversation; a command runs again. Press it again for the one before. It remembers the last 10 until you close Zonda.
- Each pane's ⋮ menu has all of this, plus **Agent beside** and **Agent below**.
- **Right-click** in the terminal: copy, paste, your [custom commands](#custom-commands), search, split and close.

Copy and paste with <kbd>Ctrl+Shift+C</kbd> and <kbd>Ctrl+Shift+V</kbd>. When an agent uses the mouse (Claude in full screen), what you select by dragging is also selected for the terminal, and copies the same way: in its pane and also if you opened it by typing `claude` in a terminal. Change the font size with <kbd>Ctrl +</kbd>, <kbd>Ctrl −</kbd> and <kbd>Ctrl 0</kbd>. Open a link with <kbd>Ctrl+click</kbd>.

## Custom commands

Shortcuts for what you type often: connecting to the VPN, deploying, a `git pull`… Like Terminator's. With a **right-click** in a terminal (or in the pane's ⋮ menu), **Commands** shows yours; when you choose one it is typed into that terminal and run, as if you had typed it.

A name with “/” makes submenus: `deploy/pull` and `deploy/build` go together inside **deploy**.

Edit them in ☰ → **Settings** → Terminals (**Add or edit commands**), or in **Commands → Edit commands…**:

![Custom commands](img/en/comandos.png)

- **New…**, **Edit…** (or double-click) and **Delete**.
- **To the top**, **Move up**, **Move down** and **To the bottom** change the order of the menu.
- The **Active** checkbox takes it out of the menu without deleting it.
- Changes take effect when you press **OK**; **Cancel** leaves everything as it was.

> [!info] If you used Terminator
> The first time, the commands you had in Terminator (its “Custom Commands” plugin) are brought over by themselves. If you add more there later, **Import from Terminator** adds the ones you don't have, without repeating any.

In an agent's pane, or in one running a command such as `npm run dev`, the command isn't typed there (it would go to the agent or the program): a terminal opens below and it runs in that one.

## Agents

Zonda works with four coding agents:

| Agent | Command |
|---|---|
| Claude Code | `claude` |
| Codex CLI | `codex` |
| Gemini CLI | `gemini` |
| OpenCode | `opencode` |

- **Which one each project uses:** the arrow next to ✳ in the project bar. For new projects, ☰ → **Settings** → Agents.
- **Several accounts:** if you have more than one for an agent, each project can use its own (see below).
- **If it isn't installed,** Zonda tells you how to install it.
- **When you reopen,** each agent pane picks up its conversation where it was. Also if you opened it by hand, typing `claude` in a terminal: it comes back with the model and limits you opened it with (such as `--permission-mode plan`), and when you leave it, it is a terminal again. In Codex, since its version 0.180, it isn't always possible to know which conversation that one had: then the latest one in the folder comes back.
- **What each agent is doing:** Zonda knows (working, finished, asking for permission) and shows you in the list and in the pane.
- <kbd>Shift+Enter</kbd> starts a new line without sending the message.
- **How full its context is:** next to the pane's magnifying glass, a ring that fills up, as in Claude desktop. It turns yellow from 70% and red from 90%, when the agent is about to summarize the conversation to continue. Hover over it for the details: the tokens it uses of its window and, in Claude, how much the conversation has cost at API prices. Claude Code and Codex show it; in Gemini and OpenCode it isn't shown.

### Saved prompts

What you often ask your agents, without typing it again: “review my changes”, “write tests”. With a **right-click** on a pane (or in its ⋮ menu), **Prompts for the agent** shows yours. The search (<kbd>Ctrl+Shift+P</kbd>) also finds them, as “Prompt: …”.

![Saved prompts](img/en/pedidos.png)

- **Who gets it:** the agent in that pane. If there isn't one there, the last one you used in the project; and if none is open, one opens with the prompt.
- **It is sent by itself,** or typed for you to complete (“Find the cause of this error and fix it: …”). You choose for each prompt.
- **If the agent is waiting for permission,** nothing is typed into it: answer it first.
- **To edit and sort them:** **Prompts for the agent → Edit prompts…**, or ☰ → **Settings** → Agents. As with commands, a name with “/” makes submenus. A few come as examples: change or delete them.

### OpenCode

[OpenCode](https://opencode.ai) works with the model you choose, from many providers or running on your computer. Zonda uses it like the others, with either of its two versions (`opencode-ai` and `@opencode/cli`), with some differences:

- **The first time,** type `/connect` in its pane to choose your provider and `/models` to choose the model.
- **A new project starts with a new conversation.** From then on, each pane picks up its own when you reopen. To go back to one you had before, type `/sessions`.
- **The commit message and “Explain this commit”** use your usual model, without tools. Version 2 keeps those requests among its archived conversations.
- **To know what it is doing,** Zonda adds its own plugin only in its terminals: your configuration doesn't change. If you already use the `OPENCODE_TUI_CONFIG` variable (in version 1), yours is respected, and Zonda doesn't find out when it finishes.
- **It doesn't have several accounts in Zonda:** OpenCode already keeps the key for each provider and you switch between them with `/models`.

### Several accounts

Each agent keeps your login, your settings and your conversations in a folder: Claude Code in `~/.claude`, Codex in `~/.codex` and Gemini CLI in `~/.gemini`, unless you tell it otherwise. With one folder per account (work, personal), each has its own login.

Add them in ☰ → **Settings** → Agents → **Add an account**: a name, its agent and its folder (Zonda suggests one from the name, such as `~/.claude-personal`). With the pencil you change the name or the folder, and with the bin you remove it from Zonda: the folder, with your login and your conversations, stays where it is.

![Accounts, in Settings](img/en/ajustes-agentes.png)

They are saved in `cuentas.json`, in the data folder, and you can also write it by hand:

```json
{"version": 1, "cuentas": [
  {"id": "work",     "nombre": "Claude - Work",     "dir": "~/.claude"},
  {"id": "personal", "nombre": "Claude - Personal", "dir": "~/.claude-personal"},
  {"id": "codex-work",  "nombre": "Codex - Work",  "agente": "codex",  "dir": "~/.codex-work"},
  {"id": "gemini-home", "nombre": "Gemini - Home", "agente": "gemini", "dir": "~/.gemini-home"}
]}
```

- **Which agent it belongs to:** `"agente"` can be `claude`, `codex` or `gemini`; without it, the account is a Claude one. Each `id` is used only once, even if the accounts belong to different agents.
- **Where you choose them:** each account appears by name below its agent, when adding a project and in the arrow next to the agent button. Plain **Claude Code**, **Codex CLI** and **Gemini CLI** are still the usual one.
- **Which one the project uses:** the agent button shows its account's name. If the bar only has icons (the Brisa theme, or a narrow window), it shows its short name: “✳ Personal”, “◎ Work”.
- **The first time** you open a new account, the agent asks you to sign in: in Claude, type `/login` in its pane; Codex and Gemini ask as soon as they open. If the folder doesn't exist, Zonda creates it (Codex won't start without it). Gemini keeps its things in a `.gemini` inside that folder.
- **Each pane remembers its account:** if you change the project's, panes that already had a conversation pick it up with theirs; new ones use the new one.
- **Also used by** the commit message and “Explain this commit”. The plan bar and today's figure are Claude's: they look at all its accounts.

## Notices

You don't need to look at each project to know how its agent is doing: below each name, in the list, Zonda tells you what is going on.

![Notices in the project list](img/en/avisos.png)

| Notice | What it means | What to do |
|---|---|---|
| <span style="color:#ffa348">**● needs your permission**</span> (orange) | The agent is stopped: it wants to run a command or touch a file and is waiting for you to say yes. | Go to the project and answer it in its pane. |
| <span style="color:#57e389">**● Claude is waiting for you**</span> (green) | The agent finished what you asked and you haven't looked at it yet. | Go and see what it did. The notice goes away by itself. |
| <span style="color:#a78bfa">**Claude working…**</span> (with the spinning circle) | The agent is working. | Nothing: carry on with your own work. |
| <span style="opacity:.6">**● there is new output**</span> (gray) | A terminal in that project showed something new while you weren't looking (for example, an `npm run dev` that gave an error). | Take a look when you can. |

It gives the name of the agent the project uses: “Codex is waiting for you”, “Gemini working…”. If there is more than one notice, the most urgent is shown: first permission, then work in progress, then what has finished.

**In the pane.** The agent's pane also shows its status at the top right (*working…*, *done* or *needs permission*). When the agent asks for permission, the pane's header turns orange so you can find it right away:

![An agent asking for permission](img/en/aviso-panel.png)

**All together.** The bell at the top (<kbd>Ctrl+Shift+J</kbd>) shows what each agent in every session is doing and for how long: first the ones asking for permission, then the ones that finished and you haven't seen, and the ones still working. The number is how many are waiting for you. A click takes you to its pane.

![The bell, with all the agents](img/en/bandeja.png)

**On the desktop.** If the project isn't in sight, Zonda also sends you a system notification: “Claude finished and is waiting for you” or “Claude needs your permission”. That way you find out even if you are in another window. When you click it, Zonda comes to the front on that project, even if it is in another session.

**On Mac**, desktop notifications come with the Zonda icon and, when you click one, you go to the project that sent it. The first time, a bar at the top of the window offers to allow them; later you can change it in ☰ → **Settings** → General. Until you answer they arrive all the same, but with the Script Editor icon and without taking you to the project. If you choose “Don't Allow”, none arrive.

> [!info] Several agents at once
> Ask for something in one project, move to another and carry on working. The notices tell you which one to go back to.

## Tasks

A task is a **`git worktree`**: a separate folder with its own branch, agent and terminal. That way several agents work at once in the same repository without stepping on each other, and your main folder is left in peace.

Press **+ New task** (or <kbd>Ctrl+Shift+B</kbd>):

![New task](img/en/nueva-tarea.png)

| Field | What it is |
|---|---|
| **Name** | The name of the task and of its branch. |
| **From branch** | Which branch it starts from (usually `main`). |
| **What the agent will do** | Optional. It is passed on as the first prompt, so it starts by itself. |
| **Set up with** | Optional. A command that runs in the new folder before starting, for example `pnpm install`. Careful: installing runs the project's scripts; in a repo you don't know, check it first. |
| **Copy .env** | Takes your `.env` files to the task's folder (git doesn't have them). |

If the branch already exists, the task picks it up.

The task appears below its project, with what has changed from its base branch (for example *+6 −1 · 1 commit*):

![An open task](img/en/tarea.png)

**When you finish**, press ✓ (**Merge into main**). It merges the task's branch in the main folder, and then offers to delete the task. You can also delete it without merging, with the bin or with a right-click → **Delete task…**.

**If your team reviews before merging**, press **Pull request** (it is there if the repo has a remote). Zonda suggests the title and description from your commits, for you to correct. When you accept, it pushes the branch and opens GitHub or GitLab in the browser with everything filled in: the pull request (in GitLab, merge request) isn't created until you submit it there.

![Creating a pull request](img/en/pull-request.png)

On Bitbucket and other sites, the page doesn't take the text: it is copied for you to paste. What you haven't committed isn't included, and Zonda tells you so.

## Changes and commit

**Changes** (<kbd>Ctrl+Shift+D</kbd>, or the branches button next to the terminals one) shows the project's diff: on the left, the changed files; in the middle, the details of each; on the right, the branches and history (see [Branches, commits and stashes](#branches-commits-and-stashes)).

![Changes](img/en/cambios.png)

**Comment for the agent.** Select one or more lines of the diff and press **Comment**, or double-click, or <kbd>Enter</kbd>. Write what you want changed. The comments gather at the bottom, and **Send to Claude** passes them all together to the project's agent, with the file and line of each.

**Commit.** Mark the files that go in the commit and write the message. **✨ Message with Claude** asks the agent to write it by looking at what changed. <kbd>Ctrl+Enter</kbd> confirms. The **Commit** arrow has **Commit and push**.

**With the remote:**

- **Pull** brings the new changes from the remote branch.
- **Publish** (or **Push**) pushes your commits.
- **Fetch** checks whether there is anything new, without touching your folder.

## The explorer

The button at the top left (or <kbd>Ctrl+Shift+L</kbd>) shows the project's files. Everything about git (branches, history) is in **Changes**.

![Files](img/en/explorador-archivos.png)

**Files.** The colors are git's:

- **U**, in green: new file;
- **M**: modified;
- in gray: ignored by git, for example `node_modules`.

Folders with changes inside have a dot. The icons are from Material Icon Theme and come with Zonda: you don't need VS Code.

- **Double-click** opens the file in the **viewer**, next to the terminals: that way you read it while the agent works.
- **Right-click** copies the path, pastes it into the terminal, opens it with its program, shows the file in its folder or opens a terminal there.

![The viewer, next to the terminals](img/en/visor.png)

**The viewer.** Code is shown with colors and line numbers, in your terminals' font. Markdown files (a README, the documentation) are shown formatted, like the notes; the page button shows the plain text. Images are shown as they are. If the agent changes the file, the viewer updates by itself. In ⋮ you can **mention it to the agent** (types `@file` in its pane), copy the path or open it with its program; **×** closes it. For a binary or very large file, it offers to open it with its program.

## Branches, commits and stashes

In **Changes**, on the right, are your branches, what you stashed and the history as a graph. Each branch has its color and runs down its lane to the commit it came from; the ring marks where you are. **History**, above the diff, hides or shows the column, and you change its width by dragging the edge: it stays the same in every project.

![Branches and history, in Changes](img/en/historial.png)

**Branches.** Click a branch to:

- switch the project to that branch;
- create a task from it;
- merge it into yours;
- see which commits it has that yours doesn't;
- see its last commit;
- **✨ Explain this branch**;
- copy its name, rename it or delete it.

If you have uncommitted changes when switching branches, Zonda asks what to do with them: take them to the other branch or stash them.

**History.** Click a commit to see its details (files and diff) in place of the terminals. **Back** takes you back.

![The details of a commit](img/en/commit.png)

Right-click a commit:

- **✨ Explain this commit**.
- **Create a branch here…**.
- **Cherry-pick**: bring it to your branch.
- **Revert**: undo it with a new commit.
- **Add a tag…**.
- Copy the hash or the message.
- **Move “main” to this commit (reset)…**, keeping your changes or discarding them. It warns you before anything is lost.

**Explain.** It asks the project's agent to explain, in Zonda's language and in a few lines, what a commit or a branch does, which files matter and what is worth reviewing:

![Explain this commit](img/en/explicacion.png)

**Stashes.** **Stash the changes…** takes your uncommitted changes out and leaves them in a list, with a name, to pick up later. Click one to see its changes, **restore** it (it goes back to your folder and leaves the list), **apply** it (and keep it in the list), create a branch with it or delete it.

## Conflicts

If something conflicts (a merge, a pull, a task), Zonda shows it above the Changes: *Merge in progress — choose what to keep*. Files in conflict are marked with ⚠.

![Resolving a conflict](img/en/conflicto.png)

For each file you can:

- keep **All yours** (your version) or **All incoming**;
- go conflict by conflict, choosing **Yours**, **Incoming** or **Both**;
- edit it by hand and press **Mark as resolved**.

**✨ Let Claude resolve it** asks the agent to do it. When there are no conflicts left, **Finish the merge** makes the commit. **Cancel the merge** leaves everything as it was before.

## Vault

The Vault is your Obsidian notes folder, to read and edit without leaving Zonda. Open it with the second button at the top left or with <kbd>Ctrl+Shift+M</kbd>. The first time, it asks you for the folder.

![The Vault](img/en/vault.png)

Notes look as they do in Obsidian:

- properties, tables, tasks and callouts;
- links `[[like this]]`;
- tags;
- **Dataview** queries (`TABLE`, `LIST`, `TASK`).

Below each note are the ones that link to it.

**Shortcuts:**

- <kbd>Ctrl+E</kbd> switches between reading and editing.
- <kbd>Ctrl+O</kbd> searches (also by `#tag`).
- <kbd>Ctrl+N</kbd> creates a note.
- <kbd>Alt+←</kbd> / <kbd>Alt+→</kbd> go back and forward.
- While editing, type `[[` to link another note.
- While editing, <kbd>Ctrl+click</kbd> on a link opens it, or <kbd>Alt+Enter</kbd> with the cursor on it.

**Renaming or moving a note** (⋮ menu) fixes the links that point to it.

**✨** gives the note, or what you selected, to an open agent.

With the two-column button, the notes stay **next to the terminals**: you read the spec while the agent works.

![Notes at the side](img/en/vault-costado.png)

## Sticky notes and reminders

For what you don't want to forget: colored slips of paper in a column, on the right of the window. It opens and closes with the yellow note at the top left or with <kbd>Ctrl+Shift+A</kbd>, and the next time you open Zonda it will be as you left it.

![Sticky notes, on the right](img/en/adhesivas.png)

There are two groups, each with its **+** to add one:

- **The project's**, for the one you are looking at. In the list, a small note with a number marks which projects have notes.
- **General**: shown in all projects.

Type directly on the note: it saves itself. <kbd>Esc</kbd> goes back to the terminal. At the bottom of each note:

| Button | What it does |
|---|---|
| Clock | A reminder: in 30 minutes, in 1 hour, today at 18:00, tomorrow at 9:00, on Monday, or on the day and time you choose. |
| Pin | Moves the project's note to General, or from General to the project you are looking at. |
| Color | Yellow, pink, green, light blue or lilac. |
| Bin | Deletes it. For a few seconds, at the bottom, you can **undo**. |

**When the time comes**, Zonda sends you a system notification with a bell and the window shakes for a moment, like the old Messenger nudge. If it was minimized or you were in another app, the bell rings all the same and the Zonda icon moves in the dock until you come back. The note gets an orange border and the button at the top shows how many reminders came up. If it belongs to another project, it appears first, under “From other projects”, and a click on its name takes you there. With the clock you choose **Done with this**, or leave it for later.

The sound and the shake can be turned off separately in ☰ → **Settings** → Notes and reminders. There, **Try in 5 s** shows you how it turned out, with time to minimize Zonda if you want to see the icon. The bell uses the system sounds volume and also rings with “Do Not Disturb”, like an alarm: in that mode the notification banner doesn't appear, it stays in the list, and the icon doesn't move. If you turned off the system's sounds or animations, Zonda respects that.

> [!note] The moving icon
> It works with the Ubuntu dock and with Dash to Dock. Other desktops may show it in their own way or not at all.

> [!info] With Zonda closed there are no reminders
> Zonda is what gives them. If the time came while it was closed, it tells you as soon as you open it.

If you remove a project from Zonda, its notes aren't deleted: they show up in General, with the project's name.

## Appearance

There are six themes, each in dark and light mode. You choose the theme in ☰ → **Settings** → Appearance, with a picture of each, and it applies right away; the ☀ button at the top switches between dark and light.

The two modern ones are **Brisa** and **Rústico**.

![Brisa and Rústico, in dark and light](img/en/temas.png)
*Top, dark; bottom, light. On the left, Brisa; on the right, Rústico.*

And four retro ones:

- **Solaris**: the CDE desktop of the Sun workstations of the 90s, bluish gray with everything in relief. Its terminal is cream, like the old dtterm. In dark mode it is its night version.
- **Fósforo**: the green monitor of the VT100 terminals. Everything is green and in a typewriter font, even the file icons and git's colors.
- **Ámbar**: the same, in the orange of amber monitors.
- **Turbo**: the blue of DOS programs, with yellow letters, double frames and green buttons.

In light mode, Fósforo and Ámbar are printer paper, with ink of their color, and Turbo takes the gray of its dialog boxes.

![The retro themes](img/en/temas-retro.png)
*Top, Solaris and Fósforo; bottom, Ámbar and Turbo.*

Terminals, the diff and notes follow the theme and mode you choose.

### Projects at the top

If you prefer the project list laid out horizontally, like tabs, choose **At the top, with an icon bar** in ☰ → **Settings** → Appearance. It applies right away, in any theme; if you turn it off, you go back to the usual list, in the same order and with the same project selected.

![Projects at the top, with the icon bar](img/en/proyectos-arriba.png)

- **At the top**, the projects of the open session as tabs, in the order of the list: the selected one, joined to what is below and with a line of its color. Each shows its notice in short next to its name (**waiting**, **permission**), and in full in the tooltip, along with the path; tasks go next to their project, with what they changed. Click to go to one; right-click for its usual menu (instead of moving up and down, it says left and right). If they don't fit, the mouse wheel scrolls the strip. The **+** at the end adds a project.
- **On the left**, the selected project's bar, with icons: Terminals and Changes, the branch (with its short name below; click to change it), a new pane with its agent, a terminal, a command and a new task. With a right-click, the agent and the terminal let you choose whether the pane opens beside or below (and the agent, which agent the project uses). At the bottom, open the folder, close and remove from the list; in a task, merge and delete.
- **At the very bottom**, your session, in a circle with a ring: a click opens the usual menu to switch sessions, create, edit or delete. If something is waiting for you in another session, the circle has a dot: green if an agent finished, orange if one is asking for permission (the tooltip says where).

Hover over an icon to see what it does. The explorer, the Vault and the sticky notes stay where they were.

## Settings

Everything you can configure is in ☰ → **Settings** (or <kbd>Ctrl+,</kbd>). Changes apply right away, without an OK button: if you choose a theme, you see Zonda change behind the window. The search at the top finds a setting by its name or by what it does (“shake”, “images”), and <kbd>Esc</kbd> closes the window.

![Settings](img/en/ajustes.png)

- **Appearance.** The theme, with a picture of each, and whether you want it dark or light. The layout of the project list: on the left, or at the top with the icon bar (see [Projects at the top](#projects-at-the-top)). **Sort from A to Z** sorts them once; afterwards you keep moving them by hand.
- **Agents.** The default agent, with which ones you have installed (and how to install the others). Your [accounts](#several-accounts). And **Show your plan usage at the top**: the Claude or Codex session bar, or “Today US$ …” if you use Claude with an API key (see [The window](#the-window)). Below, **Tell me when little of my plan is left**. And your [saved prompts](#saved-prompts).
- **Terminals.**
    - **Save what each terminal shows.** When you open again, each terminal shows the last thing it had. It is saved only for you (nobody else on the computer can read it), but if a key or a token was on screen, it is saved too. If you'd rather not, turn it off: what was already saved is deleted as well.
    - **Run the panes' commands again.** Command panes (such as `npm run dev`) run again by themselves when you open Zonda or a project. If you turn it off, they show the command and wait for you to press Enter: that way nothing runs without you seeing it, for example after a `git pull` or when you log in.
    - Your [custom commands](#custom-commands), each with a switch to show or hide it.
- **Notes and reminders.** **Load images from the internet**: as in Obsidian; if you turn it off, each image is replaced by a link to see it, so a note's author doesn't find out you opened it. The **sound** and the **shake** of the [sticky notes](#sticky-notes-and-reminders), and **Try in 5 s** to see a sample one.
- **General.** The language (English or Spanish; it changes when you restart Zonda), opening Zonda when you log in, your data folder and updates.
- **Keyboard shortcuts.** The same ones as in the table below.

## Keyboard shortcuts

They are also in ☰ → **Keyboard shortcuts** (<kbd>Ctrl+?</kbd>), which opens Settings at that section.

| Shortcut | What it does |
|---|---|
| <kbd>Ctrl+Shift+P</kbd> | Search: go to a project, a file, a note or an action |
| <kbd>Ctrl+Shift+G</kbd> | Find text in the project's files |
| <kbd>Ctrl+Shift+J</kbd> | Your agents: who finished and who is asking for permission |
| <kbd>Ctrl+Shift+N</kbd> | Add a project |
| <kbd>Ctrl+Shift+B</kbd> | New task (branch + worktree) |
| <kbd>Ctrl+Shift+D</kbd> | Terminals / Changes |
| <kbd>Enter</kbd> or double-click in the diff | Comment on the lines |
| <kbd>Ctrl+Shift+E</kbd> | Terminal beside |
| <kbd>Ctrl+Shift+O</kbd> | Terminal below |
| <kbd>Ctrl+Shift+T</kbd> | New terminal |
| <kbd>Ctrl+Shift+W</kbd> | Close the pane |
| <kbd>Ctrl+Shift+R</kbd> | Reopen the last closed pane |
| <kbd>Ctrl+Shift+X</kbd> | Maximize / restore the pane |
| <kbd>Alt+arrows</kbd> | Go to the pane next to it |
| <kbd>Ctrl+Shift+F</kbd> | Search in the terminal |
| <kbd>Ctrl+Shift+C</kbd> / <kbd>V</kbd> | Copy / paste |
| Right-click in the terminal | Copy, paste and your custom commands |
| <kbd>Ctrl+Shift+L</kbd> | Show / hide the explorer |
| <kbd>Ctrl+Shift+M</kbd> | Vault |
| <kbd>Ctrl+Shift+A</kbd> | Sticky notes and reminders |
| <kbd>Ctrl+Shift+S</kbd> | Go to the next session |
| <kbd>Ctrl+PgUp</kbd> / <kbd>PgDn</kbd> | Previous / next project |
| <kbd>Ctrl+Shift+PgUp</kbd> / <kbd>PgDn</kbd> | Move the project up / down the list |
| <kbd>Alt+1</kbd> … <kbd>Alt+9</kbd> | Go to item N in the list |
| <kbd>Ctrl +</kbd> / <kbd>−</kbd> / <kbd>0</kbd> | Font size |
| <kbd>Ctrl+click</kbd> | Open a link |
| <kbd>Ctrl+,</kbd> | Settings |
| <kbd>F1</kbd> | This manual |

## Where your data is

Everything stays on your computer, in `~/.config/zonda/`, a folder only you can open. ☰ → **Settings** → General → **Open** takes you there.

| File | What it is |
|---|---|
| `proyectos.json` | Your projects and tasks. |
| `comandos.json` | Your custom commands. |
| `pedidos.json` | Your saved prompts for the agents. |
| `adhesivas.json` | Your sticky notes and their reminders. |
| `cuentas.json` | Your Claude Code, Codex or Gemini accounts, if you have more than one (optional). |
| `sesion.json` | What you had open: panes, folders, conversations, theme, your sessions. |
| `sesiones/` | The images you chose for your sessions (a copy of each). |
| `idioma` | The language you chose in Settings, if it isn't the system's. |
| `novedades.json` | Which version you last opened and which release notes you have already seen. |
| `scroll/` | What was on screen in each terminal (unless you turned it off in ☰ → **Settings** → Terminals). |
| `eventos/` | What each agent reports (working, waiting for you, asking for permission). |
| `zonda.log` | The error log. |

Task folders go in `~/zonda-tareas/<project>/<task>`.

From a terminal, the `zt` command manages the same projects as the window (its messages are in Spanish). `zt agregar` adds the project to the session you have open, or to the one you name with `--sesion Work`.

> [!info] It used to be called Orquesta, and then Zonda Terminal
> It is the same app, with the same data. If you used Orquesta, the first time you open Zonda your projects, sessions and conversations are moved by themselves (from `~/.config/orquesta`). If Orquesta is still open, Zonda asks you to close it first.

## Updates

Zonda checks by itself whether there is a new version: a while after you open it and then every 6 hours. If there is, a bar appears at the top of the window asking whether to install it.

![The new version notice](img/en/actualizacion.png)

- **Install** downloads and installs it. It is used after a restart: the bar then offers **Restart now**, which saves everything, closes Zonda and opens it again as it was. Agents pick up their conversation, but anything running in a terminal is interrupted, so it asks you first.
- **See what changed** opens on GitHub the changes between your version and the new one.
- **×** closes it until the next time you open Zonda.

If the window isn't in sight, you also get a desktop notification. To check right now: ☰ → **Check for updates**.

**After updating**, when Zonda opens again it shows you what changed since the version you had: what's new, improvements and fixes, each in its group. If you skipped several versions, they are all there. **See all versions** shows the whole history (versions before 0.22.0 are in Spanish), and you can see it again whenever you like in ☰ → **What's new**.

![What's new after updating](img/en/novedades.png)

> [!info] If you installed it with a package manager
> With apt, AUR or dnf, the bar also tells you, but doesn't install it: it gives you the command to copy, and once you run it, it offers to restart. It only tells you when that version is already in your package manager. It asks the package manager, not GitHub, which version it has.

> [!info] What it looks up
> It only asks GitHub which versions there are (the tags of the Zonda repository). It doesn't send anything of yours or need an account.

### The Beta

**Zonda Beta** is the one that gets new things first, before they are released: the latest from `develop`, the branch where work happens. It installs next to yours without touching it, from a copy of the Zonda repository on that branch:

```bash
./instalar.sh --beta
```

- **You can tell it apart at a glance**: its icon has the **BETA** label and its window says “Zonda Beta”. It has its own entry in the applications menu, and also opens with the `zonda-beta` command.
- **It has everything separate**: its projects and session in `~/.config/zonda-beta/`, its tasks in `~/zonda-tareas-beta/`. You can have both open at once.
- **The first time, it offers to bring your projects** from the stable one. They come without their tasks (those folders belong to the stable one), and their agent starts a new conversation: the usual one may be open in the stable app, and two agents in the same conversation mix it up.
- **It updates itself**: every hour it checks whether there are new commits in `develop` and tells you with the same bar. **See what changed** shows on GitHub the commits you don't have. After a restart, the what's new window tells you what came from `develop` that you haven't seen yet.

☰ → **About** shows which commit your Beta came from.

## About and troubleshooting

☰ → **About Zonda** shows the version. **Copy information** also copies the versions of what it uses (Python, GTK, the terminal, WebKitGTK, git and the agents you have installed) and where your data is: that is what to paste if you report a problem. Zonda is free; if it's useful to you, you can buy its author a coffee right there.

![About Zonda](img/en/acerca.png)

**If something doesn't work:**

1. Press **Copy information** in “About”: it copies all the versions.
2. Look at the end of the **log** (`~/.config/zonda/zonda.log`): errors that don't stop the app are written there.
3. If an agent doesn't show up, check that its command (`claude`, `codex` or `gemini`) works in a terminal.

| Problem | What to do |
|---|---|
| Notes are shown without formatting | WebKitGTK is missing: `sudo apt install gir1.2-webkit2-4.1`. |
| Code in the viewer has no colors | Pygments is missing: `sudo apt install python3-pygments`. |
| Git asks for a username or password | Do a pull or a push once in a terminal: it is saved for next time. |
