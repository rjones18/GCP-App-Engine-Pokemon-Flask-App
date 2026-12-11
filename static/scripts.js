"use strict";

const $ = (id) => document.getElementById(id);
const form = $("search-form");
const input = $("search-input");
const list = $("suggestions");
const statusEl = $("status");
const card = $("card");
const intro = $("intro");
const VERSION = document.body.dataset.version || "";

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
  $("cry-legacy-btn").hidden = !p.cry_legacy;

  $("artwork").src = p.artwork || "";
  $("artwork").alt = `${p.display} official artwork`;
  $("number").textContent = `#${String(p.id).padStart(4, "0")}`;
  $("name").textContent = p.display;
  $("genus").textContent = [p.genus, p.legendary && "Legendary", p.mythical && "Mythical"].filter(Boolean).join(" · ");
  renderFlavor(p);
  $("height").textContent = `${p.height_m.toFixed(1)} m (${feetInches(p.height_m)})`;
  $("weight").textContent = `${p.weight_kg.toFixed(1)} kg (${(p.weight_kg * 2.20462).toFixed(1)} lbs)`;
  $("generation").textContent = p.generation;

  const types = $("types");
  types.replaceChildren(...p.types.map(typeBadge));
  card.dataset.type = p.types[0];
  card.dataset.type2 = p.types[1] || p.types[0];

  const abilities = $("abilities");
  abilities.replaceChildren(...p.abilities.map((a) => {
    const item = el("span", "ability", a.name);
    if (a.hidden) item.append(el("small", "muted", " (hidden)"));
    return item;
  }));

  renderForms(p);
  renderGallery();
  renderStats();
  renderMatchups(p.matchups);
  renderEvolution(p.evolution, p.name);

  card.hidden = false;
  intro.hidden = true;
  document.title = `${p.display} · Pokédex`;
}

// ------------------------------------------------- stats + IV/EV calculator ---

const S = window.PokeStats;
const SHEDINJA_ID = 292;
const SHORT_LABELS = {
  "hp": "HP", "attack": "Atk", "defense": "Def",
  "special-attack": "Sp. Atk", "special-defense": "Sp. Def", "speed": "Speed",
};
const calc = { level: 50, nature: "hardy", ivs: {}, evs: {} };
S.STAT_KEYS.forEach((k) => { calc.ivs[k] = S.MAX_IV; calc.evs[k] = 0; });

function renderStats() {
  if (!current) return;
  renderBaseStats();
  renderPotential();
  renderCalcResult();
}

function renderBaseStats() {
  const stats = current.stats;
  const top = S.strongest(Object.fromEntries(stats.map((s) => [s.name, s.value])));

  const rows = stats.map((s) => {
    const row = el("div", "stat");
    const value = el("span", "stat-value", s.value);
    if (top.includes(s.name)) { value.classList.add("top"); value.prepend("★ "); }
    const bar = el("div", "stat-bar");
    const fill = el("div", "stat-fill");
    fill.style.width = `${Math.min(100, (s.value / 255) * 100)}%`;
    fill.classList.add(s.value >= 100 ? "high" : s.value >= 60 ? "mid" : "low");
    bar.append(fill);
    row.append(el("span", "stat-name", STAT_LABELS[s.name] || s.name), value, bar);
    return row;
  });
  const totalRow = el("div", "stat stat-total");
  totalRow.append(el("span", "stat-name", "Total"), el("span", "stat-value", stats.reduce((sum, s) => sum + s.value, 0)));
  $("stats").replaceChildren(...rows, totalRow);

  const yields = stats.filter((s) => s.ev_yield > 0).map((s) => `+${s.ev_yield} ${STAT_LABELS[s.name] || s.name}`);
  $("ev-yield").textContent = yields.length ? `EV yield (earned for defeating it): ${yields.join(", ")}` : "";
}

// A row header cell with a title and a small description underneath.
function rowHeader(title, detail) {
  const th = el("th");
  th.scope = "row";
  th.append(el("span", "row-title", title));
  if (detail) th.append(el("small", "row-detail muted", detail));
  return th;
}

