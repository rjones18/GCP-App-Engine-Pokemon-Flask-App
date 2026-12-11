// Color theme, shared by every page. The first part runs in <head> before the page paints,
// so a saved choice never flashes the wrong theme; the button is wired up once the page loads.
// "auto" (or nothing saved) follows the operating system setting.
(function () {
  "use strict";
  var THEMES = [["auto", "🌓 Auto"], ["light", "☀️ Light"], ["dark", "🌙 Dark"]];
  var root = document.documentElement;

  try {
    var saved = localStorage.getItem("theme");
    if (saved === "light" || saved === "dark") root.dataset.theme = saved;
  } catch (e) { /* storage blocked: fall back to the system setting */ }

  function apply(theme, button) {
    if (theme === "auto") delete root.dataset.theme;
    else root.dataset.theme = theme;
    var label = THEMES.filter(function (t) { return t[0] === theme; })[0][1];
    button.textContent = label;
    button.setAttribute("aria-label", "Color theme: " + theme + ". Click to change.");
  }

  document.addEventListener("DOMContentLoaded", function () {
    var button = document.getElementById("theme-btn");
    if (!button) return;
    apply(root.dataset.theme || "auto", button);
    button.addEventListener("click", function () {
      var now = root.dataset.theme || "auto";
      var index = THEMES.map(function (t) { return t[0]; }).indexOf(now);
      var next = THEMES[(index + 1) % THEMES.length][0];
      try { localStorage.setItem("theme", next); } catch (e) { /* applies for this visit only */ }
      apply(next, button);
    });
  });
})();
