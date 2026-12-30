(() => {
  const button = document.querySelector("[data-install-app]");
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js", {scope: "/"}).catch(() => {});
  }
  let promptEvent;
  window.addEventListener("beforeinstallprompt", event => {
    event.preventDefault();
    promptEvent = event;
    if (button) button.hidden = false;
  });
  if (button) button.addEventListener("click", async () => {
    if (!promptEvent) return;
    const event = promptEvent;
    promptEvent = null;
    button.hidden = true;
    try { await event.prompt(); await event.userChoice; } catch (_) {}
  });
  window.addEventListener("appinstalled", () => {
    promptEvent = null;
    if (button) button.hidden = true;
  });
})();
