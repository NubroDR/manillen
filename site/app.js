const routeLabels = {
  tussenstand: "Tussenstand",
  speeldagen: "Speeldagen",
  scores: "Scores",
  parenhistoriek: "Parenhistoriek",
  seizoenen: "Seizoenen",
  "hall-of-fame": "Hall of Fame",
  speler: "Speler",
};

const elements = {
  heading: document.querySelector("#view-heading"),
  kicker: document.querySelector("#view-kicker"),
  build: document.querySelector("#build-label"),
  controls: document.querySelector("#view-controls"),
  content: document.querySelector("#view-content"),
  navigation: document.querySelector("#primary-navigation"),
  menu: document.querySelector("#navigation-toggle"),
  themeToggle: document.querySelector("#theme-toggle"),
  themeIcon: document.querySelector("#theme-icon"),
  themeLabel: document.querySelector("#theme-label"),
  themeColor: document.querySelector('meta[name="theme-color"]'),
  filterToggle: document.querySelector("#filter-toggle"),
  filterSummary: document.querySelector("#filter-summary"),
};

const themeStorageKey = "manillen-theme";
let manifest;
let players = [];
let pairings = [];
let hallOfFame = [];
let playerRoutes = {};
const seasonCache = new Map();
let activeRender = 0;

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = String(text);
  if (className) node.className = className;
  return node;
}

function cell(label, value, className = "", icon = "") {
  const node = element("td", undefined, className);
  if (icon) {
    const marker = element("span", icon, "rank-emoji");
    marker.setAttribute("aria-hidden", "true");
    node.append(marker);
  }
  node.append(document.createTextNode(String(value)));
  node.dataset.label = label;
  return node;
}

function playerSlug(name) {
  return String(name || "")
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLocaleLowerCase("nl")
    .replace(/&/g, " and ")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "") || "speler";
}

function profileHref(name) {
  const slug = playerSlug(name);
  return `#/speler/${encodeURIComponent(playerRoutes[slug] || slug)}`;
}

function hasProfile(name) {
  return !name.endsWith("*") && !/^Reserve\s+\d+$/i.test(name);
}

// A player's name links to their profile; reserve slots and assigned
// reserves (Name*) stay plain text because they have no own profile here.
function playerLabel(name, className = "player-name-label") {
  const display = String(name || "").trim();
  if (!display) return element("span", "—", className + " is-placeholder");
  if (!hasProfile(display)) {
    const label = element("span", display, className);
    if (/^Reserve\s+\d+$/i.test(display)) label.classList.add("is-placeholder");
    return label;
  }
  const link = element("a", display, `${className} player-link`);
  link.href = profileHref(display);
  link.title = "Ga naar profiel";
  return link;
}

// Link from a W-L result to that player's games of the playday on Scores.
function scoresHref(season, date, player, tableNumber) {
  const params = new URLSearchParams();
  if (season) params.set("seizoen", season);
  if (date) params.set("datum", date);
  if (tableNumber !== undefined && tableNumber !== null && tableNumber !== "") {
    params.set("tafel", String(tableNumber));
  }
  if (player) params.set("speler", String(player).trim());
  return routeHash("scores", params);
}

function resultLink(wins, losses, href, player, date, className = "player-result-record") {
  const link = element("a", `${wins}-${losses}`, `${className} result-link`);
  link.href = href;
  link.title = "Bekijk de spellen";
  link.setAttribute(
    "aria-label",
    `${player}: ${wins} gewonnen, ${losses} verloren op ${date}. Bekijk de spellen`,
  );
  return link;
}

// A value (number, date) that opens the matching rows on another page.
function valueLink(text, href, title, className = "") {
  const link = element("a", text, `${className} result-link`.trim());
  link.href = href;
  link.title = title;
  return link;
}

function linkCell(label, value, href, title, className = "") {
  const node = cell(label, "", className);
  node.replaceChildren(href ? valueLink(value, href, title) : document.createTextNode(String(value)));
  return node;
}

function playerCell(label, value, className = "", icon = "") {
  const node = element("td", undefined, className);
  node.dataset.label = label;
  if (icon) {
    const marker = element("span", icon, "rank-emoji");
    marker.setAttribute("aria-hidden", "true");
    node.append(marker);
  }
  node.append(playerLabel(value));
  return node;
}

function awardCell(label, value, className) {
  const node = element("td", undefined, className);
  node.dataset.label = label;
  const names = String(value || "").split("|").map((part) => part.trim()).filter(Boolean);
  if (!names.length) {
    node.textContent = "—";
    return node;
  }
  for (const [index, name] of names.entries()) {
    if (index > 0) node.append(document.createTextNode(", "));
    node.append(playerLabel(name));
  }
  return node;
}

function teamPlayersDisplay(value, className = "player-name-label") {
  const names = String(value || "").split("|").map((part) => part.trim()).filter(Boolean);
  if (!names.length) return element("span", "—", className + " is-placeholder");
  const wrapper = document.createElement("span");
  wrapper.className = "team-players";
  for (const [index, name] of names.entries()) {
    if (index > 0) wrapper.append(document.createTextNode(" + "));
    wrapper.append(playerLabel(name, className));
  }
  return wrapper;
}

function table(headers, rows, className = "data-table", rowClasses = [], headerClasses = []) {
  const root = element("table", undefined, className);
  const head = document.createElement("thead");
  const headRow = document.createElement("tr");
  for (const [index, header] of headers.entries()) {
    const item = element("th", header, headerClasses[index] || "");
    item.scope = "col";
    headRow.append(item);
  }
  head.append(headRow);
  const body = document.createElement("tbody");
  for (const [index, values] of rows.entries()) {
    const row = document.createElement("tr");
    if (rowClasses[index]) row.className = rowClasses[index];
    row.append(...values);
    body.append(row);
  }
  root.append(head, body);
  const scrollRegion = element("div", undefined, "table-scroll");
  scrollRegion.setAttribute("role", "region");
  scrollRegion.setAttribute("aria-label", "Tabel, horizontaal verschuifbaar");
  scrollRegion.tabIndex = 0;
  scrollRegion.append(root);
  return scrollRegion;
}

function emptyState(message) {
  return element("p", message, "empty-state");
}

function amsterdamDate(now = new Date()) {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Europe/Amsterdam",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(now);
  const dateParts = Object.fromEntries(
    parts.map(({ type, value }) => [type, value]),
  );
  return `${dateParts.year}-${dateParts.month}-${dateParts.day}`;
}

function playdayHasPassed(playDate, now = new Date()) {
  return /^\d{4}-\d{2}-\d{2}$/.test(playDate)
    && playDate < amsterdamDate(now);
}

