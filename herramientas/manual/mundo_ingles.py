"""El mundo de Ana en inglés, para las capturas del manual en inglés (ZONDA_IDIOMA=en): sus proyectos, sus commits, su
código, sus notas y lo que le contesta su agente de demo. En español, todo queda como está escrito."""

import os
import re

INGLES = os.environ.get("ZONDA_IDIOMA") == "en"

# Se cambia primero lo más largo, y solo palabras enteras
MUNDO = {
    "Ana Prueba": "Ana Example",
    "ana@ejemplo.test": "ana@example.test",
    # proyectos, ramas y sesiones
    "tienda-web": "shop-web",
    "tienda-api": "shop-api",
    "app-movil": "mobile-app",
    "fix/precio-envio": "fix/shipping-price",
    "pago-con-qr": "qr-payment",
    "Trabajo": "Work",
    "tienda": "shop",
    "Tienda": "Shop",
    "Tienda web": "Web shop",
    "La tienda online: catálogo, carrito y pagos.": "The online shop: catalog, cart and payments.",
    # commits
    "proyecto inicial": "initial project",
    "feat(carrito)": "feat(cart)",
    "fix(carrito)": "fix(cart)",
    "carrito con total y envío": "cart with total and shipping",
    "cliente con reintentos": "client with retries",
    "envío gratis desde $50.000": "free shipping from $50,000",
    "envío fijo de $2.900": "flat $2,900 shipping",
    "botón «Entrar con Google»": "“Sign in with Google” button",
    "Entrar con Google": "Sign in with Google",
    "cómo correr la tienda": "how to run the shop",
    "probar timeout de 30 s": "try a 30 s timeout",
    "feat(pedidos)": "feat(orders)",
    "estado del pedido": "order status",
    "cupones de descuento": "discount coupons",
    "entrar con Google": "sign in with Google",
    "el login con una cuenta nueva": "signing in with a new account",
    "cómo probarlo": "how to try it",
    # el código
    "Carrito": "Cart",
    "carrito": "cart",
    "Producto": "Product",
    "productos": "products",
    "test_productos": "test_products",
    "Cupon": "Coupon",
    "cupon": "coupon",
    "Código de descuento": "Discount code",
    "precio": "price",
    "cantidad": "quantity",
    "suma": "sum",
    "envio": "shipping",
    "Envío": "Shipping",
    "descuento": "discount",
    "cliente": "client",
    "pedir": "request",
    "pedidos": "orders",
    "pedido": "order",
    "Pedidos": "Orders",
    "estado": "status",
    "nuevo": "new",
    "crear": "create",
    "listar": "list_all",
    "test_listar": "test_list_all",
    # los comandos de Terminator
    "oficina": "office",
    "deploy/reiniciar": "deploy/restart",
    "git/ramas borradas": "git/deleted branches",
    "node/instalar": "node/install",
    # lo que se escribe en las escenas
    "Claude quiere correr: npm install": "Claude wants to run: npm install",
    "Agrega el pago con QR en el checkout, con su prueba.": "Add QR payment to the checkout, with its test.",
    "El 10 % tendría que salir de la configuración, no estar fijo.": "The 10% should come from the settings, not be hard-coded.",
    "para la foto": "for the picture",
    "Renovar el dominio\nPedir la VPN nueva": "Renew the domain\nAsk for the new VPN",
    "Cupones: probar con uno vencido antes de subir": "Coupons: try an expired one before pushing",
    "Avisarle a Marta que ya está el pago con QR": "Tell Marta that QR payment is ready",
    # el agente de demo
    "Claude Code de demo": "demo Claude Code",
    "Actualiza las dependencias": "Update the dependencies",
    "Reviso package.json": "Checking package.json",
    "Hay 3 paquetes con versión nueva": "3 packages have a new version",
    "¿Puedo correr este comando?": "Can I run this command?",
    "1. Sí": "1. Yes",
    "2. Sí, y no volver a preguntar": "2. Yes, and don't ask again",
    "Arma la pantalla de pedidos": "Build the orders screen",
    "Leo": "Reading",
    "Escribo Pedidos.tsx…": "Writing Orders.tsx…",
    "Agrega el estado del pedido": "Add the order status",
    "Edito": "Editing",
    "Corro las pruebas": "Running the tests",
    "pasan": "pass",
    "Listo: cada pedido nuevo arranca": "Done: every new order starts",
    "con estado «nuevo».": "with the status “new”.",
    "Agrega validación al login": "Add validation to the login",
    "Valido el email y la contraseña": "Validating the email and password",
    "Listo: el formulario avisa si el email": "Done: the form says so if the email",
    "no es válido o si la contraseña tiene": "isn't valid or if the password has",
    "menos de 8 caracteres.": "fewer than 8 characters.",
    "valida el email y la contraseña antes de enviar": "validate the email and password before sending",
    "## Qué hace": "## What it does",
    "Agrega el **inicio de sesión con Google** a la tienda: un botón nuevo en la pantalla de login y el flujo para volver "
    "a la página donde estabas.": "Adds **signing in with Google** to the shop: a new button on the login screen and the "
    "flow to go back to the page you were on.",
    "## Cambios importantes": "## Main changes",
    "el botón «Entrar con Google» y el manejo del error si la ventana se cierra.": "the “Sign in with Google” button and "
    "what happens if the window is closed.",
    "guarda el token y lo manda en cada pedido.": "saves the token and sends it with each request.",
    "la ruta `/login/callback`.": "the `/login/callback` route.",
    "## Para revisar": "## Worth reviewing",
    "Si el token vence, hoy el usuario queda en un error: convendría volver al login.": "If the token expires, the user is "
    "left on an error: going back to the login would be better.",
    "No hay pruebas para `/login/callback`.": "There are no tests for `/login/callback`.",
}
# Las notas: aparte, porque ahí «proyectos» es una carpeta del vault, y en los datos de Zonda, una clave
NOTAS = {
    "proyectos": "projects",
    "proyecto": "project",
    "alfa": "alpha",
    "Alfa": "Alpha",
    "Inicio": "Start",
    "Diario": "Journal",
    "diaria": "daily",
    "Lista": "List",
    "Nota que falta": "Missing note",
    "historias": "stories",
    "FE-23-reportes": "FE-23-reports",
    "adjuntos": "attachments",
    "panel": "board",
    "deuda-tecnica": "tech-debt",
    "Deuda técnica": "Technical debt",
    "prioridad": "priority",
    "Prioridad": "Priority",
    "estado": "status",
    "Estado": "Status",
    "depende-de": "depends-on",
    "Depende de": "Depends on",
    "alta": "high",
    "media": "medium",
    "pendiente": "pending",
    "resuelta": "solved",
    "Pendientes": "To do",
    "Notas que me nombran": "Notes that mention me",
    "Log con API key": "API key in the log",
    "sacar la key del log": "remove the key from the log",
    "avisar al equipo": "tell the team",
    "Timeout corto": "Short timeout",
    "subir el timeout": "raise the timeout",
    "Ver": "See",
    "Plan alfa": "Alpha plan",
    "Vuelve a": "Back to",
    "y a": "and to",
    "la portada": "the front page",
    "Objetivo": "Goal",
    "Lograr que **todo** ande.": "Get **everything** working.",
    "Otra cosa": "Something else",
    "No se incrusta.": "Not embedded.",
    "Plan beta": "Beta plan",
    "Otro plan con el mismo nombre.": "Another plan with the same name.",
    "equipo/backend": "team/backend",
    "activo": "active",
    "responsable": "owner",
    "creado": "created",
    "fecha": "date",
    "Fecha": "Date",
    "Resumen": "Summary",
    "Bienvenida": "Welcome",
    "Texto con **negrita**, *cursiva*, ==resaltado==, ~~tachado~~ y `código`.": "Text with **bold**, *italics*, "
    "==highlight==, ~~strikethrough~~ and `code`.",
    "Segunda línea del mismo párrafo.": "Second line of the same paragraph.",
    "esto no se ve": "this is not shown",
    "Link a": "Links to",
    ", a": ", to",
    "el plan alfa": "the alpha plan",
    "Tareas": "Tasks",
    "Etiqueta #importante en el texto y nota al pie": "An #important tag in the text and a footnote",
    "Cuidado": "Careful",
    "Esto es un **aviso** con": "This is a **notice** with",
    "Plegado": "Folded",
    "Contenido escondido.": "Hidden content.",
    "Una cita común.": "An ordinary quote.",
    "primera tarea": "first task",
    "tarea hecha": "finished task",
    "lista normal": "ordinary list",
    "sub ítem": "sub-item",
    "sub tarea": "sub-task",
    "uno": "one",
    "dos": "two",
    "Columna": "Column",
    "Enlace": "Link",
    "alias en tabla": "alias in a table",
    "hola": "hello",
    "nombre": "name",
    "comentario": "comment",
    "Decisión": "Decision",
    "sí": "yes",
    "Hacer": "Do it",
    "permitido": "allowed",
    "enlace md": "md link",
    "roto viejo": "old broken one",
    "y": "and",
}


def _cambiar(texto, tabla):
    if not INGLES:
        return texto
    largas = sorted(tabla, key=len, reverse=True)
    # (también después de un color de la terminal, «ESC[32m»)
    patron = r"(?:(?<!\w)|(?<=\dm))(?:" + "|".join(re.escape(x) for x in largas) + r")(?!\w)"
    return re.sub(patron, lambda m: tabla[m.group()], texto)


def demo(texto):
    """Un texto del mundo de Ana, en el idioma de las capturas."""
    return _cambiar(texto, MUNDO)


def nota(texto):
    """Lo mismo para sus notas: el contenido y los nombres de los archivos."""
    return _cambiar(texto, NOTAS)


def traducir_vault(carpeta):
    """El vault copiado, con los nombres y el texto de cada nota en inglés."""
    if not INGLES:
        return
    for p in sorted(carpeta.rglob("*"), key=lambda p: -len(p.parts)):  # primero lo de más adentro
        if ".obsidian" in p.parts:
            continue
        if p.suffix == ".md":
            p.write_text(nota(p.read_text()))
        p.rename(p.with_name(nota(p.name)))
