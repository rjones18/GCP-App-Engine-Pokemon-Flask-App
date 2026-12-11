"use strict";

// Team builder: the team lives in the URL (?t=garchomp,pikachu) so it can be shared,
// and in localStorage so the Pokédex page's "Add to team" button can append to it.

const $ = (id) => document.getElementById(id);
const VERSION = document.body.dataset.version || "";
const MAX_TEAM = 6;
const STORAGE_KEY = "team";
const MULTIPLIER_LABELS = { 4: "4×", 2: "2×", 0.5: "½", 0.25: "¼", 0: "0" };

let team = [];
let members = [];
let refreshController = null;

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function typeBadge(type) {
  return el("span", `type type-${type}`, type);
}

function setStatus(text, isError = false) {
  $("team-status").textContent = text;
  $("team-status").classList.toggle("error", isError);
}

// ------------------------------------------------------------------ state ---

function readTeam() {
  const fromUrl = new URLSearchParams(location.search).get("t");
  if (fromUrl) return fromUrl.split(",").filter(Boolean).slice(0, MAX_TEAM);
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
    return Array.isArray(saved) ? saved.slice(0, MAX_TEAM) : [];
  } catch (e) {
    return [];
  }
}

function saveTeam() {
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(team)); } catch (e) { /* the URL still has it */ }
  const url = team.length ? `${location.pathname}?t=${team.map(encodeURIComponent).join(",")}` : location.pathname;
  history.replaceState(null, "", url);
}

function addMember(query) {
  if (team.length >= MAX_TEAM) {
    setStatus("Your team is full. Remove a Pokémon to add another.", true);
    return;
  }
  team.push(query);
  $("team-input").value = "";
  refresh();
}

function removeMember(index) {
  team.splice(index, 1);
  refresh();
}

// --------------------------------------------------------------- loading ---

async function refresh() {
  saveTeam();
  renderSlots();
  if (!team.length) {
    members = [];
    renderSlots();
    $("analysis").hidden = true;
    setStatus("");
    return;
  }
  if (refreshController) refreshController.abort();
  refreshController = new AbortController();
  setStatus("Analyzing your team…");
  try {
    const params = new URLSearchParams({ members: team.join(","), v: VERSION });
    const resp = await fetch(`/api/team?${params}`, { signal: refreshController.signal });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || "Something went wrong.");
    members = data.members;
    // Store canonical form names (e.g. "mega charizard x" -> "charizard-mega-x") and drop unknown names.
    team = members.map((m) => m.form);
    saveTeam();
    renderSlots();
    renderAnalysis(data.analysis);
    const missing = data.errors.map((e) => e.query);
    setStatus(missing.length ? `Couldn't find: ${missing.join(", ")}` : "", Boolean(missing.length));
  } catch (err) {
    if (err.name === "AbortError") return;
    setStatus(err.message || "Network error. Try again in a moment.", true);
  }
}

// ------------------------------------------------------------- rendering ---

function renderSlots() {
  const slots = [];
  for (let i = 0; i < MAX_TEAM; i++) {
    const li = el("li", "team-slot");
    const m = members[i];
    if (m && team[i] === m.form) {
      const img = el("img");
      img.src = m.artwork || "";
      img.alt = "";
      img.width = 96;
      img.height = 96;
      const name = el("a", "slot-name", m.display);
      name.href = `/?p=${encodeURIComponent(m.form)}`;
      const types = el("div", "types");
      types.append(...m.types.map(typeBadge));
      const remove = el("button", "slot-remove", "×");
      remove.type = "button";
      remove.setAttribute("aria-label", `Remove ${m.display}`);
      remove.addEventListener("click", () => removeMember(i));
      li.append(remove, img, name, types);
    } else if (team[i]) {
      li.classList.add("loading");
      li.append(el("span", "muted", "Loading…"));
    } else {
      li.classList.add("empty");
      li.append(el("span", "slot-plus", "+"), el("span", "muted", `Slot ${i + 1}`));
    }
    slots.push(li);
  }
  $("team-slots").replaceChildren(...slots);
  const full = team.length >= MAX_TEAM;
  $("team-input").disabled = full;
  $("team-input").placeholder = full ? "Your team is full" : "Add a Pokémon, e.g. Garchomp or Mega Charizard X";
}

function renderAnalysis(a) {
  $("analysis").hidden = !a;
  if (!a) return;
  renderWarnings(a.warnings);
  renderDefense(a.defense);
  renderCoverage(a.coverage);
}

function renderWarnings(warnings) {
  if (!warnings.length) {
    $("warnings").replaceChildren(el("p", "ok-note",
      "✅ No shared weaknesses: no type hits 3 or more members, or 2 with nobody resisting."));
    return;
  }
  $("warnings").replaceChildren(...warnings.map((w) => {
    const box = el("div", `warning ${w.severity}`);
    const covered = w.resist + w.immune;
    const head = el("div", "warning-head");
    head.append(typeBadge(w.type), el("strong", "", `${w.weak} weak`));
    const msg = `Your team is weak to ${w.type[0].toUpperCase()}${w.type.slice(1)}: ${w.weak} member${w.weak === 1 ? "" : "s"}` +
      (covered ? `, and ${covered} ${covered === 1 ? "resists" : "resist"} it.` : ", and nobody resists it.");
    box.append(head, el("p", "", msg));
    return box;
  }));
}

