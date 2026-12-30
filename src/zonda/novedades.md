# Novedades de Zonda

<!--
Lo que ves al abrir Zonda después de actualizarla, y en ☰ → Novedades.

- Cada cambio que se nota lleva acá su línea, escrita para quien usa Zonda: qué puede hacer ahora, qué se arregló.
  Va en «## Sin publicar», que es lo que muestra la Beta.
- Cada línea nueva va también en novedades.en.md, en inglés, en el mismo lugar (una prueba falla si falta).
- Al publicar una versión, «## Sin publicar» (allá, «## Unreleased») pasa a ser «## X.Y.Z · AAAA-MM-DD» (una prueba falla si la versión
  de __init__.py no tiene su sección).
- Grupos: «### Nuevo», «### Mejoras», «### Arreglos», «### Seguridad». `código` y **negrita** se ven como tales.
-->

## 0.23.1 · 2026-12-30

### Nuevo

- **Instalar en Fedora** con dnf: agregas el repo de Zonda una vez y después se instala y se actualiza con el resto del sistema. Los pasos están en la web.

### Seguridad

- El buscador (`Ctrl+Shift+P`) ya no muestra las notas del Vault que son enlaces a un archivo de afuera, y Zonda no las abre. Con un vault ajeno, una de esas podía mostrarte un archivo tuyo, como una clave, como si fuera una nota.

## 0.23.0 · 2026-12-30

### Nuevo

- **Zonda en inglés**: en ☰ → **Ajustes** → General eliges español o inglés. Al principio usa el idioma de tu sistema: si no está en español, abre en inglés. El manual, estas novedades, el instalador y el comando `zt` también están en inglés.
- **Instalar con apt** en Ubuntu, Debian y Mint: agregas el repo de Zonda una vez y después se instala y se actualiza con el resto del sistema. Los pasos están en la web.

## 0.22.0 · 2026-12-29

### Nuevo

- **Un buscador para ir a cualquier parte**: `Ctrl+Shift+P` (en Mac, `⌘P`) encuentra proyectos y tareas de todas las sesiones, archivos del proyecto, notas del Vault y acciones de Zonda. Con `app.py:120` abres el archivo en esa línea.
- **Buscar un texto en todo el proyecto**: `Ctrl+Shift+G` (en Mac, `⇧⌘F`) busca en todos los archivos menos los que git ignora, y abre el resultado en su línea.
- **Todos tus agentes en un lugar**: la campana de arriba (`Ctrl+Shift+J`; en Mac, `⇧⌘J`) muestra quién terminó, quién pide permiso y hace cuánto, de todas las sesiones. Un clic te lleva a su panel.
- **OpenCode**, el cuarto agente: trabaja con el modelo que elijas, de muchos proveedores o en tu PC. Elígelo en la flecha junto al botón del agente. Zonda sabe si trabaja, terminó o te pide permiso, y al reabrir retoma su conversación.
- **Pedidos guardados**: lo que les pides seguido a tus agentes («revisa mis cambios», «escribe pruebas»), con clic derecho en un panel → **Pedidos al agente**. Se editan y ordenan en ☰ → Ajustes → Agentes.
- **El pull request de una tarea**: el botón **Pull request** propone título y descripción a partir de tus commits, sube la rama y abre GitHub o GitLab con todo cargado. No se crea hasta que lo envías ahí.

### Mejoras

- La vista Cambios abre al instante y gasta mucho menos mientras está a la vista, sobre todo en repos grandes.
- En Linux, si abriste Codex escribiendo `codex` en una terminal, al reabrir Zonda retoma justo esa conversación, cuando Codex deja saber cuál es. Si no (desde la 0.180 suele no decirlo), la última de la carpeta, como hasta ahora.

### Arreglos

- Si reabrías Zonda después de mandarle un solo mensaje a Codex, su panel podía empezar de cero en vez de retomar la conversación. También se le iba el anillo del contexto.
- En Mac, la letra ya no se ve borrosa al pasar Zonda de un monitor común a una pantalla Retina. Antes seguía así hasta cambiarle el tamaño.

## 0.21.0 · 2026-12-28

### Nuevo

