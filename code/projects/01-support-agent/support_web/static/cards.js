// Cards drawn from tool results, so customers see real data, not just text.

function card(iconName, tone, title, sub, status) {
  const box = el("div", "card");
  const head = el("div", "card-head");
  const badge = el("div", "card-icon " + (tone || ""));
  badge.append(icon(iconName));
  const titles = el("div");
  titles.append(el("div", "card-title", title));
  if (sub) titles.append(el("div", "card-sub", sub));
  head.append(badge, titles);
  if (status) head.append(status);
  box.append(head);
  return box;
}

function kvList(pairs) {
  const list = el("dl", "kv");
  for (const [key, value] of pairs) {
    if (value === undefined || value === null || value === "") continue;
    list.append(el("dt", null, key), el("dd", null, String(value)));
  }
  return list;
}

function alertBox(tone, text) {
  const box = el("div", "alert " + tone);
  box.append(icon(tone === "ok" ? "check" : "alert"), el("span", null, text));
  return box;
}

function refused(iconName, title, reason) {
  const box = card(iconName, "bad", title, null, pill("bad", "Not possible"));
  box.append(el("div", null, reason));
  return box;
}

const STAGES = ["Placed", "Shipped", "In transit", "Delivered"];

function progressBar(status, stuck) {
  const reached = { processing: 1, in_transit: 3, delivered: 4, cancelled: 1 }[status] || 1;
  const bar = el("div", "progress");
  STAGES.forEach((name, i) => {
    const step = el("div", i < reached ? "on" : "", name);
    if (stuck && i === reached - 1) step.className = "on stuck";
    bar.append(step);
  });
  return bar;
}

