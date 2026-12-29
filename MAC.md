# Zonda en Mac (en prueba)

Zonda anda en Mac además de Linux, y todavía está en prueba. Para eso es esta guía: lleva unos 15 minutos.

**Qué hace falta:** un Mac con Intel o con chip Apple (M1 en adelante), y [Homebrew](https://brew.sh). En un Mac con
Intel, Homebrew puede compilar GTK en vez de bajarlo listo, y esa primera instalación tarda bastante más.

## 1. Instalar lo que usa Zonda

```bash
brew install gtk+3 vte3 pygobject3 adwaita-icon-theme librsvg git
```

## 2. Bajar Zonda

```bash
git clone -b develop https://github.com/NikozV/ZondaTerminal.git
cd ZondaTerminal
```

## 3. La prueba automática

```bash
bash herramientas/mac/probar.sh
```

Revisa las versiones, corre las pruebas, prueba lo propio de Mac (procesos, avisos) y abre una Zonda de prueba
unos 25 segundos, con un proyecto de mentira: **no toca tu configuración ni tus proyectos**. Al final deja en el
Escritorio `zonda-mac-informe.tar.gz`. **Mándalo de vuelta**: con eso se ve qué anda y qué no.

## 4. Probarla a mano

Para usarla de verdad, instala la Beta:

```bash
./instalar.sh --beta
```

Deja **Zonda Beta** en tus Aplicaciones (y en Spotlight), y el comando `zonda-beta`. Se actualiza sola: cada arreglo
nuevo que llega a `develop` te aparece en una barra arriba de la ventana, para instalarlo (o búscalo en ☰ → Buscar
actualizaciones). Mientras Zonda esté en prueba en Mac, es la que conviene: la estable recibe los arreglos recién con
cada versión.

Si ya la habías instalado sin `--beta`, esa es la estable, «Zonda». La Beta se instala al lado sin tocarla, con sus
propios datos (los proyectos se agregan de nuevo). La otra la puedes quitar como dice [Desinstalar](#desinstalar).

Ábrela, agrega un proyecto y fíjate en esto:

- [ ] Se abre la ventana y las terminales andan (`ls`, `git status`, `vim`, `htop`).
- [ ] **Acentos y ñ**: escribe `canción`, `año`, `¿qué?` en una terminal, también si tu teclado los hace con Option.
- [ ] **Atajos con Cmd**, como en iTerm: ⌘T nueva terminal, ⌘D y ⇧⌘D dividir, ⌘W cerrar, ⌘C / ⌘V copiar y pegar en
      la terminal. ⌘K la limpia, y ⌘← / ⌘→ van al principio y al final de la línea. Ctrl+C sigue cortando un comando.
      La lista completa está en ☰ → Atajos de teclado.
- [ ] El título de cada terminal sigue la carpeta cuando haces `cd`.
- [ ] Un agente (Claude Code, Codex, Gemini u OpenCode) abre en su panel y avisa cuando termina.
- [ ] **Avisos del escritorio**: al abrir Zonda, una barra arriba ofrece pedir el permiso. Después llegan con el ícono de
      Zonda, y al tocar uno vas al proyecto que te avisó.
- [ ] Cierra Zonda y ábrela de nuevo: vuelve como estaba.
- [ ] ☰ → Ajustes → General → abrir al iniciar sesión: al volver a entrar a la cuenta, se abre sola.
- [ ] El Vault: las notas se abren para editar (en Mac no hay vista con formato: falta WebKitGTK). ⌘ + clic en un
      `[[enlace]]` lo abre, y ⌘[ vuelve.

Anota lo que no ande, o se vea raro, con una foto si se puede.

## Lo que ya se sabe

- **Se ve como una app de Linux.** El menú va dentro de la ventana, no en la barra de arriba de macOS, y los botones de
  la ventana son los del tema de Zonda, no los de colores.
- **En el Dock puede aparecer como «Python»** con el ícono de Python: es lo que corre por dentro.
- **Los avisos pueden llegar con el ícono del Editor de Scripts**, sin llevarte a Zonda: pasa si todavía no contestaste el
  pedido de permiso (☰ → Ajustes → General) o si faltan las herramientas de Apple cuando se instala (`xcode-select
  --install`). Si elegiste «No permitir», no llega ninguno.
- **Las notas no se ven con formato.** WebKitGTK no está en Homebrew para Mac; se pueden leer y editar como texto, y
  seguir sus enlaces con ⌘ + clic. (MacPorts sí lo tiene, pero con Zonda no se probó.)

## Si cambias algo de Zonda

**Una ventana se escribe una sola vez, igual para Linux y Mac.** Lo que cambia entre los dos vive en un solo lugar, y el
resto del código no pregunta en qué sistema está:

- **Los botones de la ventana**: usa `Gtk.HeaderBar(show_close_button=True)` y no fijes el orden ni el lado
  (`decoration_layout`). `acomodar_botones()`, en `ui/tema.py`, los pone a la izquierda en Mac para todas las ventanas;
  en Linux van donde diga el escritorio de cada uno.
- **Los atajos**: compara con `primario()`, de `ui/gtk.py`, que es Cmd en Mac y Ctrl en Linux. Para mostrarlos,
  escríbelos como en Linux y pásalos por `teclas()`, de `plataforma.py`.
- **Lo demás del sistema** (procesos, avisos, abrir al iniciar sesión): en `plataforma.py`.

## Desinstalar

La Beta:

```bash
rm -rf ~/.local/share/zonda-beta ~/.local/bin/zonda-beta "$HOME/Applications/Zonda Beta.app" \
  ~/Library/LaunchAgents/ar.zonda.Terminal.Beta.plist ~/.config/zonda-beta
```

La estable (si la instalaste sin `--beta`):

```bash
rm -rf ~/.local/share/zonda ~/.local/bin/zonda ~/.local/bin/zt "$HOME/Applications/Zonda.app" \
  ~/Library/LaunchAgents/ar.zonda.Terminal.plist ~/.config/zonda
```

(La última carpeta de cada una son sus datos: tus proyectos en Zonda y sus sesiones. Bórrala solo si ya no la vas a
usar.)
