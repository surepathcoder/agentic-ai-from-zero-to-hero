const $ = (id) => document.getElementById(id);
let currentStatus = "open";
let selected = null;

function stat(label, value, sub) {
  const card = el("div", "card stat");
  card.append(el("div", "label", label), el("div", "value", value));
  if (sub) card.append(el("div", "sub", sub));
  return card;
}

function plural(n, word) {
  return `${n} ${word}${n === 1 ? "" : "s"}`;
}

function percent(part, whole) {
  return whole ? Math.round((100 * part) / whole) + "%" : "–";
}

async function loadStats() {
  const s = await api("/api/staff/stats").then((r) => r.json());
  const rated = s.helpful + s.not_helpful;
  $("stats").replaceChildren(
    stat("Open tickets", s.open_tickets),
    stat("Conversations", s.conversations, plural(s.answers, "answer")),
    stat("Escalation rate", percent(s.escalated, s.answers), `${s.escalated} handed to a person`),
    stat("Citations verified", percent(s.verified, s.with_citations), plural(s.with_citations, "answer") + " with sources"),
    stat("Helpful", percent(s.helpful, rated), plural(rated, "rating")),
    stat("Avg. reply time", s.avg_latency_ms ? (s.avg_latency_ms / 1000).toFixed(1) + " s" : "–"),
  );
}

async function loadTickets() {
  const tickets = await api(`/api/staff/tickets?status=${currentStatus}`).then((r) => r.json());
  $("no-tickets").classList.toggle("hidden", tickets.length > 0);
  $("tickets").replaceChildren(...tickets.map((t) => {
    const row = el("tr", t.id === selected ? "active" : "");
    const status = el("td");
    status.append(chip(t.status));
    row.append(el("td", null, t.id), el("td", null, t.customer_name),
      el("td", null, t.reason), el("td", "nowrap", t.order_id || "–"),
      el("td", "nowrap", timeAgo(t.created_at)), status);
    row.addEventListener("click", () => showTicket(t.id));
    return row;
  }));
}

function kv(pairs) {
  const list = el("dl", "kv");
  for (const [key, value] of pairs) {
    list.append(el("dt", null, key), el("dd", null, value ?? "–"));
  }
  return list;
}

async function showTicket(id) {
  selected = id;
  const { ticket, order, messages } = await api(`/api/staff/tickets/${id}`).then((r) => r.json());
  const box = $("detail");
  box.replaceChildren(el("h2", null, `Ticket #${ticket.id}`), chip(ticket.status));
  box.append(kv([
    ["Customer", `${ticket.customer_name} (${ticket.customer_id})`],
    ["Email", ticket.customer_email],
    ["Reason", ticket.reason],
    ["Created", new Date(ticket.created_at).toLocaleString()],
  ]));
  if (order) {
    box.append(el("h3", "small muted", "ORDER"), kv([
      ["Order", order.id], ["Item", order.item], ["Status", order.status],
      ["Total", "$" + order.total.toFixed(2)],
      ["Delivered", order.delivered_on], ["Tracking", order.tracking_number],
    ]));
  }
  box.append(el("h3", "small muted", "CONVERSATION"));
  const transcript = el("div", "transcript");
  for (const m of messages) {
    const line = el("div", "line");
    line.append(el("b", null, m.role === "user" ? ticket.customer_name : "Assistant"),
      richText(null, m.content));
    transcript.append(line);
  }
  if (!messages.length) transcript.append(el("p", "small muted", "Created before the chat app, or by email."));
  box.append(transcript);
  transcript.scrollTop = transcript.scrollHeight;

  if (ticket.status === "open") {
    const form = el("form");
    const area = el("textarea");
    area.rows = 3;
    area.required = true;
    area.minLength = 3;
    area.placeholder = "What did you do? (the customer sees this)";
    const button = el("button", "btn primary", "Resolve ticket");
    button.type = "submit";
    form.className = "field";
    form.append(area, button);
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      button.disabled = true;
      await api(`/api/staff/tickets/${id}/resolve`, {
        method: "POST", body: JSON.stringify({ resolution: area.value }),
      });
      await Promise.all([loadTickets(), loadStats()]);
      showTicket(id);
    });
    box.append(form);
  } else {
    box.append(kv([["Resolution", ticket.resolution], ["By", ticket.resolved_by]]));
  }
  loadTickets();
}

document.querySelectorAll("[data-status]").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll("[data-status]").forEach((t) => t.classList.remove("active"));
    tab.classList.add("active");
    currentStatus = tab.dataset.status;
    loadTickets();
  });
});
$("logout").addEventListener("click", logout);

(async () => {
  const me = await api("/api/me").then((r) => r.json());
  if (me.role !== "staff") { location.href = "/chat.html"; return; }
  $("who").textContent = me.name;
  await Promise.all([loadStats(), loadTickets()]);
})();
