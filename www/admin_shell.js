// Header behaviour of the beheer-app, matching the public site: the tab list
// moves into the header navigation (a hamburger menu on phones) and the theme
// toggle switches light/dark, remembered in localStorage. The early part in
// <head> (THEME_BOOT_JS in app.py) sets the theme before the first paint.
(() => {
  if (window.manillenAdminShell) return;
  window.manillenAdminShell = true;

  const storageKey = "manillen-theme";
  const root = document.documentElement;

  function setTheme(isDark, persist) {
    const theme = isDark ? "dark" : "light";
    root.dataset.theme = theme;
    root.setAttribute("data-bs-theme", theme);
    const toggle = document.getElementById("theme-toggle");
    if (toggle) {
      toggle.setAttribute("aria-pressed", String(isDark));
      toggle.setAttribute("aria-label", `Schakel naar ${isDark ? "licht" : "donker"} thema`);
      toggle.querySelector(".theme-icon").textContent = isDark ? "☀️" : "🌙";
      toggle.querySelector(".theme-label").textContent = isDark ? "Licht" : "Donker";
    }
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.content = isDark ? "#171c19" : "#f4f1ea";
    if (persist) {
      try {
        window.localStorage.setItem(storageKey, theme);
      } catch (error) {
        // Private mode: the theme still switches, it is only not remembered.
      }
    }
  }

  function init() {
    const navigation = document.getElementById("admin-navigation");
    const menu = document.getElementById("navigation-toggle");
    const tabs = document.querySelector(
      "#main-content > .nav-tabs, .app-shell > .nav-tabs, .app-shell .tabbable > .nav-tabs",
    );
    if (navigation && tabs && !navigation.contains(tabs)) navigation.prepend(tabs);

    const closeMenu = (returnFocus) => {
      if (!navigation.classList.contains("is-open")) return;
      navigation.classList.remove("is-open");
      menu.setAttribute("aria-expanded", "false");
      menu.setAttribute("aria-label", "Open navigatie");
      if (returnFocus) menu.focus();
    };
    menu?.addEventListener("click", () => {
      const open = navigation.classList.toggle("is-open");
      menu.setAttribute("aria-expanded", String(open));
      menu.setAttribute("aria-label", open ? "Sluit navigatie" : "Open navigatie");
    });
    navigation?.addEventListener("click", (event) => {
      if (event.target.closest(".nav-link")) closeMenu(false);
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") closeMenu(true);
    });
    document.addEventListener("click", (event) => {
      if (!event.target.closest(".admin-header")) closeMenu(false);
    });

    setTheme(root.dataset.theme === "dark", false);
    document.getElementById("theme-toggle")?.addEventListener("click", () => {
      setTheme(root.dataset.theme !== "dark", true);
    });

    // Review R-11: the clear button of a location field is a real, labelled
    // button, and after clearing the cursor is back in the field so a new
    // location can be typed straight away.
    const labelClearButtons = () => {
      document.querySelectorAll(".selectize-control .clear:not([role])").forEach((button) => {
        button.setAttribute("role", "button");
        button.setAttribute("tabindex", "0");
        button.setAttribute("aria-label", button.title || "Wissen");
        // The "Add ..." line for a typed value, in Dutch.
        const select = button.closest(".selectize-control")?.previousElementSibling;
        const render = select?.selectize?.settings?.render;
        if (render) {
          const what = select.id?.startsWith("reserve") ? "Andere naam" : "Nieuwe locatie";
          render.option_create = (data, escape) => (
            `<div class="create">${what}: <strong>${escape(data.input)}</strong></div>`
          );
        }
      });
    };
    labelClearButtons();
    new MutationObserver(labelClearButtons).observe(document.body, { childList: true, subtree: true });
    document.addEventListener("click", (event) => {
      const clear = event.target.closest?.(".selectize-control .clear");
      if (!clear) return;
      const select = clear.closest(".selectize-control")?.previousElementSibling;
      window.setTimeout(() => select?.selectize?.focus(), 0);
    }, true);
    document.addEventListener("keydown", (event) => {
      if ((event.key === "Enter" || event.key === " ") && event.target.matches?.(".selectize-control .clear")) {
        event.preventDefault();
        event.target.click();
      }
    });

    // Brand: back to the start screen without reloading.
    document.querySelector(".admin-header .brand")?.addEventListener("click", (event) => {
      event.preventDefault();
      document.querySelector('.nav-link[data-value="vandaag"]')?.click();
      closeMenu(false);
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
