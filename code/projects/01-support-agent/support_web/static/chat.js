const state = { conversationId: null, busy: false, me: null };
const $ = (id) => document.getElementById(id);

const ABILITIES = [
  ["truck", "Where's my stuff?", "Live tracking, late credits, lost packages", "My charger order still hasn't arrived. What's going on?"],
  ["undo", "Return or exchange", "Checks the policy and creates the return", "Can I return the charger from ORD-1002? It works fine."],
  ["globe", "Product advice", "Our catalog plus the web, with sources", "Will the VoltMax 65W charger fast-charge a MacBook Air M2?"],
  ["shield", "Something broke", "Warranty claims and troubleshooting", "My Aurora headphones from ORD-1007 won't pair anymore."],
  ["x", "Change an order", "Cancel or change the address within the rules", "I ordered smart bulbs by mistake a few minutes ago. Please cancel."],
  ["phone", "Talk to a person", "Tickets, callbacks, email summaries", "Can someone call me tomorrow afternoon about my orders?"],
];

function docName(id) {
  if (/^https?:\/\//.test(id)) {
    try { return new URL(id).hostname.replace(/^www\./, ""); } catch { return id; }
  }
  const stem = id.split("#")[0].replace(/^product-/, "");
  return stem.split("-").map((w) => w[0].toUpperCase() + w.slice(1)).join(" ")
    .replace("Faq", "FAQ").replace("Anc", "ANC").replace("65w", "65W");
}

// ---------- Side panels ----------
async function loadConversations() {
  const conversations = await api("/api/conversations").then((r) => r.json());
  const list = $("conversations");
  list.replaceChildren();
  for (const c of conversations) {
    const item = el("button", "item" + (c.id === state.conversationId ? " active" : ""));
    const text = el("span", "text");
    text.append(el("span", "title", c.title), el("span", "meta", timeAgo(c.updated_at)));
    item.append(icon("chat"), text);
    item.addEventListener("click", () => openConversation(c.id));
    list.append(item);
  }
  if (!conversations.length) list.append(el("p", "small muted", "Your conversations will appear here."));
  return conversations;
}

const STAGE = { processing: 1, in_transit: 3, delivered: 4, cancelled: 0 };

async function loadContext() {
  const [account, orders, tickets] = await Promise.all([
    api("/api/account").then((r) => r.json()),
    api("/api/orders").then((r) => r.json()),
    api("/api/tickets").then((r) => r.json()),
  ]);
  const box = $("context");
  box.replaceChildren();

  const profile = el("div", "ctx-card");
  const top = el("div", "profile");
  const who = el("div");
  who.append(el("b", null, account.name), el("div", "muted", `${account.tier} member since ${account.joined_on.slice(0, 4)}`));
  top.append(el("span", "avatar user", initials(account.name)), who);
  const stats = el("div", "stat-mini");
  for (const [value, label] of [[money(account.store_credit), "Refunds & credits"],
    [tickets.filter((t) => t.status === "open").length, "Open tickets"]]) {
    const s = el("div");
    s.append(el("b", null, value), el("span", null, label));
    stats.append(s);
  }
  profile.append(top, stats);
  box.append(el("div", "section-title", "Your account"), profile);

  box.append(el("div", "section-title", "Orders"));
  for (const o of orders.slice(0, 7)) {
    const c = el("div", "ctx-card");
    const row = el("div", "ctx-row");
    row.append(el("b", null, o.id), pill(o.status));
    const bar = el("div", "mini-progress");
    for (let i = 1; i <= 4; i++) bar.append(el("span", i <= STAGE[o.status] ? "on" : ""));
    c.append(row, el("div", "muted", `${o.item} · ${money(o.total)}`), bar);
    box.append(c);
  }

  if (account.returns.length || account.callbacks.length || tickets.length) {
    box.append(el("div", "section-title", "In progress"));
    for (const r of account.returns) {
      const c = el("div", "ctx-card");
      const row = el("div", "ctx-row");
      row.append(el("b", null, r.ra_number), pill(r.status));
      c.append(row, el("div", "muted", `Return for ${r.order_id}`));
      box.append(c);
    }
    for (const b of account.callbacks) {
      const c = el("div", "ctx-card");
      const row = el("div", "ctx-row");
      row.append(el("b", null, "Callback"), pill("booked"));
      c.append(row, el("div", "muted", `${dateTime(b.slot)} · ${b.topic}`));
      box.append(c);
    }
    for (const t of tickets.slice(0, 5)) {
      const c = el("div", "ctx-card");
      const row = el("div", "ctx-row");
      row.append(el("b", null, "Ticket #" + t.id), pill(t.status));
      c.append(row, el("div", "muted", t.reason));
      if (t.resolution) c.append(el("div", "small", "↳ " + t.resolution));
      box.append(c);
    }
  }

  box.append(el("div", "section-title", "What Nova remembers"));
  const mem = el("div", "ctx-card");
  if (!account.notes.length) mem.append(el("div", "muted", "Nothing yet. Tell Nova a preference and it will remember it."));
  for (const n of account.notes) {
    const row = el("div", "memory");
    const forget = el("button", null, "×");
    forget.title = "Forget this";
    forget.addEventListener("click", async () => {
      await api(`/api/notes/${n.id}`, { method: "DELETE" });
      loadContext();
    });
    row.append(icon("bookmark"), el("span", null, n.note), forget);
    mem.append(row);
  }
  box.append(mem);
}

