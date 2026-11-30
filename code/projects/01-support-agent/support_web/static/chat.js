const state = { conversationId: null, busy: false };
const $ = (id) => document.getElementById(id);
const SUGGESTIONS = [
  "Where is my order ORD-1001?",
  "Can I return the charger from ORD-1002? It works fine.",
  "Please cancel ORD-1006.",
  "How long do refunds take?",
];

function docName(chunkId) {
  const stem = chunkId.split("#")[0].replace(/^product-/, "");
  return stem.split("-").map((w) => w[0].toUpperCase() + w.slice(1)).join(" ")
    .replace("Faq", "FAQ").replace("Anc", "ANC").replace("65w", "65W");
}

// ---------- Sidebar ----------
async function loadSidebar() {
  const [conversations, orders, tickets] = await Promise.all([
    api("/api/conversations").then((r) => r.json()),
    api("/api/orders").then((r) => r.json()),
    api("/api/tickets").then((r) => r.json()),
  ]);
  const list = $("conversations");
  list.replaceChildren();
  for (const c of conversations) {
    const item = el("button", "item" + (c.id === state.conversationId ? " active" : ""));
    item.append(el("span", "title", c.title), el("span", "meta", timeAgo(c.updated_at)));
    item.addEventListener("click", () => openConversation(c.id));
    list.append(item);
  }
  if (!conversations.length) list.append(el("p", "small muted", "No conversations yet."));

  $("orders").replaceChildren(...orders.slice(0, 8).map((o) => {
    const card = el("div", "order");
    const top = el("div", "row");
    top.append(el("b", null, o.id), chip(o.status));
    card.append(top, el("div", "muted", `${o.item} · $${o.total.toFixed(2)}`),
      el("div", "muted", "Placed " + shortDate(o.placed_at)));
    return card;
  }));

  const ticketList = $("tickets");
  ticketList.replaceChildren(...tickets.map((t) => {
    const card = el("div", "order");
    const top = el("div", "row");
    top.append(el("b", null, "Ticket #" + t.id), chip(t.status));
    card.append(top, el("div", "muted", t.reason));
    if (t.resolution) card.append(el("div", null, "↳ " + t.resolution));
    return card;
  }));
  if (!tickets.length) ticketList.append(el("p", "small muted", "No tickets."));
}

// ---------- Messages ----------
function showEmpty() {
  const box = el("div", "empty");
  box.append(el("h2", null, "How can we help?"),
    el("p", "muted", "I can track orders, check and start returns, cancel recent orders, and answer questions from our help center. For anything else I'll bring in a person."));
  const chips = el("div", "suggestions");
  for (const text of SUGGESTIONS) {
    const b = el("button", "btn", text);
    b.addEventListener("click", () => send(text));
    chips.append(b);
  }
  box.append(chips);
  $("messages").replaceChildren(box);
}

function userMessage(text) {
  const msg = el("div", "msg user");
  msg.append(el("div", "bubble", text));
  return msg;
}

function renderAnswer(msg, answer) {
  msg.append(richText("bubble", answer.text ?? answer.content));
  const tickets = answer.tickets || (answer.escalated ? [null] : []);
  if (tickets.length) {
    const ids = tickets.filter(Boolean).map((t) => "#" + t).join(", ");
    msg.append(el("div", "banner",
      `🎫 Ticket ${ids} created. A person from our team will reply by email.`));
  }
  if (answer.citations && answer.citations.length) {
    const details = el("details", "sources");
    const good = answer.citations.filter((c) => c.verified).length;
    details.append(el("summary", null,
      `Sources (${answer.citations.length}) · ${good} checked against the help center`));
    for (const c of answer.citations) {
      const box = el("div", "source" + (c.verified ? "" : " unverified"));
      const head = el("div", "doc", docName(c.chunk_id));
      head.append(el("span", "badge", c.verified ? "verified" : "not found in source"));
      box.append(head, el("q", null, c.quote.replaceAll("**", "")));
      details.append(box);
    }
    msg.append(details);
  }
  if (answer.id) msg.append(feedbackButtons(answer.id, answer.feedback));
}

