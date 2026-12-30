/* Application-style navigation and cart. All persisted values remain server-authoritative. */
(() => {
  const MAX_QUANTITY = 9999;
  const ajaxHeaders = {"X-Requested-With": "XMLHttpRequest"};
  const money = new Intl.NumberFormat("pt-BR", {style:"currency",currency:"BRL"});
  const pending = new Map();
  let flushing = null, navigating = false, cartValid = true, toastTimer;
  const formUrl = form => new URL(form.getAttribute("action") || location.href, location.href).href;
  const nav = () => document.querySelector(".shop-nav");
  const setText = (el, value) => { if (el) el.textContent = value; };
  function notice(message, error = false) {
    if (!message) return;
    const region = document.getElementById("shop-messages");
    if (!region) return;
    const p = document.createElement("p");
    p.className = "empty" + (error ? " error" : "");
    p.textContent = message;
    region.replaceChildren(p);
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => p.remove(), 4000);
  }
  function paint(form, value) {
    const output = form.querySelector("[data-quantity]");
    setText(output, value);
    const minus = form.querySelector('[value="decrease"]');
    const plus = form.querySelector('[value="add"]');
    if (minus) minus.disabled = value <= 0;
    if (plus) plus.disabled = value >= MAX_QUANTITY;
  }
  function updateCheckout() {
    const button = document.querySelector("[data-checkout-form] button[type=submit], [data-checkout-form] button");
    if (button) button.disabled = Boolean(flushing || pending.size || navigating || !cartValid);
  }
  function updateBasket(payload) {
    const badge = document.querySelector("[data-cart-count]");
    if (badge) { setText(badge, payload.count); badge.hidden = !payload.count; }
    if (!document.querySelector(".shop-cart")) return;
    const rows = payload.items || {};
    for (const form of document.querySelectorAll("[data-quantity-form]")) {
      const id = form.dataset.productId;
      const item = rows[id];
      if (!item) continue;
      form.dataset.confirmed = item.quantity;
      const row = form.closest("[data-product]");
      setText(row.querySelector("[data-subtotal]"), money.format(Number(item.subtotal)));
      const warning = row.querySelector("[data-quantity-error]");
      if (warning) warning.hidden = item.valid;
      if (!pending.has(id)) paint(form, item.quantity);
    }
    setText(document.querySelector("[data-cart-total]"), money.format(Number(payload.total)));
    const token = document.querySelector('[name="checkout_token"]');
    if (token) token.value = payload.checkout_token || "";
    cartValid = payload.valid;
    const empty = document.querySelector("[data-cart-empty]");
    const panel = document.querySelector("[data-checkout-panel]");
    if (empty) empty.hidden = Boolean(payload.count || pending.size);
    if (panel) panel.hidden = !payload.count;
    updateCheckout();
  }
  async function flush() {
    while (pending.size) {
      const [id, job] = pending.entries().next().value;
      pending.delete(id);
      const {form, target} = job;
      const body = new FormData(form);
      body.set("action", "set");
      body.set("quantity", String(target));
      try {
        const response = await fetch(formUrl(form), {method:"POST",body,headers:ajaxHeaders,credentials:"same-origin",cache:"no-store"});
        if (response.redirected) { location.assign(response.url); pending.clear(); return; }
        if (!response.headers.get("Content-Type")?.includes("application/json")) throw new Error("Não foi possível confirmar a alteração.");
        const payload = await response.json();
        form.dataset.confirmed = payload.quantity;
        if (!payload.ok) {
          pending.delete(id);
          paint(form, payload.quantity);
          notice(payload.error || "Não foi possível atualizar o carrinho.", true);
        } else if (!pending.has(id)) {
          paint(form, payload.quantity);
        }
        updateBasket(payload);
        if (body.get("source") === "cart" && !pending.has(id) && payload.ok && payload.quantity === 0) {
          form.closest("[data-product]")?.remove();
        }
      } catch (error) {
        pending.delete(id);
        paint(form, Number(form.dataset.confirmed) || 0);
        notice("Não foi possível confirmar a alteração. Confira o carrinho antes de finalizar.", true);
        cartValid = false;
      }
    }
  }
  function queueQuantity(form, action) {
    if (navigating) return;
    const id = form.dataset.productId;
    const current = Number(form.querySelector("[data-quantity]").textContent) || 0;
    const target = action === "remove" ? 0 : action === "decrease" ? Math.max(0,current-1) : Math.min(MAX_QUANTITY,current+1);
    if (target === current) return;
    paint(form, target);
    pending.set(id, {form, target});
    if (!flushing) {
      flushing = flush().finally(() => { flushing = null; updateCheckout(); });
    }
    updateCheckout();
  }
  function customerPath(url) {
    return url.origin === location.origin && (url.pathname === "/" ||
      url.pathname === "/cart/" || /^\/orders\/(?:\d+\/)?$/.test(url.pathname) ||
      /^\/profile\/(?:establishments\/(?:new|\d+)\/)?$/.test(url.pathname));
  }
  function revealCategory(previousOffset = 0) {
    const strip = document.querySelector(".category-filter");
    if (!strip || strip.scrollWidth <= strip.clientWidth) return;
    strip.scrollLeft = previousOffset;
    const active = strip.querySelector('[aria-current="true"]');
    if (!active) return;
    const bounds = strip.getBoundingClientRect();
    const item = active.getBoundingClientRect();
    if (item.left < bounds.left + 4) strip.scrollLeft += item.left - bounds.left - 4;
    else if (item.right > bounds.right - 4) strip.scrollLeft += item.right - bounds.right + 4;
  }
  function replacePage(html, url, push, preserveScroll) {
    const next = new DOMParser().parseFromString(html, "text/html");
    if (!next.querySelector(".shop-nav") || !next.querySelector("main")) {
      location.assign(url); return;
    }
    const previousCategoryOffset = document.querySelector(".category-filter")?.scrollLeft || 0;
    const oldMain = document.querySelector("main");
    oldMain.replaceWith(next.querySelector("main"));
    for (const selector of ["#shop-header-extra", ".shop-nav", "#shop-messages"]) {
      const current = document.querySelector(selector), incoming = next.querySelector(selector);
      if (current && incoming) current.replaceWith(incoming);
    }
    document.title = next.title || document.title;
    if (push && url !== location.href) history.pushState({shop:true},"",url);
    else if (!push && url !== location.href) history.replaceState({shop:true},"",url);
    if (!preserveScroll) window.scrollTo(0,0);
    revealCategory(previousCategoryOffset);
    cartValid = !document.querySelector("[data-quantity-error]:not([hidden])");
  }
  async function navigate(url, options = {}) {
    if (navigating) return;
    navigating = true;
    const main = document.querySelector("main");
    main?.setAttribute("aria-busy","true");
    updateCheckout();
    try {
      if (flushing) await flushing;
      const response = await fetch(url, {method:options.body ? "POST" : "GET",body:options.body,
        credentials:"same-origin",cache:"no-store",headers:ajaxHeaders});
      if (response.redirected && !customerPath(new URL(response.url))) {
        location.assign(response.url); return;
      }
      if (!response.ok) throw new Error("Não foi possível abrir esta tela.");
      replacePage(await response.text(), response.url || url, options.push !== false, options.preserveScroll);
    } catch (error) {
      notice(error.message || "Sem conexão. Tente novamente.", true);
      if (options.push === false) location.assign(url);
    } finally {
      navigating = false;
      main?.removeAttribute("aria-busy");
      updateCheckout();
    }
  }
  async function selectEstablishment(form) {
    if (navigating) return;
    const select = form.querySelector("select");
    const previous = select.dataset.saved || [...select.options].find(o=>o.defaultSelected)?.value || select.value;
    const body = new FormData(form);
    navigating = true; select.disabled = true; updateCheckout();
    try {
      if (flushing) await flushing;
      const response = await fetch(formUrl(form),{method:"POST",body,headers:ajaxHeaders,credentials:"same-origin"});
      if (response.redirected) { location.assign(response.url); return; }
      if (!response.ok) throw new Error("Não foi possível selecionar o estabelecimento.");
      const result = await response.json();
      select.dataset.saved = String(result.selected);
    } catch (error) { select.value = previous; notice(error.message,true); }
    finally { select.disabled = false; navigating = false; updateCheckout(); }
  }
  document.addEventListener("submit", event => {
    const form = event.target;
    if (!nav()) return;
    if (form.matches("[data-quantity-form]")) {
      event.preventDefault();
      queueQuantity(form, event.submitter?.value || "add"); return;
    }
    if (form.matches("[data-establishment-form]")) {
      event.preventDefault(); selectEstablishment(form); return;
    }
    if (form.matches("[data-shop-search]")) {
      event.preventDefault();
      const url = new URL(formUrl(form));
      url.search = new URLSearchParams(new FormData(form)).toString();
      navigate(url.href,{preserveScroll:true}); return;
    }
    if (form.method.toLowerCase() !== "post" || formUrl(form).includes("/logout/") ||
        !form.closest("main") || new URL(formUrl(form)).origin !== location.origin) return;
    event.preventDefault();
    if (navigating || (form.matches("[data-checkout-form]") && (!cartValid || flushing || pending.size))) return;
    const body = new FormData(form);
    if (event.submitter?.name) body.set(event.submitter.name,event.submitter.value);
    navigate(formUrl(form),{body});
  });
  document.addEventListener("click", event => {
    if (!nav() || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const link = event.target.closest("a[href]");
    if (!link || link.target || link.hasAttribute("download") || link.getAttribute("href").startsWith("#")) return;
    const url = new URL(link.href);
    if (!customerPath(url)) return;
    event.preventDefault();
    navigate(url.href,{preserveScroll:Boolean(link.closest(".category-filter"))});
  });
  window.addEventListener("popstate", () => {
    if (nav() && customerPath(new URL(location.href))) navigate(location.href,{push:false});
  });
  revealCategory();
  cartValid = !document.querySelector("[data-quantity-error]:not([hidden])");
  updateCheckout();
})();