function statHeaderRow(firstLabel) {
  const tr = el("tr");
  const corner = el("th", "", firstLabel || "");
  corner.scope = "col";
  tr.append(corner, ...current.stats.map((s) => {
    const th = el("th", "", SHORT_LABELS[s.name] || s.name);
    th.scope = "col";
    return th;
  }));
  const thead = el("thead");
  thead.append(tr);
  return thead;
}

function renderPotential() {
  const oneHp = current.id === SHEDINJA_ID;
  const stats = current.stats;
  const tbody = el("tbody");

  const baseRow = el("tr", "row-base");
  const total = stats.reduce((sum, s) => sum + s.value, 0);
  baseRow.append(rowHeader("Base stats", `Total ${total}`), ...stats.map((s) => el("td", "", s.value)));
  tbody.append(baseRow);

  [50, 100].forEach((level) => {
    const group = el("tr", "row-group");
    const th = el("th");
    th.append(el("span", "group-label", `Level ${level}`));
    th.scope = "colgroup";
    th.colSpan = stats.length + 1;
    group.append(th);
    tbody.append(group);

    S.SCENARIOS.forEach((sc) => {
      const tr = el("tr", `row-${sc.id}`);
      tr.append(rowHeader(sc.label, sc.detail), ...stats.map((s) =>
        el("td", "", S.potential(s.name, s.value, level, sc, oneHp))));
      tbody.append(tr);
    });
  });

  $("potential").replaceChildren(statHeaderRow(), tbody);
}

function renderCalcResult() {
  const oneHp = current.id === SHEDINJA_ID;
  const stats = current.stats;
  const [boosted, hindered] = S.NATURES[calc.nature];
  const yours = Object.fromEntries(stats.map((s) => [s.name, S.calcStat(s.name, s.value, {
    level: calc.level, iv: calc.ivs[s.name], ev: calc.evs[s.name], nature: calc.nature, alwaysOneHp: oneHp,
  })]));
  // HP uses a different formula (adds level + 10), so it isn't comparable to the other final stats.
  const { hp: _hp, ...battleStats } = yours;
  const top = S.strongest(battleStats);

  const yourRow = el("tr", "row-yours");
  yourRow.append(rowHeader("Your Pokémon", `Lv. ${calc.level}`), ...stats.map((s) => {
    const td = el("td", "", yours[s.name]);
    if (top.includes(s.name)) td.classList.add("top");
    if (s.name === boosted) td.append(el("span", "nature-up", " ▲"));
    if (s.name === hindered) td.append(el("span", "nature-down", " ▼"));
    return td;
  }));

  const rangeRow = el("tr", "row-range");
  rangeRow.append(rowHeader("Possible range", `Lv. ${calc.level}`), ...stats.map((s) => {
    const r = S.statRange(s.name, s.value, calc.level, oneHp);
    return el("td", "", `${r.min}–${r.max}`);
  }));

  const tbody = el("tbody");
  tbody.append(yourRow, rangeRow);
  $("calc-result").replaceChildren(statHeaderRow(), tbody);

  const totalEvs = Object.values(calc.evs).reduce((a, b) => a + b, 0);
  $("ev-total").textContent = `EVs used: ${totalEvs} / ${S.MAX_TOTAL_EV}`;
  $("ev-total").classList.toggle("over", totalEvs > S.MAX_TOTAL_EV);
}

function numberInput(id, label, value, max, step) {
  const wrap = el("label", "calc-field");
  wrap.htmlFor = id;
  const input = el("input");
  Object.assign(input, { id, type: "number", min: 0, max, step, value, inputMode: "numeric" });
  wrap.append(el("span", "muted", label), input);
  return { wrap, input };
}

function clampInput(input, max) {
  const n = Math.min(max, Math.max(0, Math.floor(Number(input.value) || 0)));
  if (String(n) !== input.value) input.value = n;
  return n;
}

