// Sacolícia Client: network-only orders, prices, sessions, and catalog.
// An offline screen is returned only for customer navigations. No personal pages,
// authentication responses, admin assets or POST requests are cached.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", event => event.waitUntil(self.clients.claim()));

function isCustomerPage(path) {
  return path === "/" || path === "/cliente/entrar/" ||
    path === "/cart/" || path.startsWith("/profile/") ||
    path === "/orders/" || /^\/orders\/\d+\/$/.test(path);
}

self.addEventListener("fetch", event => {
  const req = event.request;
  const url = new URL(req.url);
  if (req.method !== "GET" || req.mode !== "navigate" ||
      url.origin !== self.location.origin || !isCustomerPage(url.pathname)) return;
  event.respondWith(fetch(req).catch(() => new Response(
    '<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Sacolícia Client — Sem conexão</title><style>body{background:#fff3dc;color:#6d2b11;font:16px system-ui;display:grid;place-items:center;min-height:90vh;margin:0}main{max-width:350px;padding:28px}h1{color:#b90920}a{display:inline-block;padding:14px 22px;color:white;background:#b90920;border-radius:12px;text-decoration:none;font-weight:bold}</style><main><h1>Sem conexão</h1><p>Conecte-se à internet para consultar o catálogo atualizado e fazer seus pedidos.</p><a href="/cliente/entrar/">Tentar novamente</a></main></html>',
    {status:503, headers:{"Content-Type":"text/html; charset=utf-8","Cache-Control":"no-store"}}
  )));
});