const RENDER = {
  track_order(d) {
    const stuck = d.days_without_scan >= 7;
    const box = card("truck", stuck ? "warn" : "teal", `${d.order_id} · ${d.item}`,
      d.tracking_number ? `Tracking ${d.tracking_number}` : "Not shipped yet", pill(d.status));
    box.append(progressBar(d.status, stuck));
    const list = el("ol", "timeline");
    for (const e of d.events || []) {
      const li = el("li");
      li.append(el("time", null, dateTime(e.at)), document.createTextNode(e.event));
      list.append(li);
    }
    box.append(list);
    box.append(kvList([["Ship to", d.ship_to], ["Expected by", d.expected_by && shortDate(d.expected_by)]]));
    if (stuck) box.append(alertBox("warn", `No tracking update for ${d.days_without_scan} days.`));
    else if (d.business_days_late > 0) box.append(alertBox("warn", `${d.business_days_late} business days late.`));
    return box;
  },
  get_my_order(d) {
    const box = card("box", "", `${d.id} · ${d.item}`, `Placed ${shortDate(d.placed_at)}`, pill(d.status));
    box.append(kvList([["Total", money(d.total)], ["Delivered", d.delivered_on && shortDate(d.delivered_on)],
      ["Tracking", d.tracking_number], ["Ship to", d.shipping_address]]));
    return box;
  },
  list_my_orders(d) {
    const box = card("bag", "", "Your recent orders", `${d.length} orders`);
    const rowsBox = el("div", "order-rows");
    for (const o of d) {
      const row = el("div", "order-row");
      row.append(el("b", null, o.id), el("span", "grow muted", o.item), pill(o.status));
      rowsBox.append(row);
    }
    box.append(rowsBox);
    return box;
  },
  check_return_eligibility(d) {
    if (!d.eligible) {
      const box = card("undo", d.warranty_claim ? "warn" : "bad", "Return not possible",
        null, pill(d.warranty_claim ? "open" : "bad", d.warranty_claim ? "Warranty instead" : "Not eligible"));
      box.append(el("div", null, d.reason));
      return box;
    }
    const box = card("undo", "ok", "Eligible for return", `${d.days_since_delivery} days since delivery`, pill("ok", "Eligible"));
    box.append(kvList([["Return shipping", d.return_shipping_fee ? money(d.return_shipping_fee) : "Free"]]));
    return box;
  },
  start_return(d) {
    if (!d.created) return refused("undo", "Return not started", d.reason);
    const box = card("undo", "ok", "Return authorized", `${d.order_id} · ${d.item || ""}`, pill("ok", "RA issued"));
    box.append(el("div", "big-code", d.ra_number));
    box.append(kvList([["Send to", d.ship_to], ["Return shipping", d.return_shipping_fee ? money(d.return_shipping_fee) : "Free"],
      ["Estimated refund", d.refund_estimate !== undefined ? money(d.refund_estimate) : null]]));
    if (d.next_step) box.append(el("div", "note", d.next_step));
    return box;
  },
  cancel_order(d) {
    if (!d.cancelled) return refused("x", "Can't cancel this order", d.reason);
    const box = card("check", "ok", `Order ${d.order_id || ""} cancelled`, d.item, pill("cancelled"));
    if (d.refund !== undefined) box.append(kvList([["Refund", money(d.refund)], ["To", d.refund_to]]));
    return box;
  },
  change_shipping_address(d) {
    if (!d.changed) return refused("pin", "Address not changed", d.reason);
    const box = card("pin", "ok", `New address for ${d.order_id}`, null, pill("ok", "Updated"));
    box.append(kvList([["From", d.old_address], ["To", d.new_address]]));
    return box;
  },
  claim_late_delivery_credit(d) {
    if (!d.credited) return refused("credit", "No delivery credit", d.reason);
    const box = card("credit", "ok", "Delivery guarantee applied", d.order_id, pill("ok", "Credited"));
    box.append(el("div", "big-code", money(d.amount)));
    box.append(kvList([["Late by", d.business_days_late && `${d.business_days_late} business days`], ["Refund to", d.refund_to]]));
    return box;
  },
  report_lost_package(d) {
    if (!d.opened) return refused("alert", "Investigation not opened", d.reason);
    const box = card("search", "warn", "Carrier investigation opened", `Ticket #${d.ticket_id}`, pill("open"));
    if (d.next_step) box.append(el("div", null, d.next_step));
    return box;
  },
  start_warranty_claim(d) {
    if (!d.opened) return refused("shield", "Warranty claim not opened", d.reason);
    const box = card("shield", "ok", "Warranty claim opened", `Ticket #${d.ticket_id} · ${d.item}`, pill("warranty"));
    box.append(kvList([["Warranty left", `${d.warranty_days_left} days`]]));
    if (d.next_step) box.append(el("div", "note", d.next_step));
    return box;
  },
  request_price_match(d) {
    if (!d.requested) return refused("tag", "Price match not possible", d.reason);
    const box = card("tag", "ok", "Price match submitted", `Ticket #${d.ticket_id}`, pill("price_match"));
    box.append(kvList([["Our price", money(d.our_price)], ["Their price", money(d.competitor_price)], ["Difference", money(d.difference)]]));
    if (d.next_step) box.append(el("div", "note", d.next_step));
    return box;
  },
  get_my_account(d) {
    const box = card("user", "", d.name, `${d.tier} member since ${String(d.joined_on).slice(0, 4)}`);
    box.append(kvList([["Email", d.email], ["Address", d.address], ["Store credit", money(d.store_credit)],
      ["Open tickets", (d.open_tickets || []).length]]));
    return box;
  },
  remember_preference(d) {
    if (!d.saved) return refused("bookmark", "Not saved", d.reason);
    const box = card("bookmark", "teal", "Nova will remember this", d.note);
    return box;
  },
  schedule_callback(d) {
    if (!d.booked) return refused("calendar", "Callback not booked", d.reason);
    const box = card("phone", "ok", "Callback booked", d.slot, pill("booked"));
    box.append(kvList([["For", d.for], ["Topic", d.topic]]));
    return box;
  },
  email_me_summary(d) {
    const box = card("mail", "teal", "Summary emailed", `To ${d.to}`, pill("ok", "Sent"));
    box.append(el("div", "muted", d.subject));
    return box;
  },
  search_products(d) {
    const shown = d.slice(0, 3);
    const box = card("bag", "", "From our catalog", `Top ${shown.length} matches`);
    const grid = el("div", "products");
    for (const p of shown) {
      const item = el("div", "product");
      const thumb = el("div", "thumb");
      const art = { headphones: "headphones", earbuds: "earbuds", charger: "bolt", bulb: "bulb", "smart-home": "plug" };
      thumb.append(icon(art[p.item_type] || (/cable/i.test(p.item) ? "cable" : /ear tips|cushion/i.test(p.item) ? "headphones" : "box")));
      item.append(thumb, el("b", null, p.item));
      const row = el("div", "ctx-row");
      row.append(el("span", "price", money(p.price)), pill(p.in_stock ? "ok" : "bad", p.in_stock ? "In stock" : "Out of stock"));
      item.append(row, el("span", "stars", "★".repeat(Math.round(p.rating)) + `  ${p.rating}`));
      item.append(el("span", "small muted", p.summary));
      grid.append(item);
    }
    box.append(grid);
    return box;
  },
  web_search(d) {
    if (d.error) return refused("globe", "Web search failed", d.error);
    const box = card("globe", "teal", "Searched the web", `“${d.query}”`);
    const list = el("div", "results");
    for (const r of (d.results || []).slice(0, 4)) {
      const row = el("div", "result");
      let host = "";
      try { host = new URL(r.url).hostname.replace(/^www\./, ""); } catch {}
      row.append(el("div", "favicon", host[0] || "?"));
      const body = el("div");
      const a = el("a", null, r.title || host);
      if (/^https?:\/\//.test(r.url)) { a.href = r.url; a.target = "_blank"; a.rel = "noopener noreferrer"; }
      body.append(el("div", "domain", host), a, el("p", null, r.snippet));
      row.append(body);
      list.append(row);
    }
    box.append(list);
    return box;
  },
  read_webpage(d) {
    if (d.error) return refused("file", "Couldn't read the page", d.error);
    let host = "";
    try { host = new URL(d.url).hostname.replace(/^www\./, ""); } catch {}
    const box = card("file", "teal", d.title || host, host, pill("teal", "Read"));
    box.append(el("div", "small muted", (d.text || "").slice(0, 220) + "…"));
    return box;
  },
};

function renderCard(tool, data) {
  if (data && data.error && !RENDER[tool]?.handlesError) {
    if (!["web_search", "read_webpage"].includes(tool)) {
      return refused("alert", "Couldn't do that", data.error);
    }
  }
  try {
    return RENDER[tool] ? RENDER[tool](data) : null;
  } catch (e) {
    console.warn("card", tool, e);
    return null;
  }
}
