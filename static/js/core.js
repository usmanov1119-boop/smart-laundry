/* Smart Laundry — shared front-end core: storage, cart, toast, modal, drawer, price API.
   Data layer: the catalogue comes from the server (/catalog-data JSON);
   addresses / profile / order details are kept in localStorage (see store.* below). */
(function () {
  "use strict";
  const L = (window.Laundry = {});
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  L.$ = $; L.$$ = $$;

  /* ---------- helpers ---------- */
  L.esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  L.fmt = (n) => Math.round(n).toLocaleString("en-GB").replace(/ |\s/g, " ") + " ₸";
  L.debounce = (fn, ms = 250) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };
  const read = (id) => { try { return JSON.parse(document.getElementById(id).textContent); } catch (e) { return null; } };
  L.catalog = read("catalog-data") || { categories: [], items: [] };
  L.icons = read("icons-data") || {};
  L.item = (key) => L.catalog.items.find((i) => i.key === key);
  L.category = (id) => L.catalog.categories.find((c) => c.id === id);
  L.SERVICES = { wash: "Wash", dry_clean: "Dry clean", iron: "Iron" };
  L.EXTRAS = { stain: { name: "Stain removal", note: "+200 ₸ per item" }, fragrance: { name: "Fragrance", note: "+100 ₸ per item" }, express: { name: "Express", note: "+30% to the item price" } };
  L.EXTRA_ORDER = ["stain", "fragrance", "express"];
  L.TINTS = { everyday: "t1", outerwear: "t2", shoes: "t3", suits: "t4", dresses: "t5", home: "t6", leather: "t7", delicate: "t8" };
  L.thumb = (key, cls = "") => {
    const it = L.item(key);
    return `<span class="thumb ${L.TINTS[it?.category] || "t1"} ${cls}">${L.icons[key] || ""}</span>`;
  };
  /* Same formula as the Decorator pattern on the server: preview only — the server price is the one charged. */
  L.unitPreview = (key, service, extras = []) => {
    const it = L.item(key); if (!it || it.prices[service] == null) return 0;
    let p = it.prices[service];
    if (extras.includes("stain")) p += 200;
    if (extras.includes("fragrance")) p += 100;
    if (extras.includes("express")) p = Math.round(p * 1.3);
    return p;
  };
  L.lineTitle = (l) => `${L.SERVICES[l.service]} · ${L.item(l.garment)?.name || l.garment}`;
  L.lineSub = (l) => (l.extras.length ? l.extras.map((e) => L.EXTRAS[e].name).join(", ") : "No extras");
  L.plural = (n, f) => { const a = Math.abs(n) % 100, b = a % 10; return f[a > 10 && a < 20 ? 2 : b > 1 && b < 5 ? 1 : b === 1 ? 0 : 2]; };

  /* ---------- storage (works even if localStorage is blocked) ---------- */
  const mem = {};
  const store = (L.store = {
    get(key, fallback) { try { const v = localStorage.getItem("laundry." + key); return v == null ? (key in mem ? mem[key] : fallback) : JSON.parse(v); } catch (e) { return key in mem ? mem[key] : fallback; } },
    set(key, value) { mem[key] = value; try { localStorage.setItem("laundry." + key, JSON.stringify(value)); } catch (e) { /* private mode */ } },
  });

  /* ---------- toast ---------- */
  L.toast = (message, type = "ok", ms = 4200) => {
    const box = $("#toasts"); if (!box) return;
    const el = document.createElement("div");
    el.className = "toast " + type; el.setAttribute("role", type === "error" ? "alert" : "status");
    el.innerHTML = `<span class="dot"></span><span>${L.esc(message)}</span>`;
    box.appendChild(el);
    setTimeout(() => { el.classList.add("leaving"); setTimeout(() => el.remove(), 260); }, ms);
  };

  /* ---------- modal ---------- */
  let lastFocus = null;
  L.modal = ({ title, html = "", text = "", actions = [], onOpen }) => new Promise((resolve) => {
    lastFocus = document.activeElement;
    const root = document.createElement("div"); root.className = "modal-root";
    root.innerHTML = `<div class="modal" role="dialog" aria-modal="true" aria-labelledby="m-title"><h2 id="m-title">${L.esc(title)}</h2>${text ? `<p>${L.esc(text)}</p>` : ""}${html}<div class="actions"></div></div>`;
    const box = $(".actions", root);
    const close = (value) => { root.remove(); document.removeEventListener("keydown", onKey); lastFocus && lastFocus.focus && lastFocus.focus(); resolve(value); };
    actions.forEach((a) => {
      const b = document.createElement("button"); b.type = "button"; b.className = "btn " + (a.kind || "ghost"); b.textContent = a.label;
      b.addEventListener("click", () => { if (a.onClick && a.onClick(root) === false) return; close(a.value); });
      box.appendChild(b);
    });
    const onKey = (e) => {
      if (e.key === "Escape") close(false);
      if (e.key === "Tab") { const f = $$("button, input, select, textarea, a[href]", root).filter((x) => !x.disabled); if (!f.length) return; const first = f[0], last = f[f.length - 1];
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); } else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); } }
    };
    root.addEventListener("mousedown", (e) => { if (e.target === root) close(false); });
    document.addEventListener("keydown", onKey); document.body.appendChild(root);
    (($("input, select, textarea", root)) || $(".btn:last-child", root)).focus();
    onOpen && onOpen(root);
  });
  L.confirm = (title, text, label = "Confirm", kind = "") =>
    L.modal({ title, text, actions: [{ label: "Cancel", value: false }, { label, kind, value: true }] });

  /* ---------- cart ---------- */
  const listeners = [];
  const cart = (L.cart = {
    lines: store.get("cart", []),
    promo: store.get("promo", ""),
    on(fn) { listeners.push(fn); },
    _save() { store.set("cart", this.lines); store.set("promo", this.promo); listeners.forEach((f) => f(this)); },
    key: (l) => [l.garment, l.service, [...l.extras].sort().join("+")].join("|"),
    add(line) {
      if (document.body.dataset.role === "admin") { L.toast("Staff accounts cannot place orders.", "error"); return false; }
      const l = { garment: line.garment, service: line.service, qty: Math.max(1, +line.qty || 1), extras: [...(line.extras || [])].sort() };
      l.id = this.key(l);
      const same = this.lines.find((x) => x.id === l.id);
      if (same) same.qty = Math.min(50, same.qty + l.qty); else this.lines.push(l);
      this._save();
      return true;
    },
    setQty(id, qty) { const l = this.lines.find((x) => x.id === id); if (!l) return; l.qty = Math.min(50, Math.max(1, qty)); this._save(); },
    remove(id) { this.lines = this.lines.filter((x) => x.id !== id); this._save(); },
    setExtras(id, extras) { const l = this.lines.find((x) => x.id === id); if (!l) return; l.extras = [...extras].sort(); l.id = this.key(l); this._save(); },
    setPromo(code) { this.promo = (code || "").trim().toUpperCase(); this._save(); },
    replace(lines) { this.lines = lines.map((l) => ({ ...l, extras: [...(l.extras || [])].sort(), id: this.key({ ...l, extras: l.extras || [] }) })); this._save(); },
    clear() { this.lines = []; this.promo = ""; this._save(); },
    count() { return this.lines.reduce((s, l) => s + l.qty, 0); },
    payload() { return { items: this.lines.map((l) => ({ garment: l.garment, qty: l.qty, service: l.service, extras: l.extras })), promo: this.promo }; },
  });
  cart.lines = cart.lines.filter((l) => L.item(l.garment) && L.SERVICES[l.service]).map((l) => ({ ...l, extras: l.extras || [], id: cart.key({ ...l, extras: l.extras || [] }) }));

  /* ---------- price API (server is the single source of truth) ---------- */
  let priceCtl = null;
  L.price = async (payload) => {
    if (priceCtl) priceCtl.abort();
    priceCtl = new AbortController();
    try {
      const res = await fetch("/api/price", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload), signal: priceCtl.signal });
      const data = await res.json().catch(() => ({ ok: false, error: "The server returned an unexpected response." }));
      return data;
    } catch (e) {
      if (e.name === "AbortError") return { ok: false, aborted: true };
      return { ok: false, network: true, error: "No connection to the server. Check your internet and try again." };
    }
  };

  /* ---------- header, menu, counters ---------- */
  const header = $("#header");
  const onScroll = () => header && header.classList.toggle("scrolled", window.scrollY > 6);
  addEventListener("scroll", onScroll, { passive: true }); onScroll();

  const menu = $("#sheet-menu");
  const setMenu = (open) => { menu.classList.toggle("open", open); menu.setAttribute("aria-hidden", String(!open)); $("[data-open-menu]").setAttribute("aria-expanded", String(open)); document.body.style.overflow = open ? "hidden" : ""; };
  $$("[data-open-menu]").forEach((b) => b.addEventListener("click", () => setMenu(true)));
  $$("[data-close-menu]").forEach((b) => b.addEventListener("click", () => setMenu(false)));
  $$("#sheet-menu a").forEach((a) => a.addEventListener("click", () => setMenu(false)));

  const updateCount = () => $$("[data-cart-count]").forEach((b) => { const n = cart.count(); b.textContent = n; b.hidden = n === 0; });

  /* ---------- cart drawer ---------- */
  const root = $("#cart-root"), body = $("#cart-body"), foot = $("#cart-foot");
  const loggedIn = !!document.body.dataset.user;
  let drawerOpen = false, lastQuote = null;

  const openCart = () => { lastFocus = document.activeElement; root.classList.add("open"); root.setAttribute("aria-hidden", "false"); document.body.style.overflow = "hidden"; drawerOpen = true; renderCart(); $("[data-close-cart].icon-btn").focus(); };
  const closeCart = () => { root.classList.remove("open"); root.setAttribute("aria-hidden", "true"); document.body.style.overflow = ""; drawerOpen = false; lastFocus && lastFocus.focus && lastFocus.focus(); };
  L.openCart = openCart;
  $$("[data-open-cart]").forEach((b) => b.addEventListener("click", openCart));
  $$("[data-close-cart]").forEach((b) => b.addEventListener("click", closeCart));
  addEventListener("keydown", (e) => { if (e.key === "Escape" && drawerOpen && !$(".modal-root")) closeCart(); });

  const emptyState = (title, text, ico = "cart") => `<div class="state"><div class="ico">${L.icons[ico] || ""}</div><h3>${title}</h3><p>${text}</p></div>`;

  async function renderCart() {
    if (!drawerOpen) return;
    if (!cart.lines.length) {
      body.innerHTML = emptyState("Your cart is empty", "Pick items in the catalog and the price is calculated instantly.");
      foot.innerHTML = `<a class="btn" href="/services">Go to the catalog</a>`; return;
    }
    body.innerHTML = cart.lines.map((l) => `
      <div class="cart-line" data-id="${L.esc(l.id)}">
        ${L.thumb(l.garment, "")}
        <div><div class="t">${L.esc(L.lineTitle(l))}</div><div class="s">${L.esc(L.lineSub(l))}</div>
          <div class="ctl"><div class="stepper" role="group" aria-label="Quantity"><button type="button" data-dec aria-label="Less">−</button><output>${l.qty}</output><button type="button" data-inc aria-label="More">+</button></div>
          <button class="link-btn" type="button" data-del>Delete</button></div></div>
        <div class="p" data-line-price><span class="skeleton" style="display:inline-block;width:64px;height:16px"></span></div>
      </div>`).join("");
    foot.innerHTML = `<div class="skeleton" style="height:20px"></div><div class="skeleton" style="height:26px"></div><div class="skeleton" style="height:46px;border-radius:99px"></div>`;
    const res = await L.price(cart.payload());
    if (res.aborted || !drawerOpen) return;
    if (!res.ok) {
      foot.innerHTML = `<div class="inline-error"><span>${L.esc(res.error)}</span><button class="btn sm ghost" type="button" data-retry>Repeat</button></div>`;
      return;
    }
    lastQuote = res.order;
    $$(".cart-line", body).forEach((row, i) => { $("[data-line-price]", row).textContent = L.fmt(res.order.items[i].line_total); });
    const o = res.order;
    foot.innerHTML = `
      <div class="sum-row"><span>Items: ${cart.count()}</span><span>${L.fmt(o.subtotal)}</span></div>
      ${o.discount_percent ? `<div class="sum-row"><span>${L.esc(discountName(o.discount_name))} −${o.discount_percent}%</span><span>−${L.fmt(o.discount_amount)}</span></div>` : ""}
      <div class="sum-row total"><span>Total</span><span>${L.fmt(o.total)}</span></div>
      <a class="btn lg block" href="/orders/new">Place order</a>
      <button class="link-btn" type="button" data-clear style="text-align:center">Clear cart</button>`;
  }
  L.discountName = (n) => ({ "No discount": "No discount", "Bulk order": "Bulk discount", "Loyalty": "Loyalty discount", "Promo code": "Promo code" }[n] || n);
  const discountName = L.discountName;

  body.addEventListener("click", (e) => {
    const row = e.target.closest(".cart-line"); if (!row) return;
    const line = cart.lines.find((l) => l.id === row.dataset.id); if (!line) return;
    if (e.target.closest("[data-inc]")) cart.setQty(line.id, line.qty + 1);
    else if (e.target.closest("[data-dec]")) line.qty > 1 ? cart.setQty(line.id, line.qty - 1) : (cart.remove(line.id), L.toast("Item removed from the cart"));
    else if (e.target.closest("[data-del]")) { cart.remove(line.id); L.toast("Item removed from the cart"); }
  });
  foot.addEventListener("click", (e) => {
    if (e.target.closest("[data-retry]")) renderCart();
    if (e.target.closest("[data-clear]")) L.confirm("Clear the cart?", "All items will be removed from the cart.", "Clear", "danger").then((ok) => { if (ok) { cart.clear(); L.toast("Cart cleared"); } });
  });
  cart.on(() => { updateCount(); renderCart(); });
  updateCount();

  /* ---------- scroll reveal ---------- */
  if ("IntersectionObserver" in window) {
    const io = new IntersectionObserver((entries) => entries.forEach((en) => { if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); } }), { threshold: 0.12 });
    $$(".reveal").forEach((el) => io.observe(el));
  } else $$(".reveal").forEach((el) => el.classList.add("in"));

  /* ---------- auto-close flash messages into toasts ---------- */
  $$(".flash").forEach((f) => setTimeout(() => f.remove(), 7000));
  L.loggedIn = loggedIn;
})();
