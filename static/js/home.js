/* Home page: quick add, price calculator (server price), before/after slider */
(function () {
  "use strict";
  const { $, $$, fmt, cart, catalog, toast, price, SERVICES, EXTRAS, EXTRA_ORDER } = window.Laundry;

  $$("[data-quick-add]").forEach((b) => b.addEventListener("click", () => {
    if (cart.add({ garment: b.dataset.quickAdd, service: b.dataset.service, qty: 1, extras: [] })) toast("Added to cart");
  }));

  /* calculator */
  const sel = $("#c-garment"), seg = $("#c-service"), qtyOut = $("#c-qty"), extrasBox = $("#c-extras");
  const state = { garment: sel.value, service: null, qty: 1, extras: [] };

  function drawServices() {
    const it = catalog.items.find((i) => i.key === state.garment);
    if (!it.services.includes(state.service)) state.service = it.services[0];
    seg.innerHTML = it.services.map((s) => `<button type="button" data-s="${s}" aria-pressed="${s === state.service}">${SERVICES[s]}</button>`).join("");
  }
  function drawExtras() {
    extrasBox.innerHTML = EXTRA_ORDER.map((e) => `<button type="button" class="chip" data-e="${e}" aria-pressed="${state.extras.includes(e)}" title="${EXTRAS[e].note}">${EXTRAS[e].name}</button>`).join("");
  }
  async function recalc() {
    qtyOut.textContent = state.qty;
    const total = $("#c-total"), unit = $("#c-unit"), disc = $("#c-disc"), err = $("#c-err");
    err.textContent = ""; total.innerHTML = '<span class="skeleton" style="display:inline-block;width:180px;height:44px"></span>';
    const res = await price({ items: [{ garment: state.garment, qty: state.qty, service: state.service, extras: state.extras }], promo: "" });
    if (res.aborted) return;
    if (!res.ok) { total.textContent = "—"; unit.textContent = "—"; disc.textContent = "—"; err.textContent = res.error; return; }
    const o = res.order;
    total.textContent = fmt(o.total); unit.textContent = fmt(o.items[0].unit_price);
    disc.textContent = o.discount_percent ? `−${o.discount_percent}% (${fmt(o.discount_amount)})` : "none";
  }
  sel.addEventListener("change", () => { state.garment = sel.value; drawServices(); recalc(); });
  seg.addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; state.service = b.dataset.s; drawServices(); recalc(); });
  extrasBox.addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; const k = b.dataset.e; state.extras = state.extras.includes(k) ? state.extras.filter((x) => x !== k) : [...state.extras, k]; drawExtras(); recalc(); });
  $("#c-inc").addEventListener("click", () => { state.qty = Math.min(50, state.qty + 1); recalc(); });
  $("#c-dec").addEventListener("click", () => { state.qty = Math.max(1, state.qty - 1); recalc(); });
  $("#c-add").addEventListener("click", () => { if (cart.add({ garment: state.garment, service: state.service, qty: state.qty, extras: state.extras })) toast("Added to cart"); });
  drawServices(); drawExtras(); recalc();

  /* before / after */
  const ba = $("#ba"), range = $("#ba-range");
  range.addEventListener("input", () => ba.style.setProperty("--pos", range.value + "%"));
})();
