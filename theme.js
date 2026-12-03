(() => {
  "use strict";
  const key = "ag-portfolio-theme";
  const system = window.matchMedia("(prefers-color-scheme: dark)");
  const root = document.documentElement;
  const isTheme = (value) => value === "light" || value === "dark";
  let preference = "system";
  try {
    const saved = localStorage.getItem(key);
    if (isTheme(saved)) preference = saved;
  } catch {}
  function apply() {
    const resolved = isTheme(preference) ? preference : (system.matches ? "dark" : "light");
    root.dataset.theme = resolved;
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.content = resolved === "dark" ? "#101010" : "#faf9f5";
  }
  apply();
  system.addEventListener("change", () => {
    if (preference === "system") apply();
  });
  document.addEventListener("DOMContentLoaded", () => {
    const control = document.querySelector("[data-theme-control]");
    const select = document.querySelector("[data-theme-select]");
    if (!control || !select) return;
    select.value = preference;
    control.hidden = false;
    select.addEventListener("change", () => {
      preference = isTheme(select.value) ? select.value : "system";
      try {
        if (preference === "system") localStorage.removeItem(key);
        else localStorage.setItem(key, preference);
      } catch {}
      apply();
    });
    window.addEventListener("storage", (event) => {
      if (event.key !== key && event.key !== null) return;
      preference = isTheme(event.newValue) ? event.newValue : "system";
      select.value = preference;
      apply();
    });
  });
})();
