// Score entry helpers for the writable app (Scores invoeren).
// - Validates each game while typing, with the same rules the server applies
//   when saving (no equal scores, whole numbers from 0; a warning when neither
//   score reaches 101).
// - Keeps unsaved values as a draft in this browser per playday, so a dropped
//   VPN/Shiny connection or a reload does not lose typed scores. A draft value
//   that equals the saved value is dropped automatically.
// - Marks tables with unsaved changes and moves to the next field on Enter.
(() => {
  if (window.manillenScoreEntry) return;
  window.manillenScoreEntry = true;

  const draftPrefix = "manillen-score-draft:";
  const currentDate = () => document.getElementById("score_entry_date")?.value || "";
  const draftKey = () => draftPrefix + currentDate();
  const isScoreInput = (element) => element instanceof HTMLInputElement
    && element.classList.contains("score-input");

  function readDrafts() {
    try {
      return JSON.parse(window.localStorage.getItem(draftKey()) || "{}") || {};
    } catch (error) {
      return {};
    }
  }

  function writeDrafts(drafts) {
    try {
      if (Object.keys(drafts).length) {
        window.localStorage.setItem(draftKey(), JSON.stringify(drafts));
      } else {
        window.localStorage.removeItem(draftKey());
      }
    } catch (error) {
      // Private mode or full storage: entry still works, only without drafts.
    }
  }

  function gameMessage(values) {
    if (values.some((value) => value === "")) return null;
    const numbers = values.map(Number);
    if (numbers.some((number) => !Number.isInteger(number) || number < 0)) {
      return ["error", "Gebruik gehele getallen vanaf 0."];
    }
    if (numbers[0] === numbers[1]) {
      return ["error", "Gelijke scores zijn niet toegestaan."];
    }
    if (numbers[0] < 101 && numbers[1] < 101) {
      return ["warning", "Geen van beide scores is 101 of hoger."];
    }
    return null;
  }

  function validateGame(game) {
    if (!game) return;
    const inputs = [...game.querySelectorAll(".score-input")];
    const result = gameMessage(inputs.map((input) => input.value.trim()));
    const message = game.querySelector(".score-game-message");
    game.classList.toggle("has-error", result?.[0] === "error");
    game.classList.toggle("has-warning", result?.[0] === "warning");
    for (const input of inputs) {
      input.setAttribute("aria-invalid", String(result?.[0] === "error"));
    }
    if (message) message.textContent = result ? result[1] : "";
  }

  function refreshDirtyState() {
    let dirtyTables = 0;
    for (const card of document.querySelectorAll(".score-table-card")) {
      const dirty = [...card.querySelectorAll(".score-input")]
        .some((input) => input.value !== input.defaultValue);
      card.classList.toggle("is-dirty", dirty);
      const badge = card.querySelector(".score-table-dirty");
      if (badge) badge.hidden = !dirty;
      const chip = document.querySelector(
        `.score-table-chip[data-table="${card.dataset.table}"]`,
      );
      chip?.classList.toggle("is-dirty", dirty);
      if (dirty) dirtyTables += 1;
    }
    const summary = document.querySelector(".score-unsaved-summary");
    if (summary) {
      summary.textContent = dirtyTables === 0
        ? ""
        : `${dirtyTables} ${dirtyTables === 1 ? "tafel" : "tafels"} met niet-opgeslagen scores.`;
    }
  }

  function restoreDrafts() {
    const drafts = readDrafts();
    let restored = 0;
    for (const [id, value] of Object.entries(drafts)) {
      const input = document.getElementById(id);
      if (!isScoreInput(input)) continue;
      if (value === input.defaultValue) {
        delete drafts[id];
        continue;
      }
      if (input.value !== value) {
        input.value = value;
        // Shiny's number binding listens to change/input events.
        input.dispatchEvent(new Event("change", { bubbles: true }));
      }
      restored += 1;
    }
    writeDrafts(drafts);
    const notice = document.querySelector(".score-draft-notice");
    if (notice) notice.hidden = restored === 0;
    document.querySelectorAll(".score-game").forEach(validateGame);
    refreshDirtyState();
  }

  document.addEventListener("input", (event) => {
    const input = event.target;
    if (!isScoreInput(input)) return;
    const drafts = readDrafts();
    if (input.value !== input.defaultValue) drafts[input.id] = input.value;
    else delete drafts[input.id];
    writeDrafts(drafts);
    validateGame(input.closest(".score-game"));
    refreshDirtyState();
  });

  document.addEventListener("keydown", (event) => {
    if (event.key !== "Enter" || !isScoreInput(event.target)) return;
    event.preventDefault();
    const inputs = [...document.querySelectorAll(".score-input")];
    const next = inputs[inputs.indexOf(event.target) + 1];
    if (next) next.focus();
    else document.getElementById("save_scores")?.focus();
  });

  // The score tables are a Shiny output: restore drafts once it has rendered
  // (after a date change, a save, or a reconnect/reload). Shiny triggers this
  // event through jQuery, so a native listener would not see it.
  window.jQuery?.(document).on("shiny:value", (event) => {
    if (event.name === "score_entry_tables") window.setTimeout(restoreDrafts, 0);
  });
})();