function feedbackButtons(messageId, current) {
  const row = el("div", "actions");
  for (const [rating, label] of [[1, "👍"], [-1, "👎"]]) {
    const b = el("button", "btn ghost" + (current === rating ? " chosen" : ""), label);
    b.title = rating === 1 ? "Helpful" : "Not helpful";
    b.addEventListener("click", async () => {
      await api(`/api/messages/${messageId}/feedback`, {
        method: "POST", body: JSON.stringify({ rating }),
      });
      row.querySelectorAll(".btn").forEach((x) => x.classList.remove("chosen"));
      b.classList.add("chosen");
    });
    row.append(b);
  }
  return row;
}

async function openConversation(id) {
  state.conversationId = id;
  $("sidebar").classList.remove("open");
  const history = await api(`/api/conversations/${id}/messages`).then((r) => r.json());
  const box = $("messages");
  box.replaceChildren();
  if (!history.length) showEmpty();
  for (const m of history) {
    if (m.role === "user") box.append(userMessage(m.content));
    else {
      const msg = el("div", "msg assistant");
      renderAnswer(msg, m);
      box.append(msg);
    }
  }
  box.scrollTop = box.scrollHeight;
  loadSidebar();
}

async function newConversation() {
  const c = await api("/api/conversations", { method: "POST" }).then((r) => r.json());
  state.conversationId = c.id;
  showEmpty();
  loadSidebar();
  $("input").focus();
}

// ---------- Sending, with streamed progress ----------
function handleEvent(event, msg, steps, thinking) {
  if (event.type === "step") steps.insertBefore(el("div", "step", event.label), thinking);
  if (event.type === "answer") { thinking.remove(); renderAnswer(msg, event); }
  if (event.type === "error") {
    thinking.remove();
    msg.append(el("div", "bubble error", event.message));
  }
}

async function send(text) {
  text = text.trim();
  if (!text || state.busy) return;
  state.busy = true;
  $("send").disabled = true;
  const box = $("messages");
  box.querySelector(".empty")?.remove();
  box.append(userMessage(text));
  const msg = el("div", "msg assistant");
  const steps = el("div", "steps");
  const thinking = el("div", "step live", "Thinking…");
  steps.append(thinking);
  msg.append(steps);
  box.append(msg);
  box.scrollTop = box.scrollHeight;

  try {
    if (!state.conversationId) {
      const c = await api("/api/conversations", { method: "POST" }).then((r) => r.json());
      state.conversationId = c.id;
    }
    const response = await api(`/api/conversations/${state.conversationId}/messages`, {
      method: "POST", body: JSON.stringify({ text }),
    });
    // Read the Server-Sent Events stream as it arrives.
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split("\n\n");
      buffer = parts.pop();
      for (const part of parts) {
        if (!part.startsWith("data: ")) continue;
        handleEvent(JSON.parse(part.slice(6)), msg, steps, thinking);
        box.scrollTop = box.scrollHeight;
      }
    }
  } catch (e) {
    msg.append(el("div", "bubble error", e.message));
  } finally {
    thinking.remove();
    if (!steps.children.length) steps.remove();
    state.busy = false;
    $("send").disabled = false;
    loadSidebar();
  }
}

// ---------- Wiring ----------
$("composer").addEventListener("submit", (e) => {
  e.preventDefault();
  const text = $("input").value;
  $("input").value = "";
  $("input").style.height = "";
  send(text);
});
$("input").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    $("composer").requestSubmit();
  }
});
$("input").addEventListener("input", (e) => {
  e.target.style.height = "";
  e.target.style.height = Math.min(e.target.scrollHeight, 160) + "px";
});
$("new-chat").addEventListener("click", newConversation);
$("logout").addEventListener("click", logout);
$("menu").addEventListener("click", () => $("sidebar").classList.toggle("open"));

(async () => {
  const me = await api("/api/me").then((r) => r.json());
  if (me.role !== "customer") { location.href = "/staff.html"; return; }
  $("who").textContent = me.name;
  const conversations = await api("/api/conversations").then((r) => r.json());
  if (conversations.length) openConversation(conversations[0].id);
  else { showEmpty(); loadSidebar(); }
})();
