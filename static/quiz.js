"use strict";

// "Who's that Pokémon?": daily puzzle (same answer for everyone, streak tracked in the
// browser) and endless practice. The answer comes from the static index, picked locally.

const { el, typeBadge, artworkUrl, loadIndex, dayKey, dailyPick, randomPick, isCorrectGuess } = window.Dex;
const $ = (id) => document.getElementById(id);
const MAX_GUESSES = 5;
const DAILY_KEY = "quiz-daily";
const GEN_NAMES = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX"];

let entries = [];
let mode = "daily";
let answer = null;
let guesses = [];
let finished = false;
let practice = { played: 0, correct: 0 };

function load(key, fallback) {
  try { return JSON.parse(localStorage.getItem(key)) || fallback; } catch (e) { return fallback; }
}
function save(key, value) {
  try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) { /* storage blocked */ }
}

// Daily record: { today: {date, guesses, solved, done}, played, wins, streak, best, lastWin }
function dailyRecord() {
  return load(DAILY_KEY, { today: null, played: 0, wins: 0, streak: 0, best: 0, lastWin: null });
}

function yesterday(key) {
  const d = new Date(`${key}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() - 1);
  return dayKey(d);
}

// --------------------------------------------------------------- rounds ---

function startRound() {
  const today = dayKey();
  if (mode === "daily") {
    answer = dailyPick(entries, today, "quiz");
    const rec = dailyRecord();
    const saved = rec.today && rec.today.date === today ? rec.today : null;
    guesses = saved ? saved.guesses : [];
    finished = Boolean(saved && saved.done);
  } else {
    const gen = $("practice-gen").value;
    answer = randomPick(entries, (e) => e.kind === "base" && (!gen || e.gen === Number(gen)));
    guesses = [];
    finished = false;
  }
  const img = $("quiz-img");
  img.hidden = true;
  $("quiz-loading").hidden = false;
  img.classList.add("silhouette");
  img.onload = () => { img.hidden = false; $("quiz-loading").hidden = true; };
  img.src = artworkUrl(answer.art);
  $("quiz-input").value = "";
  $("quiz-feedback").textContent = "";
  render();
  if (!finished) $("quiz-input").focus();
}

function hints() {
  const list = [];
  const wrong = guesses.length;
  if (wrong >= 1) {
    const li = el("li", "", "Type: ");
    li.append(...answer.types.map(typeBadge));
    list.push(li);
  }
  if (wrong >= 2) list.push(el("li", "", `Generation ${GEN_NAMES[answer.gen - 1]}`));
  if (wrong >= 3) list.push(el("li", "", `Starts with “${answer.display[0]}” · ${answer.display.length} characters`));
  if (wrong >= 4) list.push(el("li", "", `Pokédex #${answer.num}`));
  return list;
}

function render() {
  const won = guesses.some((g) => isCorrectGuess(g, answer));
  $("quiz-progress").textContent = finished
    ? (won ? `Solved in ${guesses.length} ${guesses.length === 1 ? "guess" : "guesses"}!` : "Out of guesses.")
    : `Guess ${guesses.length + 1} of ${MAX_GUESSES}` + (guesses.length ? ` · tried: ${guesses.join(", ")}` : "");
  $("quiz-hints").replaceChildren(...(finished ? [] : hints()));
  $("quiz-form").hidden = finished;
  $("quiz-giveup").hidden = finished;
  $("quiz-result").hidden = !finished;
  $("quiz-share").hidden = mode !== "daily";
  $("quiz-next").hidden = mode === "daily";
  if (finished) reveal(won);
  renderStats();
}

function reveal(won) {
  $("quiz-img").classList.remove("silhouette");
  $("quiz-answer").replaceChildren(
    el("span", "", won ? "✅ It's " : "It was "),
    el("strong", "", answer.display),
    el("span", "", "!"),
  );
  $("quiz-dex-link").href = `/?p=${encodeURIComponent(answer.form)}`;
}

function renderStats() {
  const rows = mode === "daily"
    ? (() => {
      const rec = dailyRecord();
      return [["Played", rec.played], ["Solved", rec.wins], ["Streak", rec.streak], ["Best streak", rec.best]];
    })()
    : [["This session", `${practice.correct} / ${practice.played}`]];
  $("quiz-stats").replaceChildren(...rows.map(([label, value]) => {
    const wrap = el("div");
    wrap.append(el("dt", "", label), el("dd", "", value));
    return wrap;
  }));
}

function finish(won) {
  finished = true;
  if (mode === "daily") {
    const today = dayKey();
    const rec = dailyRecord();
    rec.played += 1;
    if (won) {
      rec.wins += 1;
      rec.streak = rec.lastWin === yesterday(today) ? rec.streak + 1 : 1;
      rec.best = Math.max(rec.best, rec.streak);
      rec.lastWin = today;
    } else {
      rec.streak = 0;
    }
    rec.today = { date: today, guesses, done: true };
    save(DAILY_KEY, rec);
  } else {
    practice.played += 1;
    if (won) practice.correct += 1;
  }
  render();
}

function saveProgress() {
  if (mode !== "daily" || finished) return;
  const rec = dailyRecord();
  rec.today = { date: dayKey(), guesses, done: false };
  save(DAILY_KEY, rec);
}

// --------------------------------------------------------------- events ---

$("quiz-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const guess = $("quiz-input").value.trim();
  if (!guess || finished) return;
  if (guesses.some((g) => g.toLowerCase() === guess.toLowerCase())) {
    $("quiz-feedback").textContent = "You already tried that one.";
    return;
  }
  guesses.push(guess);
  $("quiz-input").value = "";
  if (isCorrectGuess(guess, answer)) {
    $("quiz-feedback").textContent = "";
    finish(true);
  } else if (guesses.length >= MAX_GUESSES) {
    $("quiz-feedback").textContent = "";
    finish(false);
  } else {
    $("quiz-feedback").textContent = `Not ${guess}. Here's a hint.`;
    saveProgress();
    render();
    $("quiz-input").focus();
  }
});

$("quiz-giveup").addEventListener("click", () => { if (!finished) finish(false); });
$("quiz-next").addEventListener("click", startRound);
$("practice-gen").addEventListener("change", () => { if (mode === "practice") startRound(); });

$("quiz-share").addEventListener("click", async () => {
  const won = guesses.some((g) => isCorrectGuess(g, answer));
  const squares = guesses.map((g) => (isCorrectGuess(g, answer) ? "🟩" : "🟥")).join("");
  const text = `Who's that Pokémon? ${dayKey()}\n${won ? `✅ ${guesses.length}/${MAX_GUESSES}` : `❌ X/${MAX_GUESSES}`} ${squares}\n${location.origin}/quiz`;
  try {
    await navigator.clipboard.writeText(text);
    $("quiz-feedback").textContent = "Result copied! Paste it anywhere (no spoilers).";
  } catch (e) {
    window.prompt("Copy your result:", text);
  }
});

document.querySelectorAll("[data-mode]").forEach((tab) => tab.addEventListener("click", () => {
  mode = tab.dataset.mode;
  document.querySelectorAll("[data-mode]").forEach((t) => t.setAttribute("aria-selected", String(t === tab)));
  $("practice-gen-wrap").hidden = mode !== "practice";
  startRound();
}));

loadIndex().then((data) => { entries = data; startRound(); }).catch((err) => {
  $("quiz-loading").textContent = err.message;
});
