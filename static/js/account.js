/* cabinet: tabs (URL hash), saved addresses, payment preference, profile, repeat order */
(function () {
  "use strict";
  const { $, $$, esc, store, cart, toast, modal, confirm } = window.Laundry;

  /* ---------- tabs ---------- */
  const tabs = $$("[role=tab]");
  function show(name, focus) {
    if (!tabs.some((t) => t.dataset.tab === name)) name = "overview";
    tabs.forEach((t) => { const on = t.dataset.tab === name; t.setAttribute("aria-selected", String(on)); t.tabIndex = on ? 0 : -1; $("#p-" + t.dataset.tab).hidden = !on; });
    if (focus) $("#t-" + name).focus();
  }
  tabs.forEach((t) => {
    t.addEventListener("click", () => { show(t.dataset.tab); history.replaceState(null, "", "#" + t.dataset.tab); });
    t.addEventListener("keydown", (e) => { const i = tabs.indexOf(t), d = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key]; if (d) { e.preventDefault(); const n = tabs[(i + d + tabs.length) % tabs.length]; n.click(); n.focus(); } });
  });
  addEventListener("hashchange", () => show(location.hash.slice(1)));
  show(location.hash.slice(1));

  /* ---------- repeat order ---------- */
  document.addEventListener("click", async (e) => {
    const b = e.target.closest("[data-repeat]"); if (!b) return;
    b.classList.add("is-loading");
    try {
      const res = await fetch(`/api/orders/${b.dataset.repeat}/items`); const data = await res.json();
      if (!data.ok) throw new Error(data.error);
      cart.replace(data.items); toast("Items added to your cart"); location.href = "/orders/new";
    } catch (err) { b.classList.remove("is-loading"); toast("Could not repeat the order. Please try again.", "error"); }
  });

  /* ---------- addresses ---------- */
  const list = $("#addr-list");
  const load = () => store.get("addresses", []);
  function drawAddr() {
    const a = load();
    list.innerHTML = a.length ? a.map((x) => `<div class="addr"><div><b>${esc(x.label)}</b><span class="muted">${esc(x.city)}, ${esc(x.street)} ${esc(x.house)}${x.apt ? ", apt. " + esc(x.apt) : ""}</span></div>
        <div class="acts"><button class="btn sm ghost" type="button" data-edit="${esc(x.id)}">Edit</button><button class="btn sm ghost" type="button" data-del="${esc(x.id)}">Delete</button></div></div>`).join("")
      : `<div class="state"><div class="ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 21s7-6.2 7-12a7 7 0 0 0-14 0c0 5.8 7 12 7 12z"/><circle cx="12" cy="9" r="2.5"/></svg></div><h3>No addresses yet</h3><p>Add an address and it will be filled in when you order.</p></div>`;
  }
  async function editAddr(existing) {
    const a = existing || { label: "", city: "Almaty", street: "", house: "", apt: "" };
    const cities = ["Almaty", "Astana", "Shymkent", "Talgar", "Other city"];
    const ok = await modal({
      title: existing ? "Edit address" : "New address",
      html: `<form id="addr-form" novalidate>
        <div class="field"><label for="a-label">Label</label><input class="input" id="a-label" value="${esc(a.label)}" placeholder="Home, work…" maxlength="30"><span class="err">Enter a label.</span></div>
        <div class="field"><label for="a-city">City</label><select class="input" id="a-city">${cities.map((c) => `<option ${c === a.city ? "selected" : ""}>${c}</option>`).join("")}</select></div>
        <div class="row"><div class="field"><label for="a-street">Street</label><input class="input" id="a-street" value="${esc(a.street)}"><span class="err">Enter the street.</span></div>
        <div class="field"><label for="a-house">Building</label><input class="input" id="a-house" value="${esc(a.house)}"><span class="err">Enter the building number.</span></div></div>
        <div class="field"><label for="a-apt">Apartment / office</label><input class="input" id="a-apt" value="${esc(a.apt)}"></div></form>`,
      actions: [{ label: "Cancel", value: false }, { label: "Save", kind: "", value: true, onClick: (root) => {
        const g = (id) => $("#" + id, root), bad = [["a-label"], ["a-street"], ["a-house"]].map(([id]) => { const f = g(id).closest(".field"), x = !g(id).value.trim(); f.classList.toggle("invalid", x); return x; });
        if (bad.some(Boolean)) return false;
        const rec = { id: a.id || "a" + Date.now(), label: g("a-label").value.trim(), city: g("a-city").value, street: g("a-street").value.trim(), house: g("a-house").value.trim(), apt: g("a-apt").value.trim() };
        const all = load(); const i = all.findIndex((x) => x.id === rec.id); i >= 0 ? (all[i] = rec) : all.push(rec); store.set("addresses", all);
      } }],
    });
    if (ok) { drawAddr(); toast("Address saved"); }
  }
  $("#addr-add").addEventListener("click", () => editAddr());
  list.addEventListener("click", async (e) => {
    const ed = e.target.closest("[data-edit]"), del = e.target.closest("[data-del]");
    if (ed) editAddr(load().find((x) => x.id === ed.dataset.edit));
    if (del && (await confirm("Delete the address?", "The address will be removed from your account.", "Delete", "danger"))) { store.set("addresses", load().filter((x) => x.id !== del.dataset.del)); drawAddr(); toast("Address deleted"); }
  });
  drawAddr();

  /* ---------- payment preference ---------- */
  const pay = store.get("payment", "cash");
  $$("#pay-opts input").forEach((r) => { r.checked = r.value === pay; r.addEventListener("change", () => { store.set("payment", r.value); toast("Default payment method saved"); }); });

  /* ---------- profile ---------- */
  const p = store.get("profile", {});
  $("#pr-name").value = p.name || ""; $("#pr-phone").value = p.phone || ""; $("#pr-email").value = p.email || "";
  $("#pr-phone").addEventListener("input", (e) => {
    let d = e.target.value.replace(/\D/g, ""); if (d.startsWith("8")) d = "7" + d.slice(1); if (d && !d.startsWith("7")) d = "7" + d; d = d.slice(0, 11);
    e.target.value = [d.slice(0, 1) && "+" + d.slice(0, 1), d.slice(1, 4), d.slice(4, 7), d.slice(7, 9), d.slice(9, 11)].filter(Boolean).join(" ");
  });
  $("#profile-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const name = $("#pr-name").value.trim(), phone = $("#pr-phone").value.trim(), email = $("#pr-email").value.trim();
    const bad = { name: name && name.length < 2, phone: phone && phone.replace(/\D/g, "").length !== 11, email: email && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email) };
    ["name", "phone", "email"].forEach((k) => $("#pr-" + k).closest(".field").classList.toggle("invalid", !!bad[k]));
    if (Object.values(bad).some(Boolean)) { toast("Check the highlighted fields", "error"); return; }
    store.set("profile", { name, phone, email }); toast("Profile saved");
  });
})();