- **El uso de tu plan de Codex**: si usas Codex con un plan de ChatGPT (Plus, Pro…), la barrita de arriba también muestra cuánto llevas de la sesión de 5 horas y de la semana, con cuándo se reinicia, como `/status`. Arriba se ve la del agente del proyecto elegido.
- **Un descanso**: si llevas horas con el código, toca el ícono en «Acerca de Zonda». Hay algo para despejarte un rato.
- **Seguir los enlaces al editar una nota**: en el Vault, `Ctrl+clic` en un `[[enlace]]` lo abre sin salir del editor (en Mac, `⌘ + clic`), o `Alt+Enter` con el cursor encima. Atrás vuelve a donde estabas.
- **Un aviso cuando queda poco de tu plan**: al llegar al 80 % y al 95 % de la sesión o de la semana, en Claude o en Codex, con cuándo se reinicia. Se apaga en ☰ → Ajustes → Agentes.
- **Reabrir el panel que cerraste**: `Ctrl+Shift+R` (en Mac, `⇧⌘T`) vuelve a abrir el último panel cerrado, en su lugar: una terminal con lo que mostraba, un agente con su conversación. También está en el menú ⋮ y en el clic derecho.
- **Invítame un cafecito**: Zonda es gratis. Si te sirve y quieres apoyarla, en «Acerca de Zonda» está el enlace.

### Mejoras

- En Linux, al tocar el aviso de un proyecto (un agente terminó o pide permiso), Zonda viene al frente en ese proyecto, aunque esté en otra sesión.
- En Mac, los avisos salen con el nombre y el ícono de Zonda, y al tocar uno vas al proyecto que te avisó. La primera vez, Zonda te explica cómo darle permiso; después se cambia en ☰ → Ajustes → General.
- `Shift+Enter` en un agente baja de línea sin enviar, en su panel o si lo abriste a mano en una terminal. Antes enviaba, igual que `Enter`.
- Al abrir Zonda arranca primero el proyecto que tenías elegido, y si pasas a otro, ese. Antes iban en el orden de la lista, y con muchos proyectos el tuyo podía tardar varios segundos.

### Arreglos

- En Mac, si abres Zonda y ya estaba abierta, viene al frente esa. Antes se abrían dos con los mismos proyectos, y una pisaba lo que guardaba la otra.
- En Mac, los botones de cerrar, minimizar y maximizar están a la izquierda.
- En Mac, el scroll con el trackpad en la terminal, en los agentes y en la tira de proyectos sigue a los dedos. Antes un gesto corto corría cientos de líneas.
- En Mac, la carpeta de notas del Vault y la imagen de una sesión se eligen con el diálogo del Finder, igual que la carpeta de un proyecto.
- Al elegir la carpeta de una cuenta se empieza en tu carpeta personal y se ven las ocultas, como `~/.claude-personal`.
- Si abres un agente escribiendo `claude` (o `codex`, `gemini`) en una terminal, al reabrir Zonda (también si apagaste la PC con ella abierta) ese panel retoma la conversación, con el modelo y los límites con que lo abriste, como `--permission-mode plan`. Cuando sales del agente, vuelve a ser una terminal. Antes quedaba una terminal vacía, con lo último que se veía.
- Las cuentas que agregas o quitas en Ajustes se ven en la barrita del plan en el momento. Antes, una que quitabas se seguía mostrando y consultando hasta reiniciar Zonda.
- Una terminal en una carpeta con caracteres raros en el nombre (de un disco viejo, por ejemplo) ya no impide guardar la sesión ni cerrar Zonda.
- En el editor de notas, la lista que sale al escribir `[[` se cierra si haces clic en otra parte.
- En Mac, Zonda conserva su nombre y su ícono en el Dock después de actualizarse. Antes volvía como «Python» y la app se quedaba sin ícono.
- 🎅 En Mac, el gorrito de las fiestas también se ve en el Dock mientras Zonda está abierta.
- 🎅 Al instalar una actualización, el gorrito de las fiestas sigue en el menú y en el dock. Antes se iba hasta que reabrías Zonda.
- En el editor de notas, `Alt+Enter` sobre un enlace que no se abre (un `javascript:`) avisa que no lo abre. Antes metía un Enter en medio del enlace y lo partía en dos.
- En Mac, arriba se ve cuánto llevas de tu plan de Claude, como en Linux. Antes aparecía «Hoy US$», como si usaras una clave de API.
- Al editar notas, volver a una nota larga te deja donde estabas. A veces, con la PC ocupada, quedaba en otra parte.
- En Cambios, un archivo que recién marcabas o que recién aparecía ya no vuelve atrás por unos segundos.

### Seguridad

