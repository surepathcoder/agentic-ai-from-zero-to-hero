const form = document.getElementById("login-form");
const error = document.getElementById("error");

const FEATURES = [
  ["truck", "Delivery problems, solved", "Live tracking, late-delivery credits, and lost-package investigations."],
  ["undo", "Returns and warranty", "Checks the policy in code, then creates the return number for you."],
  ["globe", "Product advice with the web", "Compares our catalog and checks compatibility online, with sources."],
  ["phone", "A person when you need one", "Tickets, callbacks, and email summaries, linked to your chat."],
];

for (const [name, title, text] of FEATURES) {
  const item = el("div", "hero-feature");
  const body = el("div");
  body.append(el("b", null, title), el("span", null, text));
  item.append(icon(name), body);
  document.getElementById("features").append(item);
}

async function signIn(email, password) {
  error.classList.add("hidden");
  document.getElementById("submit").disabled = true;
  try {
    const response = await api("/api/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    const { role } = await response.json();
    location.href = role === "staff" ? "/staff.html" : "/chat.html";
  } catch (e) {
    error.textContent = e.message;
    error.classList.remove("hidden");
  } finally {
    document.getElementById("submit").disabled = false;
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  signIn(form.email.value, form.password.value);
});

document.querySelectorAll("[data-email]").forEach((button) => {
  button.addEventListener("click", () => {
    form.email.value = button.dataset.email;
    form.password.value = button.dataset.password;
    signIn(button.dataset.email, button.dataset.password);
  });
});
