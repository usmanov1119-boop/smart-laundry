/* /services — search, category filter, per-card options, add to cart */
(function () {
  "use strict";
  const { $, $$, esc, fmt, cart, catalog, toast, thumb, SERVICES, EXTRAS, EXTRA_ORDER, unitPreview, icons } = window.Laundry;
  const grid = $("#grid"), q = $("#q"), filtersBox = $("#filters"), note = $("#result-note");
  const params = new URLSearchParams(location.search);
  const view = { cat: params.get("cat") || "all", q: params.get("q") || "" };
  const cards = {};                       // per-card UI state, so choices survive re-filtering
  catalog.items.forEach((it) => (cards[it.key] = { service: it.services[0], qty: 1, extras: [] }));

  if (!catalog.items.length) {
    grid.setAttribute("aria-busy", "false");
    grid.innerHTML = `<div class="state bad" style="grid-column:1/-1"><div class="ico">${icons.alert}</div><h3>Could not load the catalog</h3><p>Refresh the page or try again later.</p><button class="btn" type="button" onclick="location.reload()">Refresh</button></div>`;
    return;
  }

  function drawFilters() {
    const all = [{ id: "all", name: "All" }, ...catalog.categories];
    filtersBox.innerHTML = all.map((c) => `<button type="button" class="chip" data-cat="${c.id}" aria-pressed="${view.cat === c.id}">${esc(c.name)}</button>`).join("");
  }
  const matches = (it) => {
    if (view.cat !== "all" && it.category !== view.cat) return false;
    const s = view.q.trim().toLowerCase(); if (!s) return true;
    const cat = catalog.categories.find((c) => c.id === it.category);
    return [it.name, it.text, cat ? cat.name : "", ...it.services.map((x) => SERVICES[x])].join(" ").toLowerCase().includes(s);
  };

  function card(it) {
    const st = cards[it.key], unit = unitPreview(it.key, st.service, st.extras);
    return `<article class="svc-card" data-key="${it.key}">
      ${thumb(it.key)}
      <div class="svc-body">
        <div><h3>${esc(it.name)}</h3><p>${esc(it.text)}</p></div>
        <div class="seg" role="group" aria-label="Service for: ${esc(it.name)}">${it.services.map((s) => `<button type="button" data-service="${s}" aria-pressed="${st.service === s}">${SERVICES[s]}</button>`).join("")}</div>
        <div class="extras" role="group" aria-label="Extras">${EXTRA_ORDER.map((e) => `<button type="button" class="chip" data-extra="${e}" aria-pressed="${st.extras.includes(e)}" title="${EXTRAS[e].note}">${EXTRAS[e].name}</button>`).join("")}</div>
        <div class="svc-meta"><span class="price">${fmt(unit)}</span><span class="days">lead time ${it.days} days${st.extras.includes("express") ? " → 1 day" : ""}</span></div>
        <div class="svc-tools"><div class="stepper" role="group" aria-label="Quantity"><button type="button" data-dec aria-label="Less">−</button><output>${st.qty}</output><button type="button" data-inc aria-label="More">+</button></div>
          <button class="btn" type="button" data-add>Add to cart · ${fmt(unit * st.qty)}</button></div>
      </div></article>`;
  }

  function render() {
    const list = catalog.items.filter(matches);
    grid.setAttribute("aria-busy", "false");
    note.textContent = list.length ? `Found: ${list.length}` : "";
    grid.innerHTML = list.length ? list.map(card).join("") :
      `<div class="state" style="grid-column:1/-1"><div class="ico">${icons.inbox}</div><h3>Nothing found</h3><p>Try another word or reset the filters.</p><button class="btn ghost" type="button" data-reset>Reset filters</button></div>`;
  }
  function refresh(key) {                 // re-draw one card without losing focus context
    const el = $(`[data-key="${key}"]`, grid); if (!el) return;
    const had = document.activeElement && document.activeElement.dataset ? { ...document.activeElement.dataset } : null;
    el.outerHTML = card(catalog.items.find((i) => i.key === key));
    if (had) { const sel = Object.entries(had).map(([k, v]) => `[data-${k.replace(/[A-Z]/g, (m) => "-" + m.toLowerCase())}="${v}"]`).join(""); const n = $(`[data-key="${key}"] ${sel}`, grid); n && n.focus(); }
  }

  filtersBox.addEventListener("click", (e) => { const b = e.target.closest("[data-cat]"); if (!b) return; view.cat = b.dataset.cat; drawFilters(); render(); });
  q.value = view.q;
  q.addEventListener("input", () => { view.q = q.value; render(); });
  grid.addEventListener("click", (e) => {
    if (e.target.closest("[data-reset]")) { view.cat = "all"; view.q = ""; q.value = ""; drawFilters(); render(); return; }
    const el = e.target.closest(".svc-card"); if (!el) return;
    const key = el.dataset.key, st = cards[key], it = catalog.items.find((i) => i.key === key);
    const t = e.target.closest("button"); if (!t) return;
    if (t.dataset.service) { st.service = t.dataset.service; refresh(key); }
    else if (t.dataset.extra) { const x = t.dataset.extra; st.extras = st.extras.includes(x) ? st.extras.filter((v) => v !== x) : [...st.extras, x]; refresh(key); }
    else if ("inc" in t.dataset) { st.qty = Math.min(50, st.qty + 1); refresh(key); }
    else if ("dec" in t.dataset) { st.qty = Math.max(1, st.qty - 1); refresh(key); }
    else if ("add" in t.dataset) { if (cart.add({ garment: key, service: st.service, qty: st.qty, extras: st.extras })) { toast(`${it.name} added to the cart`); st.qty = 1; } refresh(key); }
  });

  drawFilters(); setTimeout(render, 220);   // short skeleton so the page never "pops"
})();