function renderDefense(rows) {
  const head = el("tr");
  const corner = el("th", "", "Attack");
  corner.scope = "col";
  head.append(corner, ...members.map((m) => {
    const th = el("th", "member-col");
    th.scope = "col";
    const img = el("img");
    img.src = m.artwork || "";
    img.alt = "";
    img.width = 40;
    img.height = 40;
    th.append(img, el("span", "", m.display));
    return th;
  }));
  ["Weak", "Resist"].forEach((label) => {
    const th = el("th", "total-col", label);
    th.scope = "col";
    head.append(th);
  });
  const thead = el("thead");
  thead.append(head);

  const tbody = el("tbody");
  rows.forEach((row) => {
    const tr = el("tr");
    const typeCell = el("th");
    typeCell.scope = "row";
    typeCell.append(typeBadge(row.type));
    tr.append(typeCell, ...row.multipliers.map((v) => {
      const cls = v > 1 ? "weak" : v === 0 ? "immune" : v < 1 ? "resist" : "neutral";
      return el("td", `mult ${cls} ${v >= 4 ? "x4" : ""}`, v === 1 ? "" : MULTIPLIER_LABELS[v] || `${v}×`);
    }));
    const weak = el("td", `total ${row.weak >= 3 ? "bad" : ""}`, row.weak || "");
    const resist = el("td", "total good", row.resist + row.immune || "");
    tr.append(weak, resist);
    tbody.append(tr);
  });
  $("defense").replaceChildren(thead, tbody);
}

function renderCoverage(coverage) {
  const hitTypes = Object.keys(coverage.hits);
  $("coverage-summary").textContent =
    `Your team's own-type (STAB) attacks hit ${hitTypes.length} of 18 types super-effectively.`;
  const hits = el("div", "coverage-group");
  hits.append(el("h3", "subheading", "Super-effective against"));
  const list = el("ul", "coverage-list");
  hitTypes.forEach((t) => {
    const li = el("li");
    li.append(typeBadge(t), el("span", "muted", ` by ${coverage.hits[t].join(", ")}`));
    list.append(li);
  });
  hits.append(list);

  const gaps = el("div", "coverage-group");
  gaps.append(el("h3", "subheading", "Coverage gaps"));
  if (coverage.gaps.length) {
    const badges = el("div", "types");
    badges.append(...coverage.gaps.map(typeBadge));
    gaps.append(el("p", "note muted", "No team member's own type hits these super-effectively:"), badges);
  } else {
    gaps.append(el("p", "ok-note", "✅ Every type is covered."));
  }
  $("coverage").replaceChildren(hits, gaps);
}

// ----------------------------------------------------------- autocomplete ---

const input = $("team-input");
const list = $("team-suggestions");
let activeIndex = -1;
let searchTimer = null;
let searchController = null;

function closeSuggestions() {
  list.hidden = true;
  list.replaceChildren();
  input.setAttribute("aria-expanded", "false");
  input.removeAttribute("aria-activedescendant");
  activeIndex = -1;
}

async function fetchSuggestions(q) {
  if (searchController) searchController.abort();
  searchController = new AbortController();
  try {
    const params = new URLSearchParams({ q, v: VERSION });
    const resp = await fetch(`/api/search?${params}`, { signal: searchController.signal });
    const { results = [] } = await resp.json();
    if (!results.length) return closeSuggestions();
    list.replaceChildren(...results.map((r, i) => {
      const li = el("li", "suggestion");
      li.id = `team-suggestion-${i}`;
      li.setAttribute("role", "option");
      li.dataset.name = r.name;
      li.append(el("span", "muted", `#${String(r.id).padStart(4, "0")}`), el("span", "", r.display));
      li.addEventListener("mousedown", (e) => { e.preventDefault(); closeSuggestions(); addMember(r.name); });
      return li;
    }));
    list.hidden = false;
    input.setAttribute("aria-expanded", "true");
    activeIndex = -1;
  } catch (err) {
    if (err.name !== "AbortError") console.error(err);
  }
}

input.addEventListener("input", () => {
  clearTimeout(searchTimer);
  const q = input.value.trim();
  if (!q) return closeSuggestions();
  searchTimer = setTimeout(() => fetchSuggestions(q), 150);
});

input.addEventListener("keydown", (e) => {
  const items = list.querySelectorAll("li");
  if (list.hidden || !items.length) return;
  const move = (i) => {
    items.forEach((li, j) => li.setAttribute("aria-selected", String(j === i)));
    activeIndex = i;
    input.setAttribute("aria-activedescendant", items[i].id);
  };
  if (e.key === "ArrowDown") { e.preventDefault(); move((activeIndex + 1) % items.length); }
  else if (e.key === "ArrowUp") { e.preventDefault(); move((activeIndex - 1 + items.length) % items.length); }
  else if (e.key === "Escape") { closeSuggestions(); }
  else if (e.key === "Enter" && activeIndex >= 0) {
    e.preventDefault();
    const name = items[activeIndex].dataset.name;
    closeSuggestions();
    addMember(name);
  }
});

input.addEventListener("blur", () => setTimeout(closeSuggestions, 100));

$("team-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const q = input.value.trim();
  closeSuggestions();
  if (q) addMember(q);
});

// ---------------------------------------------------------------- actions ---

$("copy-link").addEventListener("click", async () => {
  if (!team.length) return setStatus("Add some Pokémon first, then share your team.", true);
  try {
    await navigator.clipboard.writeText(location.href);
    setStatus("Link copied! Anyone with it will see this exact team.");
  } catch (e) {
    window.prompt("Copy this link to share your team:", location.href);
  }
});

$("clear-team").addEventListener("click", () => {
  team = [];
  refresh();
});

team = readTeam();
refresh();
