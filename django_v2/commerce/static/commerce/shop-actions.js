/* Application-style navigation and cart. All persisted values remain server-authoritative. */
(() => {
  const MAX_QUANTITY = 9999;
  const ajaxHeaders = {"X-Requested-With": "XMLHttpRequest"};
  const money = new Intl.NumberFormat("pt-BR", {style:"currency",currency:"BRL"});
  const pending = new Map();
  let inFlight = new Map(), confirmed = {}, flushing = null, flushTimer = null;
  let navigating = false, cartValid = true, syncFailed = false, toastTimer;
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
  function busy() {
    return Boolean(flushing || pending.size || navigating);
  }
  function updateCheckout() {
    const button = document.querySelector("[data-checkout-form] button[type=submit], [data-checkout-form] button");
    if (button) button.disabled = busy() || !cartValid || syncFailed;
  }
  function loadConfirmed() {
    const state = document.getElementById("shop-cart-state");
    try {
      const data = JSON.parse(state?.textContent || "{}");
      confirmed = data && typeof data === "object" && !Array.isArray(data) ? data : {};
    } catch (_) { confirmed = {}; }
  }
  function overlay(data, changes) {
    for (const [id, job] of changes) {
      if (job.target > 0) data[id] = job.target;
      else delete data[id];
    }
  }
  function optimisticCart() {
    const data = {...confirmed};
    overlay(data, inFlight);
    overlay(data, pending);
    return data;
  }
  function paintCart() {
    const data = optimisticCart(), count = Object.keys(data).length;
    const badge = document.querySelector("[data-cart-count]");
    if (badge) { setText(badge, count); badge.hidden = !count; }
    const isCart = Boolean(document.querySelector(".shop-cart"));
    let cents = 0;
    for (const form of document.querySelectorAll("[data-quantity-form]")) {
      const id = form.dataset.productId, quantity = data[id] || 0;
      form.dataset.confirmed = confirmed[id] || 0;
      paint(form, quantity);
      if (!isCart) continue;
      const row = form.closest("[data-product]");
      const unit = Math.round(Number(row.dataset.unitPrice) * 100);
      const subtotal = unit * quantity;
      if (Number.isFinite(subtotal)) {
        cents += subtotal;
        setText(row.querySelector("[data-subtotal]"), money.format(subtotal / 100));
      }
      row.hidden = quantity === 0;
    }
    if (isCart) {
      setText(document.querySelector("[data-cart-total]"), money.format(cents / 100));
      const empty = document.querySelector("[data-cart-empty]");
      const panel = document.querySelector("[data-checkout-panel]");
      if (empty) empty.hidden = Boolean(count);
      if (panel) panel.hidden = !count;
    }
    updateCheckout();
  }
  function applyServer(payload) {
    confirmed = payload.quantities;
    cartValid = payload.valid;
    const token = document.querySelector('[name="checkout_token"]');
    if (token) token.value = payload.checkout_token || "";
    paintCart();
    if (document.querySelector(".shop-cart")) {
      for (const form of document.querySelectorAll("[data-quantity-form]")) {
        const id = form.dataset.productId, item = payload.items?.[id];
        if (pending.has(id)) continue;
        const row = form.closest("[data-product]");
        if (item) {
          setText(row.querySelector("[data-subtotal]"), money.format(Number(item.subtotal)));
          const warning = row.querySelector("[data-quantity-error]");
          if (warning) warning.hidden = item.valid;
        }
      }
      if (!pending.size) setText(document.querySelector("[data-cart-total]"), money.format(Number(payload.total)));
    }
  }
  async function flush() {
    while (pending.size) {
      // Keep all session writes sequential. Up to 100 final quantities per request.
      inFlight = new Map([...pending].slice(0,100));
      for (const id of inFlight.keys()) pending.delete(id);
      const [job] = inFlight.values();
      const changes = Object.fromEntries([...inFlight].map(([id, item]) => [id, item.target]));
      const csrf = job.form.querySelector('[name="csrfmiddlewaretoken"]')?.value;
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), 20000);
      try {
        const response = await fetch(nav().dataset.cartBatchUrl, {
          method:"POST", headers:{...ajaxHeaders,"Content-Type":"application/json","X-CSRFToken":csrf},
          credentials:"same-origin",cache:"no-store",signal:controller.signal,
          body:JSON.stringify({changes,source:document.querySelector(".shop-cart") ? "cart" : "catalog"})
        });
        if (response.redirected) { location.assign(response.url); pending.clear(); return; }
        if (!response.headers.get("Content-Type")?.includes("application/json")) throw new Error("Resposta inválida.");
        const payload = await response.json();
        if (!payload.quantities || typeof payload.quantities !== "object") throw new Error("Resposta inválida.");
        inFlight.clear();
        syncFailed = false;
        applyServer(payload);
        if (!payload.ok) notice(payload.error || "Não foi possível atualizar o carrinho.", true);
      } catch (_) {
        // Uncertain commit: the server may have received the update. Do not
        // permit checkout with an unconfirmed session; require a fresh read.
        inFlight.clear();
        pending.clear();
        syncFailed = true;
        cartValid = false;
        paintCart();
        notice("Não foi possível confirmar o carrinho. Abra o carrinho novamente para conferir.", true);
        return;
      } finally {
        clearTimeout(timeout);
        inFlight.clear();
      }
    }
  }
  function flushNow() {
    if (flushTimer !== null) { clearTimeout(flushTimer); flushTimer = null; }
    if (!flushing && pending.size) {
      flushing = flush().finally(() => { flushing = null; updateCheckout(); });
    }
    return flushing || Promise.resolve();
  }
  function queueQuantity(form, action) {
    if (navigating || syncFailed) {
      if (syncFailed) notice("Abra o carrinho novamente para conferir a conexão.", true);
      return;
    }
    const id = form.dataset.productId;
    const current = optimisticCart()[id] || 0;
    const target = action === "remove" ? 0 : action === "decrease" ? Math.max(0,current-1) : Math.min(MAX_QUANTITY,current+1);
    if (target === current) return;
    pending.set(id, {form, target});
    paintCart();
    // Short coalescing window: rapid taps and different products travel together.
    if (!flushing && flushTimer === null) flushTimer = setTimeout(flushNow, 140);
  }
  function customerPath(url) {
    return url.origin === location.origin && (url.pathname === "/" ||
      url.pathname === "/cart/" || /^\/orders\/(?:\d+\/)?$/.test(url.pathname) ||
      /^\/profile\/(?:establishments\/(?:new|\d+)\/)?$/.test(url.pathname));
  }
  function localCatalog(url, push = true) {
    const main = document.querySelector('.shop-catalog[data-local-catalog="true"]');
    if (!main || navigating || url.origin !== location.origin || url.pathname !== "/" ||
        (url.searchParams.get("page") && url.searchParams.get("page") !== "1")) return false;
    const category = url.searchParams.get("categoria") || "";
    const query = (url.searchParams.get("q") || "").trim().slice(0,100);
    const links = [...main.querySelectorAll(".category-filter a[data-category]")];
    if (!links.some(a => a.dataset.category === category)) return false;
    let visible = 0;
    for (const row of main.querySelectorAll(".shop-products [data-product]")) {
      const name = row.querySelector("h3")?.textContent || "";
      row.hidden = Boolean((category && row.dataset.categoryId !== category) ||
        (query && !name.toLocaleLowerCase("pt-BR").includes(query.toLocaleLowerCase("pt-BR"))));
      if (!row.hidden) visible++;
    }
    for (const link of links) {
      if (link.dataset.category === category) link.setAttribute("aria-current","true");
      else link.removeAttribute("aria-current");
      const params = new URLSearchParams();
      if (link.dataset.category) params.set("categoria",link.dataset.category);
      if (query) params.set("q",query);
      link.href = params.toString() ? "?" + params.toString() : "/";
    }
    const empty = main.querySelector("[data-catalog-empty]");
    if (empty) empty.hidden = Boolean(visible);
    const search = document.querySelector("[data-shop-search]");
    if (search) {
      search.elements.q.value = query;
      search.elements.categoria.value = category;
    }
    for (const form of main.querySelectorAll("[data-quantity-form]")) {
      form.elements.q.value = query;
      form.elements.categoria.value = category;
      form.elements.page.value = 1;
    }
    if (push && url.href !== location.href) history.pushState({shop:true},"",url.href);
    revealCategory(main.querySelector(".category-filter")?.scrollLeft || 0);
    return true;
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
    loadConfirmed();
    syncFailed = false;
    cartValid = !document.querySelector("[data-quantity-error]:not([hidden])");
    paintCart();
  }
  async function navigate(url, options = {}) {
    if (navigating) return;
    navigating = true;
    const main = document.querySelector("main");
    main?.setAttribute("aria-busy","true");
    updateCheckout();
    try {
      await flushNow();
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
      await flushNow();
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
      if (!localCatalog(url)) navigate(url.href,{preserveScroll:true}); return;
    }
    if (form.method.toLowerCase() !== "post" || formUrl(form).includes("/logout/") ||
        !form.closest("main") || new URL(formUrl(form)).origin !== location.origin) return;
    event.preventDefault();
    if (navigating || (form.matches("[data-checkout-form]") && (!cartValid || syncFailed || flushing || pending.size))) return;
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
    if (!localCatalog(url)) navigate(url.href,{preserveScroll:Boolean(link.closest(".category-filter"))});
  });
  window.addEventListener("popstate", () => {
    if (nav() && customerPath(new URL(location.href)) && !localCatalog(new URL(location.href),false)) navigate(location.href,{push:false});
  });
  loadConfirmed();
  revealCategory();
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden" && pending.size) flushNow();
  });
  window.addEventListener("beforeunload", event => {
    if (!pending.size && !flushing) return;
    event.preventDefault();
    event.returnValue = "";
  });
  cartValid = !document.querySelector("[data-quantity-error]:not([hidden])");
  updateCheckout();
})();
