"use strict";

const $ = (id) => document.getElementById(id);
const form = $("search-form");
const input = $("search-input");
const list = $("suggestions");
const statusEl = $("status");
const card = $("card");

const STAT_LABELS = {
  "hp": "HP", "attack": "Attack", "defense": "Defense",
  "special-attack": "Sp. Atk", "special-defense": "Sp. Def", "speed": "Speed",
};
const MATCHUP_LABELS = [
  ["4", "4× weak"], ["2", "2× weak"], ["0.5", "½× resists"], ["0.25", "¼× resists"], ["0", "Immune"],
];

let current = null;
let shiny = false;
let activeIndex = -1;
let searchTimer = null;
let searchController = null;

// ---------------------------------------------------------------- helpers ---

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function typeBadge(type) {
  return el("span", `type type-${type}`, type);
}

function feetInches(meters) {
  const totalInches = Math.round(meters * 39.3701);
  return `${Math.floor(totalInches / 12)}′${String(totalInches % 12).padStart(2, "0")}″`;
}

function setStatus(text, isError = false) {
  statusEl.textContent = text;
  statusEl.classList.toggle("error", isError);
}

// ------------------------------------------------------------- rendering ---

function renderCard(p) {
  current = p;
  shiny = false;
  $("shiny-btn").setAttribute("aria-pressed", "false");
  $("shiny-btn").disabled = !p.artwork_shiny;
  $("cry-btn").disabled = !p.cry;

  $("artwork").src = p.artwork || "";
  $("artwork").alt = `${p.display} official artwork`;
  $("number").textContent = `#${String(p.id).padStart(4, "0")}`;
  $("name").textContent = p.display;
  $("genus").textContent = [p.genus, p.legendary && "Legendary", p.mythical && "Mythical"].filter(Boolean).join(" · ");
  $("flavor").textContent = p.flavor_text;
  $("height").textContent = `${p.height_m.toFixed(1)} m (${feetInches(p.height_m)})`;
  $("weight").textContent = `${p.weight_kg.toFixed(1)} kg (${(p.weight_kg * 2.20462).toFixed(1)} lbs)`;
  $("generation").textContent = p.generation;

  const types = $("types");
  types.replaceChildren(...p.types.map(typeBadge));
  card.dataset.type = p.types[0];

  const abilities = $("abilities");
  abilities.replaceChildren(...p.abilities.map((a) => {
    const item = el("span", "ability", a.name);
    if (a.hidden) item.append(el("small", "muted", " (hidden)"));
    return item;
  }));

  renderStats(p.stats);
  renderMatchups(p.matchups);
  renderEvolution(p.evolution, p.name);

  card.hidden = false;
  document.title = `${p.display} · Pokédex`;
}

function renderStats(stats) {
  const rows = stats.map((s) => {
    const row = el("div", "stat");
    const bar = el("div", "stat-bar");
    const fill = el("div", "stat-fill");
    fill.style.width = `${Math.min(100, (s.value / 255) * 100)}%`;
    fill.classList.add(s.value >= 100 ? "high" : s.value >= 60 ? "mid" : "low");
    bar.append(fill);
    row.append(el("span", "stat-name", STAT_LABELS[s.name] || s.name), el("span", "stat-value", s.value), bar);
    return row;
  });
  const total = stats.reduce((sum, s) => sum + s.value, 0);
  const totalRow = el("div", "stat stat-total");
  totalRow.append(el("span", "stat-name", "Total"), el("span", "stat-value", total));
  $("stats").replaceChildren(...rows, totalRow);
}

function renderMatchups(matchups) {
  const groups = MATCHUP_LABELS.filter(([key]) => matchups[key] && matchups[key].length).map(([key, label]) => {
    const group = el("div", "matchup");
    const chips = el("div", "types");
    chips.append(...matchups[key].map(typeBadge));
    group.append(el("span", `matchup-label m-${key.replace(".", "_")}`, label), chips);
    return group;
  });
  $("matchups").replaceChildren(...(groups.length ? groups : [el("p", "muted", "No notable weaknesses or resistances.")]));
}

