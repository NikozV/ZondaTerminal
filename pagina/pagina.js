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