- Un enlace `orq:` escrito en una nota ya no hace nada. Esos los arma Zonda (las casillas de las tareas): uno escrito a mano en una nota de otro podía tildar tareas de otra nota con un clic.
- Una nota con miles de espacios adentro de un enlace ya no congela la ventana al leerla.
- Tu login de Claude, que Zonda usa para preguntar cuánto llevas del plan, no se le manda a otro sitio si la respuesta redirige.

## 0.20.0 · 2026-12-22

### Nuevo

- **Ajustes**: ☰ → Ajustes (o `Ctrl+,`) junta en una ventana todo lo que se configura, con un buscador. El tema se elige con una foto de cada uno y se aplica al momento; también el modo claro u oscuro, la forma de la lista de proyectos, el agente por defecto, las terminales, los recordatorios y los atajos. El menú ☰ quedó corto.
- **Tus cuentas, sin escribir `cuentas.json`**: en Ajustes → Agentes las agregas, les cambias el nombre o la carpeta y las quitas.
- **Los proyectos arriba**, si lo prefieres: en ☰ → Ajustes → Apariencia, «Arriba, con barra de íconos» pone tus proyectos
  en una tira arriba, como pestañas (la elegida, con una raya de su color, y cada una con su aviso al lado del nombre), y
  los botones del proyecto y tu sesión en una barra de íconos a la izquierda (con un punto si algo te espera en otra
  sesión). Se aplica al momento, y se vuelve a la lista de siempre igual de fácil.
- **Zonda en Mac, en prueba**: con los atajos de iTerm (`⌘T` abre una terminal, `⌘D` divide, `⌘W` cierra) y su lugar en Aplicaciones. Cómo instalarla y qué falta está en `MAC.md`, en el repositorio.
- En Mac, `⌘K` limpia la terminal, `⌘←` y `⌘→` van al principio y al final de la línea, y `⌘Borrar` borra hasta el principio. Las combinaciones con ⌘ que Zonda no usa ya no le mandan nada a la terminal.

### Arreglos

- En Mac, los acentos, la ñ y los signos que se hacen con Option se escriben en la terminal, y Option con las flechas salta de palabra en palabra. Si usas Option como Meta en emacs o en el shell, se prende en Ajustes → Terminales.
- En Claude, lo que marcas con el mouse ya se puede copiar: **Copiar** del clic derecho y `Ctrl+Shift+C` ya no quedan apagados. Anda en su panel y también si lo abriste escribiendo `claude` en una terminal.
- En el tema Brisa, lo que no se puede elegir en un menú se ve apagado (antes se veía igual que lo demás).
- Si el archivo de tus proyectos tiene un error (editado a mano, o cortado al guardarse), Zonda abre igual con los que se
  pueden leer, te avisa y guarda una copia como estaba. Si se rompe con Zonda abierta, ya no desaparecen los
  proyectos cerrados ni lo que tenían guardado.
- Abrir una tubería (FIFO) desde el explorador ya no cuelga Zonda: el visor dice que no es un archivo común.
- A mitad de una fusión, las casillas de Cambios ya no la arruinan: marcar un archivo que choca pregunta si todavía
  tiene `<<<<<<<`, «todos» no marca los que chocan, y desmarcar todos ya no deshace la fusión.
- Un conflicto en un archivo con ñ, tildes o espacios en el nombre se muestra con ⚠ y se puede resolver (antes no
  dejaba terminar la fusión).
- En un repo recién creado, Cambios muestra los archivos nuevos y puedes hacer el primer commit (antes mostraba un
  error de git). «Nueva tarea» ahí te explica que primero hace falta ese commit.
- Una tarea creada con HEAD separado sale de una rama, y una vieja que quedó con base «HEAD» ya no se fusiona en un
  commit suelto: antes, al fusionarla y borrarla, el trabajo quedaba fuera de toda rama.
- Una nota hecha para trabar Zonda ya no la traba (ni al volver a abrirla): muchos `**` sin cerrar, citas `>` una
  dentro de otra, miles de notas incrustadas o una expresión regular de Dataview como `(a+)+`. Las expresiones que
  pueden tardar para siempre no se corren y la consulta dice por qué.
- Renombrar una nota cambiando solo mayúsculas (`ideas` → `Ideas`) ya no pisa otra nota que se llame así.
- Escribir `zonda` (o `zonda-beta`) en una terminal de Zonda ya no abre otra Zonda aparte sobre los mismos proyectos:
  trae al frente la que ya está, y la Beta usa sus propios datos.
