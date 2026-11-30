const $ = (id) => document.getElementById(id);
const view = { status: "open", kind: "", selected: null };
const KINDS = [["", "All types"], ["general", "General"], ["lost_package", "Lost package"],
  ["warranty", "Warranty"], ["price_match", "Price match"]];

function plural(n, word) {
  return `${n} ${word}${n === 1 ? "" : "s"}`;
}

function percent(part, whole) {
  return whole ? Math.round((100 * part) / whole) + "%" : "–";
}

function stat(iconName, tone, label, value, sub) {
  const box = el("div", "stat");
  const badge = el("div", "card-icon " + tone);
  badge.append(icon(iconName));
  const body = el("div");
  body.append(el("div", "label", label), el("div", "value", value));
  if (sub) body.append(el("div", "sub", sub));
  box.append(badge, body);
  return box;
}

async function loadStats() {
  const s = await api("/api/staff/stats").then((r) => r.json());
  const rated = s.helpful + s.not_helpful;
  $("stats").replaceChildren(
    stat("ticket", "warn", "Open tickets", s.open_tickets),
    stat("chat", "", "Conversations", s.conversations, plural(s.answers, "answer")),
    stat("sparkle", "ok", "Solved by Nova", percent(s.answers - s.escalated, s.answers), `${s.escalated} handed to a person`),
    stat("file", "teal", "Sources verified", percent(s.verified, s.with_citations), plural(s.with_citations, "answer") + " with sources"),
    stat("undo", "", "Returns · callbacks", `${s.returns} · ${s.callbacks}`, money(s.credits) + " credited"),
    stat("clock", "", "Avg. reply", s.avg_latency_ms ? (s.avg_latency_ms / 1000).toFixed(1) + " s" : "–", `${percent(s.helpful, rated)} helpful`),
  );
}

function filters() {
  const head = $("filters");
  head.replaceChildren(el("h2", null, "Tickets"));
  for (const [status, label] of [["open", "Open"], ["resolved", "Resolved"], ["all", "All"]]) {
    const tab = el("button", "tab" + (view.status === status ? " active" : ""), label);
    tab.addEventListener("click", () => { view.status = status; filters(); loadTickets(); });
    head.append(tab);
  }
  head.append(el("span", "spacer"));
  for (const [kind, label] of KINDS) {
    const tab = el("button", "tab" + (view.kind === kind ? " active" : ""), label);
    tab.addEventListener("click", () => { view.kind = kind; filters(); loadTickets(); });
    head.append(tab);
  }
}

async function loadTickets() {
  const query = `status=${view.status}` + (view.kind ? `&kind=${view.kind}` : "");
  const tickets = await api(`/api/staff/tickets?${query}`).then((r) => r.json());
  $("no-tickets").classList.toggle("hidden", tickets.length > 0);
  $("tickets").replaceChildren(...tickets.map((t) => {
    const row = el("tr", t.id === view.selected ? "active" : "");
    const kind = el("td");
    kind.append(pill(t.kind));
    const status = el("td");
    status.append(pill(t.status));
    row.append(el("td", null, t.id), el("td", "nowrap", t.customer_name), kind,
      el("td", null, t.reason), el("td", "nowrap", t.order_id || "–"),
      el("td", "nowrap", timeAgo(t.created_at)), status);
    row.addEventListener("click", () => showTicket(t.id));
    return row;
  }));
}

function kv(pairs) {
  const list = el("dl", "kv");
  for (const [key, value] of pairs) list.append(el("dt", null, key), el("dd", null, value ?? "–"));
  return list;
}

