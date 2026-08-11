document.addEventListener("DOMContentLoaded", () => {
  const existing = getSession();
  if (existing) {
    window.location.replace("eval.html");
    return;
  }

  const form = document.getElementById("login-form");
  const errorEl = document.getElementById("login-error");
  const submitBtn = document.getElementById("login-submit");

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    errorEl.hidden = true;
    errorEl.textContent = "";

    const login = form.login.value.trim();
    const password = form.password.value;

    if (!login || !password) {
      errorEl.textContent = "Введите логин и пароль";
      errorEl.hidden = false;
      return;
    }

    submitBtn.disabled = true;
    submitBtn.textContent = "Вход…";

    try {
      const data = await api("/api/login", {
        method: "POST",
        body: JSON.stringify({ login, password }),
      });
      setSession(data.login);
      window.location.href = "eval.html";
    } catch (err) {
      errorEl.textContent = err.message || "Не удалось войти";
      errorEl.hidden = false;
      submitBtn.disabled = false;
      submitBtn.textContent = "Войти";
    }
  });
});
