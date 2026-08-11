document.addEventListener("DOMContentLoaded", async () => {
  const session = requireAuth();
  if (!session) return;

  const progressLine = document.getElementById("progress-line");
  const evalMain = document.getElementById("eval-main");
  const donePanel = document.getElementById("done-panel");
  const card = document.getElementById("card");
  const fieldStimul = document.getElementById("field-stimul");
  const fieldRes = document.getElementById("field-res");
  const fieldTrans = document.getElementById("field-trans");
  const answerButtons = document.getElementById("answer-buttons");
  const errorEl = document.getElementById("eval-error");
  const logoutBtn = document.getElementById("logout-btn");
  const doneLogout = document.getElementById("done-logout");

  let materials = [];
  let evaluatedIds = new Set();
  let currentItem = null;
  let busy = false;

  function logout() {
    clearSession();
    window.location.href = "index.html";
  }

  logoutBtn.addEventListener("click", logout);
  doneLogout.addEventListener("click", logout);

  function showError(message) {
    errorEl.textContent = message;
    errorEl.hidden = !message;
  }

  function updateProgress() {
    const done = evaluatedIds.size;
    const total = materials.length;
    progressLine.textContent = `${session.login} · оценено ${done} из ${total}`;
  }

  function remainingItems() {
    return materials.filter((item) => !evaluatedIds.has(item.id));
  }

  function pickRandom(items) {
    return items[Math.floor(Math.random() * items.length)];
  }

  function setButtonsDisabled(disabled) {
    answerButtons.querySelectorAll("button").forEach((btn) => {
      btn.disabled = disabled;
    });
  }

  function fillCard(item) {
    fieldStimul.textContent = item.stimul || "—";
    fieldRes.textContent = item.res || "—";
    fieldTrans.textContent = item.trans_res || "—";
  }

  async function showNextCard() {
    const remaining = remainingItems();
    updateProgress();

    if (remaining.length === 0) {
      currentItem = null;
      evalMain.hidden = true;
      donePanel.hidden = false;
      return;
    }

    donePanel.hidden = true;
    evalMain.hidden = false;
    currentItem = pickRandom(remaining);

    card.classList.remove("is-leaving");
    card.classList.add("is-entering");
    fillCard(currentItem);
    await sleep(20);
    card.classList.remove("is-entering");
    setButtonsDisabled(false);
  }

  async function handleAnswer(answer, button) {
    if (busy || !currentItem) return;
    busy = true;
    showError("");
    setButtonsDisabled(true);
    button.classList.add("is-pressed");

    try {
      const result = await submitAnswer({
        login: session.login,
        id: currentItem.id,
        answer,
      });

      const ids = (result.progress && result.progress.evaluated_ids) || [];
      evaluatedIds = new Set(ids.map(Number));

      card.classList.add("is-leaving");
      await sleep(260);
      button.classList.remove("is-pressed");
      await showNextCard();
    } catch (err) {
      button.classList.remove("is-pressed");
      if (err.status === 409 && err.data && err.data.progress) {
        const ids = err.data.progress.evaluated_ids || [];
        evaluatedIds = new Set(ids.map(Number));
        await showNextCard();
      } else {
        showError(err.message || "Не удалось сохранить ответ");
        setButtonsDisabled(false);
      }
    } finally {
      busy = false;
    }
  }

  answerButtons.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-answer]");
    if (!button) return;
    handleAnswer(button.dataset.answer, button);
  });

  try {
    progressLine.textContent = "Загрузка материалов…";
    const [mats, progress] = await Promise.all([
      fetchMaterials(),
      fetchProgress(session.login),
    ]);
    materials = Array.isArray(mats) ? mats : [];
    evaluatedIds = new Set((progress.evaluated_ids || []).map(Number));
    await showNextCard();
  } catch (err) {
    progressLine.textContent = "Ошибка загрузки";
    showError(err.message || "Не удалось начать оценку");
    setButtonsDisabled(true);
  }
});