function nextAmsterdamMidnight(now = new Date()) {
  const [year, month, day] = amsterdamDate(now).split("-").map(Number);
  const nextDate = new Date(Date.UTC(year, month - 1, day + 1));
  const target = {
    year: nextDate.getUTCFullYear(),
    month: nextDate.getUTCMonth() + 1,
    day: nextDate.getUTCDate(),
  };
  const desiredUtc = Date.UTC(target.year, target.month - 1, target.day);
  let timestamp = desiredUtc;

  for (let attempt = 0; attempt < 3; attempt += 1) {
    const parts = new Intl.DateTimeFormat("en-CA", {
      timeZone: "Europe/Amsterdam",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hourCycle: "h23",
    }).formatToParts(new Date(timestamp));
    const localParts = Object.fromEntries(
      parts.map(({ type, value }) => [type, Number(value)]),
    );
    const localAsUtc = Date.UTC(
      localParts.year,
      localParts.month - 1,
      localParts.day,
      localParts.hour,
      localParts.minute,
      localParts.second,
    );
    const adjustment = desiredUtc - localAsUtc;
    timestamp += adjustment;
    if (adjustment === 0) break;
  }
  return new Date(timestamp);
}

let observedAmsterdamDate = amsterdamDate();
function scheduleAmsterdamDateRefresh() {
  const delay = Math.max(
    0,
    nextAmsterdamMidnight().getTime() - Date.now(),
  );
  window.setTimeout(() => {
    const currentDate = amsterdamDate();
    if (currentDate !== observedAmsterdamDate) {
      observedAmsterdamDate = currentDate;
      if (routeFromHash().route === "speeldagen") renderRoute();
    }
    scheduleAmsterdamDateRefresh();
  }, delay);
}
scheduleAmsterdamDateRefresh();

// On a phone (<= 600 px, CSS) the filters of these routes fold behind one
// button that shows the active filters, so the results start higher up. Larger
// screens always show the filters; the button is hidden there by CSS.
const collapsibleFilterRoutes = new Set(["tussenstand", "speeldagen", "scores"]);
let filtersOpen = false;
let filterRoute = "";

function filterSummaryText() {
  const parts = [];
  for (const control of elements.controls.querySelectorAll("select, input")) {
    const value = control.value.trim();
    if (!value) continue;
    if (control.tagName === "SELECT") {
      if (control.name === "seizoen") parts.push(value === "all" ? "Alle seizoenen" : value);
      else parts.push(control.selectedOptions[0]?.textContent || value);
    } else {
      parts.push(value);
    }
  }
  return parts.join(" · ");
}

function updateFilterToggle(route = routeFromHash().route) {
  if (route !== filterRoute) {
    filterRoute = route;
    filtersOpen = false;
  }
  const collapsible = collapsibleFilterRoutes.has(route);
  elements.filterToggle.hidden = !collapsible;
  elements.controls.classList.toggle("is-collapsible", collapsible);
  elements.controls.classList.toggle("is-open", collapsible && filtersOpen);
  elements.filterToggle.setAttribute("aria-expanded", String(collapsible && filtersOpen));
  elements.filterSummary.textContent = collapsible ? filterSummaryText() : "";
}

function setContent(node) {
  elements.content.replaceChildren(node);
  updateFilterToggle();
  labelTableRegions();
  elements.content.setAttribute("aria-busy", "false");
}

// Several scrollable tables can share a page (profile): name each region after
// the heading of its section so screen reader landmarks stay distinguishable.
function labelTableRegions() {
  const regions = elements.content.querySelectorAll(".table-scroll[role='region']");
  if (regions.length < 2) return;
  for (const region of regions) {
    const block = region.closest("section, details, div:has(> h3), div:has(> h4)");
    const heading = block?.querySelector(":scope > h3, :scope > h4, :scope > summary");
    if (heading) {
      region.setAttribute("aria-label", `${heading.textContent.trim()}, tabel, horizontaal verschuifbaar`);
    }
  }
}

// Number of filter fields each route renders (kept in sync with the inline
// script in index.html). On a first load the filters
// arrive together with the data; empty placeholders keep their space so the
// content below does not jump (layout shift).
const filterFieldCount = { tussenstand: 2, speeldagen: 2, scores: 4, parenhistoriek: 1 };

function reserveFilterSpace(route) {
  if (elements.controls.childElementCount) return;
  const placeholders = [];
  for (let index = 0; index < (filterFieldCount[route] || 0); index += 1) {
    const field = element("div", undefined, "filter-field filter-placeholder");
    field.setAttribute("aria-hidden", "true");
    field.append(element("span", " "), element("span", undefined, "filter-placeholder-control"));
    placeholders.push(field);
  }
  elements.controls.replaceChildren(...placeholders);
}

function setLoading() {
  const state = element("div", undefined, "loading-state");
  const indicator = element("span", undefined, "loading-indicator");
  indicator.setAttribute("aria-hidden", "true");
  state.append(indicator, element("p", "Gegevens laden…"));
  elements.content.replaceChildren(state);
  elements.content.setAttribute("aria-busy", "true");
}

function setError(message) {
  setContent(element("p", message, "error-state"));
}

