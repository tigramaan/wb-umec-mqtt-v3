const I18N = {
  en: {
    title: "Controller management",
    refresh: "Refresh",
    token: "WebUI bearer token",
    unlock: "Unlock",
    tokenHint: "The token stays in this browser session and is sent only as an Authorization header.",
    connection: "Connection status",
    credentials: "Credential state",
    settings: "UMEC MQTT v3 settings",
    platform: "Platform MQTT v3",
    platformHost: "Host",
    platformPort: "Port",
    tenant: "Tenant",
    deviceId: "Device ID",
    caPath: "CA path",
    tls: "TLS",
    insecureTls: "Insecure TLS",
    local: "Local WirenBoard MQTT",
    localHost: "Host",
    localPort: "Port",
    inventoryInterval: "Inventory interval, sec",
    stateInterval: "State interval, sec",
    web: "WebUI",
    webHost: "Bind host",
    webPort: "Bind port",
    webEnabled: "Enabled",
    replaceCredentials: "Replace credentials",
    platformUsername: "Platform username",
    platformPassword: "Platform password",
    localUsername: "Local username",
    localPassword: "Local password",
    newToken: "New WebUI token",
    removePlatformPassword: "Remove platform password",
    removeLocalPassword: "Remove local password",
    save: "Save settings",
    yes: "yes",
    no: "no",
    never: "never",
    savedRestart: "Saved. Restart required.",
    savedNoRestart: "Saved. No restart required.",
    authFailed: "Authorization failed.",
    loadFailed: "Unable to load status or config.",
    saveFailed: "Unable to save settings.",
    localMqttConnected: "Local WirenBoard MQTT",
    platformMqttConnected: "Platform MQTT v3",
    rootOnline: "Root online",
    ackMode: "ACK mode",
    lastInventoryTs: "Last inventory",
    lastStateTs: "Last state",
    lastPlatformResponse: "Last platform response",
    lastCommandTs: "Last command",
    pendingRequestCount: "Pending requests",
    lastError: "Last error",
    platformUsernameConfigured: "Platform username",
    platformPasswordConfigured: "Platform password",
    localUsernameConfigured: "Local username",
    localPasswordConfigured: "Local password",
    webTokenConfigured: "WebUI token"
  },
  ru: {
    title: "Управление контроллером",
    refresh: "Обновить",
    token: "Bearer-токен WebUI",
    unlock: "Открыть",
    tokenHint: "Токен хранится только в этой сессии браузера и отправляется только в заголовке Authorization.",
    connection: "Состояние подключения",
    credentials: "Состояние учетных данных",
    settings: "Настройки UMEC MQTT v3",
    platform: "Платформенный MQTT v3",
    platformHost: "Хост",
    platformPort: "Порт",
    tenant: "Тенант",
    deviceId: "ID устройства",
    caPath: "Путь CA",
    tls: "TLS",
    insecureTls: "Небезопасный TLS",
    local: "Локальный MQTT WirenBoard",
    localHost: "Хост",
    localPort: "Порт",
    inventoryInterval: "Интервал inventory, сек",
    stateInterval: "Интервал state, сек",
    web: "WebUI",
    webHost: "Адрес привязки",
    webPort: "Порт привязки",
    webEnabled: "Включен",
    replaceCredentials: "Замена учетных данных",
    platformUsername: "Имя платформы",
    platformPassword: "Пароль платформы",
    localUsername: "Локальное имя",
    localPassword: "Локальный пароль",
    newToken: "Новый токен WebUI",
    removePlatformPassword: "Удалить пароль платформы",
    removeLocalPassword: "Удалить локальный пароль",
    save: "Сохранить настройки",
    yes: "да",
    no: "нет",
    never: "никогда",
    savedRestart: "Сохранено. Нужен перезапуск.",
    savedNoRestart: "Сохранено. Перезапуск не нужен.",
    authFailed: "Ошибка авторизации.",
    loadFailed: "Не удалось загрузить состояние или настройки.",
    saveFailed: "Не удалось сохранить настройки.",
    localMqttConnected: "Локальный MQTT WirenBoard",
    platformMqttConnected: "Платформенный MQTT v3",
    rootOnline: "Root online",
    ackMode: "Режим ACK",
    lastInventoryTs: "Последний inventory",
    lastStateTs: "Последний state",
    lastPlatformResponse: "Последний ответ платформы",
    lastCommandTs: "Последняя команда",
    pendingRequestCount: "Ожидающие запросы",
    lastError: "Последняя ошибка",
    platformUsernameConfigured: "Имя платформы",
    platformPasswordConfigured: "Пароль платформы",
    localUsernameConfigured: "Локальное имя",
    localPasswordConfigured: "Локальный пароль",
    webTokenConfigured: "Токен WebUI"
  }
};