function refreshSides() {
  loadConversations();
  loadContext();
}

// ---------- Messages ----------
function showWelcome() {
  const box = el("div", "welcome");
  const first = (state.me?.name || "").split(" ")[0];
  box.append(el("span", "avatar nova", "✦"), el("h2", null, `Hi ${first}, I'm Nova`),
    el("p", null, "Your Northwind support agent. Tell me what's wrong and I'll check your orders, our policies, and the web if needed, then fix it, asking you before I change anything."));
  const grid = el("div", "abilities");
  for (const [iconName, title, text, prompt] of ABILITIES) {
    const tile = el("button", "ability");
    const badge = el("div", "card-icon");
    badge.append(icon(iconName));
    const body = el("div");
    body.append(el("b", null, title), el("span", null, text));
    tile.append(badge, body);
    tile.addEventListener("click", () => send(prompt));
    grid.append(tile);
  }
  box.append(grid);
  $("messages").replaceChildren(box);
}

function userMessage(text) {
  const msg = el("div", "msg user");
  const body = el("div", "msg-body");
  body.append(el("div", "bubble", text));
  msg.append(el("span", "avatar user", initials(state.me?.name)), body);
  return msg;
}

function novaMessage() {
  const msg = el("div", "msg nova");
  const body = el("div", "msg-body");
  msg.append(el("span", "avatar nova", "✦"), body);
  return { msg, body };
}

function workPanel(open) {
  const details = el("details", "work");
  details.open = open;
  const summary = el("summary");
  const label = el("span", null, "Nova is working");
  const count = el("span", "count", "");
  summary.append(icon("sparkle"), label, count);
  const steps = el("div", "steps");
  details.append(summary, steps);
  return { details, label, count, steps };
}

function countSteps(work) {
  const n = work.steps.querySelectorAll(".step").length;
  work.count.textContent = `· ${n} step${n === 1 ? "" : "s"}`;
}

function addStep(work, text, live) {
  const step = el("div", "step" + (live ? " live" : ""));
  step.append(el("span", "dot", live ? "" : "✓"), el("span", null, text));
  work.steps.append(step);
  countSteps(work);
  return step;
}

