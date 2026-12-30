document.addEventListener("click", event => {
  const button = event.target.closest("[data-password-toggle]");
  if (!button) return;
  const input = button.closest(".password-wrap").querySelector("input");
  const visible = input.type === "text";
  input.type = visible ? "password" : "text";
  button.setAttribute("aria-pressed", String(!visible));
  button.setAttribute("aria-label", visible ? "Mostrar senha" : "Ocultar senha");
  button.querySelector("[data-eye-on]").hidden = !visible;
  button.querySelector("[data-eye-off]").hidden = visible;
});
