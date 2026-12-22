# Zonda en Mac (en prueba)

Zonda anda en Mac además de Linux, y todavía está en prueba: se usó en un Mac con Intel, y falta probarla en uno con
chip Apple. Para eso es esta guía. Lleva unos 15 minutos.

**Qué hace falta:** un Mac con chip Apple (M1 en adelante) y [Homebrew](https://brew.sh). En los Mac con Intel
Homebrew ya no trae GTK listo para usar: habría que compilarlo, y tarda mucho.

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

Para usarla de verdad:

```bash
./instalar.sh
```

Deja **Zonda** en tus Aplicaciones (y en Spotlight), y el comando `zonda`. Ábrela, agrega un proyecto y
fíjate en esto:

- [ ] Se abre la ventana y las terminales andan (`ls`, `git status`, `vim`, `htop`).
- [ ] **Acentos y ñ**: escribe `canción`, `año`, `¿qué?` en una terminal (si hay un problema en Mac, es acá).
- [ ] **Atajos con Cmd**, como en iTerm: ⌘T nueva terminal, ⌘D y ⇧⌘D dividir, ⌘W cerrar, ⌘C / ⌘V copiar y pegar en
      la terminal. ⌘K la limpia, y ⌘← / ⌘→ van al principio y al final de la línea. Ctrl+C sigue cortando un comando.
      La lista completa está en ☰ → Atajos de teclado.
- [ ] El título de cada terminal sigue la carpeta cuando haces `cd`.
- [ ] Un agente (Claude Code, Codex o Gemini) abre en su panel y avisa cuando termina.
- [ ] Llegan los avisos del escritorio.
- [ ] Cierra Zonda y ábrela de nuevo: vuelve como estaba.
- [ ] ☰ → Ajustes → General → abrir al iniciar sesión: al volver a entrar a la cuenta, se abre sola.
- [ ] El Vault: las notas se abren para editar (en Mac no hay vista con formato: falta WebKitGTK).

Anota lo que no ande, o se vea raro, con una foto si se puede.

## Lo que ya se sabe

- **En la terminal, los acentos que se hacen con Option no salen** (⌥e e da «e»). En los campos de texto sí.
- **Se ve como una app de Linux.** El menú va dentro de la ventana, no en la barra de arriba de macOS, y los botones de
  la ventana están a la derecha.
- **En el Dock puede aparecer como «Python»** con el ícono de Python: es lo que corre por dentro.
- **Las notas no se ven con formato.** WebKitGTK no existe para Mac; se pueden leer y editar como texto.

## Desinstalar

```bash
rm -rf ~/.local/share/zonda ~/.local/bin/zonda ~/.local/bin/zt "$HOME/Applications/Zonda.app" \
  ~/Library/LaunchAgents/ar.zonda.Terminal.plist ~/.config/zonda
```

(La última carpeta son los datos de Zonda: tus proyectos en Zonda y sus sesiones. Bórrala solo si ya no la vas a
usar.)
