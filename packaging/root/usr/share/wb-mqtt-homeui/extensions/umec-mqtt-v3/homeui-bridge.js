(() => {
  const routeHashes = new Set([
    "#!/integrations/umec-mqtt-v3",
    "#!/integrations/umec-mqtt-v3/",
    "#/integrations/umec-mqtt-v3",
    "#/integrations/umec-mqtt-v3/"
  ]);
  const apiBase = "/api/integrations/umec-mqtt-v3";
  let mounted = null;
  let suppressNavigationRestore = false;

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

  const request = async (method, path, body) => {
    const response = await fetch(`${apiBase}${path}`, {
      method,
      credentials: "same-origin",
      headers: body === undefined ? {} : {"Content-Type": "application/json"},
      body: body === undefined ? undefined : JSON.stringify(body)
    });
    if (!response.ok) throw new Error(`UMEC request failed: ${response.status}`);
    if (response.status === 204) return null;
    return response.json();
  };

  const restoreHomeUiContent = () => {
    if (!mounted) return;
    mounted.host.remove();
    for (const item of mounted.hidden) {
      item.node.style.display = item.display;
      if (item.priority) item.node.style.setProperty("display", item.display, item.priority);
    }
    mounted = null;
  };

  const setMenuActive = () => {
    for (const link of document.querySelectorAll(".menuItem-linkActive")) {
      link.classList.remove("menuItem-linkActive");
    }
    const current = document.querySelector('a[href="#!/integrations/umec-mqtt-v3/"]');
    if (current) current.classList.add("menuItem-linkActive");
  };

  const ensureEmbeddedStyles = () => {
    if (document.getElementById("umec-homeui-bridge-style")) return;
    const style = document.createElement("style");
    style.id = "umec-homeui-bridge-style";
    style.textContent = ".umec-homeui-embedded{width:100%;min-width:0}.umec-homeui-embedded .umec-page{margin:0;max-width:1240px}";
    document.head.appendChild(style);
  };

  const closeMobileNavigation = () => {
    const button = document.querySelector("button.navigation-mobileButton");
    if (!button) return;
    const rect = button.getBoundingClientRect();
    const style = window.getComputedStyle(button);
    if (style.display === "none" || style.visibility === "hidden" || rect.width === 0 || rect.height === 0) return;
    window.setTimeout(() => {
      suppressNavigationRestore = true;
      button.click();
      window.setTimeout(() => { suppressNavigationRestore = false; }, 0);
    }, 0);
  };

  const mount = async () => {
    const wrapper = document.querySelector(".wrapper-content");
    if (!wrapper) return;
    restoreHomeUiContent();

    const hidden = Array.from(wrapper.querySelectorAll(".page-container"))
      .filter((node) => !node.classList.contains("umec-homeui-embedded"))
      .map((node) => {
        let target = node;
        while (target.parentElement && target.parentElement !== wrapper) target = target.parentElement;
        return target;
      })
      .filter((node, index, nodes) => node !== wrapper && nodes.indexOf(node) === index)
      .map((node) => ({node, display: node.style.display || "", priority: node.style.getPropertyPriority("display") || ""}));
    for (const item of hidden) item.node.style.setProperty("display", "none", "important");

    ensureEmbeddedStyles();
    const host = document.createElement("div");
    host.className = "page-container umec-homeui-embedded";
    host.style.width = "100%";
    const root = document.createElement("main");
    root.className = "page umec-extension-root";
    root.style.width = "100%";
    root.setAttribute("tabindex", "-1");
    host.appendChild(root);
    wrapper.appendChild(host);
    mounted = {host, hidden};
    setMenuActive();

    const module = await import("/integrations/umec-mqtt-v3/entry.js");
    const component = module.default({
      isAdmin: true,
      api: {
        get: (path) => request("GET", path),
        post: (path, body) => request("POST", path, body),
        put: (path, body) => request("PUT", path, body)
      }
    });
    if (mounted && mounted.host === host && component && typeof component.ref === "function") {
      component.ref(root);
      root.focus({preventScroll: true});
      closeMobileNavigation();
    }
  };

  document.addEventListener("click", (event) => {
    const hash = linkHash(event.target);
    if (!routeHashes.has(hash)) {
      if (suppressNavigationRestore) return;
      if (event.target && event.target.closest && event.target.closest("nav.navigation")) restoreHomeUiContent();
      return;
    }
    event.preventDefault();
    event.stopImmediatePropagation();
    mount().catch((err) => {
      console.error("UMEC HomeUI bridge failed", err);
      restoreHomeUiContent();
      window.location.assign("/integrations/umec-mqtt-v3/");
    });
  }, true);

})();
