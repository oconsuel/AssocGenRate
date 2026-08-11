async function fetchMaterials() {
  const response = await fetch("data/materials.json", { cache: "no-store" });
  if (!response.ok) {
    throw new Error("Не удалось загрузить материалы");
  }
  return response.json();
}

async function fetchProgress(login) {
  const data = await api(`/api/progress?login=${encodeURIComponent(login)}`);
  return data.progress;
}

async function submitAnswer({ login, id, answer }) {
  return api("/api/answer", {
    method: "POST",
    body: JSON.stringify({ login, id, answer }),
  });
}