function renderAnswer(body, answer, latest) {
  const line = el("div", "name-line", "Nova");
  if (answer.verified === true) line.append(pill("ok", "Sources verified"));
  const work = body.querySelector(".work");
  const anchor = work ? work.nextSibling : body.firstChild;
  body.insertBefore(line, anchor);
  body.insertBefore(richText("bubble", answer.text ?? answer.content), anchor);
  const tickets = answer.tickets || (answer.escalated ? [null] : []);
  if (tickets.length) {
    const ids = tickets.filter(Boolean).map((t) => "#" + t).join(", ");
    const banner = el("div", "banner");
    banner.append(icon("ticket"), el("span", null, `Ticket ${ids} is with our team. A person will follow up by email.`));
    body.append(banner);
  }
  if (answer.citations && answer.citations.length) {
    const details = el("details", "sources");
    const good = answer.citations.filter((c) => c.verified).length;
    details.append(el("summary", null, `Sources (${answer.citations.length}) · ${good} verified against the original text`));
    for (const c of answer.citations) {
      const box = el("div", "source" + (c.verified ? "" : " unverified"));
      const head = el("div", "doc");
      if (/^https?:\/\//.test(c.chunk_id)) {
        const a = el("a", null, docName(c.chunk_id));
        a.href = c.chunk_id; a.target = "_blank"; a.rel = "noopener noreferrer";
        head.append(icon("globe"), a);
      } else head.append(icon("file"), el("span", null, docName(c.chunk_id)));
      head.append(pill("ok", c.verified ? "verified" : "not found in source"));
      box.append(head, el("q", null, c.quote.replaceAll("**", "")));
      details.append(box);
    }
    body.append(details);
  }
  const footer = el("div", "footer-row");
  if (answer.id) footer.append(...feedbackButtons(answer.id, answer.feedback));
  body.append(footer);
  if (latest && answer.suggestions && answer.suggestions.length) {
    const chips = el("div", "suggestions");
    for (const s of answer.suggestions) {
      const b = el("button", "suggestion", s);
      b.addEventListener("click", () => send(s));
      chips.append(b);
    }
    body.append(chips);
  }
}

function feedbackButtons(messageId, current) {
  return [[1, "👍 Helpful"], [-1, "👎"]].map(([rating, label]) => {
    const b = el("button", "btn ghost" + (current === rating ? " chosen" : ""), label);
    b.addEventListener("click", async () => {
      await api(`/api/messages/${messageId}/feedback`, { method: "POST", body: JSON.stringify({ rating }) });
      b.parentElement.querySelectorAll(".btn").forEach((x) => x.classList.remove("chosen"));
      b.classList.add("chosen");
    });
    return b;
  });
}

function clearSuggestions() {
  document.querySelectorAll(".suggestions").forEach((s) => s.remove());
}

async function openConversation(id) {
  state.conversationId = id;
  $("sidebar").classList.remove("open");
  const history = await api(`/api/conversations/${id}/messages`).then((r) => r.json());
  const box = $("messages");
  box.replaceChildren();
  if (!history.length) showWelcome();
  history.forEach((m, i) => {
    if (m.role === "user") return box.append(userMessage(m.content));
    const { msg, body } = novaMessage();
    const last = i === history.length - 1;
    const cards = el("div", "cards");
    for (const c of m.cards) {
      if (c.tool === "approval") continue;
      const node = renderCard(c.tool, c.data);
      if (node) cards.append(node);
    }
    if (cards.children.length) body.append(cards);
    const approval = m.cards.find((c) => c.tool === "approval");
    if (approval) body.append(approvalCard(approval.data.actions, last));
    if (m.content) renderAnswer(body, m, last);
    box.append(msg);
  });
  box.scrollTop = box.scrollHeight;
  refreshSides();
}

async function newConversation() {
  const c = await api("/api/conversations", { method: "POST" }).then((r) => r.json());
  state.conversationId = c.id;
  showWelcome();
  loadConversations();
  $("input").focus();
}

