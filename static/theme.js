// Applies the saved color theme before the page paints, so there's no flash.
// "auto" (or nothing saved) follows the operating system setting.
(function () {
  try {
    var saved = localStorage.getItem("theme");
    if (saved === "light" || saved === "dark") document.documentElement.dataset.theme = saved;
  } catch (e) { /* storage blocked: fall back to the system setting */ }
})();
