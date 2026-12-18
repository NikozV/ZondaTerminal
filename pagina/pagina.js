// Los botones «Copiar» de los comandos de instalación
for (const boton of document.querySelectorAll(".copiar")) {
  boton.addEventListener("click", async () => {
    const texto = boton.closest(".comando").querySelector("code").textContent;
    try {
      await navigator.clipboard.writeText(texto);
      boton.textContent = "¡Copiado!";
      boton.classList.add("listo");
    } catch {
      boton.textContent = "Selecciónalo y copia";
    }
    setTimeout(() => {
      boton.textContent = "Copiar";
      boton.classList.remove("listo");
    }, 1800);
  });
}
