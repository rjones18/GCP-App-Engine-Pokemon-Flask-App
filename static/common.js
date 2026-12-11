// Helpers shared by every page (window.Dex). Pure functions are also exported for Node tests.
(function (root) {
  "use strict";

  const ARTWORK = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/";
  const FAVORITES_KEY = "favorites";

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function typeBadge(type) {
    return el("span", `type type-${type}`, type);
  }

  function artworkUrl(artId) {
    return `${ARTWORK}${artId}.png`;
  }

  // ------------------------------------------------------------ the index ---

  let indexPromise = null;

  // Every Pokémon and notable form, built by scripts/build_index.py. Fetched once per page.
  function loadIndex() {
    if (!indexPromise) {
      const url = document.body.dataset.indexUrl;
      indexPromise = fetch(url).then((r) => {
        if (!r.ok) throw new Error(`Couldn't load the Pokémon list (${r.status})`);
        return r.json();
      }).then((data) => data.pokemon);
      indexPromise.catch(() => { indexPromise = null; });  // allow a retry later
    }
    return indexPromise;
  }

  // --------------------------------------------------- daily / random picks ---

  // UTC date, so everyone gets the same "daily" Pokémon at the same time.
  function dayKey(date) {
    return (date || new Date()).toISOString().slice(0, 10);
  }

  // FNV-1a: a small, stable string hash (same result in every browser).
  function hash(text) {
    let h = 0x811c9dc5;
    for (let i = 0; i < text.length; i++) {
      h ^= text.charCodeAt(i);
      h = Math.imul(h, 0x01000193) >>> 0;
    }
    return h;
  }

  // Deterministic pick from the base species for a given day; "salt" keeps the
  // Pokémon of the Day and the daily quiz answer from always matching.
  function dailyPick(entries, key, salt) {
    const species = entries.filter((e) => e.kind === "base");
    return species[hash(`${salt}:${key}`) % species.length];
  }

  function randomPick(entries, filter) {
    const pool = entries.filter(filter || ((e) => e.kind === "base"));
    return pool[Math.floor(Math.random() * pool.length)];
  }

  // ------------------------------------------------------------ the quiz ---

  // Mirrors pokeapi.normalize() on the server: "Mr. Mime" -> "mr-mime", "Flabébé" -> "flabebe".
  function normalizeName(text) {
    return String(text || "").trim().toLowerCase()
      .replace(/♀/g, "-f").replace(/♂/g, "-m")
      .normalize("NFD").replace(/[̀-ͯ]/g, "")
      .replace(/[.'’:]/g, "")
      .replace(/[\s_]+/g, "-").replace(/-{2,}/g, "-").replace(/^-|-$/g, "");
  }

  // Accept the official name with or without punctuation/spaces ("mr mime", "mrmime", "Farfetch'd").
  function isCorrectGuess(guess, entry) {
    const g = normalizeName(guess);
    if (!g) return false;
    const answers = [entry.species, normalizeName(entry.display)];
    return answers.some((a) => a === g || a.replace(/-/g, "") === g.replace(/-/g, ""));
  }

  // ------------------------------------------------------------ favorites ---

  function getFavorites() {
    try {
      const saved = JSON.parse(localStorage.getItem(FAVORITES_KEY) || "[]");
      return Array.isArray(saved) ? saved : [];
    } catch (e) {
      return [];
    }
  }

  function isFavorite(form) {
    return getFavorites().some((f) => f.form === form);
  }

  // entry: { form, display, num } plus either artwork (a URL) or art (an artwork id).
  // Returns true if it's now a favorite.
  function toggleFavorite(entry) {
    let favorites = getFavorites();
    const exists = favorites.some((f) => f.form === entry.form);
    favorites = exists
      ? favorites.filter((f) => f.form !== entry.form)
      : [...favorites, { form: entry.form, display: entry.display, num: entry.num,
        artwork: entry.artwork || artworkUrl(entry.art) }];
    try { localStorage.setItem(FAVORITES_KEY, JSON.stringify(favorites)); } catch (e) { /* storage blocked */ }
    return !exists;
  }

  const api = {
    el, typeBadge, artworkUrl, loadIndex, dayKey, hash, dailyPick, randomPick,
    normalizeName, isCorrectGuess, getFavorites, isFavorite, toggleFavorite,
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Dex = api;
})(typeof window !== "undefined" ? window : globalThis);