async function showTicket(id) {
  view.selected = id;
  const { ticket, order, messages } = await api(`/api/staff/tickets/${id}`).then((r) => r.json());
  const box = $("detail");
  const head = el("div", "ctx-row");
  head.append(el("h2", null, `Ticket #${ticket.id}`), pill(ticket.kind));
  box.replaceChildren(head, pill(ticket.status));
  box.append(kv([
    ["Customer", `${ticket.customer_name} (${ticket.customer_id})`],
    ["Email", ticket.customer_email],
    ["Reason", ticket.reason],
    ["Created", dateTime(ticket.created_at)],
  ]));
  if (order) {
    box.append(el("div", "section-title", "Order"), kv([
      ["Order", order.id], ["Item", order.item], ["Status", order.status],
      ["Total", money(order.total)], ["Delivered", order.delivered_on],
      ["Tracking", order.tracking_number], ["Ship to", order.shipping_address],
    ]));
  }
  box.append(el("div", "section-title", "Conversation with Nova"));
  const transcript = el("div", "transcript");
  for (const m of messages) {
    const line = el("div", "line");
    line.append(el("b", null, m.role === "user" ? ticket.customer_name : "Nova"), richText(null, m.content));
    transcript.append(line);
  }
  if (!messages.length) transcript.append(el("p", "small muted", "Created before the chat app, or by email."));
  box.append(transcript);
  transcript.scrollTop = transcript.scrollHeight;

  if (ticket.status === "open") {
    const form = el("form", "field");
    const area = el("textarea");
    area.rows = 3;
    area.required = true;
    area.minLength = 3;
    area.placeholder = "What did you do? The customer sees this note.";
    const button = el("button", "btn primary", "Resolve ticket");
    button.type = "submit";
    form.append(area, button);
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      button.disabled = true;
      await api(`/api/staff/tickets/${id}/resolve`, { method: "POST", body: JSON.stringify({ resolution: area.value }) });
      await Promise.all([loadTickets(), loadStats()]);
      showTicket(id);
    });
    box.append(form);
  } else {
    box.append(kv([["Resolution", ticket.resolution], ["By", ticket.resolved_by]]));
  }
  loadTickets();
}

function table(title, iconName, columns, items) {
  const panel = el("div", "panel");
  const head = el("div", "panel-head");
  const badge = el("div", "card-icon");
  badge.append(icon(iconName));
  head.append(badge, el("h2", null, title), el("span", "muted small", plural(items.length, "item")));
  panel.append(head);
  if (!items.length) { panel.append(el("p", "empty-state", "Nothing yet.")); return panel; }
  const wrap = el("div", "table-wrap");
  const t = el("table");
  const tr = el("tr");
  for (const [label] of columns) tr.append(el("th", null, label));
  const thead = el("thead");
  thead.append(tr);
  const tbody = el("tbody");
  for (const item of items) {
    const row = el("tr");
    for (const [, get] of columns) row.append(el("td", null, get(item)));
    tbody.append(row);
  }
  t.append(thead, tbody);
  wrap.append(t);
  panel.append(wrap);
  return panel;
}

async function loadActivity() {
  const a = await api("/api/staff/activity").then((r) => r.json());
  const box = $("view-activity");
  box.className = "";
  box.replaceChildren(
    el("h1", null, "What Nova did for customers"),
    table("Returns authorized", "undo", [["RA", (r) => r.ra_number], ["Customer", (r) => r.customer_name],
      ["Order", (r) => r.order_id], ["Fee", (r) => money(r.fee)], ["Status", (r) => STATUS_LABELS[r.status] || r.status],
      ["When", (r) => dateTime(r.created_at)]], a.returns),
    table("Callbacks booked", "phone", [["When", (r) => dateTime(r.slot)], ["Customer", (r) => r.customer_name],
      ["Topic", (r) => r.topic], ["Status", (r) => r.status]], a.callbacks),
    table("Delivery credits", "credit", [["Customer", (r) => r.customer_name], ["Order", (r) => r.order_id],
      ["Amount", (r) => money(r.amount)], ["Reason", (r) => r.reason.replace("_", " ")], ["When", (r) => dateTime(r.created_at)]], a.credits),
    table("Emails sent", "mail", [["To", (r) => r.to_email], ["Subject", (r) => r.subject],
      ["Preview", (r) => r.body.slice(0, 90) + (r.body.length > 90 ? "…" : "")], ["When", (r) => dateTime(r.created_at)]], a.emails),
  );
  box.style.display = "grid";
  box.style.gap = "16px";
}

function nav(active) {
  const items = [["tickets", "ticket", "Tickets"], ["activity", "sparkle", "Agent activity"]];
  $("nav").replaceChildren(...items.map(([key, iconName, label]) => {
    const b = el("button", "item" + (active === key ? " active" : ""));
    const text = el("span", "text");
    text.append(el("span", "title", label));
    b.append(icon(iconName), text);
    b.addEventListener("click", () => show(key));
    return b;
  }));
}

function show(key) {
  nav(key);
  $("view-tickets").classList.toggle("hidden", key !== "tickets");
  $("view-activity").classList.toggle("hidden", key !== "activity");
  if (key === "activity") loadActivity();
  else loadTickets();
}

$("logout").addEventListener("click", logout);

(async () => {
  const me = await api("/api/me").then((r) => r.json());
  if (me.role !== "staff") { location.href = "/chat.html"; return; }
  $("who").append(el("span", "avatar nova", initials(me.name)), el("span", null, me.name));
  filters();
  show("tickets");
  loadStats();
})();
