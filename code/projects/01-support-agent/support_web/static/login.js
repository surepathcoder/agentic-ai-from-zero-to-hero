const form = document.getElementById("login-form");
const error = document.getElementById("error");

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
