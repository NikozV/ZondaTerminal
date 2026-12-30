<img src="../icono/zonda.svg" width="96" alt="El ícono de Zonda">

# Manual de Zonda

Zonda junta en una sola ventana tus proyectos, cada uno con sus terminales y su agente de código (Claude Code, Codex, Gemini CLI u OpenCode). Mientras un agente trabaja en un proyecto, tú sigues en otro: Zonda te avisa cuando alguno termina o te pide permiso. Al cerrarla, aunque apagues la PC, todo vuelve como lo dejaste.

![La ventana de Zonda](img/ventana.png)
*A la izquierda, tus proyectos; al medio, los archivos; a la derecha, el agente y una terminal.*

**En este manual**

- [Primeros pasos](#primeros-pasos)
- [La ventana](#la-ventana)
- [Buscar](#buscar)
- [Sesiones](#sesiones)
- [Paneles](#paneles)
- [Comandos personalizados](#comandos-personalizados)
- [Agentes](#agentes)
- [Los avisos](#los-avisos)
- [Tareas](#tareas)
- [Cambios y commit](#cambios-y-commit)
- [El explorador](#el-explorador)
- [Ramas, commits y guardados aparte](#ramas-commits-y-guardados-aparte)
- [Conflictos](#conflictos)
- [Vault](#vault)
- [Notas adhesivas y recordatorios](#notas-adhesivas-y-recordatorios)
- [Apariencia](#apariencia)
- [Ajustes](#ajustes)
- [Atajos de teclado](#atajos-de-teclado)
- [Dónde están tus datos](#dónde-están-tus-datos)
- [Actualizaciones](#actualizaciones)
- [Acerca de y problemas](#acerca-de-y-problemas)

## Primeros pasos

1. Pulsa **+ Agregar proyecto**, debajo del último proyecto de la lista (o <kbd>Ctrl+Shift+N</kbd>).
2. Elige la **carpeta** del proyecto. El nombre sale solo de la carpeta; puedes cambiarlo.
3. Elige qué paneles quieres al abrirlo: **un agente** (Claude Code, Codex, Gemini u OpenCode), **una terminal al lado** y, si quieres, un **comando extra** que quede corriendo, como `npm run dev`.

![Agregar un proyecto](img/agregar-proyecto.png)

Listo: el proyecto aparece en la lista con sus paneles abiertos. No hay nada que guardar: la sesión se guarda sola. Al volver a abrir Zonda, cada proyecto vuelve con sus paneles, cada agente retoma su conversación y cada terminal vuelve a su carpeta con lo que tenía en pantalla.

> [!info] Abrir Zonda al encender la PC
> En ☰ → **Ajustes** → General, prende **Abrir Zonda al iniciar sesión**.

## La ventana

**La lista de proyectos** (izquierda). Cada proyecto tiene sus iniciales en un cuadro de color, su carpeta y, debajo, su estado (ver [Los avisos](#los-avisos)). Las tareas de un proyecto aparecen debajo de él, con ↳.

- Clic para ir a un proyecto. <kbd>Alt+1</kbd> … <kbd>Alt+9</kbd> van directo al elemento N de la lista, y <kbd>Ctrl+RePág</kbd> / <kbd>Ctrl+AvPág</kbd> al anterior o al siguiente.
- Arrastra un proyecto para cambiarlo de lugar: una línea marca dónde va a caer, y en una lista larga, al llegar a un borde, se desplaza sola. Una tarea se mueve igual, dentro de su proyecto. Con el teclado: <kbd>Ctrl+Shift+RePág</kbd> / <kbd>Ctrl+Shift+AvPág</kbd>.
- **Clic derecho** en un proyecto: elegir su color, subirlo o bajarlo, moverlo a otra sesión, abrirlo o cerrarlo, crear una tarea, quitarlo de la lista.
- **Al pie de la lista**, la sesión en la que estás (ver [Sesiones](#sesiones)).

Si prefieres los proyectos en una tira arriba, como pestañas, mira [Los proyectos arriba](#los-proyectos-arriba).

**La barra de arriba.** Los tres botones de la izquierda muestran u ocultan el **explorador** de archivos, el **Vault** de notas y las [notas adhesivas](#notas-adhesivas-y-recordatorios). Si algún agente está haciendo algo, al lado aparece la [campana](#los-avisos) con cuántos te esperan. A la derecha están el botón de modo claro u oscuro (☀) y el menú ☰.

**Cuánto llevas de tu plan.** Si usas Claude Code con un plan (Pro, Max…) o Codex con uno de ChatGPT (Plus, Pro…), arriba a la derecha aparece **Sesión** con una barrita y un porcentaje: cuánto llevas de la sesión de 5 horas, lo mismo que muestra `/usage` en Claude Code o `/status` en Codex. Un clic muestra cada período (la sesión, la semana y, si tu plan lo tiene, la de Opus) con cuándo se reinicia. La rayita blanca marca cuánto pasó de cada período: si la barra va detrás, te sobra. Arriba se ve la del agente y la cuenta del proyecto elegido; en el detalle, todas. Al llegar al 80 % y al 95 % de un período te llega un aviso del escritorio, una vez por período.

![El uso del plan de Claude, con cada período](img/uso-plan.png)

El de Claude, Zonda se lo pregunta a Anthropic cada 5 minutos con el login que Claude Code guarda para cada cuenta, como hace `/usage`. Ese login solo viaja a Anthropic: Zonda no lo guarda ni lo anota en ningún lado. Si venció, Zonda no lo renueva: espera a que lo haga Claude Code la próxima vez que lo uses.

El de Codex no se le pregunta a nadie: Codex lo anota en tu carpeta con cada respuesta, y Zonda lee lo último. Por eso es el de tu último uso de Codex (el detalle dice de hace cuánto); lo que sí se sabe es cuándo se reinicia cada período, y al pasar esa hora vuelve a cero.

**Si usas una clave de API** (sin plan), en su lugar aparece **Hoy US$ …**: lo que sumarían hoy tus conversaciones (las de Zonda y las de afuera) a precio de la API, con el detalle por modelo. Sale de lo que Claude Code guarda en tu PC, sin consultar nada en internet. Las dos cosas se ocultan en ☰ → **Ajustes** → Agentes.

![Lo de hoy en Claude Code, con su detalle](img/costo-hoy.png)

**La barra del proyecto**, de izquierda a derecha:

| Botón | Qué hace |
|---|---|
| Terminales / Cambios | Pasa de los paneles al diff del proyecto y vuelve (<kbd>Ctrl+Shift+D</kbd>). |
| ⎇ main | La rama actual. Clic para cambiar de rama. |
| ✳ y su flecha | Abre un panel con el agente. La flecha elige si sale al lado o abajo, y qué agente usa este proyecto. |
| Terminal y su flecha | Abre una terminal nueva, al lado o abajo (<kbd>Ctrl+Shift+T</kbd>). |
| ▶ Comando… | Un panel que ejecuta algo y queda corriendo, por ejemplo `npm run dev`. |
| + Nueva tarea | Una rama con su propia carpeta, su agente y su terminal (ver [Tareas](#tareas)). |
| Carpeta | Abre la carpeta del proyecto. |
| Apagar | Cierra el proyecto: detiene sus procesos. Al abrirlo de nuevo vuelve todo como estaba. |
| Papelera | Quita el proyecto de la lista. La carpeta no se toca. |

## Buscar

**Ir a cualquier parte** (<kbd>Ctrl+Shift+P</kbd>, o ☰ → **Buscar…**). Escribe parte del nombre y pulsa <kbd>Enter</kbd>. Encuentra:

- los **proyectos y tareas** de todas las sesiones, y las sesiones;
- los **archivos** del proyecto en el que estás (menos los que git ignora), que se abren en el visor;
- las **notas** del Vault;
- las **acciones** de Zonda: dividir, nueva tarea, ajustes, modo claro…

![El buscador](img/buscador.png)

Las palabras pueden ir en cualquier orden, sin fijarse en mayúsculas ni tildes: «carrito comp» encuentra `components/Carrito.tsx`. Con `Carrito.tsx:12` lo abres en la línea 12. <kbd>↑</kbd> y <kbd>↓</kbd> eligen y <kbd>Esc</kbd> cierra.

**Un texto en los archivos** (<kbd>Ctrl+Shift+G</kbd>, o ☰ → **Buscar en el proyecto…**). Busca mientras escribes en todos los archivos del proyecto, menos los que git ignora y los binarios. <kbd>Enter</kbd> o un clic abre el archivo en esa línea. Al volver a abrirla está como la dejaste, para seguir con el resultado siguiente. **Aa** distingue mayúsculas y **.\*** acepta expresiones regulares.

![Buscar un texto en el proyecto](img/busqueda.png)

Para buscar en lo que mostró una terminal, <kbd>Ctrl+Shift+F</kbd>.

## Sesiones

Una sesión es un grupo de proyectos con nombre, por ejemplo **Trabajo** y **Personal**. La lista de la izquierda muestra solo los proyectos de la sesión en la que estás. Al pie de la lista está la sesión: su círculo (con su inicial y su color, o una imagen), su nombre y cuántos proyectos tiene.

![El globo de la sesión, al pie de la lista](img/sesiones.png)

- **Cambiar de sesión**: clic en la sesión, al pie de la lista, y elige otra. <kbd>Ctrl+Shift+S</kbd> pasa a la siguiente.
- **Lo de las otras sesiones sigue corriendo**: sus agentes siguen trabajando y sus comandos siguen levantados. Cambiar de sesión no cierra nada.
- **Si algo te espera en otra sesión** (un agente terminó o pide permiso), aparece una tarjeta arriba de la sesión: **Personal te espera**, en verde, o **necesita tu permiso**, en naranja. Un clic te lleva. Los avisos del escritorio también dicen en qué sesión está el proyecto.
- **Crear, editar o borrar** una sesión: en el mismo globo. Al crearla o editarla eliges su nombre, su color y, si quieres, una imagen para el círculo (Zonda guarda una copia, recortada en redondo). Al borrar una sesión que tiene proyectos, te pregunta qué hacer con ellos: **quitarlos también** (se cierran sus terminales y sus agentes; las carpetas no se tocan) o **pasarlos** a otra sesión como están, sin cerrar nada.
- **Mover un proyecto** a otra sesión: clic derecho sobre él → **Mover a la sesión**. Sus tareas van con él.
- **Agregar un proyecto** lo deja en la sesión en la que estás. Cada sesión recuerda qué proyecto tenías elegido.

Al empezar, todos tus proyectos están en una sola sesión, **Principal**: nada cambia hasta que crees otra.

## Paneles

Cada proyecto tiene sus paneles: terminales, agentes o comandos. Los divides al lado o abajo como quieras, y arrastras el borde entre dos paneles para cambiar su tamaño.

- <kbd>Ctrl+Shift+E</kbd> abre una terminal al lado del panel activo; <kbd>Ctrl+Shift+O</kbd>, abajo.
- <kbd>Alt+flechas</kbd> pasa al panel de la izquierda, la derecha, arriba o abajo.
- <kbd>Ctrl+Shift+X</kbd> maximiza el panel (los demás siguen corriendo) y lo vuelve a su lugar.
- <kbd>Ctrl+Shift+F</kbd> (o la lupa del panel) busca en lo que mostró la terminal. <kbd>Enter</kbd> va al anterior y <kbd>Shift+Enter</kbd> al siguiente.
- <kbd>Ctrl+Shift+W</kbd> cierra el panel. Si hay un agente trabajando, te pregunta antes.
- <kbd>Ctrl+Shift+R</kbd> reabre el último panel que cerraste, en su lugar: una terminal, en su carpeta y con lo que mostraba; un agente, con su conversación; un comando vuelve a correr. De nuevo, el anterior. Se acuerda de los últimos 10 hasta que cierras Zonda.
- El menú ⋮ de cada panel tiene todo esto, más **Agente al lado** y **Agente abajo**.
- **Clic derecho** en la terminal: copiar, pegar, tus [comandos personalizados](#comandos-personalizados), buscar, dividir y cerrar.

Copia y pega con <kbd>Ctrl+Shift+C</kbd> y <kbd>Ctrl+Shift+V</kbd>. Cuando un agente usa el mouse (Claude en pantalla completa), lo que marcas arrastrando también queda marcado para la terminal, y se copia igual: en su panel y también si lo abriste escribiendo `claude` en una terminal. Cambia el tamaño de la letra con <kbd>Ctrl +</kbd>, <kbd>Ctrl −</kbd> y <kbd>Ctrl 0</kbd>. Abre un enlace con <kbd>Ctrl+clic</kbd>.

## Comandos personalizados

Atajos a lo que escribes seguido: conectar la VPN, hacer un deploy, un `git pull`… Como los de Terminator. Con **clic derecho** en una terminal (o en el menú ⋮ del panel), **Comandos** muestra los tuyos; al elegir uno se escribe en esa terminal y se ejecuta, como si lo hubieras tecleado.

Un nombre con «/» arma submenús: `deploy/pull` y `deploy/build` quedan juntos dentro de **deploy**.

Se editan en ☰ → **Ajustes** → Terminales (**Agregar o editar comandos**), o en **Comandos → Editar comandos…**:

![Comandos personalizados](img/comandos.png)

- **Nuevo…**, **Editar…** (o doble clic) y **Borrar**.
- **Al principio**, **Subir**, **Bajar** y **Al final** cambian el orden del menú.
- La casilla **Activo** lo saca del menú sin borrarlo.
- Los cambios valen al pulsar **Aceptar**; **Cancelar** deja todo como estaba.

> [!info] Si usabas Terminator
> La primera vez se traen solos los comandos que tenías en Terminator (su plugin «Custom Commands»). Si después agregas más allá, **Traer de Terminator** suma los que te falten, sin repetir.

En el panel de un agente, o en uno que corre un comando como `npm run dev`, el comando no se escribe ahí (le llegaría al agente o al programa): se abre una terminal abajo y corre en ella.

## Agentes

Zonda trabaja con cuatro agentes de código:

| Agente | Comando |
|---|---|
| Claude Code | `claude` |
| Codex CLI | `codex` |
| Gemini CLI | `gemini` |
| OpenCode | `opencode` |

- **Cuál usa cada proyecto:** la flecha junto a ✳ en la barra del proyecto. Para los proyectos nuevos, ☰ → **Ajustes** → Agentes.
- **Varias cuentas:** si tienes más de una de un agente, cada proyecto puede usar la suya (ver abajo).
- **Si no está instalado,** Zonda te dice cómo instalarlo.
- **Al reabrir,** cada panel de agente retoma su conversación donde quedó. También si lo abriste a mano, escribiendo `claude` en una terminal: vuelve con el modelo y los límites con que lo abriste (como `--permission-mode plan`), y cuando sales de él es una terminal otra vez. En Codex, desde su versión 0.180, no siempre se puede saber qué conversación tenía ese: entonces vuelve la última de la carpeta.
- **Lo que hace cada agente:** Zonda lo sabe (trabajando, terminó, te pide permiso) y te lo muestra en la lista y en el panel.
- <kbd>Shift+Enter</kbd> baja de línea sin enviar el mensaje.
- **Cuánto contexto lleva:** junto a la lupa del panel, un anillo que se va llenando, como en Claude desktop. Pasa a amarillo desde el 70 % y a rojo desde el 90 %, cuando el agente está por resumir la conversación para seguir. Con el mouse encima ves el detalle: los tokens que usa de su ventana y, en Claude, cuánto lleva la conversación a precio de la API. Lo muestran Claude Code y Codex; en Gemini y en OpenCode no se ve.

### Pedidos guardados

Lo que les pides seguido a tus agentes, sin volver a escribirlo: «revisa mis cambios», «escribe pruebas». Con **clic derecho** en un panel (o en su menú ⋮), **Pedidos al agente** muestra los tuyos. También los encuentra el buscador (<kbd>Ctrl+Shift+P</kbd>), como «Pedir: …».

![Pedidos guardados](img/pedidos.png)

- **A quién le llega:** al agente de ese panel. Si ahí no hay uno, al último que usaste en el proyecto; y si no hay ninguno abierto, se abre uno con el pedido.
- **Se envía solo,** o queda escrito para que lo completes («Encuentra la causa de este error y arréglala: …»). Lo eliges en cada pedido.
- **Si el agente espera un permiso,** no se le escribe: respóndele primero.
- **Para editarlos y ordenarlos:** **Pedidos al agente → Editar pedidos…**, o ☰ → **Ajustes** → Agentes. Como en los comandos, un nombre con «/» arma submenús. Vienen algunos de ejemplo: cámbialos o bórralos.

### OpenCode

[OpenCode](https://opencode.ai) trabaja con el modelo que elijas, de muchos proveedores o corriendo en tu PC. Zonda lo usa como a los demás, con cualquiera de sus dos versiones (`opencode-ai` y `@opencode/cli`), y con algunas diferencias:

- **La primera vez,** escribe `/connect` en su panel para elegir tu proveedor y `/models` para elegir el modelo.
- **Un proyecto nuevo empieza con una conversación nueva.** Desde ahí, cada panel retoma la suya al reabrir. Para volver a una que tenías de antes, escribe `/sessions`.
- **El mensaje de commit y «Explícame este commit»** usan tu modelo de siempre, sin herramientas. La versión 2 guarda esos pedidos entre sus conversaciones archivadas.
- **Para saber en qué está,** Zonda le suma un plugin suyo solo en sus terminales: tu configuración no cambia. Si ya usas la variable `OPENCODE_TUI_CONFIG` (en la versión 1), se respeta la tuya, y Zonda no se entera de cuándo termina.
- **No tiene varias cuentas en Zonda:** OpenCode ya guarda la clave de cada proveedor y cambias entre ellos con `/models`.

### Varias cuentas

Cada agente guarda tu sesión, tus ajustes y tus conversaciones en una carpeta: Claude Code en `~/.claude`, Codex en `~/.codex` y Gemini CLI en `~/.gemini`, si no le dices otra. Con una carpeta por cuenta (la del trabajo, la personal), cada una tiene su propio login.

Se agregan en ☰ → **Ajustes** → Agentes → **Agregar una cuenta**: un nombre, su agente y su carpeta (Zonda te propone una a partir del nombre, como `~/.claude-personal`). Con el lápiz cambias el nombre o la carpeta, y con la papelera la quitas de Zonda: la carpeta, con tu login y tus conversaciones, queda donde está.

![Las cuentas, en Ajustes](img/ajustes-agentes.png)

Se guardan en `cuentas.json`, en la carpeta de datos, y también lo puedes escribir a mano:

```json
{"version": 1, "cuentas": [
  {"id": "trabajo",  "nombre": "Claude - Trabajo",  "dir": "~/.claude"},
  {"id": "personal", "nombre": "Claude - Personal", "dir": "~/.claude-personal"},
  {"id": "codex-trabajo", "nombre": "Codex - Trabajo", "agente": "codex",  "dir": "~/.codex-trabajo"},
  {"id": "gemini-casa",   "nombre": "Gemini - Casa",   "agente": "gemini", "dir": "~/.gemini-casa"}
]}
```

- **De qué agente es:** `"agente"` puede ser `claude`, `codex` o `gemini`; sin él, la cuenta es de Claude. Cada `id` va una sola vez, aunque las cuentas sean de agentes distintos.
- **Dónde se eligen:** cada cuenta aparece con su nombre debajo de su agente, al agregar un proyecto y en la flecha junto al botón del agente. **Claude Code**, **Codex CLI** y **Gemini CLI** a secas siguen siendo la de siempre.
- **Cuál usa el proyecto:** el botón del agente dice el nombre de su cuenta. Si la barra va solo con íconos (el tema Brisa, o una ventana angosta), lleva su nombre corto: «✳ Personal», «◎ Trabajo».
- **La primera vez** que abras una cuenta nueva, el agente te pide entrar: en Claude, escribe `/login` en su panel; Codex y Gemini te lo piden apenas abren. Si la carpeta no existe, Zonda la crea (Codex no arranca sin ella). Gemini guarda lo suyo en un `.gemini` dentro de esa carpeta.
- **Cada panel recuerda su cuenta:** si cambias la del proyecto, los paneles que ya tenían una conversación la retoman con la suya; los nuevos usan la nueva.
- **También la usan** el mensaje de commit y «Explícame este commit». La barrita de tu plan y la cifra de lo que llevas hoy son de Claude: miran todas sus cuentas.

## Los avisos

No necesitas mirar cada proyecto para saber cómo va su agente: debajo de cada nombre, en la lista, Zonda te dice qué está pasando.

![Los avisos en la lista de proyectos](img/avisos.png)

| Aviso | Qué quiere decir | Qué hacer |
|---|---|---|
| <span style="color:#ffa348">**● necesita tu permiso**</span> (naranja) | El agente está frenado: quiere correr un comando o tocar un archivo y espera que digas que sí. | Entra al proyecto y respóndele en su panel. |
| <span style="color:#57e389">**● Claude te espera**</span> (verde) | El agente terminó lo que le pediste y todavía no lo miraste. | Entra a ver qué hizo. El aviso se va solo. |
| <span style="color:#a78bfa">**Claude trabajando…**</span> (con el círculo que gira) | El agente está trabajando. | Nada: sigue con lo tuyo. |
| <span style="opacity:.6">**● hay salida nueva**</span> (gris) | Una terminal de ese proyecto mostró algo nuevo mientras no lo mirabas (por ejemplo, un `npm run dev` que dio un error). | Échale un vistazo cuando puedas. |

Dice el nombre del agente que usa el proyecto: «Codex te espera», «Gemini trabajando…». Si hay más de un aviso, se muestra el más urgente: primero el permiso, después el trabajo en curso y después lo terminado.

**En el panel.** El panel del agente también muestra su estado arriba a la derecha (*trabajando…*, *listo* o *necesita permiso*). Cuando el agente te pide permiso, la cabecera del panel se pinta de naranja para que lo encuentres enseguida:

![Un agente que pide permiso](img/aviso-panel.png)

**Todos juntos.** La campana de arriba (<kbd>Ctrl+Shift+J</kbd>) muestra qué hace cada agente de todas las sesiones y hace cuánto: primero los que piden permiso, después los que terminaron y no viste, y los que siguen trabajando. El número es cuántos te esperan. Un clic te lleva a su panel.

![La campana, con todos los agentes](img/bandeja.png)

**En el escritorio.** Si el proyecto no está a la vista, Zonda además te manda una notificación del sistema: «Claude terminó y te espera» o «Claude necesita tu permiso». Así te enteras aunque estés en otra ventana. Al tocarla, Zonda viene al frente en ese proyecto, aunque esté en otra sesión.

**En Mac**, los avisos del escritorio salen con el ícono de Zonda y, al tocar uno, vas al proyecto que te avisó. La primera vez, una barra arriba de la ventana te ofrece darles permiso; después se cambia en ☰ → **Ajustes** → General. Mientras no contestes llegan igual, pero con el ícono del Editor de Scripts y sin llevarte al proyecto. Si eliges «No permitir», no llega ninguno.

> [!info] Varios agentes a la vez
> Pide algo en un proyecto, pasa a otro y sigue trabajando. Los avisos te dicen a cuál volver.

## Tareas

Una tarea es un **`git worktree`**: una carpeta aparte con su propia rama, su agente y su terminal. Así varios agentes trabajan a la vez en el mismo repositorio sin pisarse, y tu carpeta principal queda tranquila.

Pulsa **+ Nueva tarea** (o <kbd>Ctrl+Shift+B</kbd>):

![Nueva tarea](img/nueva-tarea.png)

| Campo | Qué es |
|---|---|
| **Nombre** | El nombre de la tarea y de su rama. |
| **Desde la rama** | De qué rama sale (normalmente `main`). |
| **Qué hará el agente** | Opcional. Se lo pasa como primer pedido, así arranca solo. |
| **Preparar con** | Opcional. Un comando que corre en la carpeta nueva antes de empezar, por ejemplo `pnpm install`. Ojo: instalar corre los scripts del proyecto; en un repo que no conoces, revísalo antes. |
| **Copiar .env** | Lleva tus archivos `.env` a la carpeta de la tarea (git no los tiene). |

Si la rama ya existe, la tarea la retoma.

La tarea aparece debajo de su proyecto, con lo que cambió respecto de su rama base (por ejemplo *+6 −1 · 1 commit*):

![Una tarea abierta](img/tarea.png)

**Cuando terminas**, pulsa ✓ (**Fusionar en main**). Hace el merge de la rama de la tarea en la carpeta principal, y después te ofrece borrar la tarea. También puedes borrarla sin fusionar, con la papelera o con clic derecho → **Borrar tarea…**.

**Si en tu equipo se revisa antes de fusionar**, pulsa **Pull request** (está si el repo tiene un remoto). Zonda propone el título y la descripción a partir de tus commits, para que los corrijas. Al aceptar, sube la rama y abre GitHub o GitLab en el navegador con todo cargado: el pull request (en GitLab, merge request) no se crea hasta que lo envías ahí.

![Crear un pull request](img/pull-request.png)

En Bitbucket y otros sitios, la página no recibe el texto: queda copiado para que lo pegues. Lo que no commiteaste no se incluye, y Zonda te lo avisa.

## Cambios y commit

**Cambios** (<kbd>Ctrl+Shift+D</kbd>, o el botón de las ramas al lado de las terminales) muestra el diff del proyecto: a la izquierda, los archivos cambiados; en el medio, el detalle de cada uno; a la derecha, las ramas y el historial (ver [Ramas, commits y guardados aparte](#ramas-commits-y-guardados-aparte)).

![Cambios](img/cambios.png)

**Comentar para el agente.** Selecciona una o varias líneas del diff y pulsa **Comentar**, o haz doble clic, o <kbd>Enter</kbd>. Escribe qué quieres que cambie. Los comentarios se juntan abajo, y **Enviar a Claude** se los pasa todos juntos al agente del proyecto, con el archivo y la línea de cada uno.

**Commit.** Marca los archivos que van en el commit y escribe el mensaje. **✨ Mensaje con Claude** le pide al agente que lo escriba mirando lo que cambió. <kbd>Ctrl+Enter</kbd> confirma. La flecha de **Commit** tiene **Commit y push**.

**Con el remoto:**

- **Pull** trae los cambios nuevos de la rama remota.
- **Publicar** (o **Push**) sube tus commits.
- **Fetch** consulta si hay algo nuevo, sin tocar tu carpeta.

## El explorador

El botón de arriba a la izquierda (o <kbd>Ctrl+Shift+L</kbd>) muestra los archivos del proyecto. Lo de git (las ramas, el historial) está en **Cambios**.

![Archivos](img/explorador-archivos.png)

**Archivos.** Los colores son los de git:

- **U**, en verde: archivo nuevo;
- **M**: modificado;
- en gris: ignorado por git, por ejemplo `node_modules`.

Las carpetas con cambios adentro llevan un punto. Los íconos son los de Material Icon Theme, que vienen con Zonda: no hace falta tener VS Code.

- **Doble clic** abre el archivo en el **visor**, al costado de las terminales: así lo lees mientras el agente trabaja.
- **Clic derecho** copia la ruta, la pega en la terminal, lo abre con su programa, muestra el archivo en su carpeta o abre una terminal ahí.

![El visor, al costado de las terminales](img/visor.png)

**El visor.** El código se ve con colores y números de línea, en la letra de tus terminales. Los Markdown (un README, la documentación) se ven con formato, como las notas; el botón de la hoja muestra el texto tal cual. Las imágenes se ven tal cual. Si el agente cambia el archivo, el visor se actualiza solo. En ⋮ puedes **mencionárselo al agente** (escribe `@archivo` en su panel), copiar la ruta o abrirlo con su programa; **×** lo cierra. Un archivo binario o muy grande se ofrece abrir con su programa.

## Ramas, commits y guardados aparte

En **Cambios**, a la derecha, están tus ramas, lo que guardaste aparte y el historial como grafo. Cada rama va en su color y baja por su carril hasta el commit del que salió; el anillo marca dónde estás. **Historial**, arriba del diff, oculta o muestra la columna, y su ancho se cambia arrastrando el borde: queda igual en todos los proyectos.

![Las ramas y el historial, en Cambios](img/historial.png)

**Ramas.** Clic en una rama:

- cambiar el proyecto a esa rama;
- crear una tarea desde ella;
- fusionarla en la tuya;
- ver qué commits tiene que la tuya no;
- ver su último commit;
- **✨ Explícame esta rama**;
- copiar su nombre, renombrarla o borrarla.

Si al cambiar de rama tienes cambios sin commitear, Zonda pregunta qué hacer con ellos: llevarlos a la otra rama o guardarlos aparte.

**Historial.** Clic en un commit para ver su detalle (archivos y diff) en el lugar de las terminales. **Volver** te devuelve.

![El detalle de un commit](img/commit.png)

Clic derecho en un commit:

- **✨ Explícame este commit**.
- **Crear una rama acá…**.
- **Cherry-pick**: traerlo a tu rama.
- **Revert**: deshacerlo con un commit nuevo.
- **Poner un tag…**.
- Copiar el hash o el mensaje.
- **Llevar «main» hasta este commit (reset)…**, conservando tus cambios o descartándolos. Te avisa antes de perder algo.

**Explícame.** Le pide al agente del proyecto que te explique, en el idioma de Zonda y en pocas líneas, qué hace un commit o una rama, qué archivos importan y qué conviene revisar:

![Explícame este commit](img/explicacion.png)

**Guardados aparte** (stash). **Guardar aparte los cambios…** saca tus cambios sin commitear y los deja en una lista, con un nombre, para retomarlos después. Clic en uno para ver sus cambios, **recuperarlo** (vuelve a tu carpeta y sale de la lista), **aplicarlo** (y dejarlo en la lista), crear una rama con él o borrarlo.

## Conflictos

Si una fusión choca (un merge, un pull, una tarea), Zonda lo muestra arriba de los Cambios: *Fusión a medias — elige qué queda*. Los archivos en conflicto llevan ⚠.

![Resolver un conflicto](img/conflicto.png)

Para cada archivo puedes:

- quedarte con **Todo lo de acá** (tu versión) o con **Todo lo que llega**;
- ir conflicto por conflicto, eligiendo **Lo de acá**, **Lo que llega** o **Ambos**;
- editarlo a mano y pulsar **Marcar resuelto**.

**✨ Que lo resuelva Claude** se lo pide al agente. Cuando no quedan conflictos, **Terminar la fusión** hace el commit. **Cancelar la fusión** deja todo como estaba antes.

## Vault

El Vault es tu carpeta de notas de Obsidian, para leer y editar sin salir de Zonda. Ábrelo con el segundo botón de arriba a la izquierda o con <kbd>Ctrl+Shift+M</kbd>. La primera vez te pide la carpeta.

![El Vault](img/vault.png)

Las notas se ven como en Obsidian:

- propiedades, tablas, tareas y callouts;
- enlaces `[[así]]`;
- etiquetas;
- consultas de **Dataview** (`TABLE`, `LIST`, `TASK`).

Abajo de cada nota están las que la enlazan.

**Atajos:**

- <kbd>Ctrl+E</kbd> pasa de leer a editar.
- <kbd>Ctrl+O</kbd> busca (también por `#etiqueta`).
- <kbd>Ctrl+N</kbd> crea una nota.
- <kbd>Alt+←</kbd> / <kbd>Alt+→</kbd> van atrás y adelante.
- Al editar, escribe `[[` para enlazar otra nota.
- Al editar, <kbd>Ctrl+clic</kbd> en un enlace lo abre, o <kbd>Alt+Enter</kbd> con el cursor encima.

**Renombrar o mover una nota** (menú ⋮) arregla los enlaces que apuntan a ella.

**✨** le pasa la nota, o lo que marcaste, a un agente abierto.

Con el botón de dos columnas, las notas quedan **al costado de las terminales**: lees la especificación mientras el agente trabaja.

![Las notas al costado](img/vault-costado.png)

## Notas adhesivas y recordatorios

Para lo que no te quieres olvidar: papelitos de colores en una columna, a la derecha de la ventana. Se abre y se cierra con el papelito amarillo de arriba a la izquierda o con <kbd>Ctrl+Shift+A</kbd>, y la próxima vez que abras Zonda estará como la dejaste.

![Las notas adhesivas, a la derecha](img/adhesivas.png)

Hay dos grupos, cada uno con su **+** para agregar una:

- **Las del proyecto** que estás viendo. En la lista, un papelito con un número marca qué proyectos tienen notas.
- **General**: se ven en todos los proyectos.

Escribe directamente en el papel: se guarda solo. <kbd>Esc</kbd> vuelve a la terminal. Al pie de cada nota:

| Botón | Qué hace |
|---|---|
| Campanita | Un recordatorio: en 30 minutos, en 1 hora, hoy a las 18:00, mañana a las 9:00, el lunes o el día y la hora que elijas. |
| Chinche | Pasa la nota del proyecto a General, o de General al proyecto que estás viendo. |
| Color | Amarillo, rosa, verde, celeste o lila. |
| Papelera | La borra. Durante unos segundos, abajo, puedes **deshacer**. |

**Cuando llega la hora**, Zonda te manda una notificación del sistema con una campanita y la ventana tiembla un momento, como el zumbido del viejo Messenger. Si la tenías minimizada o estabas en otra app, la campanita suena igual y el ícono de Zonda se mueve en el dock hasta que vuelves. La nota queda con un borde naranja y el botón de arriba dice cuántos recordatorios llegaron. Si es de otro proyecto, aparece primero, en «De otros proyectos», y un clic en su nombre te lleva ahí. Con la campanita eliges **Listo, ya está**, o lo dejas para más tarde.

El sonido y el zumbido se apagan, cada uno por su lado, en ☰ → **Ajustes** → Notas y recordatorios. Ahí mismo, **Probar en 5 s** te muestra cómo quedó, con tiempo para minimizar Zonda si quieres ver el ícono. La campanita usa el volumen de los sonidos del sistema y suena también con «No molestar», como una alarma: en ese modo no aparece el cartel del aviso, que queda en la lista, y el ícono no se mueve. Si apagaste los sonidos del sistema o sus animaciones, Zonda les hace caso.

> [!note] El ícono que se mueve
> Funciona con el dock de Ubuntu y con Dash to Dock. Otros escritorios pueden mostrarlo a su manera o no mostrarlo.

> [!info] Con Zonda cerrada no hay avisos
> Los recordatorios los da Zonda. Si llegó la hora y estaba cerrada, te avisa apenas la abres.

Si quitas un proyecto de Zonda, sus notas no se borran: pasan a verse en General, con el nombre del proyecto.

## Apariencia

Hay seis temas, cada uno en modo oscuro y claro. El tema se elige en ☰ → **Ajustes** → Apariencia, con una foto de cada uno, y se aplica al momento; el botón ☀ de arriba pasa de oscuro a claro y vuelve.

Los dos modernos son **Brisa** y **Rústico**.

![Brisa y Rústico, en oscuro y en claro](img/temas.png)
*Arriba, oscuro; abajo, claro. A la izquierda, Brisa; a la derecha, Rústico.*

Y cuatro retro:

- **Solaris**: el escritorio CDE de las estaciones Sun de los 90, gris azulado y con todo en relieve. Su terminal es crema, como la vieja dtterm. En oscuro es su variante nocturna.
- **Fósforo**: el monitor verde de las terminales VT100. Todo es verde y en letra de máquina, hasta los íconos de los archivos y los colores de git.
- **Ámbar**: lo mismo, con el naranja de los monitores ámbar.
- **Turbo**: el azul de los programas de DOS, con letras amarillas, marcos dobles y botones verdes.

En claro, Fósforo y Ámbar son papel de impresora, con tinta de su color, y Turbo toma el gris de sus cuadros de diálogo.

![Los temas retro](img/temas-retro.png)
*Arriba, Solaris y Fósforo; abajo, Ámbar y Turbo.*

Las terminales, el diff y las notas siguen el tema y el modo que elijas.

### Los proyectos arriba

Si prefieres la lista de proyectos en horizontal, como pestañas, elige en ☰ → **Ajustes** → Apariencia la forma **Arriba, con barra de íconos**. Se aplica al momento, en cualquier tema; si la apagas, vuelves a la lista de siempre, con el mismo orden y el mismo proyecto elegido.

![Los proyectos arriba, con la barra de íconos](img/proyectos-arriba.png)

- **Arriba**, los proyectos de la sesión abierta como pestañas, en el orden de la lista: la elegida, unida a lo de abajo y con una raya de su color. Cada una muestra su aviso en corto al lado del nombre (**te espera**, **permiso**), y entero en el tooltip, junto a la ruta; las tareas van al lado de su proyecto, con lo que cambiaron. Clic para ir a uno; clic derecho, su menú de siempre (en lugar de subir y bajar, dice a la izquierda y a la derecha). Si no entran, la rueda del mouse corre la tira. El **+** del final agrega un proyecto.
- **A la izquierda**, la barra del proyecto elegido, con íconos: Terminales y Cambios, la rama (con su nombre corto debajo; clic para cambiarla), un panel nuevo con su agente, una terminal, un comando y una tarea nueva. Con clic derecho, el agente y la terminal te dejan elegir si el panel sale al lado o abajo (y el agente, qué agente usa el proyecto). Al pie, abrir la carpeta, cerrar y quitar de la lista; en una tarea, fusionar y borrar.
- **Abajo de todo**, tu sesión, en un círculo con un aro: un clic abre el globo de siempre para cambiar de sesión, crear, editar o borrar. Si algo te espera en otra sesión, el círculo lleva un punto: verde si un agente terminó, naranja si alguno pide permiso (el tooltip dice dónde).

Pasa el mouse por un ícono para ver qué hace. El explorador, el Vault y las notas adhesivas quedan donde estaban.

## Ajustes

Todo lo que se configura está en ☰ → **Ajustes** (o <kbd>Ctrl+,</kbd>). Los cambios se aplican al momento, sin botón de aceptar: si eliges un tema, ves cambiar Zonda detrás de la ventana. El buscador de arriba encuentra un ajuste por su nombre o por lo que hace («zumbido», «imágenes»), y <kbd>Esc</kbd> la cierra.

![Ajustes](img/ajustes.png)

- **Apariencia.** El tema, con una foto de cada uno, y si lo quieres oscuro o claro. La forma de la lista de proyectos: a la izquierda, o arriba con la barra de íconos (ver [Los proyectos arriba](#los-proyectos-arriba)). **Ordenar de la A a la Z** los ordena una vez; después los sigues moviendo a mano.
- **Agentes.** El agente por defecto, con cuáles tienes instalados (y cómo instalar los que no). Tus [cuentas](#varias-cuentas). Y **Mostrar arriba el uso de tu plan**: la barrita de la sesión de Claude o de Codex, o «Hoy US$ …» si usas Claude con una clave de API (ver [La ventana](#la-ventana)). Debajo, **Avisar cuando queda poco de tu plan**. Y tus [pedidos guardados](#pedidos-guardados).
- **Terminales.**
    - **Guardar lo que muestra cada terminal.** Al volver a abrir, cada terminal muestra lo último que tenía. Se guarda solo para ti (nadie más en la PC puede leerlo), pero si por la pantalla pasó una clave o un token, queda guardado. Si prefieres que no, apágalo: también se borra lo que ya estaba guardado.
    - **Volver a correr los comandos de los paneles.** Los paneles de comando (como `npm run dev`) vuelven a correr solos al abrir Zonda o un proyecto. Si lo apagas, muestran el comando y esperan a que pulses Enter: así nada corre sin que lo veas, por ejemplo después de un `git pull` o al iniciar sesión.
    - Tus [comandos personalizados](#comandos-personalizados), cada uno con un interruptor para mostrarlo u ocultarlo.
- **Notas y recordatorios.** **Cargar las imágenes de internet**: como en Obsidian; si lo apagas, en lugar de cada imagen queda un enlace para verla, y así el autor de una nota no se entera de que la abriste. El **sonido** y el **zumbido** de las [notas adhesivas](#notas-adhesivas-y-recordatorios), y **Probar en 5 s** para ver uno de ejemplo.
- **General.** El idioma (español o inglés; cambia al reiniciar Zonda), abrir Zonda al iniciar sesión, la carpeta de tus datos y las actualizaciones.
- **Atajos de teclado.** Los mismos de la tabla de abajo.

## Atajos de teclado

También están en ☰ → **Atajos de teclado** (<kbd>Ctrl+?</kbd>), que abre Ajustes en esa sección.

| Atajo | Qué hace |
|---|---|
| <kbd>Ctrl+Shift+P</kbd> | Buscar: ir a un proyecto, un archivo, una nota o una acción |
| <kbd>Ctrl+Shift+G</kbd> | Buscar un texto en los archivos del proyecto |
| <kbd>Ctrl+Shift+J</kbd> | Tus agentes: quién terminó y quién pide permiso |
| <kbd>Ctrl+Shift+N</kbd> | Agregar un proyecto |
| <kbd>Ctrl+Shift+B</kbd> | Nueva tarea (rama + worktree) |
| <kbd>Ctrl+Shift+D</kbd> | Terminales / Cambios |
| <kbd>Enter</kbd> o doble clic en el diff | Comentar las líneas |
| <kbd>Ctrl+Shift+E</kbd> | Terminal al lado |
| <kbd>Ctrl+Shift+O</kbd> | Terminal abajo |
| <kbd>Ctrl+Shift+T</kbd> | Nueva terminal |
| <kbd>Ctrl+Shift+W</kbd> | Cerrar el panel |
| <kbd>Ctrl+Shift+R</kbd> | Reabrir el último panel cerrado |
| <kbd>Ctrl+Shift+X</kbd> | Maximizar / restaurar el panel |
| <kbd>Alt+flechas</kbd> | Pasar al panel de al lado |
| <kbd>Ctrl+Shift+F</kbd> | Buscar en la terminal |
| <kbd>Ctrl+Shift+C</kbd> / <kbd>V</kbd> | Copiar / pegar |
| Clic derecho en la terminal | Copiar, pegar y tus comandos personalizados |
| <kbd>Ctrl+Shift+L</kbd> | Mostrar / ocultar el explorador |
| <kbd>Ctrl+Shift+M</kbd> | Vault |
| <kbd>Ctrl+Shift+A</kbd> | Notas adhesivas y recordatorios |
| <kbd>Ctrl+Shift+S</kbd> | Pasar a la siguiente sesión |
| <kbd>Ctrl+RePág</kbd> / <kbd>AvPág</kbd> | Proyecto anterior / siguiente |
| <kbd>Ctrl+Shift+RePág</kbd> / <kbd>AvPág</kbd> | Subir / bajar el proyecto en la lista |
| <kbd>Alt+1</kbd> … <kbd>Alt+9</kbd> | Ir al elemento N de la lista |
| <kbd>Ctrl +</kbd> / <kbd>−</kbd> / <kbd>0</kbd> | Tamaño de letra |
| <kbd>Ctrl+clic</kbd> | Abrir un enlace |
| <kbd>Ctrl+,</kbd> | Ajustes |
| <kbd>F1</kbd> | Este manual |

## Dónde están tus datos

Todo queda en tu PC, en `~/.config/zonda/`, una carpeta que solo tú puedes abrir. ☰ → **Ajustes** → General → **Abrir** te lleva ahí.

| Archivo | Qué es |
|---|---|
| `proyectos.json` | Tus proyectos y tareas. |
| `comandos.json` | Tus comandos personalizados. |
| `pedidos.json` | Tus pedidos guardados para los agentes. |
| `adhesivas.json` | Tus notas adhesivas y sus recordatorios. |
| `cuentas.json` | Tus cuentas de Claude Code, Codex o Gemini, si tienes más de una (opcional). |
| `sesion.json` | Lo que tenías abierto: paneles, carpetas, conversaciones, tema, tus sesiones. |
| `sesiones/` | Las imágenes que elegiste para tus sesiones (una copia de cada una). |
| `idioma` | El idioma que elegiste en Ajustes, si no es el del sistema. |
| `novedades.json` | Qué versión abriste la última vez y qué novedades ya viste. |
| `scroll/` | Lo que había en pantalla en cada terminal (si no lo apagaste en ☰ → **Ajustes** → Terminales). |
| `eventos/` | Lo que reporta cada agente (trabajando, te espera, pide permiso). |
| `zonda.log` | El registro de errores. |

Las carpetas de las tareas van en `~/zonda-tareas/<proyecto>/<tarea>`.

Desde una terminal, el comando `zt` maneja los mismos proyectos que la ventana. `zt agregar` deja el proyecto en la sesión que tengas abierta, o en la que digas con `--sesion Trabajo`.

> [!info] Antes se llamaba Orquesta, y después Zonda Terminal
> Es la misma app, con los mismos datos. Si usabas Orquesta, la primera vez que abres Zonda se pasan solos tus proyectos, sesiones y conversaciones (desde `~/.config/orquesta`). Si Orquesta sigue abierta, Zonda te pide que la cierres primero.

## Actualizaciones

Zonda se fija sola si hay una versión nueva: al rato de abrirla y después cada 6 horas. Si la hay, aparece una barra arriba de la ventana que te pregunta si la instalas.

![El aviso de versión nueva](img/actualizacion.png)

- **Instalar** la baja y la instala. Se usa al reiniciar: la barra ofrece entonces **Reiniciar ahora**, que guarda todo, cierra Zonda y la vuelve a abrir como estaba. Los agentes retoman su conversación, pero lo que esté corriendo en una terminal se corta, así que primero te pregunta.
- **Ver qué cambió** abre en GitHub los cambios entre tu versión y la nueva.
- **×** la cierra hasta la próxima vez que abras Zonda.

Si la ventana no está a la vista, además llega un aviso del escritorio. Para buscar en el momento: ☰ → **Buscar actualizaciones**.

**Después de actualizar**, cuando Zonda se vuelve a abrir te muestra qué cambió desde la versión que tenías: lo nuevo, las mejoras y los arreglos, cada cosa en su grupo. Si te saltaste varias versiones, están todas. **Ver todas las versiones** muestra el historial entero, y lo vuelves a ver cuando quieras en ☰ → **Novedades**.

![Las novedades después de actualizar](img/novedades.png)

> [!info] Si la instalaste con un gestor de paquetes
> Con apt, AUR o dnf, la barra también te avisa, pero no la instala: te da el comando para copiar, y cuando lo corres te ofrece reiniciar. Te avisa recién cuando esa versión ya está en tu gestor. Le pregunta a él, y no a GitHub, qué versión tiene.

> [!info] Qué consulta
> Solo le pregunta a GitHub qué versiones hay (los tags del repositorio de Zonda). No manda nada tuyo ni necesita una cuenta.

### La Beta

**Zonda Beta** es la que recibe primero lo nuevo, antes de que salga como versión: lo último de `develop`, la rama donde se trabaja. Se instala al lado de la tuya sin tocarla, desde una copia del repositorio de Zonda en esa rama:

```bash
./instalar.sh --beta
```

- **Se distingue a la vista**: su ícono lleva la etiqueta **BETA** y su ventana dice «Zonda Beta». En el menú de aplicaciones está aparte, y se abre también con el comando `zonda-beta`.
- **Tiene todo lo suyo aparte**: sus proyectos y su sesión en `~/.config/zonda-beta/`, sus tareas en `~/zonda-tareas-beta/`. Puedes tener las dos abiertas a la vez.
- **La primera vez te ofrece traer tus proyectos** de la estable. Vienen sin sus tareas (esas carpetas son de la estable), y su agente empieza una conversación nueva: la de siempre puede estar abierta en la estable, y dos agentes en la misma conversación la mezclan.
- **Se actualiza sola**: cada hora se fija si hay commits nuevos en `develop` y te avisa con la misma barra. **Ver qué cambió** muestra en GitHub los commits que no tienes. Al reiniciar, el cartel de novedades te cuenta lo que llegó de `develop` y todavía no viste.

En ☰ → **Acerca de** se ve de qué commit salió la Beta que tienes.

## Acerca de y problemas

☰ → **Acerca de Zonda** muestra la versión. **Copiar información** copia además la de lo que usa (Python, GTK, la terminal, WebKitGTK, git y los agentes que tienes instalados) y dónde están tus datos: es lo que sirve pegar si reportas un problema. Zonda es gratis; si te sirve, ahí mismo puedes invitarle un cafecito a quien la hace.

![Acerca de Zonda](img/acerca.png)

**Si algo no anda:**

1. Pulsa **Copiar información** en «Acerca de»: copia todas las versiones.
2. Mira el final del **registro** (`~/.config/zonda/zonda.log`): ahí quedan los errores que no cortan la app.
3. Si un agente no aparece, revisa que su comando (`claude`, `codex` o `gemini`) ande en una terminal.

| Problema | Qué hacer |
|---|---|
| Las notas se ven sin formato | Falta WebKitGTK: `sudo apt install gir1.2-webkit2-4.1`. |
| El código del visor se ve sin colores | Falta Pygments: `sudo apt install python3-pygments`. |
| Git pide usuario o contraseña | Haz un pull o un push una vez en una terminal: queda guardado para las próximas. |