function buildCalculator() {
  const select = $("nature");
  select.replaceChildren(...Object.entries(S.NATURES).map(([nature, [up, down]]) => {
    const label = nature[0].toUpperCase() + nature.slice(1);
    const effect = up ? ` (+${STAT_LABELS[up]} −${STAT_LABELS[down]})` : " (neutral)";
    const opt = el("option", "", label + effect);
    opt.value = nature;
    return opt;
  }));
  select.value = calc.nature;
  select.addEventListener("change", () => { calc.nature = select.value; renderStats(); });

  const ivInputs = {};
  const evInputs = {};
  const rows = S.STAT_KEYS.map((stat) => {
    const row = el("div", "calc-row");
    const iv = numberInput(`iv-${stat}`, "IV", calc.ivs[stat], S.MAX_IV, 1);
    const ev = numberInput(`ev-${stat}`, "EV", calc.evs[stat], S.MAX_EV, 4);
    iv.input.addEventListener("input", () => { calc.ivs[stat] = clampInput(iv.input, S.MAX_IV); renderStats(); });
    ev.input.addEventListener("input", () => { calc.evs[stat] = clampInput(ev.input, S.MAX_EV); renderStats(); });
    ivInputs[stat] = iv.input;
    evInputs[stat] = ev.input;
    row.append(el("span", "stat-name", STAT_LABELS[stat]), iv.wrap, ev.wrap);
    return row;
  });
  $("calc-grid").replaceChildren(...rows);

  $("max-ivs").addEventListener("click", () => {
    S.STAT_KEYS.forEach((k) => { calc.ivs[k] = S.MAX_IV; ivInputs[k].value = S.MAX_IV; });
    renderStats();
  });
  $("reset-evs").addEventListener("click", () => {
    S.STAT_KEYS.forEach((k) => { calc.evs[k] = 0; evInputs[k].value = 0; });
    renderStats();
  });

  const levelInput = $("level");
  const setLevel = (value) => {
    calc.level = Math.min(100, Math.max(1, Math.floor(Number(value) || 1)));
    levelInput.value = calc.level;
    document.querySelectorAll("[data-level]").forEach((b) =>
      b.setAttribute("aria-pressed", String(Number(b.dataset.level) === calc.level)));
    renderStats();
  };
  levelInput.addEventListener("change", () => setLevel(levelInput.value));
  document.querySelectorAll("[data-level]").forEach((b) => b.addEventListener("click", () => setLevel(b.dataset.level)));
  setLevel(calc.level);
}

buildCalculator();