function renderEvolution(stages, currentName) {
  const container = $("evolution");
  if (stages.length <= 1) {
    container.replaceChildren(el("p", "muted", "This Pokémon does not evolve."));
    return;
  }
  const nodes = [];
  stages.forEach((stage, i) => {
    if (i > 0) nodes.push(el("span", "evo-arrow", "→"));
    const column = el("div", "evo-stage");
    stage.forEach((mon) => {
      const btn = el("button", "evo-mon");
      btn.type = "button";
      if (mon.name === currentName) btn.setAttribute("aria-current", "true");
      const img = el("img");
      img.src = mon.artwork;
      img.alt = "";
      img.loading = "lazy";
      btn.append(img, el("span", "evo-name", mon.display));
      if (mon.trigger) btn.append(el("small", "evo-trigger muted", mon.trigger));
      btn.addEventListener("click", () => load(mon.name));
      column.append(btn);
    });
    nodes.push(column);
  });
  container.replaceChildren(...nodes);
}

// --------------------------------------------------------------- loading ---

async function load(query, { push = true } = {}) {
  closeSuggestions();
  setStatus("Loading…");
  try {
    const resp = await fetch(`/api/pokemon/${encodeURIComponent(query)}`);
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      let msg = data.error || "Something went wrong.";
      if (data.suggestions && data.suggestions.length) msg += ` Did you mean ${data.suggestions.join(", ")}?`;
      setStatus(msg, true);
      return;
    }
    renderCard(data);
    setStatus("");
    input.value = data.display;
    if (push) history.pushState({ p: data.name }, "", `?p=${encodeURIComponent(data.name)}`);
  } catch (err) {
    console.error(err);
    setStatus("Network error. Check your connection and try again.", true);
  }
}

// ----------------------------------------------------------- autocomplete ---

function closeSuggestions() {
  list.hidden = true;
  list.replaceChildren();
  input.setAttribute("aria-expanded", "false");
  input.removeAttribute("aria-activedescendant");
  activeIndex = -1;
}

function highlight(index) {
  const items = list.querySelectorAll("li");
  items.forEach((li, i) => li.setAttribute("aria-selected", String(i === index)));
  activeIndex = index;
  if (items[index]) input.setAttribute("aria-activedescendant", items[index].id);
}

async function fetchSuggestions(q) {
  if (searchController) searchController.abort();
  searchController = new AbortController();
  try {
    const resp = await fetch(`/api/search?q=${encodeURIComponent(q)}`, { signal: searchController.signal });
    const { results = [] } = await resp.json();
    if (!results.length) return closeSuggestions();
    list.replaceChildren(...results.map((r, i) => {
      const li = el("li", "suggestion");
      li.id = `suggestion-${i}`;
      li.setAttribute("role", "option");
      li.append(el("span", "muted", `#${String(r.id).padStart(4, "0")}`), el("span", "", r.display));
      li.addEventListener("mousedown", (e) => { e.preventDefault(); load(r.name); });
      li.dataset.name = r.name;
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
  if (e.key === "ArrowDown") { e.preventDefault(); highlight((activeIndex + 1) % items.length); }
  else if (e.key === "ArrowUp") { e.preventDefault(); highlight((activeIndex - 1 + items.length) % items.length); }
  else if (e.key === "Escape") { closeSuggestions(); }
  else if (e.key === "Enter" && activeIndex >= 0) { e.preventDefault(); load(items[activeIndex].dataset.name); }
});

input.addEventListener("blur", () => setTimeout(closeSuggestions, 100));

form.addEventListener("submit", (e) => {
  e.preventDefault();
  const q = input.value.trim();
  if (q) load(q);
});

// ------------------------------------------------------------ card extras ---

$("shiny-btn").addEventListener("click", () => {
  if (!current) return;
  shiny = !shiny;
  $("shiny-btn").setAttribute("aria-pressed", String(shiny));
  $("artwork").src = shiny ? current.artwork_shiny : current.artwork;
});

$("cry-btn").addEventListener("click", () => {
  if (current && current.cry) new Audio(current.cry).play().catch(() => setStatus("Couldn't play the cry.", true));
});

window.addEventListener("popstate", (e) => {
  if (e.state && e.state.p) load(e.state.p, { push: false });
});

const initial = new URLSearchParams(location.search).get("p");
if (initial) load(initial, { push: false });
