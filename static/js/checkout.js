/* /orders/new — five-step checkout. Items and price go to the real back-end;
   contact, address, time and payment are demo data kept in localStorage (no real courier/payment API). */
(function () {
  "use strict";
  const { $, $$, esc, fmt, cart, store, price, toast, modal, thumb, EXTRAS, EXTRA_ORDER, SERVICES, icons, discountName, lineTitle, lineSub } = window.Laundry;
  const form = $("#checkout"), TOTAL = 5;
  let step = 1, quote = null, quoteError = null;
  const SLOTS = [["09:00–12:00", "morning"], ["12:00–15:00", "afternoon"], ["15:00–18:00", "late afternoon"], ["18:00–21:00", "evening"]];
  const PAY = { cash: "Cash to the courier", card: "Card to the courier", qr: "Kaspi QR to the courier" };
  const RECV = { courier: "Courier brings them to the same address", pickup: "Self pickup: pickup point (demo), Almaty, Abay Ave 10" };

  /* ---------- prefill: profile + last draft ---------- */
  const profile = store.get("profile", {}), draft = store.get("draft", {});
  const set = (id, v) => { const el = $("#" + id); if (el && v != null) el.value = v; };
  set("f-name", draft.name ?? profile.name ?? document.body.dataset.user); set("f-phone", draft.phone ?? profile.phone); set("f-email", draft.email ?? profile.email);
  ["city", "street", "house", "apt"].forEach((k) => set("f-" + k, draft[k]));
  $("#promo").value = cart.promo;

  const today = new Date(); today.setHours(0, 0, 0, 0);
  const iso = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 10);
  const dateEl = $("#f-date"); dateEl.min = iso(today); const maxD = new Date(today); maxD.setDate(maxD.getDate() + 14); dateEl.max = iso(maxD);
  dateEl.value = iso(new Date(today.getTime() + 864e5));
  $("#slots").innerHTML = SLOTS.map(([t, n], i) => `<label class="opt"><input type="radio" name="slot" value="${t}"><span>${t}<small>${n}</small></span></label>`).join("");

  /* saved addresses (from the cabinet) */
  const addrs = store.get("addresses", []);
  if (addrs.length) {
    $("#saved-wrap").hidden = false;
    $("#saved").innerHTML = addrs.map((a) => `<button type="button" class="chip" data-addr="${esc(a.id)}">${esc(a.label)}: ${esc(a.street)} ${esc(a.house)}</button>`).join("");
    $("#saved").addEventListener("click", (e) => { const b = e.target.closest("[data-addr]"); if (!b) return; const a = addrs.find((x) => x.id === b.dataset.addr);
      set("f-city", a.city); set("f-street", a.street); set("f-house", a.house); set("f-apt", a.apt); $$("#saved .chip").forEach((c) => c.setAttribute("aria-pressed", String(c === b))); });
  }
  $("#f-comment").addEventListener("input", (e) => ($("#cc").textContent = e.target.value.length));

  /* phone mask: +7 700 123 45 67 */
  $("#f-phone").addEventListener("input", (e) => {
    let d = e.target.value.replace(/\D/g, ""); if (d.startsWith("8")) d = "7" + d.slice(1); if (d && !d.startsWith("7")) d = "7" + d; d = d.slice(0, 11);
    const p = [d.slice(0, 1) && "+" + d.slice(0, 1), d.slice(1, 4), d.slice(4, 7), d.slice(7, 9), d.slice(9, 11)].filter(Boolean);
    e.target.value = p.join(" ");
  });

  /* ---------- step 1: items + server quote ---------- */
  async function requote() {
    quote = null; quoteError = null; drawSummary();
    if (!cart.lines.length) { drawLines(); drawSummary(); return; }
    const res = await price(cart.payload());
    if (res.aborted) return;
    if (res.ok) quote = res.order; else quoteError = res.error;
    drawLines(); drawSummary();
    if (step === 5) drawReview();
  }
  function drawLines() {
    const box = $("#lines");
    if (!cart.lines.length) {
      box.innerHTML = `<div class="state"><div class="ico">${icons.cart}</div><h3>Your cart is empty</h3><p>Add items from the catalog and we will continue checkout.</p><a class="btn" href="/services">Go to the catalog</a></div>`; return;
    }
    box.innerHTML = cart.lines.map((l, i) => `
      <div class="cart-line" data-id="${esc(l.id)}" style="grid-template-columns:52px 1fr auto">
        ${thumb(l.garment)}
        <div><div class="t">${esc(lineTitle(l))}</div>
          <div class="extras" style="margin:6px 0">${EXTRA_ORDER.map((e) => `<button type="button" class="chip" data-extra="${e}" aria-pressed="${l.extras.includes(e)}" title="${EXTRAS[e].note}">${EXTRAS[e].name}</button>`).join("")}</div>
          <div class="ctl"><div class="stepper" role="group" aria-label="Quantity"><button type="button" data-dec aria-label="Less">−</button><output>${l.qty}</output><button type="button" data-inc aria-label="More">+</button></div><button class="link-btn" type="button" data-del>Delete</button></div></div>
        <div class="p">${quote ? fmt(quote.items[i].line_total) : '<span class="skeleton" style="display:inline-block;width:60px;height:16px"></span>'}</div>
      </div>`).join("");
  }
  $("#lines").addEventListener("click", (e) => {
    const row = e.target.closest(".cart-line"); if (!row) return; const l = cart.lines.find((x) => x.id === row.dataset.id); if (!l) return;
    if (e.target.closest("[data-inc]")) cart.setQty(l.id, l.qty + 1);
    else if (e.target.closest("[data-dec]")) l.qty > 1 ? cart.setQty(l.id, l.qty - 1) : cart.remove(l.id);
    else if (e.target.closest("[data-del]")) { cart.remove(l.id); toast("Item removed from the order"); }
    else { const b = e.target.closest("[data-extra]"); if (b) { const x = b.dataset.extra; cart.setExtras(l.id, l.extras.includes(x) ? l.extras.filter((v) => v !== x) : [...l.extras, x]); } }
  });
  $("#promo-apply").addEventListener("click", async () => {
    const code = $("#promo").value.trim().toUpperCase(), msg = $("#promo-msg");
    cart.setPromo(code); await requote();
    if (!code) msg.textContent = "No promo code entered."; else if (quote && quote.discount_name === "Promo code") { msg.textContent = `Promo code applied: −${quote.discount_percent}%.`; toast("Promo code applied"); }
    else if (quote) { msg.textContent = "No such promo code, or another discount is better."; }
  });

  function drawSummary() {
    const box = $("#summary");
    if (!cart.lines.length) { box.innerHTML = `<p class="muted">The order is empty.</p>`; return; }
    if (quoteError) { box.innerHTML = `<div class="inline-error"><span>${esc(quoteError)}</span><button class="btn sm ghost" type="button" id="retry-q">Repeat</button></div>`; const r = $("#retry-q"); r && r.addEventListener("click", requote); return; }
    if (!quote) { box.innerHTML = `<div class="skeleton" style="height:18px;margin-bottom:10px"></div><div class="skeleton" style="height:18px;margin-bottom:10px"></div><div class="skeleton" style="height:30px"></div>`; return; }
    box.innerHTML = `<div class="kv" style="gap:10px">
      <div><span>Items</span><span>${cart.count()}</span></div><div><span>Amount</span><span>${fmt(quote.subtotal)}</span></div>
      ${quote.discount_percent ? `<div><span>${esc(discountName(quote.discount_name))} −${quote.discount_percent}%</span><span>−${fmt(quote.discount_amount)}</span></div>` : ""}
      <div style="font-size:1.2rem;padding-top:10px;border-top:1px solid var(--line)"><span style="color:var(--ink)">To pay</span><span>${fmt(quote.total)}</span></div></div>
      <p class="hint" style="margin-top:12px">You pay the courier on receipt. Bonuses are added after delivery.</p>`;
  }

  /* ---------- validation ---------- */
  const setErr = (el, bad) => { const f = el.closest(".field"); f && f.classList.toggle("invalid", bad); el.setAttribute("aria-invalid", String(bad)); return bad; };
  const val = {
    1() { if (!cart.lines.length) { toast("Add at least one item", "error"); return false; } if (quoteError) { toast("Could not calculate the price. Please retry.", "error"); return false; } if (!quote) { toast("Calculating the price, one second"); return false; } return true; },
    2() {
      const bad = [setErr($("#f-name"), $("#f-name").value.trim().length < 2),
        setErr($("#f-phone"), $("#f-phone").value.replace(/\D/g, "").length !== 11),
        setErr($("#f-email"), !!$("#f-email").value && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test($("#f-email").value)),
        setErr($("#f-street"), $("#f-street").value.trim().length < 2), setErr($("#f-house"), !$("#f-house").value.trim())];
      const first = $$(".field.invalid .input", $('[data-step="2"]'))[0]; if (first) first.focus(); return !bad.some(Boolean);
    },
    3() {
      const d = dateEl.value, badDate = !d || d < dateEl.min || d > dateEl.max; setErr(dateEl, badDate);
      const noSlot = !form.slot || !form.slot.value; $("#slot-err").style.display = noSlot ? "block" : "none";
      if (badDate) dateEl.focus(); return !badDate && !noSlot;
    },
    4() { return true; },
    5() { const bad = !$("#f-agree").checked; $("#agree-err").style.display = bad ? "block" : "none"; return !bad; },
  };
  $$(".input", form).forEach((el) => el.addEventListener("input", () => el.closest(".field") && el.closest(".field").classList.remove("invalid")));

  /* ---------- navigation ---------- */
  function go(n) {
    step = n;
    $$(".step-panel").forEach((p) => p.classList.toggle("on", +p.dataset.step === n));
    $$("#progress li").forEach((li) => { const i = +li.dataset.p; li.classList.toggle("current", i === n); li.classList.toggle("done", i < n); li.setAttribute("aria-current", i === n ? "step" : "false"); });
    $("#back").style.visibility = n === 1 ? "hidden" : "visible";
    const next = $("#next"); next.textContent = n === TOTAL ? "Confirm order" : "Next"; next.classList.remove("is-loading");
    if (n === 5) drawReview();
    const head = $(`[data-step="${n}"] h2`); head.setAttribute("tabindex", "-1"); head.focus({ preventScroll: true });
    window.scrollTo({ top: Math.max(0, $("#progress").getBoundingClientRect().top + scrollY - 90), behavior: "smooth" });
  }
  $("#back").addEventListener("click", () => go(Math.max(1, step - 1)));
  $("#next").addEventListener("click", () => { if (!val[step]()) return; if (step < TOTAL) go(step + 1); else submit(); });
  form.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.tagName !== "TEXTAREA" && e.target.type !== "checkbox") { e.preventDefault(); $("#next").click(); } });

  function details() {
    const v = (id) => $("#" + id).value.trim();
    return { name: v("f-name"), phone: v("f-phone"), email: v("f-email"),
      address: { city: v("f-city"), street: v("f-street"), house: v("f-house"), apt: v("f-apt") },
      date: dateEl.value, slot: form.slot.value, receive: form.receive.value, payment: form.payment.value, comment: v("f-comment") };
  }
  function drawReview() {
    const d = details(), a = d.address;
    const dt = new Date(d.date + "T00:00").toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" });
    $("#review").innerHTML = `
      <dt>Items</dt><dd>${cart.lines.map((l) => `${esc(lineTitle(l))} × ${l.qty}`).join("<br>")}</dd>
      <dt>Contacts</dt><dd>${esc(d.name)}, ${esc(d.phone)}${d.email ? ", " + esc(d.email) : ""}</dd>
      <dt>Pickup address</dt><dd>${esc(a.city)}, ${esc(a.street)} ${esc(a.house)}${a.apt ? ", apt. " + esc(a.apt) : ""}</dd>
      <dt>Courier visit</dt><dd>${esc(dt)}, ${esc(d.slot)}</dd>
      <dt>Return method</dt><dd>${esc(RECV[d.receive])}</dd><dt>Payment</dt><dd>${esc(PAY[d.payment])}</dd>
      ${d.comment ? `<dt>Comment</dt><dd>${esc(d.comment)}</dd>` : ""}
      <dt>Total</dt><dd style="font-size:1.25rem">${quote ? fmt(quote.total) : "—"}</dd>`;
  }

  /* ---------- submit ---------- */
  async function submit() {
    const btn = $("#next"), err = $("#submit-error"); err.style.display = "none"; btn.classList.add("is-loading");
    const d = details();
    store.set("draft", { name: d.name, phone: d.phone, email: d.email, ...d.address });
    if ($("#f-save").checked && !addrs.some((a) => a.street === d.address.street && a.house === d.address.house)) {
      store.set("addresses", [...addrs, { id: "a" + Date.now(), label: "Address " + (addrs.length + 1), ...d.address }]);
    }
    try {
      const res = await fetch("/orders/new", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cart.payload()) });
      if (res.redirected || !(res.headers.get("content-type") || "").includes("json")) {
        btn.classList.remove("is-loading");
        return modal({ title: "Please log in", text: "Your session has ended. The cart is saved: log in and repeat checkout.", actions: [{ label: "Log in", kind: "", value: true, onClick: () => { location.href = "/login?next=/orders/new"; return false; } }] });
      }
      const data = await res.json();
      if (!data.ok) throw new Error(data.error || "Could not place the order.");
      store.set("order." + data.order_id, { ...d, createdAt: Date.now() });
      cart.clear(); toast("Order placed. The courier will contact you soon.");
      location.href = data.redirect;
    } catch (e) {
      btn.classList.remove("is-loading");
      err.style.display = "flex"; err.innerHTML = `<span>${esc(e.message === "Failed to fetch" ? "No connection to the server. Check your internet." : e.message)}</span>`;
      err.scrollIntoView({ block: "center", behavior: "smooth" });
    }
  }

  cart.on(() => requote());
  go(1); requote();
})();