function renderForms(p) {
  const container = $("forms");
  container.hidden = !p.forms.length;
  container.replaceChildren(...p.forms.map((f) => {
    const btn = el("button", "form-btn", f.label);
    btn.type = "button";
    btn.setAttribute("aria-pressed", String(f.name === p.form));
    if (/^Mega\b/.test(f.label)) btn.classList.add("form-mega");
    if (f.label === "Gigantamax") btn.classList.add("form-gmax");
    btn.addEventListener("click", () => { if (f.name !== p.form) load(f.name); });
    return btn;
  }));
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
    const resp = await fetch(`/api/pokemon/${encodeURIComponent(query)}?v=${VERSION}`);
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      let msg = data.error || "Something went wrong.";
      if (data.suggestions && data.suggestions.length) msg += ` Did you mean ${data.suggestions.join(", ")}?`;
      setStatus(msg, true);
      if (card.hidden) intro.hidden = false;
      return;
    }
    renderCard(data);
    setStatus("");
    input.value = data.display;
    if (push) history.pushState({ p: data.form }, "", `?p=${encodeURIComponent(data.form)}`);
  } catch (err) {
    console.error(err);
    setStatus("Network error. Check your connection and try again.", true);
    if (card.hidden) intro.hidden = false;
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
    const resp = await fetch(`/api/search?q=${encodeURIComponent(q)}&v=${VERSION}`, { signal: searchController.signal });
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

function playCry(url) {
  if (url) new Audio(url).play().catch(() => setStatus("Couldn't play the cry.", true));
}
$("cry-btn").addEventListener("click", () => current && playCry(current.cry));
$("cry-legacy-btn").addEventListener("click", () => current && playCry(current.cry_legacy));

// --------------------------------------------------------- Pokédex entries ---

function renderFlavor(p) {
  const select = $("flavor-game");
  const entries = p.flavor_texts && p.flavor_texts.length ? p.flavor_texts : [{ games: [], text: p.flavor_text }];
  select.replaceChildren(...entries.map((e, i) => {
    const opt = el("option", "", e.games.length ? e.games.join(" / ") : "Pokédex entry");
    opt.value = i;
    return opt;
  }));
  select.hidden = entries.length < 2;
  select.onchange = () => { $("flavor").textContent = entries[select.value].text; };
  $("flavor").textContent = entries[0].text;
}

// ---------------------------------------------------------- sprite gallery ---

const gallery = { side: "front", shiny: false, animated: false };

function renderGallery() {
  if (!current) return;
  const tiles = current.sprite_gallery || [];
  const hasAnimated = tiles.some((t) => t.animated);
  $("gallery-animated").disabled = !hasAnimated;
  const key = `${gallery.side}_${gallery.shiny ? "shiny" : "default"}`;

  const nodes = tiles.map((t) => {
    const tile = el("figure", "sprite-tile");
    const frame = el("div", "sprite-frame");
    const src = (gallery.animated && t.animated && t.animated[key]) || t.sprites[key];
    if (src) {
      const img = el("img");
      img.src = src;
      img.alt = `${current.display} ${gallery.side}${gallery.shiny ? " shiny" : ""} sprite from ${t.game}`;
      img.loading = "lazy";
      if (t.generation) img.classList.add("pixel");
      frame.append(img);
    } else {
      const reason = gallery.shiny && t.generation === 1 ? "No shinies in Gen I"
        : gallery.side === "back" && !t.generation ? "No back view" : "Not available";
      frame.append(el("span", "sprite-missing muted", reason));
    }
    const caption = el("figcaption", "", t.game);
    if (t.generation) caption.append(el("small", "muted", ` · Gen ${t.generation}`));
    tile.append(frame, caption);
    return tile;
  });
  $("gallery").replaceChildren(...(nodes.length ? nodes : [el("p", "muted", "No game sprites for this form.")]));
}

document.querySelectorAll("[data-side]").forEach((b) => b.addEventListener("click", () => {
  gallery.side = b.dataset.side;
  document.querySelectorAll("[data-side]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
  renderGallery();
}));
$("gallery-shiny").addEventListener("click", (e) => {
  gallery.shiny = !gallery.shiny;
  e.currentTarget.setAttribute("aria-pressed", String(gallery.shiny));
  renderGallery();
});
$("gallery-animated").addEventListener("click", (e) => {
  gallery.animated = !gallery.animated;
  e.currentTarget.setAttribute("aria-pressed", String(gallery.animated));
  renderGallery();
});

// ------------------------------------------------------------- color theme ---

const THEMES = [["auto", "🌓 Auto"], ["light", "☀️ Light"], ["dark", "🌙 Dark"]];

function applyTheme(theme) {
  if (theme === "auto") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = theme;
  const [, label] = THEMES.find(([t]) => t === theme);
  $("theme-btn").textContent = label;
  $("theme-btn").setAttribute("aria-label", `Color theme: ${theme}. Click to change.`);
}

$("theme-btn").addEventListener("click", () => {
  const now = document.documentElement.dataset.theme || "auto";
  const next = THEMES[(THEMES.findIndex(([t]) => t === now) + 1) % THEMES.length][0];
  try { localStorage.setItem("theme", next); } catch (e) { /* storage blocked: applies for this visit only */ }
  applyTheme(next);
});
applyTheme(document.documentElement.dataset.theme || "auto");

function showHome() {
  current = null;
  card.hidden = true;
  intro.hidden = false;
  input.value = "";
  setStatus("");
  document.title = "Pokédex";
}

document.querySelectorAll("[data-try]").forEach((btn) =>
  btn.addEventListener("click", () => load(btn.dataset.try)));

window.addEventListener("popstate", (e) => {
  if (e.state && e.state.p) load(e.state.p, { push: false });
  else showHome();
});

const initial = new URLSearchParams(location.search).get("p");
if (initial) {
  intro.hidden = true;  // avoid flashing the instructions before a shared link loads
  history.replaceState({ p: initial }, "", location.href);  // so Back returns here, not to the intro
  load(initial, { push: false });
}
