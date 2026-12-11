// Stat math for Generation III+ games. Works in the browser (window.PokeStats)
// and in Node (require) so the formulas can be unit tested.
(function (root) {
  "use strict";

  const STAT_KEYS = ["hp", "attack", "defense", "special-attack", "special-defense", "speed"];
  const MAX_IV = 31;
  const MAX_EV = 252;
  const MAX_TOTAL_EV = 510;

  // nature -> [boosted stat, hindered stat]; neutral natures have neither.
  const NATURES = {
    hardy: [null, null], lonely: ["attack", "defense"], brave: ["attack", "speed"],
    adamant: ["attack", "special-attack"], naughty: ["attack", "special-defense"],
    bold: ["defense", "attack"], docile: [null, null], relaxed: ["defense", "speed"],
    impish: ["defense", "special-attack"], lax: ["defense", "special-defense"],
    timid: ["speed", "attack"], hasty: ["speed", "defense"], serious: [null, null],
    jolly: ["speed", "special-attack"], naive: ["speed", "special-defense"],
    modest: ["special-attack", "attack"], mild: ["special-attack", "defense"],
    quiet: ["special-attack", "speed"], bashful: [null, null], rash: ["special-attack", "special-defense"],
    calm: ["special-defense", "attack"], gentle: ["special-defense", "defense"],
    sassy: ["special-defense", "speed"], careful: ["special-defense", "special-attack"], quirky: [null, null],
  };

  // Nature effect as an integer percentage, matching the games' integer math.
  function naturePercent(nature, stat) {
    const [up, down] = NATURES[nature] || [null, null];
    if (stat === up) return 110;
    if (stat === down) return 90;
    return 100;
  }

  function clamp(n, lo, hi) {
    n = Math.floor(Number(n));
    return Number.isFinite(n) ? Math.min(hi, Math.max(lo, n)) : lo;
  }

  // opts: { level, iv, ev, nature, alwaysOneHp } (alwaysOneHp is for Shedinja)
  function calcStat(stat, base, opts) {
    const level = clamp(opts.level, 1, 100);
    const iv = clamp(opts.iv, 0, MAX_IV);
    const ev = clamp(opts.ev, 0, MAX_EV);
    const core = Math.floor(((2 * base + iv + Math.floor(ev / 4)) * level) / 100);
    if (stat === "hp") return opts.alwaysOneHp ? 1 : core + level + 10;
    return Math.floor(((core + 5) * naturePercent(opts.nature, stat)) / 100);
  }

  // Training scenarios from worst to best. "nature" is relative to each stat:
  // "hinder" uses a nature that lowers that stat, "boost" one that raises it.
  const SCENARIOS = [
    { id: "min", label: "Minimum", detail: "0 IVs · 0 EVs · ▼ nature", iv: 0, ev: 0, nature: "hinder" },
    { id: "untrained", label: "Perfect IVs, untrained", detail: "31 IVs · 0 EVs · neutral", iv: MAX_IV, ev: 0, nature: "neutral" },
    { id: "max-hinder", label: "Max, ▼ nature", detail: "31 IVs · 252 EVs · lowers stat", iv: MAX_IV, ev: MAX_EV, nature: "hinder" },
    { id: "max-neutral", label: "Max, neutral nature", detail: "31 IVs · 252 EVs · neutral", iv: MAX_IV, ev: MAX_EV, nature: "neutral" },
    { id: "max", label: "Max, ▲ nature", detail: "31 IVs · 252 EVs · raises stat", iv: MAX_IV, ev: MAX_EV, nature: "boost" },
  ];

  function potential(stat, base, level, scenario, alwaysOneHp) {
    const nature = scenario.nature === "boost" ? boostingNatureFor(stat)
      : scenario.nature === "hinder" ? hinderingNatureFor(stat) : "hardy";
    return calcStat(stat, base, { level, iv: scenario.iv, ev: scenario.ev, nature, alwaysOneHp });
  }

  // Lowest and highest possible value of a stat at a level.
  function statRange(stat, base, level, alwaysOneHp) {
    return {
      min: potential(stat, base, level, SCENARIOS[0], alwaysOneHp),
      max: potential(stat, base, level, SCENARIOS[SCENARIOS.length - 1], alwaysOneHp),
    };
  }

  function boostingNatureFor(stat) {
    return Object.keys(NATURES).find((n) => NATURES[n][0] === stat);
  }

  function hinderingNatureFor(stat) {
    return Object.keys(NATURES).find((n) => NATURES[n][1] === stat);
  }

  // Keys of the highest value(s) in an object like { attack: 120, speed: 120 }.
  function strongest(values) {
    const top = Math.max(...Object.values(values));
    return Object.keys(values).filter((k) => values[k] === top);
  }

  const api = {
    STAT_KEYS, NATURES, MAX_IV, MAX_EV, MAX_TOTAL_EV, SCENARIOS,
    naturePercent, calcStat, potential, statRange, boostingNatureFor, hinderingNatureFor, strongest,
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.PokeStats = api;
})(typeof window !== "undefined" ? window : globalThis);
