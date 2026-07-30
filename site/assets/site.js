(() => {
  "use strict";

  for (const button of document.querySelectorAll("[data-copy]")) {
    button.addEventListener("click", async () => {
      const value = button.getAttribute("data-copy");
      if (!value || !navigator.clipboard) {
        return;
      }
      const original = button.textContent;
      try {
        await navigator.clipboard.writeText(value);
        button.textContent = document.documentElement.lang === "ru" ? "Скопировано" : "Copied";
      } catch {
        button.textContent = document.documentElement.lang === "ru" ? "Не удалось" : "Copy failed";
      }
      window.setTimeout(() => {
        button.textContent = original;
      }, 1600);
    });
  }
})();