// ---------- Approvals: nothing changes until the customer clicks ----------
function approvalCard(actions, active) {
  const box = el("div", "card approval");
  const head = el("div", "card-head");
  const badge = el("div", "card-icon warn");
  badge.append(icon("shield"));
  const titles = el("div");
  titles.append(el("div", "card-title", "Nova would like to do this for you"),
    el("div", "card-sub", "Nothing changes until you approve."));
  head.append(badge, titles);
  const list = el("ul", "approval-list");
  for (const a of actions) {
    const li = el("li");
    li.append(icon("check"), el("span", null, a.label));
    list.append(li);
  }
  box.append(head, list);
  const row = el("div", "approval-actions");
  if (active) {
    const yes = el("button", "btn primary", actions.length > 1 ? "Approve all" : "Approve");
    const no = el("button", "btn", "Decline");
    const decide = (approve) => {
      row.replaceChildren(pill(approve ? "ok" : "cancelled", approve ? "Approved" : "Declined"));
      streamTurn(`/api/conversations/${state.conversationId}/decision`, { approve });
    };
    yes.addEventListener("click", () => decide(true));
    no.addEventListener("click", () => decide(false));
    row.append(yes, no, el("span", "small muted", "or reply in your own words"));
  } else {
    row.append(el("span", "small muted", "Answered"));
  }
  box.append(row);
  return box;
}

// ---------- Sending, with streamed progress, cards, and approvals ----------
async function send(text) {
  text = text.trim();
  if (!text || state.busy) return;
  document.querySelectorAll(".approval-actions .btn").forEach((b) => {
    b.parentElement.replaceChildren(el("span", "small muted", "You replied instead"));
  });
  $("messages").querySelector(".welcome")?.remove();
  $("messages").append(userMessage(text));
  if (!state.conversationId) {
    const c = await api("/api/conversations", { method: "POST" }).then((r) => r.json());
    state.conversationId = c.id;
  }
  await streamTurn(`/api/conversations/${state.conversationId}/messages`, { text });
}

async function streamTurn(url, payload) {
  if (state.busy) return;
  state.busy = true;
  $("send").disabled = true;
  clearSuggestions();
  const box = $("messages");
  const { msg, body } = novaMessage();
  const work = workPanel(true);
  const cards = el("div", "cards");
  const thinking = el("div", "thinking");
  const dots = el("span", "typing");
  dots.append(el("i"), el("i"), el("i"));
  thinking.append(dots, el("span", null, "Nova is working on it…"));
  body.append(thinking);
  box.append(msg);
  box.scrollTop = box.scrollHeight;
  let live = null;
  const finishStep = () => {
    if (live) { live.classList.remove("live"); live.querySelector(".dot").textContent = "✓"; }
  };

  const handle = (event) => {
    if (event.type === "step") {
      if (!work.details.isConnected) body.insertBefore(work.details, thinking);
      finishStep();
      live = addStep(work, event.label, true);
    } else if (event.type === "card") {
      const node = renderCard(event.tool, event.data);
      if (node) {
        if (!cards.isConnected) body.insertBefore(cards, thinking);
        cards.append(node);
      }
    } else if (event.type === "approval") {
      thinking.remove();
      body.append(approvalCard(event.actions, true));
    } else if (event.type === "answer") {
      thinking.remove();
      renderAnswer(body, event, true);
    } else if (event.type === "error") {
      thinking.remove();
      body.append(el("div", "bubble error", event.message));
    }
    box.scrollTop = box.scrollHeight;
  };

  try {
    const response = await api(url, { method: "POST", body: JSON.stringify(payload) });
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
        if (part.startsWith("data: ")) handle(JSON.parse(part.slice(6)));
      }
    }
  } catch (e) {
    thinking.remove();
    body.append(el("div", "bubble error", e.message));
  } finally {
    thinking.remove();
    finishStep();
    work.label.textContent = "How Nova worked on it";
    work.details.open = false;
    countSteps(work);
    state.busy = false;
    $("send").disabled = false;
    refreshSides();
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
  state.me = await api("/api/me").then((r) => r.json());
  if (state.me.role !== "customer") { location.href = "/staff.html"; return; }
  const who = $("who");
  who.append(el("span", "avatar user", initials(state.me.name)), el("span", null, state.me.name));
  const conversations = await loadConversations();
  if (conversations.length) openConversation(conversations[0].id);
  else { showWelcome(); loadContext(); }
})();