- Un proyecto o una tarea ya no se puede llamar «..», «.algo» o «-algo» (una tarea de un proyecto «..» quedaba fuera
  de la carpeta de tareas), ni tener más de 64 caracteres. Lo mismo con `zt agregar`.
- Una nota adhesiva vacía ya se puede borrar (antes «Borrar la nota» no hacía nada).
- Al borrar una tarea cuya rama base ya no existe, «Borrar también la rama» ya no viene marcada: Zonda cuenta los
  commits que no están en ninguna otra rama y te avisa (antes los daba por fusionados y se podían perder).
- Lo que cambias a mano en el archivo de proyectos con Zonda abierta (`zt editar`) ya no se pierde: un proyecto
  cerrado toma el cambio al momento, y si estaba abierto Zonda te avisa y guarda una copia del archivo como lo
  dejaste. Un `zt agregar` justo antes de que Zonda guarde tampoco se pierde.
- Un `comandos.json` con un error ya no se reemplaza por una lista vacía: queda como está, con una copia al lado,
  hasta que lo arregles.
- Un error al guardar la sesión ya no apaga el guardado automático hasta reiniciar Zonda.
- Zonda ya no estropea los archivos que no están en UTF-8 (Latin-1, por ejemplo): una nota así se lee pero no se edita
  ni se tilda acá, y un conflicto en un archivo así se resuelve con tu editor. Antes se guardaban con � en lugar de
  los caracteres que no entendía.
- Un archivo cuyo nombre no es UTF-8 ya no rompe el explorador ni Cambios: se ve con �.
- En una ventana angosta, lo que no entra en la barra del proyecto pasa a un botón de tres puntitos, siempre a la
  vista en el borde derecho. Antes la barra se cortaba y Carpeta, Cerrar o Quitar no se podían usar.
- En las notas, una imagen o un enlace escritos en HTML con una dirección de internet (`<img src="https://…">`) ya no
  salen rotos, y los videos y audios del vault que incrustas (`![[clase.mp4]]`) se reproducen.
- En los temas retro, «Sesión 34 %» y los íconos de la barra de título van del color de la barra: en Turbo claro eran
  negros sobre azul y casi no se leían.
- Un aviso del escritorio con un mensaje larguísimo de un agente se recorta a 200 caracteres: antes tapaba media
  pantalla.
- «Acerca de» ya no muestra caracteres raros en la versión de un agente, y no corre cada agente cada vez que lo abres.
- El visor dice «No tienes permiso para leerlo» en vez de «Ya no está», y un archivo en Latin-1 (uno viejo de Windows)
  se ve con sus tildes, con «Latin-1» abajo.
- En una sesión sin proyectos, el explorador ya no muestra la carpeta del proyecto anterior.
- Con Ctrl+AvPág, Ctrl+RePág o Alt+número, la lista de proyectos se desplaza hasta el que eliges (antes quedaba
  elegido uno que no se veía).
- Buscar en una terminal ya no aplasta a las de al lado: en un panel angosto, la barra de búsqueda se recorta (Enter
  igual busca) y la × queda a la vista.
- Buscar en una terminal que quedó detrás de otra maximizada ya no cierra Zonda de golpe: la búsqueda maximiza la
  terminal donde buscas.
- Si cierras una por una todas las terminales de un proyecto, el cartel ya no promete que vuelve todo como lo dejaste:
  dice que arranca como la primera vez.
- La terminal que tenías maximizada vuelve maximizada al reabrir Zonda (y al volver a abrir el proyecto).
- Cerrar una terminal (o Zonda) también cierra un programa que no se dejaba cerrar, como un agente colgado: a los 3
  segundos se lo corta. Antes quedaba corriendo sin terminal.
- Si abriste Zonda desde una terminal, Push, Pull y Fusionar ya no se quedan esperando la clave de ssh en esa terminal
  (que no ves): usan tu programa de claves, o avisan. Si es la primera vez que te conectas a un servidor, el aviso
  dice qué hacer.
- En Cambios, cuando el agente escribe y la lista se refresca, el diff que estabas leyendo se queda donde estaba
  (antes volvía arriba). Y en un repo grande, el refresco ya no traba la ventana.
- Fusionar una tarea ya no congela la ventana mientras git trabaja (por ejemplo, con un hook que corre las pruebas).

### Seguridad

- Una rama con un nombre que parece una opción de git (`--detach`, `--orphan=x`, que puede traer un repo ajeno) ya no
  se lee como opción: Zonda no cambia a ella y te avisa, y borrarla o fusionarla actúa sobre esa rama.