async function fetchJson(path) {
  const response = await fetch(`./data/${path}?v=${encodeURIComponent(manifest.buildId)}`, {
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    throw new Error(`JSON-bestand niet beschikbaar: ${path}`);
  }
  return response.json();
}

async function loadSeason(season) {
  if (!seasonCache.has(season)) {
    const request = fetchJson(`seasons/${encodeURIComponent(season)}.json`)
      .catch((error) => {
        seasonCache.delete(season);
        throw error;
      });
    seasonCache.set(season, request);
  }
  return seasonCache.get(season);
}

function routeFromHash() {
  const hash = window.location.hash.slice(1);
  const [path, query = ""] = hash.split("?", 2);
  const parts = path.replace(/^\/+/, "").split("/").filter(Boolean);
  const route = parts[0] && routeLabels[parts[0]] ? parts[0] : "tussenstand";
  const player = route === "speler" && parts[1] ? decodeURIComponent(parts[1]) : "";
  return {
    route,
    player,
    params: new URLSearchParams(query),
  };
}

function isHomeHash() {
  return !window.location.hash.slice(1).split("?", 1)[0].replace(/^\/+/, "");
}

// The start page: Speeldagen while the active season has a playday that is
// still coming (today included), otherwise the Tussenstand.
async function homeHash() {
  const params = new URLSearchParams({ seizoen: manifest.activeSeason });
  try {
    const season = await loadSeason(manifest.activeSeason);
    if ((season.playdays || []).some((day) => !playdayHasPassed(day.date))) {
      return routeHash("speeldagen", params);
    }
  } catch (error) {
    console.error(error);
  }
  return routeHash("tussenstand", params);
}

async function openHome() {
  const hash = await homeHash();
  if (isHomeHash()) window.history.replaceState(null, "", hash);
}

function routeHash(route, params) {
  const query = params.toString();
  return `#/${route}${query ? `?${query}` : ""}`;
}

function updateFilter(name, value, currentRoute, currentParams) {
  const params = new URLSearchParams(currentParams);
  if (value) params.set(name, value);
  else params.delete(name);
  if (name === "seizoen") params.delete("datum");
  if (name === "seizoen" || name === "datum") params.delete("tafel");
  const hash = routeHash(currentRoute, params);
  if (hash === window.location.hash) renderRoute();
  else window.location.hash = hash;
}

function replaceSearchFilter(name, value, route, params) {
  const nextParams = new URLSearchParams(params);
  if (value) nextParams.set(name, value);
  else nextParams.delete(name);
  window.history.replaceState(null, "", routeHash(route, nextParams));
}

function selectControl(label, name, options, selected, onChange) {
  const field = element("label", undefined, "filter-field");
  field.append(element("span", label));
  const select = document.createElement("select");
  select.name = name;
  for (const [value, text, disabled = false] of options) {
    const option = element("option", text);
    option.value = value;
    option.disabled = disabled;
    option.selected = value === selected;
    select.append(option);
  }
  select.addEventListener("change", () => onChange(select.value));
  field.append(select);
  return field;
}

function searchControl(label, value, placeholder, onInput) {
  const field = element("label", undefined, "filter-field");
  field.append(element("span", label));
  const input = document.createElement("input");
  input.type = "search";
  input.value = value;
  input.placeholder = placeholder;
  input.autocomplete = "off";
  input.addEventListener("input", () => onInput(input.value));
  field.append(input);
  return field;
}

function seasonOptions(includeAll = true) {
  const options = [];
  if (includeAll) options.push(["all", "Alle seizoenen"]);
  for (const season of [...manifest.seasons].sort(
    (left, right) => right.seasonNumber - left.seasonNumber,
  )) {
    // Legacy seasons only have final awards: shown greyed out, not selectable.
    const available = hasSeasonData(season);
    options.push([
      season.season,
      `S${season.seasonNumber} · ${season.season}${available ? "" : " (geen scores)"}`,
      !available,
    ]);
  }
  return options;
}

function hasSeasonData(season) {
  return season.hasIndividualData !== false;
}

function chosenSeason(params, includeAll = true) {
  const selected = params.get("seizoen");
  return selected && ((includeAll && selected === "all") || manifest.seasons.some(
    (season) => season.season === selected && hasSeasonData(season),
  ))
    ? selected
    : manifest.activeSeason;
}

function updateNavigation(activeRoute) {
  for (const link of elements.navigation.querySelectorAll("a[data-route]")) {
    if (link.dataset.route === activeRoute) {
      link.setAttribute("aria-current", "page");
    } else {
      link.removeAttribute("aria-current");
    }
  }
}

function closeNavigation(returnFocus = false) {
  elements.navigation.classList.remove("is-open");
  elements.menu.setAttribute("aria-expanded", "false");
  elements.menu.setAttribute("aria-label", "Open navigatie");
  if (returnFocus) elements.menu.focus();
}

function setTheme(isDark, persist = false) {
  const theme = isDark ? "dark" : "light";
  document.documentElement.dataset.theme = theme;
  elements.themeToggle.setAttribute("aria-pressed", String(isDark));
  elements.themeToggle.setAttribute(
    "aria-label",
    `Schakel naar ${isDark ? "licht" : "donker"} thema`,
  );
  elements.themeIcon.textContent = isDark ? "☀️" : "🌙";
  elements.themeLabel.textContent = isDark ? "Licht" : "Donker";
  elements.themeColor.content = isDark ? "#171c19" : "#f4f1ea";

  if (persist) {
    try {
      window.localStorage.setItem(themeStorageKey, theme);
    } catch (error) {
      console.warn("Thema-voorkeur kon niet worden opgeslagen.", error);
    }
  }
}

function loadTheme() {
  try {
    return window.localStorage.getItem(themeStorageKey) === "dark";
  } catch (error) {
    console.warn("Thema-voorkeur kon niet worden gelezen.", error);
    return false;
  }
}

function standingsView(data, route, params) {
  const currentSeason = chosenSeason(params, false);
  const selectedDate = params.get("datum") || "";
  const dateOptions = [["", "Alle speeldagen"]];
  for (const day of data.playdays) dateOptions.push([day.date, day.date]);
  const validDate = dateOptions.some(([value]) => value === selectedDate)
    ? selectedDate
    : "";
  elements.controls.replaceChildren(
    selectControl("Seizoen", "seizoen", seasonOptions(false), currentSeason, (value) => {
      updateFilter("seizoen", value, route, params);
    }),
    selectControl(
      "Speeldag",
      "datum",
      dateOptions,
      validDate,
      (value) => updateFilter("datum", value, route, params),
    ),
  );
  let rows = data.standings;
  if (validDate) {
    rows = data.playdays.find((day) => day.date === validDate)?.standings || [];
  }
  if (!rows.length) return emptyState("Nog geen scores gevonden.");
  const medalClasses = ["rank-gold", "rank-silver", "rank-bronze"];
  const medalEmojis = ["🥇", "🥈", "🥉"];
  // Medals and the lantern only in the season standings (all playdays), and
  // only for rows that compete for awards: pool players with enough games,
  // never reserves (review R-16). A snapshot without the flag falls back to
  // everyone with games. A single playday gets no medals.
  const competing = validDate ? [] : rows
    .map((row, index) => ((row.eligible ?? row.gamesPlayed > 0) ? index : -1))
    .filter((index) => index >= 0);
  const placeOf = new Map(competing.slice(0, 3).map((rowIndex, place) => [rowIndex, place]));
  const lastActiveIndex = competing.length ? competing[competing.length - 1] : -1;
  const medal = (index) => (placeOf.has(index) ? placeOf.get(index) : -1);
  const bodyRows = rows.map((row, index) => [
    cell("#", index + 1, "numeric"),
    playerCell(
      "Speler",
      row.player,
      "",
      medalEmojis[medal(index)] || (index === lastActiveIndex ? "🏮" : ""),
    ),
    linkCell("Gewonnen", row.wins, row.gamesPlayed > 0
      ? scoresHref(currentSeason, validDate, row.player) : "", "Bekijk de spellen", "numeric"),
    linkCell("Gespeeld", row.gamesPlayed, row.gamesPlayed > 0
      ? scoresHref(currentSeason, validDate, row.player) : "", "Bekijk de spellen", "numeric"),
    cell("Voor", row.pointsFor, "numeric"),
    cell("Tegen", row.pointsAgainst, "numeric"),
    cell("Saldo", row.pointDiff, "numeric"),
  ]);
  const rowClasses = rows.map((_, index) => (
    medalClasses[medal(index)] || (index === lastActiveIndex ? "rank-lantern" : "")
  ));
  const root = element("div");
  root.append(table(
    ["#", "Speler", "Gewonnen", "Gespeeld", "Voor", "Tegen", "Saldo"],
    bodyRows,
    "data-table standings-table",
    rowClasses,
    ["numeric", "", "numeric", "numeric", "numeric", "numeric", "numeric"],
  ));
  root.append(element(
    "p",
    validDate
      ? "* = reservespeler."
      : "* = reservespeler. Medailles en 🏮 alleen voor poolspelers met minstens 3 spellen.",
    "reserve-footnote",
  ));
  return root;
}

function playdaysView(data, route, params) {
  const selectedSeason = chosenSeason(params);
  const selectedDate = params.get("datum") || "";
  const dateOptions = [["", "Alle speeldagen"], ...data.playdays.map((day) => [day.date, day.date])];
  const validDate = dateOptions.some(([value]) => value === selectedDate) ? selectedDate : "";
  elements.controls.replaceChildren(
    selectControl("Seizoen", "seizoen", seasonOptions(), selectedSeason, (value) => {
      updateFilter("seizoen", value, route, params);
    }),
    selectControl(
      "Speeldag",
      "datum",
      dateOptions,
      validDate,
      (value) => updateFilter("datum", value, route, params),
    ),
  );
  if (!data.playdays.length) return emptyState("Nog geen speeldagen gevonden.");
  const fragment = document.createDocumentFragment();
  const days = validDate
    ? data.playdays.filter((day) => day.date === validDate)
    : data.playdays;
  // Coming playdays (today included) come first, the nearest on top, under
  // their own heading; the played ones follow, newest first.
  const coming = days.filter((day) => !playdayHasPassed(day.date)).reverse();
  const played = days.filter((day) => playdayHasPassed(day.date));
  for (const day of [...coming, ...played]) {
    if (coming.length && day === coming[0]) {
      fragment.append(element(
        "h3",
        coming.length === 1 ? "Komende speeldag" : "Komende speeldagen",
        "playday-section-title",
      ));
    } else if (coming.length && day === played[0]) {
      fragment.append(element("h3", "Gespeelde speeldagen", "playday-section-title"));
    }
    const showResults = playdayHasPassed(day.date);
    const card = element("section", undefined, "day-card");
    const title = element("h3");
    const daySeason = day.season || (data.season !== "all" ? data.season : "");
    // After the playday, the date opens that day's standings (before, the
    // results stay hidden, as on this page).
    if (showResults && daySeason && day.tables.some(
      (tableData) => tableData.standings.some(({ wins, losses }) => wins + losses > 0),
    )) {
      title.append(valueLink(
        day.date,
        routeHash("tussenstand", new URLSearchParams({ seizoen: daySeason, datum: day.date })),
        "Bekijk de stand van deze speeldag",
      ));
    } else {
      title.textContent = day.date;
    }
    if (day.location) {
      title.append(element("span", ` · ${day.location}`));
    }
    card.append(title);
    for (const tableData of day.tables) {
      const tableCard = element("section", undefined, "table-card");
      const tableTitle = element("h3");
      if (showResults && tableData.standings.some(({ wins, losses }) => wins + losses > 0)) {
        tableTitle.append(valueLink(
          `Tafel ${tableData.table}`,
          scoresHref(day.season || (data.season !== "all" ? data.season : ""), day.date, "", tableData.table),
          "Bekijk de spellen van deze tafel",
        ));
      } else {
        tableTitle.textContent = `Tafel ${tableData.table}`;
      }
      tableCard.append(tableTitle);
      const names = element("ul", undefined, "player-list");
      const hasResults = tableData.standings.some(
        ({ wins, losses }) => wins + losses > 0,
      );
      if (tableData.validPlayerCount === false) {
        tableCard.append(element(
          "p",
          `Deze tafel heeft ${tableData.players.length} spelers in plaats van 4; er is geen rangschikking.`,
          "table-warning",
        ));
      }
      if (!showResults || !hasResults || tableData.validPlayerCount === false) {
        names.setAttribute("aria-label", "Spelers aan tafel");
        for (const player of tableData.players) {
          const row = element("li", undefined, "player-result-row");
          row.append(playerLabel(player, "player-result-name"));
          names.append(row);
        }
        tableCard.append(names);
        // Before and on the playday no results are expected: no note.
        if (showResults && tableData.validPlayerCount !== false) {
          tableCard.append(emptyState("Nog geen scores voor deze tafel."));
        }
        card.append(tableCard);
        continue;
      }
      if (tableData.complete === false) {
        tableTitle.append(element("span", "Onvolledig", "table-status"));
      }
      names.setAttribute("aria-label", "W-L-resultaten per speler");
      for (const standing of tableData.standings) {
        const { player, wins, losses, place } = standing;
        const row = element("li", undefined, "player-result-row");
        const placeLabel = element("span", place ? `${place}.` : "", "player-result-place");
        if (place) placeLabel.setAttribute("aria-label", `Plaats ${place}`);
        row.append(placeLabel);
        row.append(playerLabel(player, "player-result-name"));
        row.append(resultLink(
          wins,
          losses,
          scoresHref(day.season || (data.season !== "all" ? data.season : ""), day.date, player),
          player,
          day.date,
        ));
        names.append(row);
      }
      tableCard.append(names);
      const duplicates = Array.isArray(tableData.duplicateGames) ? tableData.duplicateGames : [];
      if (duplicates.length) {
        tableCard.append(element(
          "p",
          duplicates.length === 1
            ? `Spel ${duplicates[0]} staat meer dan eens in de scores en telt niet mee.`
            : `Spellen ${duplicates.join(", ")} staan meer dan eens in de scores en tellen niet mee.`,
          "table-warning",
        ));
      } else if (tableData.complete === false) {
        tableCard.append(element(
          "p",
          "Niet alle drie de spellen hebben een geldige score; alleen geldige spellen tellen mee.",
          "subtle-note",
        ));
      }
      card.append(tableCard);
    }
    const sheetLink = scoresheetLink(day);
    if (sheetLink) card.append(sheetLink);
    fragment.append(card);
  }
  return fragment;
}

const PRINTER_ICON_PATHS = [
  "M7 9V3h10v6",
  "M7 18H5a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2",
  "M7 14h10v7H7z",
];

function printerIcon() {
  const namespace = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(namespace, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("focusable", "false");
  for (const value of PRINTER_ICON_PATHS) {
    const path = document.createElementNS(namespace, "path");
    path.setAttribute("d", value);
    svg.append(path);
  }
  return svg;
}

// A quiet link to the Excel scorebladen of a playday that is still to come;
// the beheer-app adds them when it publishes a playday without scores.
function scoresheetLink(day) {
  const file = day.scoresheet && day.scoresheet.file;
  if (typeof file !== "string" || !/^scoresheets\/\d{4}-\d{2}-\d{2}\.xlsx$/.test(file)) {
    return null;
  }
  if (playdayHasPassed(day.date)) return null;
  const row = element("p", undefined, "scoresheet-row");
  const link = element("a", undefined, "scoresheet-link");
  link.href = `./data/${file}?v=${encodeURIComponent(manifest.buildId)}`;
  link.download = `scorebladen${day.date.replaceAll("-", "")}.xlsx`;
  link.title = "Scorebladen van deze speeldag downloaden om af te drukken";
  link.append(printerIcon(), document.createTextNode("Scorebladen (Excel)"));
  row.append(link);
  return row;
}

function scoresView(data, route, params) {
  const selectedSeason = chosenSeason(params, false);
  const selectedDate = params.get("datum") || "";
  const playerQuery = params.get("speler") || "";
  const dates = [["", "Alle speeldagen"], ...data.playdays.map((day) => [day.date, day.date])];
  const validDate = dates.some(([value]) => value === selectedDate) ? selectedDate : "";
  const tableNumbers = [...new Set(data.scores
    .filter((score) => !validDate || score.date === validDate)
    .map((score) => String(score.table)))]
    .sort((left, right) => Number(left) - Number(right));
  const selectedTable = tableNumbers.includes(params.get("tafel") || "") ? params.get("tafel") : "";
  const results = element("div");
  const playerFilter = searchControl("Filter op speler", playerQuery, "Typ een naam…", (value) => {
    replaceSearchFilter("speler", value, route, params);
    results.replaceChildren(scoresTable(data, validDate, value, selectedTable));
  });
  elements.controls.replaceChildren(
    selectControl("Seizoen", "seizoen", seasonOptions(false), selectedSeason, (value) => {
      updateFilter("seizoen", value, route, params);
    }),
    selectControl(
      "Speeldag",
      "datum",
      dates,
      validDate,
      (value) => updateFilter("datum", value, route, params),
    ),
    selectControl(
      "Tafel",
      "tafel",
      [["", "Alle tafels"], ...tableNumbers.map((number) => [number, `Tafel ${number}`])],
      selectedTable,
      (value) => updateFilter("tafel", value, route, params),
    ),
    playerFilter,
  );
  results.append(scoresTable(data, validDate, playerQuery, selectedTable));
  return results;
}

function scoreKey(name) {
  return String(name || "").trim().replace(/\*$/, "").trim().toLocaleLowerCase("nl");
}

function scorePlayers(score) {
  return `${score.team1Players}|${score.team2Players}`.split("|").map(scoreKey).filter(Boolean);
}

function teamKeys(team) {
  return String(team || "").split("|").map(scoreKey).filter(Boolean);
}

// "Bruno + Gildon" (as in a link from Partners) shows the games those players
// played together in one team. A full player name matches only that player,
// so "An" does not also show Johan; other text matches partially.
function scoreMatcher(data, playerQuery) {
  const query = playerQuery.trim().toLocaleLowerCase("nl");
  if (!query) return () => true;
  const known = new Set(data.scores.flatMap(scorePlayers));
  const names = query.split("+").map(scoreKey).filter(Boolean);
  if (names.length > 1 && names.every((name) => known.has(name))) {
    return (score) => [score.team1Players, score.team2Players].some(
      (team) => names.every((name) => teamKeys(team).includes(name)),
    );
  }
  if (known.has(scoreKey(query))) {
    return (score) => scorePlayers(score).includes(scoreKey(query));
  }
  return (score) => `${score.team1Players} ${score.team2Players}`
    .toLocaleLowerCase("nl").includes(query);
}

function scoresTable(data, selectedDate, playerQuery, selectedTable = "") {
  const matches = scoreMatcher(data, playerQuery);
  const rows = data.scores.filter((score) => (
    (!selectedDate || score.date === selectedDate)
    && (!selectedTable || String(score.table) === selectedTable)
    && matches(score)
  ));
  if (!rows.length) return emptyState("Nog geen scores gevonden.");
  return table(
    ["Datum", "Tafel", "Spel", "Team 1", "Score", "Team 2", "Score"],
    rows.map((row) => {
      const team1Won = row.validScore && row.team1Score > row.team2Score;
      const team2Won = row.validScore && row.team2Score > row.team1Score;
      const team1Cell = cell("Team 1", "", !row.validScore ? "" : team1Won ? "score-winner" : "score-loser");
      team1Cell.replaceChildren(teamPlayersDisplay(row.team1Players, "player-name-link"));
      const team2Cell = cell("Team 2", "", !row.validScore ? "" : team2Won ? "score-winner" : "score-loser");
      team2Cell.replaceChildren(teamPlayersDisplay(row.team2Players, "player-name-link"));
      return [
        linkCell(
          "Datum",
          row.date,
          routeHash("speeldagen", new URLSearchParams({ seizoen: data.season, datum: row.date })),
          "Bekijk de speeldag",
        ),
        cell("Tafel", row.table, "numeric"),
        cell(
          "Spel",
          row.validScore ? row.game : `${row.game} — ongeldig: gelijke score`,
          row.validScore ? "numeric" : "numeric score-invalid",
        ),
        team1Cell,
        cell("Score", row.team1Score, "numeric"),
        team2Cell,
        cell("Score", row.team2Score, "numeric"),
      ];
    }),
    "data-table",
    [],
    ["", "numeric", "numeric", "", "numeric", "", "numeric"],
  );
}

function pairingsView(route, params) {
  const playerQuery = params.get("speler") || "";
  const results = element("div");
  const playerFilter = searchControl("Zoek speler", playerQuery, "Typ een naam…", (value) => {
    replaceSearchFilter("speler", value, route, params);
    results.replaceChildren(pairingsTable(value));
  });
  elements.controls.replaceChildren(playerFilter);
  results.append(pairingsTable(playerQuery));
  return results;
}

function pairingsTable(playerQuery) {
  const query = playerQuery.trim().toLocaleLowerCase("nl");
  const rows = pairings.filter((pair) => (
    pair.count > 0
    && (!query || `${pair.player1} ${pair.player2}`.toLocaleLowerCase("nl").includes(query))
  ));
  if (!rows.length) return emptyState("Geen paringen gevonden.");
  return table(
    ["Speler 1", "Speler 2", "Samen gespeeld"],
    rows.map((row) => [
      playerCell("Speler 1", row.player1),
      playerCell("Speler 2", row.player2),
      cell("Samen gespeeld", row.count, "numeric"),
    ]),
    "data-table",
    [],
    ["", "", "numeric"],
  );
}

function seasonsView(seasonData) {
  elements.controls.replaceChildren();
  const rows = [...seasonData]
    .sort(
      (left, right) => right.seasonNumber - left.seasonNumber,
    )
    .map((season) => {
      const item = manifest.seasons.find((row) => row.season === season.season);
      const playdayCell = cell("Speeldagen", "—");
      if (season.playdays.length) {
        const label = season.playdays.length === 1
          ? "Bekijk 1 speeldag"
          : `Bekijk ${season.playdays.length} speeldagen`;
        const link = element("a", label, "season-playdays-link");
        link.href = routeHash(
          "speeldagen",
          new URLSearchParams({ seizoen: season.season }),
        );
        playdayCell.replaceChildren(link);
      }
      return [
        cell("Seizoen", `S${item?.seasonNumber ?? season.seasonNumber}`),
        linkCell(
          "Label",
          season.season,
          item && hasSeasonData(item)
            ? routeHash("tussenstand", new URLSearchParams({ seizoen: season.season }))
            : "",
          "Bekijk de tussenstand",
        ),
        cell("Pool", item?.poolSize ?? season.poolSize, "numeric"),
        awardCell("🥇 Goud", season.awards.Gold, "rank-gold"),
        awardCell("🥈 Zilver", season.awards.Silver, "rank-silver"),
        awardCell("🥉 Brons", season.awards.Bronze, "rank-bronze"),
        awardCell("🏮 Rode lantaarn", season.awards.RedLantern, "rank-lantern"),
        playdayCell,
      ];
    });
  if (!rows.length) return emptyState("Nog geen seizoenen gevonden.");
  return table(
    ["Seizoen", "Label", "Pool", "🥇 Goud", "🥈 Zilver", "🥉 Brons", "🏮 Rode lantaarn", "Speeldagen"],
    rows,
    "data-table",
    [],
    ["", "", "numeric", "rank-gold", "rank-silver", "rank-bronze", "rank-lantern", ""],
  );
}

function hallOfFameView() {
  elements.controls.replaceChildren();
  if (!hallOfFame.length) return emptyState("Nog geen Hall of Fame-resultaten.");
  return table(
    ["Speler", "🥇 Goud", "🥈 Zilver", "🥉 Brons", "🏮 Rode lantaarn"],
    hallOfFame.map((row) => [
      playerCell("Speler", row.Player),
      cell("🥇 Goud", row.Gold, "numeric rank-gold"),
      cell("🥈 Zilver", row.Silver, "numeric rank-silver"),
      cell("🥉 Brons", row.Bronze, "numeric rank-bronze"),
      cell("🏮 Rode lantaarn", row.RedLantern, "numeric rank-lantern"),
    ]),
    "data-table",
    [],
    ["", "numeric rank-gold", "numeric rank-silver", "numeric rank-bronze", "numeric rank-lantern"],
  );
}

async function loadPlayerProfile(slug) {
  const safeRoute = String(slug || "").trim();
  if (!/^(?:plr_[a-z0-9]{5}|[a-z0-9-]+)$/i.test(safeRoute)) return null;
  try {
    return await fetchJson(`players/${safeRoute}.json`);
  } catch (error) {
    console.warn("Spelersprofiel niet beschikbaar", error);
    return null;
  }
}

const notAvailable = "niet beschikbaar";

const awardLabels = {
  Gold: ["🥇", "Goud"],
  Silver: ["🥈", "Zilver"],
  Bronze: ["🥉", "Brons"],
  RedLantern: ["🏮", "Rode lantaarn"],
};

function winPercentage(wins, games) {
  return games > 0 ? `${((wins / games) * 100).toFixed(1)}%` : notAvailable;
}

function rankLabel(rank, rankedPlayers) {
  return rank ? `${rank} / ${rankedPlayers}` : notAvailable;
}

function profileSection(title) {
  const section = element("section", undefined, "profile-section");
  section.append(element("h3", title));
  return section;
}

const svgNamespace = "http://www.w3.org/2000/svg";

function svgElement(tag, attributes = {}, text) {
  const node = document.createElementNS(svgNamespace, tag);
  for (const [name, value] of Object.entries(attributes)) {
    node.setAttribute(name, String(value));
  }
  if (text !== undefined) node.textContent = String(text);
  return node;
}

function rankingChart(points, season) {
  const width = 320;
  const height = 150;
  const padding = { top: 22, right: 18, bottom: 18, left: 46 };
  const rankedPlayers = Math.max(...points.map((point) => point.rankedPlayers));
  const worstRank = Math.max(...points.map((point) => point.rank));
  const maxRank = Math.max(Math.min(rankedPlayers, worstRank + 1), 2);
  const plotWidth = width - padding.left - padding.right;
  const plotHeight = height - padding.top - padding.bottom;
  const x = (index) => padding.left + (points.length === 1
    ? plotWidth / 2
    : (index * plotWidth) / (points.length - 1));
  const y = (rank) => padding.top + ((rank - 1) * plotHeight) / (maxRank - 1);
  const first = points[0];
  const last = points[points.length - 1];
  const svg = svgElement("svg", {
    viewBox: `0 0 ${width} ${height}`,
    class: "ranking-chart",
    role: "img",
    "aria-label": `Rankingverloop ${season}: van plaats ${first.rank} naar plaats ${last.rank} over ${points.length} speeldagen.`,
  });
  svg.append(
    svgElement("line", { x1: padding.left, x2: width - padding.right, y1: y(1), y2: y(1), class: "ranking-grid" }),
    svgElement("line", { x1: padding.left, x2: width - padding.right, y1: y(maxRank), y2: y(maxRank), class: "ranking-grid" }),
    svgElement("text", { x: 4, y: y(1) + 4, class: "ranking-axis" }, "Plaats 1"),
    svgElement("text", { x: 4, y: y(maxRank) + 4, class: "ranking-axis" }, `Plaats ${maxRank}`),
    svgElement("polyline", {
      points: points.map((point, index) => `${x(index)},${y(point.rank)}`).join(" "),
      class: "ranking-line",
    }),
  );
  points.forEach((point, index) => {
    const marker = svgElement("circle", { cx: x(index), cy: y(point.rank), r: 4, class: "ranking-point" });
    marker.append(svgElement("title", {}, `${point.date}: plaats ${point.rank} van ${point.rankedPlayers}`));
    svg.append(
      marker,
      svgElement("text", { x: x(index), y: y(point.rank) - 9, class: "ranking-value", "text-anchor": "middle" }, point.rank),
    );
  });
  return svg;
}

function rankingSection(history) {
  const seasons = [...new Set(history.map((point) => point.season))].sort().reverse();
  if (!seasons.length) return null;
  const section = profileSection("Rankingverloop");
  for (const season of seasons) {
    const points = history.filter((point) => point.season === season);
    const block = element("div", undefined, "profile-ranking-season");
    block.append(element("h4", season));
    if (points.length > 1) block.append(rankingChart(points, season));
    const details = element("details", undefined, "profile-ranking-table");
    if (points.length === 1) details.open = true;
    details.append(element("summary", points.length > 1 ? "Toon als tabel" : "Plaats na de speeldag"));
    details.append(table(
      ["Speeldag", "Plaats"],
      points.map((point) => [
        linkCell(
          "Speeldag",
          point.date,
          routeHash("speeldagen", new URLSearchParams({ seizoen: point.season, datum: point.date })),
          "Bekijk de speeldag",
        ),
        cell("Plaats", rankLabel(point.rank, point.rankedPlayers), "numeric"),
      ]),
      "data-table",
      [],
      ["", "numeric"],
    ));
    block.append(details);
    section.append(block);
  }
  section.append(element(
    "p",
    "Plaats in de tussenstand van het seizoen na elke speeldag waarop gespeeld is.",
    "subtle-note",
  ));
  return section;
}

function recentFormSection(form, profile) {
  if (!form.length) return null;
  // The season of a date comes from the profile's own playday list.
  const seasonByDate = new Map();
  for (const season of Array.isArray(profile.seasons) ? profile.seasons : []) {
    for (const playday of Array.isArray(season.playdays) ? season.playdays : []) {
      seasonByDate.set(playday.date, season.season);
    }
  }
  const section = profileSection("Recente vorm");
  const list = element("ul", undefined, "profile-form-list");
  for (const day of form) {
    const item = element("li");
    // The whole chip opens this player's games of that playday on Scores.
    const link = element("a", undefined, "profile-form-item result-link");
    link.href = scoresHref(seasonByDate.get(day.date) || "", day.date, profile.name);
    link.title = "Bekijk de spellen";
    link.setAttribute(
      "aria-label",
      `${day.date}: ${day.wins} gewonnen, ${day.losses} verloren. Bekijk de spellen`,
    );
    const date = element("time", day.date);
    date.dateTime = day.date;
    link.append(date, element("strong", `${day.wins}-${day.losses}`, "player-result-record"));
    item.append(link);
    list.append(item);
  }
  section.append(list, element(
    "p",
    form.length === 1
      ? "W-L op de laatste speeldag met uitslagen."
      : `W-L op de laatste ${form.length} speeldagen met uitslagen.`,
    "subtle-note",
  ));
  return section;
}

function partnersSection(partners, profile) {
  if (!partners.length) return null;
  const season = chosenSeason(new URLSearchParams(), false);
  const section = profileSection("Partners");
  section.append(table(
    ["Partner", "Samen", "Gewonnen", "Winst %"],
    partners.map((row) => [
      playerCell("Partner", row.partner),
      linkCell(
        "Samen",
        row.games,
        row.games > 0 && hasProfile(row.partner)
          ? scoresHref(season, "", `${profile.name} + ${row.partner}`)
          : "",
        "Bekijk de spellen samen",
        "numeric",
      ),
      cell("Gewonnen", row.wins, "numeric"),
      cell("Winst %", winPercentage(row.wins, row.games), "numeric"),
    ]),
    "data-table",
    [],
    ["", "numeric", "numeric", "numeric"],
  ));
  if (partners.some((row) => row.partner.endsWith("*"))) {
    section.append(element("p", "* = reservespeler.", "reserve-footnote"));
  }
  return section;
}

function awardsSection(awards) {
  const known = awards.filter((award) => awardLabels[award.award] && award.count > 0);
  if (!known.length) return null;
  const section = profileSection("Hall of Fame");
  const list = element("ul", undefined, "profile-award-list");
  for (const award of known) {
    const [emoji, label] = awardLabels[award.award];
    const item = element("li", undefined, "profile-award");
    const marker = element("span", emoji, "rank-emoji");
    marker.setAttribute("aria-hidden", "true");
    item.append(marker, document.createTextNode(`${label} × ${award.count}`));
    list.append(item);
  }
  section.append(list);
  return section;
}

function playerProfileView(profile) {
  if (!profile) {
    return emptyState("Speler niet gevonden.");
  }
  const wrapper = element("div", undefined, "player-profile");
  const stats = element("dl", undefined, "profile-stats");
  const values = [
    ["Speeldagen", profile.playdaysAttended ?? 0],
    ["Gespeeld", profile.gamesPlayed],
    ["Gewonnen", profile.wins],
    ["Verloren", profile.losses],
    ["Winstpercentage", winPercentage(profile.wins, profile.gamesPlayed)],
    ["Saldo", profile.pointDiff],
    ["3-0-tafels", profile.perfectTables ?? 0],
  ];
  for (const [label, value] of values) {
    const item = element("div", undefined, "profile-stat");
    item.append(element("dt", label), element("dd", value));
    stats.append(item);
  }
  wrapper.append(stats);
  const hasSeasons = Array.isArray(profile.seasons) && profile.seasons.length;
  const awards = awardsSection(Array.isArray(profile.awards) ? profile.awards : []);
  if (!hasSeasons && !awards) {
    wrapper.append(emptyState("Nog geen geregistreerde speeldagen of uitslagen voor deze speler."));
  }
  if (awards) wrapper.append(awards);
  for (const section of [
    recentFormSection(Array.isArray(profile.recentForm) ? profile.recentForm : [], profile),
    rankingSection(Array.isArray(profile.rankingHistory) ? profile.rankingHistory : []),
    partnersSection(Array.isArray(profile.partners) ? profile.partners : [], profile),
  ]) {
    if (section) wrapper.append(section);
  }
  if (hasSeasons) {
    const seasonsSection = profileSection("Per seizoen");
    seasonsSection.append(table(
      ["Seizoen", "Plaats", "Gespeeld", "Gewonnen", "Verloren", "Winst %", "Saldo", "Aanwezig"],
      profile.seasons.map((season) => {
        const withData = manifest.seasons.some(
          (item) => item.season === season.season && hasSeasonData(item),
        );
        const standingsHref = withData
          ? routeHash("tussenstand", new URLSearchParams({ seizoen: season.season }))
          : "";
        return [
        linkCell("Seizoen", season.season, standingsHref, "Bekijk de tussenstand"),
        linkCell(
          "Plaats",
          rankLabel(season.rank, season.rankedPlayers),
          standingsHref && season.rank ? standingsHref : "",
          "Bekijk de tussenstand",
          "numeric",
        ),
        linkCell(
          "Gespeeld",
          season.gamesPlayed,
          withData && season.gamesPlayed > 0 ? scoresHref(season.season, "", profile.name) : "",
          "Bekijk de spellen",
          "numeric",
        ),
        cell("Gewonnen", season.wins, "numeric"),
        cell("Verloren", season.losses, "numeric"),
        cell("Winst %", winPercentage(season.wins, season.gamesPlayed), "numeric"),
        cell("Saldo", season.pointDiff, "numeric"),
        linkCell(
          "Aanwezig",
          season.playdaysAttended || 0,
          withData && season.playdaysAttended
            ? routeHash("speeldagen", new URLSearchParams({ seizoen: season.season }))
            : "",
          "Bekijk de speeldagen",
          "numeric",
        ),
      ];
      }),
      "data-table",
      [],
      ["", "numeric", "numeric", "numeric", "numeric", "numeric", "numeric", "numeric"],
    ));
    wrapper.append(seasonsSection);

    const attendedSeasons = profile.seasons.filter(
      (season) => Array.isArray(season.playdays) && season.playdays.length,
    );
    if (attendedSeasons.length) {
      const attendance = element("section", undefined, "profile-attendance");
      attendance.append(element("h3", "Aanwezigheid per seizoen"));
      for (const season of attendedSeasons) {
        const details = element("details", undefined, "profile-attendance-season");
        details.append(element(
          "summary",
          `${season.season} · ${season.playdays.length} ${season.playdays.length === 1 ? "speeldag" : "speeldagen"}`,
        ));
        const playdays = element("ul");
        for (const playday of season.playdays) {
          const item = element("li");
          // The date opens that playday on the Speeldagen page.
          const date = element("a", undefined, "profile-playday-link");
          date.href = routeHash(
            "speeldagen",
            new URLSearchParams({ seizoen: season.season, datum: playday.date }),
          );
          const time = element("time", playday.date);
          time.dateTime = playday.date;
          date.append(time);
          const locations = Array.isArray(playday.locations) && playday.locations.length
            ? playday.locations.join(", ")
            : "Locatie onbekend";
          item.append(date, document.createTextNode(" · "), element("span", locations));
          playdays.append(item);
        }
        details.append(playdays);
        attendance.append(details);
      }
      attendance.append(element(
        "p",
        "Persoonlijke aanwezigheid is beschikbaar voor speeldagen met spelersregistratie.",
        "subtle-note",
      ));
      wrapper.append(attendance);
    }
  }
  return wrapper;
}

async function renderRoute() {
  const renderId = ++activeRender;
  const { route, player, params } = routeFromHash();
  const routeKey = route;
  updateNavigation(routeKey);
  elements.heading.textContent = routeLabels[routeKey] || "Tussenstand";
  elements.heading.classList.remove("is-player-name");
  elements.kicker.textContent = routeKey === "speler" ? "SPELERSPROFIEL" : "OVERZICHT";
  document.title = `Manillen | ${routeLabels[routeKey] || "Tussenstand"}`;
  closeNavigation();
  setLoading();
  reserveFilterSpace(routeKey);
  updateFilterToggle(routeKey);
  try {
    if (!manifest) {
      throw new Error("Het snapshotmanifest is nog niet geladen.");
    }
    if (route === "speler") {
      const slug = player || params.get("speler") || "";
      const profile = await loadPlayerProfile(slug);
      if (renderId !== activeRender) return;
      // A profile shows every season itself; filters left over from the
      // previous route would do nothing here.
      elements.controls.replaceChildren();
      if (profile) {
        // The player's name is the page title, so it is clear whose profile this is.
        elements.heading.textContent = profile.name;
        elements.heading.classList.add("is-player-name");
        document.title = `${profile.name} | Manillen`;
        // Links shared with a PlayerID or an alias show the name URL.
        if (profile.slug && profile.slug !== slug && /^[a-z0-9-]+$/.test(profile.slug)) {
          window.history.replaceState(null, "", `#/speler/${profile.slug}`);
        }
      }
      setContent(playerProfileView(profile) || emptyState("Speler niet gevonden."));
      return;
    }
    if (route === "seizoenen") {
      const seasonData = await Promise.all(
        manifest.seasons.map((season) => loadSeason(season.season)),
      );
      if (renderId !== activeRender) return;
      setContent(seasonsView(seasonData));
      return;
    }
    if (route === "hall-of-fame") {
      if (!hallOfFame.length) hallOfFame = await fetchJson("hall-of-fame.json");
      if (renderId !== activeRender) return;
      setContent(hallOfFameView());
      return;
    }
    if (route === "parenhistoriek") {
      if (!pairings.length) pairings = await fetchJson("pairings.json");
      if (renderId !== activeRender) return;
      setContent(pairingsView(routeKey, params));
      return;
    }
    const selectedSeason = chosenSeason(
      params,
      route !== "tussenstand" && route !== "scores",
    );
    if (selectedSeason !== params.get("seizoen")) {
      params.set("seizoen", selectedSeason);
      window.history.replaceState(null, "", routeHash(routeKey, params));
    }
    const data = await loadSeason(selectedSeason);
    if (renderId !== activeRender) return;
    if (route === "tussenstand") setContent(standingsView(data, routeKey, params));
    else if (route === "speeldagen") setContent(playdaysView(data, routeKey, params));
    else setContent(scoresView(data, routeKey, params));
  } catch (error) {
    if (renderId === activeRender) {
      setError("De gegevens konden niet worden geladen. Probeer het later opnieuw.");
      console.error(error);
    }
  }
}

async function start() {
  try {
    // Always ask GitHub Pages whether the manifest changed, so a new
    // publication shows up at once instead of after its 10-minute cache
    // (review R-28). The other data files carry the buildId in their URL.
    const response = await fetch("./data/manifest.json", { cache: "no-cache" });
    if (!response.ok) throw new Error("Het snapshotmanifest is niet beschikbaar.");
    manifest = await response.json();
    if (!manifest.buildId || !manifest.activeSeason || !Array.isArray(manifest.seasons)) {
      throw new Error("Het snapshotmanifest heeft een ongeldig schema.");
    }
    const routesResponse = await fetch(
      `./data/player-routes.json?v=${encodeURIComponent(manifest.buildId)}`,
      { headers: { Accept: "application/json" } },
    );
    if (routesResponse.status !== 404) {
      if (!routesResponse.ok) {
        throw new Error("De spelerprofielroutes konden niet worden geladen.");
      }
      const routes = await routesResponse.json();
      if (
        !routes
        || typeof routes !== "object"
        || Array.isArray(routes)
        || Object.entries(routes).some(([slug, route]) => (
          !/^[a-z0-9-]+$/i.test(slug)
          || typeof route !== "string"
          || !/^(?:plr_[a-z0-9]{5}|[a-z0-9-]+)$/i.test(route)
        ))
      ) {
        throw new Error("De spelerprofielroutes hebben een ongeldig schema.");
      }
      playerRoutes = routes;
    }
    elements.build.textContent = ` · gegevensversie ${manifest.buildId}`;
    if (isHomeHash()) await openHome();
    await renderRoute();
  } catch (error) {
    setError("De gegevens konden niet worden geladen. Probeer het later opnieuw.");
    console.error(error);
  }
}

elements.filterToggle.addEventListener("click", () => {
  filtersOpen = !filtersOpen;
  updateFilterToggle();
});
// Typing in a search filter does not re-render the page: keep the summary current.
elements.controls.addEventListener("input", () => updateFilterToggle());

elements.menu.addEventListener("click", () => {
  const open = elements.navigation.classList.toggle("is-open");
  elements.menu.setAttribute("aria-expanded", String(open));
  elements.menu.setAttribute("aria-label", open ? "Sluit navigatie" : "Open navigatie");
});

setTheme(loadTheme());
elements.themeToggle.addEventListener("click", () => {
  setTheme(document.documentElement.dataset.theme !== "dark", true);
});

elements.navigation.addEventListener("click", (event) => {
  if (event.target.closest("a")) closeNavigation();
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && elements.navigation.classList.contains("is-open")) {
    closeNavigation(true);
  }
});

document.addEventListener("click", (event) => {
  if (
    elements.navigation.classList.contains("is-open")
    && !elements.navigation.contains(event.target)
    && !elements.menu.contains(event.target)
  ) {
    closeNavigation();
  }
});

// A new page (another route or player) starts at the top; a filter change on
// the same page keeps the scroll position.
let currentPagePath = window.location.hash.split("?", 1)[0];
window.addEventListener("hashchange", async () => {
  // The logo links to "#/": open the start page that fits today.
  if (manifest && isHomeHash()) await openHome();
  const pagePath = window.location.hash.split("?", 1)[0];
  if (pagePath !== currentPagePath) window.scrollTo(0, 0);
  currentPagePath = pagePath;
  renderRoute();
});
start();
