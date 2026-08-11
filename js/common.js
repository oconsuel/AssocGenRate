const SESSION_KEY = "assocgenrate_session";

function getSession() {
  try {
    const raw = sessionStorage.getItem(SESSION_KEY);
    if (!raw) return null;
    const data = JSON.parse(raw);
    if (!data || typeof data.login !== "string" || !data.login) return null;
    return data;
  } catch {
    return null;
  }
}

function setSession(login) {
  sessionStorage.setItem(SESSION_KEY, JSON.stringify({ login }));
}

function clearSession() {
  sessionStorage.removeItem(SESSION_KEY);
}

function requireAuth() {
  const session = getSession();
  if (!session) {
    window.location.replace("login.html");
    return null;
  }
  return session;
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const error = new Error((data && data.error) || "Ошибка запроса");
    error.status = response.status;
    error.data = data;
    throw error;
  }

  return data;
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}