- Una nota ajena ya no puede tapar tu nota con un enlace invisible: el HTML escrito en una nota no puede salirse de
  sus atributos, y de un `style` solo quedan colores, letra, bordes y tamaños (nada de `position`, `transform` ni
  márgenes negativos).
- Una consulta de Dataview ya no puede mandar a internet lo que lee de tus otras notas (en la dirección de una
  imagen): lo que arma una consulta no carga imágenes de internet; las que están escritas en tus notas se ven como
  siempre.
- Un `.md` que es un enlace a un archivo de afuera del vault ya no se lee como nota.
- Los archivos de datos de Zonda (proyectos, sesión, cuentas, notas adhesivas, avisos de los agentes, registro) quedan
  solo para ti (0600). Antes la carpeta era privada, pero los archivos de adentro no.
- «Abrir con su programa» (en el explorador y en Cambios) pregunta antes de abrir un archivo que puede ejecutar algo,
  como un lanzador .desktop o un script, igual que los enlaces de las notas. Los PDF, las imágenes y los documentos se
  abren directo.

## 0.19.0 · 2026-12-18

### Nuevo

- **Varias cuentas de Codex y de Gemini**, como ya había de Claude: cada proyecto puede usar la suya (la del trabajo,
  la personal). Se agregan en `cuentas.json` con `"agente": "codex"` o `"gemini"`; el manual explica cómo.

### Arreglos

- El menú del **clic derecho** en una nota adhesiva salía con letras oscuras sobre fondo oscuro: ahora se lee como
  los demás.

## 0.18.0 · 2026-12-17

### Nuevo

- **Notas adhesivas.** El papelito amarillo de arriba (o `Ctrl+Shift+A`) abre una columna con tus notas, a la derecha:
  las del proyecto que estás viendo y las generales, en cinco colores. Se escriben ahí mismo y se guardan solas.
- **Recordatorios.** Con la campanita, la nota te avisa en un rato, mañana a las 9:00 o el día y la hora que elijas. Si
  Zonda estaba cerrada, te avisa al abrirla.
- **Sonido y zumbido** en los recordatorios: suena una campanita y la ventana tiembla, como los zumbidos de los chats de
  antes. Si estás en otra app, se mueve el ícono de Zonda en el dock hasta que vuelves. Se prueban y se apagan, cada
  uno por su lado, en ☰ → **Opciones**. Suena aunque tengas el sistema en «No molestar».

### Mejoras

- La app ahora se llama **Zonda**, a secas: hace rato que es más que una terminal. Tus datos, los comandos y las
  actualizaciones siguen igual.

### Arreglos

- El panel de **Archivos** se abría solo al iniciar Zonda: ahora queda abierto o cerrado, como lo dejaste.

## 0.17.1 · 2026-12-16

### Mejoras

- Al arrastrar un proyecto, una línea marca dónde va a caer y la lista se desplaza sola cuando llegas a un borde. Si lo
  sueltas debajo del último, queda al final.

### Arreglos

- El **clic derecho** sobre un proyecto no hacía nada: ahora abre su menú, con **Mover a la sesión**, el color, subir,
  bajar, abrir, cerrar y quitar.
- **Arrastrar** un proyecto o una tarea para cambiarlo de lugar tampoco respondía: ya anda.

## 0.17.0 · 2026-12-16

### Nuevo

- 🎅 Por las fiestas, el ícono de Zonda lleva un gorrito. Se pone solo el 8 de diciembre y el 7 de enero vuelve el de
  siempre.

## 0.16.0 · 2026-12-14

### Mejoras

- Las ramas, lo guardado aparte y el historial pasaron del explorador a **Cambios**, en una columna a la derecha.
  **Historial**, arriba del diff, la oculta o la muestra. El explorador queda solo con los archivos.
- El historial se dibuja con líneas continuas: cada rama en su color, bajando por su carril hasta el commit del que
  salió, y un anillo donde estás.
- El botón de **Cambios** tiene un ícono de ramas, en lugar del lápiz que parecía de notas.

### Arreglos

- La hora en que se reinicia tu plan de Claude queda redondeada como en `/usage`: «a las 20:00», no «a las 19:59».
  Lo que falta, también: «1 día y 8 h», no «1 día y 7 h» cuando faltan 7 h 59 min.

## 0.15.0 · 2026-12-11

### Nuevo

