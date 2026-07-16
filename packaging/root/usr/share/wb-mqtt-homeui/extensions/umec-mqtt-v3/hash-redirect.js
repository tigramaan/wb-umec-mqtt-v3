(() => {
  const targetPath = "/integrations/umec-mqtt-v3/";
  const hashes = new Set([
    "#!/integrations/umec-mqtt-v3",
    "#!/integrations/umec-mqtt-v3/",
    "#/integrations/umec-mqtt-v3",
    "#/integrations/umec-mqtt-v3/"
  ]);
  const redirect = () => {
    if (hashes.has(window.location.hash) && window.location.pathname !== targetPath) {
      window.location.replace(targetPath);
    }
  };
  const linkHash = (node) => {
    const link = node && node.closest ? node.closest("a[href]") : null;
    if (!link) return "";
    const href = link.getAttribute("href") || "";
    if (href.startsWith("#!") || href.startsWith("#/")) return href;
    try {
      return new URL(href, window.location.href).hash;
    } catch (_err) {
      return "";
    }
  };
  document.addEventListener("click", (event) => {
    if (!hashes.has(linkHash(event.target))) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    window.location.assign(targetPath);
  }, true);
  redirect();
  window.addEventListener("hashchange", redirect);
})();
