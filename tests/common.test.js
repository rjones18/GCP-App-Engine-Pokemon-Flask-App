// Run with: node --test tests/common.test.js
const test = require("node:test");
const assert = require("node:assert/strict");
const D = require("../static/common.js");

const entries = [
  { form: "bulbasaur", species: "bulbasaur", display: "Bulbasaur", kind: "base" },
  { form: "charizard", species: "charizard", display: "Charizard", kind: "base" },
  { form: "charizard-mega-x", species: "charizard", display: "Mega Charizard X", kind: "mega" },
  { form: "mr-mime", species: "mr-mime", display: "Mr. Mime", kind: "base" },
  { form: "farfetchd", species: "farfetchd", display: "Farfetch’d", kind: "base" },
  { form: "nidoran-f", species: "nidoran-f", display: "Nidoran♀", kind: "base" },
];

test("dayKey uses the UTC date", () => {
  assert.equal(D.dayKey(new Date("2026-12-11T23:30:00-08:00")), "2026-12-12");
});

test("dailyPick is deterministic, base species only, and salted", () => {
  const a = D.dailyPick(entries, "2026-12-11", "potd");
  assert.equal(D.dailyPick(entries, "2026-12-11", "potd"), a);
  assert.equal(a.kind, "base");
  const days = Array.from({ length: 30 }, (_, i) => D.dailyPick(entries, `2026-11-${String(i + 1).padStart(2, "0")}`, "potd").form);
  assert.ok(new Set(days).size > 1, "should vary across days");
  const differs = days.some((_, i) => D.dailyPick(entries, `2026-11-${String(i + 1).padStart(2, "0")}`, "quiz").form !== days[i]);
  assert.ok(differs, "quiz and Pokémon of the Day should not always match");
});

test("hash is stable", () => {
  assert.equal(D.hash("potd:2026-12-11"), D.hash("potd:2026-12-11"));
  assert.notEqual(D.hash("a"), D.hash("b"));
});

test("normalizeName mirrors the server", () => {
  assert.equal(D.normalizeName(" Mr. Mime "), "mr-mime");
  assert.equal(D.normalizeName("Flabébé"), "flabebe");
  assert.equal(D.normalizeName("Nidoran♀"), "nidoran-f");
  assert.equal(D.normalizeName("Farfetch’d"), "farfetchd");
});

test("quiz guesses are forgiving about punctuation and spacing", () => {
  const byForm = Object.fromEntries(entries.map((e) => [e.form, e]));
  assert.ok(D.isCorrectGuess("charizard", byForm.charizard));
  assert.ok(D.isCorrectGuess("  CHARIZARD ", byForm.charizard));
  assert.ok(D.isCorrectGuess("mr mime", byForm["mr-mime"]));
  assert.ok(D.isCorrectGuess("mrmime", byForm["mr-mime"]));
  assert.ok(D.isCorrectGuess("farfetch'd", byForm.farfetchd));
  assert.ok(D.isCorrectGuess("nidoran f", byForm["nidoran-f"]));
  assert.ok(!D.isCorrectGuess("charmander", byForm.charizard));
  assert.ok(!D.isCorrectGuess("", byForm.charizard));
});

test("randomPick respects the filter", () => {
  for (let i = 0; i < 20; i++) assert.equal(D.randomPick(entries, (e) => e.kind === "mega").form, "charizard-mega-x");
  assert.equal(D.randomPick(entries).kind, "base");
});