- **Sesiones**: grupos de proyectos con nombre (Trabajo, Personal…). Abajo a la izquierda está la sesión abierta, con
  su círculo de color o una imagen: un clic y pasas a otra, creas una nueva o la editas.
- Arriba, **cuánto llevas de tu plan de Claude**, como `/usage`: el porcentaje de la sesión de 5 horas y, con un clic,
  la semana y Opus, con cuándo se reinicia cada uno. Si usas una clave de API, sigue la cifra de hoy en dólares.
- Después de actualizar, este cartel con lo que cambió. Lo vuelves a ver cuando quieras en ☰ → Novedades.
- **Zonda Terminal Beta**: una segunda Zonda con lo último en desarrollo, para probarlo antes de que se publique.
  Convive con la estable sin tocarla.

### Arreglos

- Borrar una sesión que tiene proyectos ya no los pasa a otra sin preguntar: eliges si se quitan o se pasan a otra
  sesión.

## 0.14.4 · 2026-12-11

### Nuevo

- El instalador revisa lo que Zonda necesita del sistema (GTK, VTE, git…) y te ofrece instalar lo que falte.

### Mejoras

- Con el botón compacto del agente también se ve qué cuenta de Claude usa el proyecto.

### Arreglos

- El botón «Comando» lleva el ícono de correr, no un engranaje.

## 0.14.3 · 2026-12-10

### Arreglos

- Si no se pueden ver los procesos de un panel, igual se cierra, y Zonda también.
- Saber si el agente sigue corriendo ya no falla cuando no se pueden ver los procesos.
- Buscar con Ctrl+Shift+F en un proyecto sin paneles ya no da error.

## 0.14.2 · 2026-12-10

### Arreglos

- Los íconos del árbol de archivos faltaban en la versión instalada.

## 0.14.1 · 2026-12-10

### Mejoras

- Los íconos del árbol de archivos vienen con Zonda: no dependen de lo que tengas instalado.

## 0.14.0 · 2026-12-10

### Nuevo

- Cada proyecto puede usar su propia cuenta de Claude Code, por ejemplo la del trabajo y la personal.

## 0.13.1 · 2026-12-10

### Arreglos

- Los avisos del escritorio ya no desaparecen: Zonda los manda por su propia conexión.
- Al cerrar un panel, git no se olvida de tus claves.

## 0.13.0 · 2026-12-10

### Nuevo

- Los archivos del explorador se abren dentro de Zonda.

### Mejoras

- Los avisos del escritorio se juntan bajo Zonda, uno por proyecto.

### Arreglos

- La búsqueda de un panel, cerrada, ya no ocupa lugar.

## 0.12.0 · 2026-12-10

### Nuevo

- Arriba, lo que llevas hoy en Claude Code a precio de la API.
- Un anillo junto a la lupa muestra cuánto contexto lleva usado el agente.

## 0.11.0 · 2026-12-10

### Nuevo

- ☰ → Opciones: eliges qué se guarda, qué se vuelve a correr y qué se carga solo.

### Arreglos

- El acceso del menú y el arranque al iniciar sesión andan aunque la ruta tenga espacios.

## 0.10.0 · 2026-12-10

### Nuevo

- Zonda avisa cuando hay una versión nueva y la instala con un clic.

### Seguridad

- Una nota no puede ejecutar código ni leer tus archivos.
- Guardar un archivo no sigue un enlace simbólico ajeno.
- Los pedidos de una sola vez al agente corren fuera del repo.

## 0.9.0 · 2026-12-09

### Nuevo

- Cuatro temas retro: Solaris, Fósforo, Ámbar y Turbo.

### Arreglos

- El editor de notas tenía el fondo negro en Rústico claro.

## 0.8.1 · 2026-12-09

### Mejoras

- El ícono en la portada del manual.

## 0.8.0 · 2026-12-09

### Nuevo

- Comandos personalizados, como los de Terminator.

### Mejoras

- «Acerca de» muestra solo el nombre y la versión.

## 0.7.0 · 2026-12-09

### Nuevo

- Orquesta pasa a llamarse **Zonda Terminal**, con su ícono.

## 0.6.0 · 2026-12-09

### Mejoras

- El manual de uso se abre en PDF.

## 0.5.0 · 2026-12-09

### Nuevo

- La primera versión publicada: tus proyectos con sus terminales y su agente (Claude Code, Codex o Gemini CLI), tareas
  en worktrees, git, las notas de Obsidian, temas claros y oscuros, y el manual.
