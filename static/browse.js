"use strict";

// Browse grid: filters and sorting run in the browser over the static index, so every
// change is instant. Filter state is kept in the URL so a view can be bookmarked or shared.

const { el, typeBadge, artworkUrl, loadIndex, getFavorites } = window.Dex;
const $ = (id) => document.getElementById(id);
const PAGE_SIZE = 60;
const STAT_NAMES = ["HP", "Attack", "Defense", "Sp. Atk", "Sp. Def", "Speed"];
const GEN_NAMES = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX"];
const CATEGORY_TEXT = {
  base: "Pokémon", legendary: "Legendary Pokémon", mythical: "Mythical Pokémon", mega: "Mega Evolutions",
  regional: "regional forms", gmax: "Gigantamax forms", all: "Pokémon and forms", favorites: "favorites",
};
const FIELDS = { q: "f-q", gen: "f-gen", type: "f-type", cat: "f-cat", sort: "f-sort" };
const DEFAULTS = { q: "", gen: "", type: "", cat: "base", sort: "num" };

let all = [];
let results = [];
let shown = 0;

function state() {
  return Object.fromEntries(Object.entries(FIELDS).map(([k, id]) => [k, $(id).value.trim()]));
}

function readUrl() {
  const params = new URLSearchParams(location.search);
  Object.entries(FIELDS).forEach(([k, id]) => {
    const v = params.get(k);
    const field = $(id);
    if (v === null) { field.value = DEFAULTS[k]; return; }
    // Only accept values the controls actually offer.
    if (field.tagName === "SELECT" && ![...field.options].some((o) => o.value === v)) return;
    field.value = v.slice(0, 40);
  });
}

function writeUrl(s) {
  const params = new URLSearchParams();
  Object.entries(s).forEach(([k, v]) => { if (v && v !== DEFAULTS[k]) params.set(k, v); });
  const qs = params.toString();
  history.replaceState(null, "", qs ? `?${qs}` : location.pathname);
}

const total = (e) => e.stats.reduce((a, b) => a + b, 0);

function matches(e, s, favorites) {
  if (s.cat === "favorites") { if (!favorites.has(e.form)) return false; }
  else if (s.cat === "legendary") { if (e.kind !== "base" || !e.legendary) return false; }
  else if (s.cat === "mythical") { if (e.kind !== "base" || !e.mythical) return false; }
  else if (s.cat !== "all" && e.kind !== s.cat) return false;
  if (s.gen && e.gen !== Number(s.gen)) return false;
  if (s.type && !e.types.includes(s.type)) return false;
  if (s.q) {
    const q = s.q.toLowerCase();
    if (!e.display.toLowerCase().includes(q) && !e.form.includes(q) && String(e.num) !== q.replace(/^#0*/, "")) return false;
  }
  return true;
}

function sorter(sort) {
  if (sort === "name") return (a, b) => a.display.localeCompare(b.display);
  if (sort === "total") return (a, b) => total(b) - total(a) || a.num - b.num;
  if (/^[0-5]$/.test(sort)) return (a, b) => b.stats[sort] - a.stats[sort] || a.num - b.num;
  return (a, b) => a.num - b.num || a.art - b.art;
}

function describe(s, count) {
  const parts = [];
  if (s.type) parts.push(`${s.type[0].toUpperCase()}${s.type.slice(1)}-type`);
  const noun = CATEGORY_TEXT[s.cat] || "Pokémon";
  parts.push(count === 1 ? noun.replace(/s$/, "") : noun);  // "1 favorite", "1 Mega Evolution"
  if (s.gen) parts.push(`from Gen ${GEN_NAMES[s.gen - 1]}`);
  if (s.q) parts.push(`matching “${s.q}”`);
  const order = s.sort === "total" ? ", strongest first" : /^[0-5]$/.test(s.sort) ? `, highest ${STAT_NAMES[s.sort]} first` : "";
  return `${count.toLocaleString()} ${parts.join(" ")}${order}`;
}

function tile(e, sort) {
  const li = el("li", "browse-tile");
  const link = el("a", "browse-link");
  link.href = `/?p=${encodeURIComponent(e.form)}`;
  const img = el("img");
  img.src = artworkUrl(e.art);
  img.alt = "";
  img.loading = "lazy";
  img.width = 120;
  img.height = 120;
  img.addEventListener("error", () => img.classList.add("missing"), { once: true });
  const types = el("div", "types");
  types.append(...e.types.map(typeBadge));
  const stat = /^[0-5]$/.test(sort) ? `${STAT_NAMES[sort]} ${e.stats[sort]}` : `Total ${total(e)}`;
  link.append(img, el("span", "muted tile-num", `#${String(e.num).padStart(4, "0")}`),
    el("span", "tile-name", e.display), types, el("span", "tile-stat", stat));
  li.append(link);
  return li;
}

function renderMore() {
  const s = state();
  const next = results.slice(shown, shown + PAGE_SIZE);
  $("browse-grid").append(...next.map((e) => tile(e, s.sort)));
  shown += next.length;
  $("browse-more").hidden = shown >= results.length;
}

function apply() {
  const s = state();
  writeUrl(s);
  const favorites = new Set(getFavorites().map((f) => f.form));
  results = all.filter((e) => matches(e, s, favorites)).sort(sorter(s.sort));
  shown = 0;
  $("browse-grid").replaceChildren();
  $("browse-count").classList.remove("error");
  if (!results.length) {
    $("browse-count").textContent = s.cat === "favorites" && !favorites.size
      ? "No favorites yet. Tap ☆ Favorite on any Pokémon's page to add it here."
      : "No Pokémon match these filters.";
    $("browse-more").hidden = true;
    return;
  }
  $("browse-count").textContent = describe(s, results.length);
  renderMore();
}

let typingTimer = null;
$("f-q").addEventListener("input", () => { clearTimeout(typingTimer); typingTimer = setTimeout(apply, 150); });
["f-gen", "f-type", "f-cat", "f-sort"].forEach((id) => $(id).addEventListener("change", apply));
$("browse-filters").addEventListener("submit", (e) => { e.preventDefault(); apply(); });
$("f-reset").addEventListener("click", () => {
  Object.entries(FIELDS).forEach(([k, id]) => { $(id).value = DEFAULTS[k]; });
  apply();
});
$("browse-more").addEventListener("click", renderMore);

// Load the next page automatically when the "Show more" button scrolls into view.
if ("IntersectionObserver" in window) {
  new IntersectionObserver((items) => {
    if (items.some((i) => i.isIntersecting) && !$("browse-more").hidden) renderMore();
  }, { rootMargin: "400px" }).observe($("browse-more"));
}

readUrl();
loadIndex().then((entries) => { all = entries; apply(); }).catch((err) => {
  $("browse-count").textContent = err.message;
  $("browse-count").classList.add("error");
});