const state = {
  lang: sessionStorage.getItem("umec.lang") || "en",
  token: sessionStorage.getItem("umec.webToken") || "",
  timer: null,
  config: null,
  loadController: null
};

const $ = (selector) => document.querySelector(selector);

function t(key) {
  return I18N[state.lang][key] || key;
}

function authHeaders() {
  return { Authorization: `Bearer ${state.token}` };
}

function applyLanguage() {
  document.documentElement.lang = state.lang;
  for (const node of document.querySelectorAll("[data-i18n]")) {
    node.textContent = t(node.dataset.i18n);
  }
  renderStatus(window.lastStatus || {});
  renderCredentials(state.config || {});
}

async function api(path, options = {}) {
  const controller = options.controller || new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), options.timeoutMs || 4000);
  const response = await fetch(path, {
    ...options,
    signal: controller.signal,
    headers: {
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...authHeaders(),
      ...(options.headers || {})
    },
    cache: "no-store"
  }).finally(() => window.clearTimeout(timeout));
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new Error(data.error?.code || response.statusText);
  }
  return response.json();
}

function fmtBool(value) {
  const klass = value ? "ok" : "warn";
  return `<span class="badge ${klass}">${value ? t("yes") : t("no")}</span>`;
}

function fmtTime(value) {
  if (!value) return t("never");
  return new Date(value * 1000).toLocaleString();
}

function renderStatus(status) {
  window.lastStatus = status;
  const rows = [
    ["localMqttConnected", fmtBool(Boolean(status.localMqttConnected))],
    ["platformMqttConnected", fmtBool(Boolean(status.platformMqttConnected))],
    ["rootOnline", fmtBool(Boolean(status.rootOnline))],
    ["ackMode", String(status.ackMode ?? "")],
    ["lastInventoryTs", fmtTime(status.lastInventoryTs)],
    ["lastStateTs", fmtTime(status.lastStateTs)],
    ["lastPlatformResponse", status.lastPlatformResponse || ""],
    ["lastCommandTs", fmtTime(status.lastCommandTs)],
    ["pendingRequestCount", String(status.pendingRequestCount ?? 0)],
    ["lastError", status.lastError ? `<span class="badge err">${escapeHtml(status.lastError)}</span>` : ""]
  ];
  $("#statusMetrics").innerHTML = rows.map(([key, value]) => `<dt>${t(key)}</dt><dd>${value}</dd>`).join("");
}

function renderCredentials(config) {
  const local = config.local_mqtt || {};
  const platform = config.platform || {};
  const web = config.web || {};
  const rows = [
    ["platformUsernameConfigured", fmtBool(Boolean(platform.username_configured))],
    ["platformPasswordConfigured", fmtBool(Boolean(platform.password_configured))],
    ["localUsernameConfigured", fmtBool(Boolean(local.username_configured))],
    ["localPasswordConfigured", fmtBool(Boolean(local.password_configured))],
    ["webTokenConfigured", fmtBool(Boolean(web.token_configured))]
  ];
  $("#credentialMetrics").innerHTML = rows.map(([key, value]) => `<dt>${t(key)}</dt><dd>${value}</dd>`).join("");
}

