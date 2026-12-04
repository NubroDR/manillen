// Score entry helpers for the writable app (Scores invoeren).
// - Validates each game while typing, with the same rules the server applies
//   when saving (no equal scores, whole numbers from 0; a warning when neither
//   score reaches 101).
// - Asks once for confirmation before saving changed games in which neither
//   score reaches 101 (review R-23).
// - Keeps unsaved values as a draft in this browser per playday, so a dropped
//   VPN/Shiny connection or a reload does not lose typed scores. Each draft
//   remembers the saved value it was typed over; when another device saved a
//   different value meanwhile, the draft is not put back silently but offered
//   as a choice (review R-09). Drafts expire after two days. A draft value
//   that equals the saved value is dropped automatically.
// - Marks tables with unsaved changes and moves to the next field on Enter.
(() => {
  if (window.manillenScoreEntry) return;
  window.manillenScoreEntry = true;

  const draftPrefix = "manillen-score-draft:";
  const draftMaxAge = 2 * 24 * 60 * 60 * 1000;
  const currentDate = () => document.getElementById("score_entry_date")?.value || "";
  const draftKey = () => draftPrefix + currentDate();
  const isScoreInput = (element) => element instanceof HTMLInputElement
    && element.classList.contains("score-input");
  let conflicts = [];
  let confirmedGames = null;
  let pendingSave = null;

  // A draft is {value, base, at}: the typed value, the saved value it was
  // typed over and when. Older drafts were a plain string without a base.
  function normaliseDraft(entry) {
    if (typeof entry === "string") return { value: entry, base: "", at: Date.now() };
    if (entry && typeof entry.value === "string") {
      return {
        value: entry.value,
        base: typeof entry.base === "string" ? entry.base : "",
        at: Number(entry.at) || 0,
      };
    }
    return null;
  }

  function readDrafts() {
    let stored = {};
    try {
      stored = JSON.parse(window.localStorage.getItem(draftKey()) || "{}") || {};
    } catch (error) {
      return {};
    }
    const drafts = {};
    const oldest = Date.now() - draftMaxAge;
    for (const [id, entry] of Object.entries(stored)) {
      const draft = normaliseDraft(entry);
      if (draft && draft.at >= oldest) drafts[id] = draft;
    }
    return drafts;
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

  // "score_t2_g3_team1" -> "Tafel 2, spel 3" plus the team names of the field.
  function describeField(input) {
    const match = /^score_t(\d+)_g(\d+)_team[12]$/.exec(input.id);
    const where = match ? `Tafel ${match[1]}, spel ${match[2]}` : input.id;
    const team = input.closest(".score-side")?.querySelector(".score-team")?.textContent;
    return team ? `${where} (${team})` : where;
  }

  function setInput(input, value) {
    if (input.value === value) return;
    input.value = value;
    // Shiny's number binding listens to change/input events.
    input.dispatchEvent(new Event("change", { bubbles: true }));
  }

  function showConflicts(drafts) {
    const box = document.querySelector(".score-draft-conflict");
    if (!box) return;
    conflicts = conflicts.filter((id) => drafts[id] && document.getElementById(id));
    box.hidden = conflicts.length === 0;
    if (!conflicts.length) return;
    const text = box.querySelector(".score-draft-conflict-text");
    text.textContent = conflicts.length === 1
      ? "Op een ander toestel is intussen een andere score opgeslagen voor een veld "
        + "dat je hier niet had opgeslagen. Welke wil je houden?"
      : "Op een ander toestel zijn intussen andere scores opgeslagen voor velden "
        + "die je hier niet had opgeslagen. Welke wil je houden?";
    const list = box.querySelector(".score-draft-conflict-list");
    list.replaceChildren(...conflicts.map((id) => {
      const input = document.getElementById(id);
      const item = document.createElement("li");
      item.textContent = `${describeField(input)}: opgeslagen ${input.defaultValue || "leeg"}, `
        + `op dit toestel ${drafts[id].value || "leeg"}.`;
      return item;
    }));
  }

  function restoreDrafts() {
    const drafts = readDrafts();
    let restored = 0;
    conflicts = [];
    for (const [id, draft] of Object.entries(drafts)) {
      const input = document.getElementById(id);
      if (!isScoreInput(input)) continue;
      if (draft.value === input.defaultValue) {
        delete drafts[id];
        continue;
      }
      if (draft.base !== input.defaultValue) {
        // The saved value changed since this draft was typed (R-09).
        conflicts.push(id);
        continue;
      }
      setInput(input, draft.value);
      restored += 1;
    }
    writeDrafts(drafts);
    const notice = document.querySelector(".score-draft-notice");
    if (notice) notice.hidden = restored === 0;
    showConflicts(drafts);
    hideConfirm();
    document.querySelectorAll(".score-game").forEach(validateGame);
    refreshDirtyState();
  }

  function resolveConflicts(choice) {
    const drafts = readDrafts();
    let restored = 0;
    for (const id of conflicts) {
      const input = document.getElementById(id);
      if (!drafts[id] || !isScoreInput(input)) continue;
      if (choice === "mine") {
        drafts[id] = { value: drafts[id].value, base: input.defaultValue, at: Date.now() };
        setInput(input, drafts[id].value);
        validateGame(input.closest(".score-game"));
        restored += 1;
      } else {
        delete drafts[id];
      }
    }
    conflicts = [];
    writeDrafts(drafts);
    showConflicts(drafts);
    const notice = document.querySelector(".score-draft-notice");
    if (notice && restored) notice.hidden = false;
    refreshDirtyState();
  }

  // Changed, valid games in which neither score reaches 101 (R-23).
  function gamesWithout101() {
    const games = [];
    for (const game of document.querySelectorAll(".score-game")) {
      const inputs = [...game.querySelectorAll(".score-input")];
      const values = inputs.map((input) => input.value.trim());
      const changed = inputs.some((input) => input.value !== input.defaultValue);
      if (changed && gameMessage(values)?.[0] === "warning") {
        const table = game.closest(".score-table-card")?.dataset.table;
        games.push(`Tafel ${table}, spel ${game.dataset.game}: ${values[0]}–${values[1]}`);
      }
    }
    return games;
  }

  function hideConfirm() {
    const box = document.querySelector(".score-confirm");
    if (box) box.hidden = true;
    pendingSave = null;
  }

  document.addEventListener("click", (event) => {
    const choice = event.target.closest?.("[data-draft-choice]");
    if (choice) {
      resolveConflicts(choice.dataset.draftChoice);
      return;
    }
    const answer = event.target.closest?.("[data-score-confirm]");
    if (answer) {
      const button = pendingSave && document.getElementById(pendingSave);
      const games = gamesWithout101();
      hideConfirm();
      if (answer.dataset.scoreConfirm === "yes" && button) {
        confirmedGames = games.join("|");
        button.click();
      } else {
        document.querySelector(".score-game.has-warning .score-input")?.focus();
      }
      return;
    }
    const save = event.target.closest?.("#save_scores, #save_and_publish");
    if (!save) return;
    const games = gamesWithout101();
    if (!games.length || games.join("|") === confirmedGames) return;
    // Stop Shiny from seeing this click until the organiser confirms.
    event.preventDefault();
    event.stopImmediatePropagation();
    const box = document.querySelector(".score-confirm");
    if (!box) return;
    pendingSave = save.id;
    box.querySelector(".score-confirm-text").textContent = (games.length === 1
      ? "Bij dit spel haalt geen van beide scores 101: "
      : "Bij deze spellen haalt geen van beide scores 101: ")
      + games.join("; ") + ". Klopt dat?";
    box.hidden = false;
    box.querySelector('[data-score-confirm="no"]')?.focus();
  }, true);

  document.addEventListener("input", (event) => {
    const input = event.target;
    if (!isScoreInput(input)) return;
    const drafts = readDrafts();
    if (input.value !== input.defaultValue) {
      drafts[input.id] = { value: input.value, base: input.defaultValue, at: Date.now() };
    } else {
      delete drafts[input.id];
    }
    // Typing in a conflicting field answers the conflict for that field.
    conflicts = conflicts.filter((id) => id !== input.id);
    writeDrafts(drafts);
    showConflicts(drafts);
    hideConfirm();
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
