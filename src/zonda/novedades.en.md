# What's new in Zonda

<!--
novedades.md en inglés, desde la 0.22.0 (las versiones de antes se muestran en español). Cada versión lleva los mismos
grupos y las mismas líneas que allá, en el mismo orden: así Zonda sabe cuál es la traducción de cuál. Una prueba falla
si falta una.
-->

## 0.23.1 · 2026-12-30

### New

- **Install on Fedora** with dnf: you add Zonda's repository once, and from then on it is installed and updated with the rest of the system. The steps are on the website.

### Security

- The search (`Ctrl+Shift+P`) no longer lists Vault notes that are links to a file outside the vault, and Zonda won't open them. In someone else's vault, one of those could show you a file of yours, such as a key, as if it were a note.

## 0.23.0 · 2026-12-30

### New

- **Zonda in English**: in ☰ → **Settings** → General you choose English or Spanish. At first it uses your system's language: if it isn't Spanish, it opens in English. The manual, these notes, the installer and the `zt` command are in English too.
- **Install with apt** on Ubuntu, Debian and Mint: you add Zonda's repository once, and from then on it is installed and updated with the rest of the system. The steps are on the website.

## 0.22.0 · 2026-12-29

### New

- **A search to go anywhere**: `Ctrl+Shift+P` (on Mac, `⌘P`) finds projects and tasks from every session, files in the project, Vault notes and Zonda actions. With `app.py:120` you open the file at that line.
- **Find text in the whole project**: `Ctrl+Shift+G` (on Mac, `⇧⌘F`) searches every file except the ones git ignores, and opens the result at its line.
- **All your agents in one place**: the bell at the top (`Ctrl+Shift+J`; on Mac, `⇧⌘J`) shows who finished, who is asking for permission and how long ago, from every session. One click takes you to its pane.
- **OpenCode**, the fourth agent: it works with the model you choose, from many providers or on your computer. Pick it with the arrow next to the agent button. Zonda knows whether it is working, finished or asking for permission, and picks up its conversation when you reopen.
- **Saved prompts**: what you often ask your agents (“review my changes”, “write tests”), with a right-click on a pane → **Prompts for the agent**. Edit and sort them in ☰ → Settings → Agents.
- **A task's pull request**: the **Pull request** button suggests a title and description from your commits, pushes the branch and opens GitHub or GitLab with everything filled in. It isn't created until you submit it there.

### Improvements

- The Changes view opens instantly and uses far less while it is in sight, especially in large repositories.
- On Linux, if you opened Codex by typing `codex` in a terminal, reopening Zonda picks up exactly that conversation, when Codex lets it know which one it is. If not (since 0.180 it usually doesn't say), the latest one in the folder, as before.

### Fixes

- If you reopened Zonda after sending Codex a single message, its pane could start from scratch instead of picking up the conversation. It also lost its context ring.
- On Mac, text no longer looks blurry when Zonda moves from a regular monitor to a Retina display. Before, it stayed that way until you changed its size.
