// Shared helpers. Every value from the server is inserted with
// textContent, never innerHTML, so replies can't inject HTML.
async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
  });
  if (response.status === 401 && !path.endsWith("/login")) {
    location.href = "/login.html";
    throw new Error("Not signed in");
  }
  if (!response.ok) {
    let detail = response.statusText;
    try { detail = (await response.json()).detail || detail; } catch {}
    throw new Error(typeof detail === "string" ? detail : "Request failed");
  }
  return response;
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

function shortDate(iso) {
  if (!iso) return "";
  const date = new Date(iso.length === 10 ? iso + "T12:00:00" : iso);
  return date.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

function timeAgo(iso) {
  const seconds = (Date.now() - new Date(iso).getTime()) / 1000;
  if (seconds < 60) return "just now";
  if (seconds < 3600) return Math.floor(seconds / 60) + " min ago";
  if (seconds < 86400) return Math.floor(seconds / 3600) + " h ago";
  return shortDate(iso);
}

const STATUS_LABELS = {
  processing: "Processing", in_transit: "In transit", delivered: "Delivered",
  cancelled: "Cancelled", open: "Open", resolved: "Resolved",
};

function chip(status) {
  return el("span", "chip " + status, STATUS_LABELS[status] || status);
}

async function logout() {
  await fetch("/api/logout", { method: "POST" });
  location.href = "/login.html";
}

// **bold** only, built from text nodes, so it stays injection-safe.
function richText(className, text) {
  const node = el("div", className);
  String(text).split(/\*\*(.+?)\*\*/g).forEach((part, i) => {
    node.append(i % 2 ? el("strong", null, part) : document.createTextNode(part));
  });
  return node;
}
