// Run with: node --test tests/
const test = require("node:test");
const assert = require("node:assert/strict");
const S = require("../static/stats.js");

const GARCHOMP = { hp: 108, attack: 130, defense: 95, "special-attack": 80, "special-defense": 85, speed: 102 };

test("matches Bulbapedia's worked example (Lv. 78 Adamant Garchomp)", () => {
  const spread = {
    hp: [24, 74], attack: [12, 190], defense: [30, 91],
    "special-attack": [16, 48], "special-defense": [23, 84], speed: [5, 23],
  };
  const expected = { hp: 289, attack: 278, defense: 193, "special-attack": 135, "special-defense": 171, speed: 171 };
  for (const stat of S.STAT_KEYS) {
    const [iv, ev] = spread[stat];
    assert.equal(S.calcStat(stat, GARCHOMP[stat], { level: 78, iv, ev, nature: "adamant" }), expected[stat], stat);
  }
});

test("level 100 maximums", () => {
  assert.equal(S.calcStat("hp", 108, { level: 100, iv: 31, ev: 252 }), 420);
  assert.equal(S.calcStat("attack", 130, { level: 100, iv: 31, ev: 252, nature: "adamant" }), 394);
});

test("stat ranges use hindering and boosting natures", () => {
  assert.deepEqual(S.statRange("attack", 130, 100), { min: 238, max: 394 });
  assert.deepEqual(S.statRange("hp", 108, 50), { min: 168, max: 215 });
});

test("training scenarios at Lv. 50 and 100 (Garchomp Attack, base 130)", () => {
  const at = (level) => S.SCENARIOS.map((sc) => S.potential("attack", 130, level, sc));
  // min, perfect IVs untrained, max hindering, max neutral, max beneficial
  assert.deepEqual(at(100), [238, 296, 323, 359, 394]);
  assert.deepEqual(at(50), [121, 150, 163, 182, 200]);
});

test("nature never changes HP", () => {
  const hp = S.SCENARIOS.slice(2).map((sc) => S.potential("hp", 108, 100, sc));
  assert.deepEqual(hp, [420, 420, 420]);
});

test("Shedinja always has 1 HP", () => {
  assert.equal(S.calcStat("hp", 1, { level: 100, iv: 31, ev: 252, alwaysOneHp: true }), 1);
  assert.deepEqual(S.statRange("hp", 1, 50, true), { min: 1, max: 1 });
});

test("natures: every non-neutral nature boosts one stat and hinders another", () => {
  assert.equal(Object.keys(S.NATURES).length, 25);
  for (const [up, down] of Object.values(S.NATURES)) {
    assert.ok((up === null) === (down === null));
    if (up) assert.notEqual(up, down);
  }
  assert.equal(S.naturePercent("modest", "special-attack"), 110);
  assert.equal(S.naturePercent("modest", "attack"), 90);
  assert.equal(S.naturePercent("modest", "hp"), 100);
});

test("inputs are clamped to legal values", () => {
  const legal = S.calcStat("attack", 100, { level: 100, iv: 31, ev: 252, nature: "hardy" });
  assert.equal(S.calcStat("attack", 100, { level: 100, iv: 99, ev: 999, nature: "hardy" }), legal);
  assert.equal(S.calcStat("attack", 100, { level: 100, iv: "abc", ev: -5, nature: "hardy" }),
               S.calcStat("attack", 100, { level: 100, iv: 0, ev: 0, nature: "hardy" }));
});

test("strongest returns ties", () => {
  assert.deepEqual(S.strongest({ attack: 120, speed: 120, hp: 80 }), ["attack", "speed"]);
});