function setForm(config) {
  state.config = config;
  const form = $("#configForm");
  for (const [name, value] of Object.entries({
    "platform.host": config.platform?.host,
    "platform.port": config.platform?.port,
    "platform.tenant": config.platform?.tenant,
    "platform.device_id": config.platform?.device_id,
    "platform.ca_file": config.platform?.ca_file || "",
    "platform.tls": config.platform?.tls,
    "platform.insecure_tls": config.platform?.insecure_tls,
    "local_mqtt.host": config.local_mqtt?.host,
    "local_mqtt.port": config.local_mqtt?.port,
    inventory_interval_sec: config.inventory_interval_sec,
    state_interval_sec: config.state_interval_sec,
    "web.enabled": config.web?.enabled,
    "web.host": config.web?.host,
    "web.port": config.web?.port
  })) {
    const input = form.elements[name];
    if (!input) continue;
    if (input.type === "checkbox") input.checked = Boolean(value);
    else input.value = value ?? "";
  }
  renderCredentials(config);
}

async function loadAll() {
  if (!state.token || document.hidden || state.loadController) return;
  const controller = new AbortController();
  state.loadController = controller;
  try {
    const [status, config] = await Promise.all([
      api("/api/v3/status", { controller }),
      api("/api/v3/config", { controller })
    ]);
    renderStatus(status);
    setForm(config);
    $("#saveState").textContent = "";
  } catch (error) {
    if (error.name !== "AbortError") {
      $("#saveState").textContent = error.message === "unauthorized" ? t("authFailed") : t("loadFailed");
    }
  } finally {
    if (state.loadController === controller) state.loadController = null;
  }
}

function collectConfig() {
  const form = $("#configForm");
  const value = (name) => form.elements[name].value;
  const checked = (name) => form.elements[name].checked;
  return {
    config: {
      platform: {
        host: value("platform.host"),
        port: Number(value("platform.port")),
        tenant: value("platform.tenant"),
        device_id: value("platform.device_id"),
        tls: checked("platform.tls"),
        ca_file: value("platform.ca_file") || null,
        insecure_tls: checked("platform.insecure_tls")
      },
      local_mqtt: {
        host: value("local_mqtt.host"),
        port: Number(value("local_mqtt.port"))
      },
      web: {
        enabled: checked("web.enabled"),
        host: value("web.host"),
        port: Number(value("web.port"))
      },
      inventory_interval_sec: Number(value("inventory_interval_sec")),
      state_interval_sec: Number(value("state_interval_sec"))
    },
    credentials: {
      platform: {
        username: value("credentials.platform.username"),
        password: value("credentials.platform.password"),
        remove_password: checked("credentials.platform.remove_password")
      },
      local_mqtt: {
        username: value("credentials.local_mqtt.username"),
        password: value("credentials.local_mqtt.password"),
        remove_password: checked("credentials.local_mqtt.remove_password")
      },
      web: {
        token: value("credentials.web.token")
      }
    }
  };
}

async function save(event) {
  event.preventDefault();
  const replacementToken = $("#configForm").elements["credentials.web.token"].value;
  try {
    const result = await api("/api/v3/config", { method: "PUT", body: JSON.stringify(collectConfig()) });
    if (replacementToken) {
      state.token = replacementToken;
      sessionStorage.setItem("umec.webToken", state.token);
      $("#token").value = state.token;
    }
    setForm(result.config);
    $("#configForm").reset();
    setForm(result.config);
    $("#saveState").textContent = result.restartRequired ? t("savedRestart") : t("savedNoRestart");
  } catch (error) {
    $("#saveState").textContent = `${t("saveFailed")} ${error.message}`;
  }
}

function startPolling() {
  stopPolling();
  if (document.hidden || !state.token) return;
  loadAll();
  state.timer = window.setInterval(loadAll, 5000);
}

function stopPolling() {
  if (state.timer) window.clearInterval(state.timer);
  state.timer = null;
  if (state.loadController) {
    state.loadController.abort();
    state.loadController = null;
  }
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (char) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  })[char]);
}

$("#language").value = state.lang;
$("#token").value = state.token;
applyLanguage();

$("#language").addEventListener("change", (event) => {
  state.lang = event.target.value;
  sessionStorage.setItem("umec.lang", state.lang);
  applyLanguage();
});

$("#unlock").addEventListener("click", () => {
  state.token = $("#token").value;
  sessionStorage.setItem("umec.webToken", state.token);
  startPolling();
});

$("#refresh").addEventListener("click", loadAll);
$("#configForm").addEventListener("submit", save);
document.addEventListener("visibilitychange", startPolling);
startPolling();
