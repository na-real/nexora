/* NEXORA Day / Dark Theme Controller (CSP-safe external script) */
(function () {
  "use strict";

  var STORAGE_KEY = "nx_theme";

  function getInitialTheme() {
    try {
      var saved = localStorage.getItem(STORAGE_KEY);
      if (saved === "dark" || saved === "light") return saved;
    } catch (_e) {
      // ignore storage restrictions
    }
    if (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches) {
      return "dark";
    }
    return "light";
  }

  function applyTheme(theme) {
    var resolved = theme === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", resolved);
    try {
      localStorage.setItem(STORAGE_KEY, resolved);
    } catch (_e) {
      // ignore
    }
    updateToggleButtons(resolved);
    return resolved;
  }

  function updateToggleButtons(theme) {
    var isDark = theme === "dark";
    var sunSvg =
      '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">' +
      '<circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/>' +
      '<path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/>' +
      '<path d="M2 12h2"/><path d="M20 12h2"/>' +
      '<path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/></svg>';
    var moonSvg =
      '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">' +
      '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/></svg>';

    var buttons = document.querySelectorAll("[data-theme-toggle]");
    for (var i = 0; i < buttons.length; i++) {
      var btn = buttons[i];
      btn.setAttribute("aria-pressed", isDark ? "true" : "false");
      btn.setAttribute("title", isDark ? "Switch to Day Mode" : "Switch to Dark Mode");
      btn.innerHTML = isDark
        ? sunSvg + "<span>Day</span>"
        : moonSvg + "<span>Dark</span>";
    }
  }

  var current = getInitialTheme();
  document.documentElement.setAttribute("data-theme", current);

  document.addEventListener("DOMContentLoaded", function () {
    updateToggleButtons(document.documentElement.getAttribute("data-theme") || current);
    var buttons = document.querySelectorAll("[data-theme-toggle]");
    for (var i = 0; i < buttons.length; i++) {
      buttons[i].addEventListener("click", function () {
        var active = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
        applyTheme(active === "dark" ? "light" : "dark");
      });
    }
  });

  window.NexoraTheme = {
    get: function () {
      return document.documentElement.getAttribute("data-theme") || "light";
    },
    set: applyTheme,
    toggle: function () {
      return applyTheme(this.get() === "dark" ? "light" : "dark");
    },
  };
})();
