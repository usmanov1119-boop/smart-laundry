/* order page: courier details (demo, from localStorage), repeat order, cancel confirmation */
(function () {
  "use strict";
  const { $, esc, store, cart, toast, confirm } = window.Laundry;
  const id = $("[data-order]").dataset.order;
  const PAY = { cash: "Cash to the courier", card: "Card to the courier", qr: "Kaspi QR to the courier" };
  const meta = store.get("order." + id, null);
  if (meta) {
    const a = meta.address, d = new Date(meta.date + "T00:00").toLocaleDateString("en-GB", { day: "numeric", month: "long" });
    $("#meta").innerHTML = `<div><span>Contact</span><span>${esc(meta.name)}<br>${esc(meta.phone)}</span></div>
      <div><span>Address</span><span>${esc(a.city)}, ${esc(a.street)} ${esc(a.house)}${a.apt ? ", apt. " + esc(a.apt) : ""}</span></div>
      <div><span>Pickup</span><span>${esc(d)}, ${esc(meta.slot)}</span></div>
      <div><span>Return</span><span>${meta.receive === "pickup" ? "Self pickup" : "By courier"}</span></div>
      <div><span>Payment</span><span>${esc(PAY[meta.payment] || "—")}</span></div>
      ${meta.comment ? `<div><span>Comment</span><span>${esc(meta.comment)}</span></div>` : ""}`;
  }
  const cancel = $("#cancel");
  if (cancel) cancel.addEventListener("click", async () => { if (await confirm("Cancel this order?", "Only an order in status “Accepted” can be cancelled. This cannot be undone.", "Cancel order", "danger")) $("#cancel-form").submit(); });
  const repeat = $("#repeat");
  if (repeat) repeat.addEventListener("click", async () => {
    repeat.classList.add("is-loading");
    try {
      const res = await fetch(`/api/orders/${id}/items`); const data = await res.json();
      if (!data.ok) throw new Error(data.error);
      cart.replace(data.items); toast("Items from the order added to your cart"); location.href = "/orders/new";
    } catch (e) { repeat.classList.remove("is-loading"); toast("Could not repeat the order. Please try again.", "error"); }
  });
})();
