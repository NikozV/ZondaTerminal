// Los botones «Copiar» de los comandos de instalación, en el idioma de la página
const TEXTOS = document.documentElement.lang === "en"
  ? { copiar: "Copy", listo: "Copied!", error: "Select it and copy" }
  : { copiar: "Copiar", listo: "¡Copiado!", error: "Selecciónalo y copia" };
for (const boton of document.querySelectorAll(".copiar")) {
  boton.addEventListener("click", async () => {
    const texto = boton.closest(".comando").querySelector("code").textContent;
    try {
      await navigator.clipboard.writeText(texto);
      boton.textContent = TEXTOS.listo;
      boton.classList.add("listo");
    } catch {
      boton.textContent = TEXTOS.error;
    }
    setTimeout(() => {
      boton.textContent = TEXTOS.copiar;
      boton.classList.remove("listo");
    }, 1800);
  });
}

// «¿Qué Linux usas?»: se ve solo el comando de esa opción (sin JavaScript se ven todas). Empieza en apt, salvo que el
// navegador diga que es otro
const opciones = [...document.querySelectorAll("[data-opcion]")];
function elegir(cual) {
  for (const boton of opciones) boton.setAttribute("aria-pressed", boton.dataset.opcion === cual);
  for (const caja of document.querySelectorAll("[data-para]")) caja.hidden = caja.dataset.para !== cual;
}
if (opciones.length) {
  for (const boton of opciones) boton.addEventListener("click", () => elegir(boton.dataset.opcion));
  const sistema = navigator.userAgent;
  elegir(/Fedora/i.test(sistema) ? "fedora" : /Arch|Manjaro|SUSE/i.test(sistema) ? "otro" : "apt");
}
