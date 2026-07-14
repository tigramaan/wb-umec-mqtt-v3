const messages = {
  en: {
    access: "Through WirenBoard WebUI",
    all: "All",
    backToDevices: "Back to devices",
    clearSelection: "Clear selection",
    command: "Command",
    configured: "configured",
    connection: "Connection",
    controlCount: "Controls",
    controls: "Select controls",
    controlsFor: "Controls for",
    deviceError: "Device error",
    deviceStale: "Device data stale",
    deviceId: "Device",
    error: "Error",
    fieldGuide: "Field reference",
    fieldGuideCredentials: "MQTT username and password are not edited here. Set them with wb-umec-mqtt-v3-agent-setup or the root-only secret config from the integration card.",
    fieldGuideDeviceId: "Device is the stable controller ID in UMEC. Use a unique ID from the object or gateway card.",
    fieldGuideHost: "Host is the UMEC MQTT broker host from the project integration settings.",
    fieldGuidePort: "Port is the broker port from the same settings. Usually 8883 for secure MQTT TCP.",
    fieldGuideTenant: "Tenant is the namespace used in MQTT topics. It is issued by the UMEC platform for the project.",
    fieldGuideTransport: "Transport selects secure MQTT TCP or secure WebSocket. Use WebSocket only when the platform card explicitly gives a WSS path.",
    filter: "Filter",
    heartbeat: "Heartbeat, seconds",
    host: "Host",
    language: "Language",
    liveState: "Live state",
    loading: "Loading",
    login: "Login",
    model: "Model",
    mqtt: "MQTT",
    name: "Name",
    no: "no",
    noControls: "No controls match the search",
    noError: "No error",
    noValue: "No current value",
    notApplicable: "Not applicable",
    offline: "Offline",
    online: "Online",
    operatorReadOnly: "Control publication is read-only for this role",
    other: "Other",
    parameter: "Parameter",
    password: "Password",
    passwordHint: "leave blank to keep current",
    physical: "Physical",
    port: "Port",
    publish: "Publish",
    published: "Published",
    requestFailed: "Request failed",
    save: "Save",
    saved: "Saved",
    search: "Search",
    searchControls: "Search controls",
    selectAll: "Select all",
    sensor: "Sensor",
    sensorDisconnected: "Sensor disconnected",
    sensorStale: "Sensor stale",
    services: "Services",
    setupGuide: "How to configure",
    setupIntro: "Fill this page from the UMEC project integration card, then publish only the devices and controls that must be visible in the platform.",
    setupStepCredentialsText: "Copy broker host, port, tenant, controller ID, MQTT username and password from the UMEC integration card. Do not send credentials to chat logs.",
    setupStepCredentialsTitle: "1. Get integration data",
    setupStepDevicesText: "Use the device table to enable physical devices. Open controls to select values, heartbeat and numeric threshold. Service devices stay off unless the project explicitly needs them.",
    setupStepDevicesTitle: "3. Select telemetry",
    setupStepFieldsText: "Write host, port, tenant, device ID, transport and MQTT version here. Save as Administrator. Secret credentials are configured outside this page.",
    setupStepFieldsTitle: "2. Fill connection fields",
    setupStepVerifyText: "Status should show local MQTT and platform MQTT as connected. If data is missing, check DNS, time/NTP, TLS certificates, credentials and selected controls.",
    setupStepVerifyTitle: "4. Verify status",
    stableId: "Stable ID",
    status: "Status",
    statusConnected: "connected",
    statusConnecting: "connecting",
    statusDisconnected: "disconnected",
    tenant: "Tenant",
    threshold: "Threshold",
    troubleshooting: "Troubleshooting",
    troubleshootingAuth: "Authentication errors usually mean wrong username/password or tenant/device pair.",
    troubleshootingData: "No telemetry usually means the device or its controls are not selected, or WB has not published a current value yet.",
    troubleshootingNetwork: "Connection errors usually mean DNS, firewall, port, TLS certificate or controller time problem.",
    tls: "TLS",
    transport: "Transport",
    secureTcp: "Secure MQTT TCP",
    secureWebsocket: "Secure MQTT WebSocket",
    websocketPath: "WebSocket path",
    protocolVersion: "MQTT wire version",
    mtls: "mTLS client authentication",
    notConfigured: "not configured",
    type: "Type",
    valueAvailable: "Current value available",
    writeFailure: "Write failure",
    yes: "yes"
  },
  ru: {
    access: "Через WirenBoard WebUI",
    all: "Все",
    backToDevices: "Назад к устройствам",
    clearSelection: "Снять выделение",
    command: "Команда",
    configured: "задан",
    connection: "Подключение",
    controlCount: "Каналы",
    controls: "Выбрать каналы",
    controlsFor: "Каналы устройства",
    deviceError: "Ошибка устройства",
    deviceStale: "Данные устройства устарели",
    deviceId: "Устройство",
    error: "Ошибка",
    fieldGuide: "Справочник полей",
    fieldGuideCredentials: "MQTT логин и пароль здесь не меняются. Их задают через wb-umec-mqtt-v3-agent-setup или root-only secret config из карточки интеграции.",
    fieldGuideDeviceId: "Устройство - стабильный ID контроллера в UMEC. Используйте уникальный ID из карточки объекта или шлюза.",
    fieldGuideHost: "Хост - адрес UMEC MQTT broker из настроек интеграции проекта.",
    fieldGuidePort: "Порт - порт broker из тех же настроек. Обычно 8883 для secure MQTT TCP.",
    fieldGuideTenant: "Тенант - namespace для MQTT topics. Его выдает UMEC platform для проекта.",
    fieldGuideTransport: "Транспорт выбирает secure MQTT TCP или secure WebSocket. WebSocket нужен только если в карточке platform явно указан WSS path.",
    filter: "Фильтр",
    heartbeat: "Период heartbeat, секунд",
    host: "Хост",
    language: "Язык",
    liveState: "Текущее состояние",
    loading: "Загрузка",
    login: "Логин",
    model: "Модель",
    mqtt: "MQTT",
    name: "Имя",
    no: "нет",
    noControls: "Нет каналов, соответствующих поиску",
    noError: "Нет ошибки",
    noValue: "Нет текущего значения",
    notApplicable: "Не применяется",
    offline: "Не в сети",
    online: "В сети",
    operatorReadOnly: "Для этой роли настройка публикации доступна только для чтения",
    other: "Другое",
    parameter: "Параметр",
    password: "Пароль",
    passwordHint: "оставьте пустым, чтобы сохранить текущий",
    physical: "Физические",
    port: "Порт",
    publish: "Публиковать",
    published: "Публикуется",
    requestFailed: "Ошибка запроса",
    save: "Сохранить",
    saved: "Сохранено",
    search: "Поиск",
    searchControls: "Поиск каналов",
    selectAll: "Выбрать все",
    sensor: "Датчик",
    sensorDisconnected: "Датчик отключен",
    sensorStale: "Данные датчика устарели",
    services: "Сервисы",
    setupGuide: "Как настроить",
    setupIntro: "Заполните страницу данными из карточки интеграции UMEC проекта, затем включите только те устройства и каналы, которые должны быть видны на platform.",
    setupStepCredentialsText: "Скопируйте broker host, port, tenant, controller ID, MQTT логин и пароль из карточки интеграции UMEC. Не отправляйте учетные данные в чаты и логи.",
    setupStepCredentialsTitle: "1. Получить данные интеграции",
    setupStepDevicesText: "В таблице устройств включите физические устройства. В каналах выберите значения, heartbeat и числовой threshold. Сервисные устройства оставляйте выключенными, если проект явно их не требует.",
    setupStepDevicesTitle: "3. Выбрать телеметрию",
    setupStepFieldsText: "Запишите здесь host, port, tenant, device ID, transport и MQTT version. Сохраняет Administrator. Секретные учетные данные настраиваются вне этой страницы.",
    setupStepFieldsTitle: "2. Заполнить поля подключения",
    setupStepVerifyText: "Статус должен показывать local MQTT и platform MQTT как подключенные. Если данных нет, проверьте DNS, время/NTP, TLS certificates, учетные данные и выбранные каналы.",
    setupStepVerifyTitle: "4. Проверить статус",
    stableId: "Стабильный ID",
    status: "Статус",
    statusConnected: "подключено",
    statusConnecting: "подключение",
    statusDisconnected: "отключено",
    tenant: "Тенант",
    threshold: "Порог",
    troubleshooting: "Диагностика",
    troubleshootingAuth: "Ошибки authentication обычно означают неверный username/password или пару tenant/device.",
    troubleshootingData: "Нет телеметрии обычно означает, что устройство или каналы не выбраны, либо WB еще не опубликовал текущее значение.",
    troubleshootingNetwork: "Ошибки подключения обычно связаны с DNS, firewall, port, TLS certificate или временем контроллера.",
    tls: "TLS",
    transport: "Транспорт",
    secureTcp: "Защищённый MQTT TCP",
    secureWebsocket: "Защищённый MQTT WebSocket",
    websocketPath: "Путь WebSocket",
    protocolVersion: "Версия протокола MQTT",
    mtls: "Клиентская аутентификация mTLS",
    notConfigured: "не настроена",
    type: "Тип",
    valueAvailable: "Текущее значение получено",
    writeFailure: "Ошибка записи",
    yes: "да"
  }
};

const elementType = Symbol.for("react.element");
const initialized = new WeakSet();

function UmecPage(context) {
  return {
    $$typeof: elementType,
    type: "div",
    key: null,
    ref: (node) => {
      if (node && !initialized.has(node)) {
        initialized.add(node);
        mount(node, context);
      }
    },
    props: { className: "umec-extension-root" },
    _owner: null
  };
}

function mount(root, context) {
  const initialLanguage = context.i18n && String(context.i18n.language || "").toLowerCase().startsWith("en") ? "en" : "ru";
  const state = {
    status: null,
    config: null,
    modules: [],
    controls: [],
    selectedDevice: null,
    filter: "all",
    search: "",
    controlSearch: "",
    saving: false,
    loadingControls: false,
    messageKey: "",
    language: initialLanguage
  };
  const t = (key) => messages[state.language][key] || messages.en[key] || key;

  root.innerHTML = `<style>${styles}</style><div class="umec-page"><p role="status">${escapeHtml(t("loading"))}</p></div>`;

  const load = async () => {
    const [status, config, modules] = await Promise.all([
      context.api.get("/status"),
      context.api.get("/config"),
      context.api.get("/modules")
    ]);
    state.status = status;
    state.config = config;
    state.modules = Array.isArray(modules.modules) ? modules.modules : [];
    state.form = {
      platformHost: config.platform.host,
      platformPort: config.platform.port,
      tenant: config.platform.tenant,
      deviceId: config.platform.device_id,
      tls: config.platform.tls,
      transport: config.platform.transport,
      websocketPath: config.platform.websocket_path,
      protocolVersion: config.platform.protocol_version,
    };
    render();
  };

  const saveConfig = async (event) => {
    event.preventDefault();
    if (!context.isAdmin) return;
    state.saving = true;
    state.messageKey = "";
    readConfigForm(root, state.form);
    render();
    try {
      await context.api.put("/config", {
        config: {
          platform: {
            host: state.form.platformHost,
            port: Number(state.form.platformPort),
            tenant: state.form.tenant,
            device_id: state.form.deviceId,
            tls: true,
            transport: state.form.transport,
            websocket_path: state.form.websocketPath || "/mqtt",
            protocol_version: state.form.protocolVersion
          }
        }
      });
      state.messageKey = "saved";
      await load();
    } catch (_error) {
      state.messageKey = "requestFailed";
    } finally {
      state.saving = false;
      render();
    }
  };

  const toggleModule = async (id, published) => {
    if (!context.isAdmin) return;
    state.saving = true;
    state.messageKey = "";
    render();
    try {
      const response = await context.api.put("/modules", { overrides: { [id]: !published } });
      state.modules = Array.isArray(response.modules) ? response.modules : state.modules;
      state.messageKey = "saved";
    } catch (_error) {
      state.messageKey = "requestFailed";
    } finally {
      state.saving = false;
      render();
    }
  };

  const openControls = async (deviceId) => {
    state.loadingControls = true;
    state.selectedDevice = state.modules.find((item) => item.stableId === deviceId) || { stableId: deviceId, name: deviceId };
    state.controls = [];
    state.controlSearch = "";
    state.messageKey = "";
    render();
    try {
      const response = await context.api.post("/controls/query", { deviceId });
      state.selectedDevice = { ...state.selectedDevice, ...(response.device || {}) };
      state.controls = Array.isArray(response.controls) ? response.controls.map((item) => ({ ...item })) : [];
    } catch (_error) {
      state.messageKey = "requestFailed";
    } finally {
      state.loadingControls = false;
      render();
    }
  };

  const saveControls = async () => {
    if (!context.isAdmin || !state.selectedDevice) return;
    readControlForm(root, state.controls);
    state.saving = true;
    state.messageKey = "";
    render();
    try {
      const controls = state.controls.map((control) => {
        const payload = { id: control.id, selected: Boolean(control.selected) };
        if (control.kind !== "command") {
          payload.heartbeatSec = Number(control.heartbeatSec);
          if (control.valueType === "number") payload.threshold = Number(control.threshold);
        }
        return payload;
      });
      const response = await context.api.put("/controls", {
        deviceId: state.selectedDevice.stableId || state.selectedDevice.id,
        controls
      });
      state.selectedDevice = { ...state.selectedDevice, ...(response.device || {}) };
      state.controls = Array.isArray(response.controls) ? response.controls.map((item) => ({ ...item })) : state.controls;
      state.messageKey = "saved";
    } catch (_error) {
      state.messageKey = "requestFailed";
    } finally {
      state.saving = false;
      render();
    }
  };

  const visibleControls = () => {
    const needle = state.controlSearch.trim().toLowerCase();
    return state.controls.filter((control) => !needle || [control.name, control.stableId, control.type, control.kind, control.code]
      .some((value) => String(value || "").toLowerCase().includes(needle)));
  };

  const bulkSelect = (selected) => {
    if (!context.isAdmin) return;
    readControlForm(root, state.controls);
    const visibleIds = new Set(visibleControls().map((control) => control.id));
    state.controls.forEach((control) => {
      if (visibleIds.has(control.id)) control.selected = selected;
    });
    render();
  };

  const render = () => {
    if (!state.status || !state.config) return;
    const page = root.querySelector(".umec-page");
    page.innerHTML = state.selectedDevice ? renderControlView() : renderDeviceView();
    bindCommonHandlers();
    if (state.selectedDevice) bindControlHandlers();
    else bindDeviceHandlers();
  };

  const languageControl = () => `<div class="umec-language" role="group" aria-label="${escapeHtml(t("language"))}">
    <span>${escapeHtml(t("language"))}</span>
    <button type="button" data-language="ru" aria-pressed="${state.language === "ru"}" class="${state.language === "ru" ? "umec-language-active" : ""}">RU</button>
    <button type="button" data-language="en" aria-pressed="${state.language === "en"}" class="${state.language === "en" ? "umec-language-active" : ""}">EN</button>
  </div>`;

  const renderDeviceView = () => {
    const visible = state.modules.filter((item) => {
      const needle = state.search.trim().toLowerCase();
      if (state.filter !== "all" && item.type !== state.filter) return false;
      return !needle || [item.name, item.model, item.stableId, item.type].some((value) => String(value || "").toLowerCase().includes(needle));
    });
    return `
      <section class="umec-section">
        <div class="umec-heading"><h2>UMEC MQTT v3</h2>${languageControl()}</div>
        <div class="umec-grid">
          ${field(t("access"), t("access"))}
          ${field(t("mqtt"), `${translatedStatus(state.status.localMqttStatus, t)} / ${translatedStatus(state.status.platformMqttStatus, t)}`)}
          ${field(t("tenant"), state.config.platform.tenant)}
          ${field(t("deviceId"), state.config.platform.device_id)}
          ${field(t("tls"), state.config.platform.tls ? t("yes") : t("no"))}
          ${field(t("transport"), state.config.platform.transport === "websocket" ? t("secureWebsocket") : t("secureTcp"))}
          ${field(t("protocolVersion"), state.config.platform.protocol_version)}
          ${field(t("mtls"), state.config.platform.mtls_configured ? t("configured") : t("notConfigured"))}
          ${field(t("status"), `${state.status.moduleCount || 0}/${state.status.discoveredModuleCount || 0}`)}
        </div>
      </section>
      <form class="umec-section" id="umec-config-form">
        <h3>${escapeHtml(t("connection"))}</h3>
        <div class="umec-form-grid">
          ${input(t("host"), "platformHost", state.form.platformHost, context.isAdmin)}
          ${input(t("port"), "platformPort", state.form.platformPort, context.isAdmin, "number")}
          ${input(t("tenant"), "tenant", state.form.tenant, context.isAdmin)}
          ${input(t("deviceId"), "deviceId", state.form.deviceId, context.isAdmin)}
          ${selectInput(t("transport"), "transport", [["tcp", t("secureTcp")], ["websocket", t("secureWebsocket")]], state.form.transport, context.isAdmin)}
          ${selectInput(t("protocolVersion"), "protocolVersion", [["3.1.1", "3.1.1"], ["5.0", "5.0"]], state.form.protocolVersion, context.isAdmin)}
          ${state.form.transport === "websocket" ? input(t("websocketPath"), "websocketPath", state.form.websocketPath, context.isAdmin) : ""}
        </div>
        <button type="submit" ${!context.isAdmin || state.saving ? "disabled" : ""}>${escapeHtml(state.saving ? t("loading") : t("save"))}</button>
      </form>
      ${renderSetupGuide(t)}
      <section class="umec-section">
        <div class="umec-toolbar">
          <label class="umec-visually-hidden" for="umec-device-search">${escapeHtml(t("search"))}</label>
          <input id="umec-device-search" name="search" placeholder="${escapeHtml(t("search"))}" value="${escapeHtml(state.search)}">
          <label class="umec-visually-hidden" for="umec-device-filter">${escapeHtml(t("filter"))}</label>
          <select id="umec-device-filter" name="filter">
            ${option("all", t("all"), state.filter)}
            ${option("physical", t("physical"), state.filter)}
            ${option("service", t("services"), state.filter)}
            ${option("other", t("other"), state.filter)}
          </select>
        </div>
        <div class="umec-table umec-device-table" role="table">
          <div class="umec-row umec-device-row umec-head" role="row"><span>${t("name")}</span><span>${t("model")}</span><span>${t("stableId")}</span><span>${t("type")}</span><span>${t("published")}</span><span>${t("controls")}</span></div>
          ${visible.map((item) => deviceRow(item, t, context.isAdmin, state.saving)).join("")}
        </div>
      </section>
      ${statusMessage(state, t, context.isAdmin)}
    `;
  };

  const renderControlView = () => {
    const controls = visibleControls();
    const deviceId = state.selectedDevice.stableId || state.selectedDevice.id;
    const deviceErrors = Array.isArray(state.selectedDevice.errors) ? state.selectedDevice.errors : [];
    return `
      <section class="umec-section">
        <div class="umec-heading"><div><button type="button" class="umec-secondary" data-back>${escapeHtml(t("backToDevices"))}</button><h2>${escapeHtml(t("controlsFor"))}: ${escapeHtml(state.selectedDevice.name || deviceId)}</h2></div>${languageControl()}</div>
        <div class="umec-grid">
          ${field(t("stableId"), deviceId)}
          ${field(t("model"), state.selectedDevice.model || "")}
          ${field(t("status"), state.selectedDevice.online ? t("online") : t("offline"))}
          ${field(t("deviceError"), deviceErrors.length ? deviceErrors.map((code) => translatedError(code, t)).join(", ") : t("noError"))}
          ${field(t("controlCount"), state.controls.length)}
        </div>
      </section>
      <section class="umec-section">
        <div class="umec-toolbar umec-control-toolbar">
          <label class="umec-visually-hidden" for="umec-control-search">${escapeHtml(t("searchControls"))}</label>
          <input id="umec-control-search" name="controlSearch" placeholder="${escapeHtml(t("searchControls"))}" value="${escapeHtml(state.controlSearch)}">
          <button type="button" class="umec-secondary" data-select-all ${!context.isAdmin || state.saving ? "disabled" : ""}>${escapeHtml(t("selectAll"))}</button>
          <button type="button" class="umec-secondary" data-clear-selection ${!context.isAdmin || state.saving ? "disabled" : ""}>${escapeHtml(t("clearSelection"))}</button>
        </div>
        ${!context.isAdmin ? `<p class="umec-readonly">${escapeHtml(t("operatorReadOnly"))}</p>` : ""}
        ${state.loadingControls ? `<p role="status">${escapeHtml(t("loading"))}</p>` : `
          <div class="umec-table umec-controls-table" role="table">
            <div class="umec-row umec-control-row umec-head" role="row"><span>${t("publish")}</span><span>${t("name")}</span><span>${t("stableId")}</span><span>${t("type")}</span><span>${t("liveState")}</span><span>${t("threshold")}</span><span>${t("heartbeat")}</span></div>
            ${controls.map((control) => controlRow(control, t, context.isAdmin, state.saving, Boolean(state.selectedDevice.online))).join("")}
          </div>
          ${controls.length ? "" : `<p class="umec-empty">${escapeHtml(t("noControls"))}</p>`}
          <div class="umec-actions"><button type="button" data-save-controls ${!context.isAdmin || state.saving ? "disabled" : ""}>${escapeHtml(state.saving ? t("loading") : t("save"))}</button></div>
        `}
      </section>
      ${statusMessage(state, t, context.isAdmin)}
    `;
  };

  const bindCommonHandlers = () => {
    for (const button of root.querySelectorAll("[data-language]")) {
      button.addEventListener("click", () => {
        if (state.selectedDevice) readControlForm(root, state.controls);
        else readConfigForm(root, state.form);
        state.language = button.dataset.language;
        render();
      });
    }
  };

  const bindDeviceHandlers = () => {
    root.querySelector("#umec-config-form").addEventListener("submit", saveConfig);
    root.querySelector("[name=search]").addEventListener("input", (event) => { state.search = event.target.value; render(); });
    root.querySelector("[name=filter]").addEventListener("change", (event) => { state.filter = event.target.value; render(); });
    root.querySelector("[name=transport]").addEventListener("change", (event) => { readConfigForm(root, state.form); state.form.transport = event.target.value; render(); });
    for (const button of root.querySelectorAll("[data-module-id]")) {
      button.addEventListener("click", () => toggleModule(button.dataset.moduleId, button.dataset.published === "true"));
    }
    for (const button of root.querySelectorAll("[data-controls-id]")) {
      button.addEventListener("click", () => openControls(button.dataset.controlsId));
    }
  };

  const bindControlHandlers = () => {
    root.querySelector("[data-back]").addEventListener("click", () => {
      state.selectedDevice = null;
      state.controls = [];
      state.messageKey = "";
      render();
    });
    root.querySelector("[name=controlSearch]").addEventListener("input", (event) => {
      readControlForm(root, state.controls);
      state.controlSearch = event.target.value;
      render();
    });
    const save = root.querySelector("[data-save-controls]");
    if (save) save.addEventListener("click", saveControls);
    root.querySelector("[data-select-all]").addEventListener("click", () => bulkSelect(true));
    root.querySelector("[data-clear-selection]").addEventListener("click", () => bulkSelect(false));
    for (const checkbox of root.querySelectorAll("[data-control-selected]")) {
      checkbox.addEventListener("change", () => {
        readControlForm(root, state.controls);
        render();
      });
    }
  };

  load().catch((_error) => {
    root.querySelector(".umec-page").innerHTML = `<p role="alert">${escapeHtml(t("requestFailed"))}</p>`;
  });
}

function readConfigForm(root, target) {
  const form = root.querySelector("#umec-config-form");
  if (!form) return;
  for (const key of ["platformHost", "platformPort", "tenant", "deviceId", "transport", "protocolVersion", "websocketPath"]) {
    if (form.elements[key]) target[key] = form.elements[key].value;
  }
}

function readControlForm(root, controls) {
  const byId = new Map(controls.map((control) => [control.id, control]));
  for (const row of root.querySelectorAll("[data-control-row]")) {
    const control = byId.get(row.dataset.controlRow);
    if (!control) continue;
    const selected = row.querySelector("[data-control-selected]");
    if (selected) control.selected = selected.checked;
    const heartbeat = row.querySelector("[data-heartbeat]");
    if (heartbeat) control.heartbeatSec = heartbeat.value;
    const threshold = row.querySelector("[data-threshold]");
    if (threshold) control.threshold = threshold.value;
  }
}

function field(label, value) {
  return `<div class="umec-field"><span>${escapeHtml(label)}</span><b>${escapeHtml(value)}</b></div>`;
}

function input(label, name, value, enabled, type = "text", placeholder = "") {
  return `<label><span>${escapeHtml(label)}</span><input name="${name}" type="${type}" value="${escapeHtml(value)}" placeholder="${escapeHtml(placeholder)}" ${enabled ? "" : "disabled"}></label>`;
}

function selectInput(label, name, choices, current, enabled) {
  return `<label><span>${escapeHtml(label)}</span><select name="${name}" ${enabled ? "" : "disabled"}>${choices.map(([value, text]) => option(value, text, current)).join("")}</select></label>`;
}

function renderSetupGuide(t) {
  const steps = [
    ["setupStepCredentialsTitle", "setupStepCredentialsText"],
    ["setupStepFieldsTitle", "setupStepFieldsText"],
    ["setupStepDevicesTitle", "setupStepDevicesText"],
    ["setupStepVerifyTitle", "setupStepVerifyText"]
  ];
  const fields = [
    ["host", "fieldGuideHost"],
    ["port", "fieldGuidePort"],
    ["tenant", "fieldGuideTenant"],
    ["deviceId", "fieldGuideDeviceId"],
    ["transport", "fieldGuideTransport"],
    ["login", "fieldGuideCredentials"]
  ];
  const troubleshooting = ["troubleshootingNetwork", "troubleshootingAuth", "troubleshootingData"];
  return `<section class="umec-section umec-guide">
    <h3>${escapeHtml(t("setupGuide"))}</h3>
    <p>${escapeHtml(t("setupIntro"))}</p>
    <div class="umec-guide-grid">
      ${steps.map(([title, text]) => guideCard(t(title), t(text))).join("")}
    </div>
    <h4>${escapeHtml(t("fieldGuide"))}</h4>
    <dl class="umec-guide-list">
      ${fields.map(([label, text]) => `<div><dt>${escapeHtml(t(label))}</dt><dd>${escapeHtml(t(text))}</dd></div>`).join("")}
    </dl>
    <h4>${escapeHtml(t("troubleshooting"))}</h4>
    <ul class="umec-guide-bullets">${troubleshooting.map((key) => `<li>${escapeHtml(t(key))}</li>`).join("")}</ul>
  </section>`;
}

function guideCard(title, text) {
  return `<article class="umec-guide-card"><h4>${escapeHtml(title)}</h4><p>${escapeHtml(text)}</p></article>`;
}

function option(value, label, current) {
  return `<option value="${value}" ${value === current ? "selected" : ""}>${escapeHtml(label)}</option>`;
}

function deviceRow(item, t, enabled, saving) {
  return `<div class="umec-row umec-device-row" role="row">
    <span>${escapeHtml(item.name)}</span>
    <span>${escapeHtml(item.model)}</span>
    <span class="umec-native-id">${escapeHtml(item.stableId)}</span>
    <span>${escapeHtml(t(item.type) || item.type)}</span>
    <button type="button" data-module-id="${escapeHtml(item.stableId)}" data-published="${item.published ? "true" : "false"}" ${!enabled || saving ? "disabled" : ""}>${escapeHtml(item.published ? t("yes") : t("no"))}</button>
    <button type="button" class="umec-secondary" data-controls-id="${escapeHtml(item.stableId)}" ${saving ? "disabled" : ""}>${escapeHtml(t("controls"))}</button>
  </div>`;
}

function controlRow(control, t, enabled, saving, deviceOnline) {
  const disabled = !enabled || saving;
  const errors = Array.isArray(control.errors) ? control.errors : [];
  const live = errors.length ? errors.map((code) => translatedError(code, t)).join(", ") : (!deviceOnline ? t("offline") : (control.hasValue ? t("valueAvailable") : t("noValue")));
  const threshold = control.kind !== "command" && control.valueType === "number"
    ? `<label><span class="umec-mobile-label">${escapeHtml(t("threshold"))}</span><input data-threshold type="number" min="0" step="any" value="${escapeHtml(control.threshold)}" ${disabled || !control.selected ? "disabled" : ""}></label>`
    : `<span>${escapeHtml(t("notApplicable"))}</span>`;
  const heartbeat = control.kind !== "command"
    ? `<label><span class="umec-mobile-label">${escapeHtml(t("heartbeat"))}</span><input data-heartbeat type="number" min="1" max="86400" step="1" value="${escapeHtml(control.heartbeatSec)}" ${disabled || !control.selected ? "disabled" : ""}></label>`
    : `<span>${escapeHtml(t("notApplicable"))}</span>`;
  return `<div class="umec-row umec-control-row" role="row" data-control-row="${escapeHtml(control.id)}">
    <label class="umec-publish-check"><span class="umec-mobile-label">${escapeHtml(t("publish"))}</span><input data-control-selected type="checkbox" ${control.selected ? "checked" : ""} ${disabled ? "disabled" : ""}></label>
    <span><b>${escapeHtml(control.name)}</b><small>${escapeHtml(t(control.kind))}</small></span>
    <span class="umec-native-id">${escapeHtml(control.stableId)}</span>
    <span>${escapeHtml(control.type)}</span>
    <span class="${errors.length ? "umec-error" : ""}">${escapeHtml(live)}</span>
    ${threshold}
    ${heartbeat}
  </div>`;
}

function statusMessage(state, t, isAdmin) {
  const message = state.messageKey ? `<p role="${state.messageKey === "requestFailed" ? "alert" : "status"}" class="umec-message">${escapeHtml(t(state.messageKey))}</p>` : "";
  const readonly = !isAdmin && !state.selectedDevice ? `<p class="umec-readonly">${escapeHtml(t("operatorReadOnly"))}</p>` : "";
  return `${message}${readonly}`;
}

function translatedStatus(status, t) {
  const key = { connected: "statusConnected", connecting: "statusConnecting", disconnected: "statusDisconnected" }[status];
  return key ? t(key) : String(status || "");
}

function translatedError(code, t) {
  const key = {
    sensor_disconnected: "sensorDisconnected",
    sensor_stale: "sensorStale",
    control_write_failure: "writeFailure",
    device_failure: "deviceError",
    device_stale: "deviceStale",
    device_write_failure: "writeFailure"
  }[code];
  return key ? t(key) : t("error");
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));
}

const styles = `
.umec-page{display:flex;flex-direction:column;gap:16px;max-width:1240px;margin:0 auto;padding:16px;color:var(--text-color,#1f2933)}
.umec-section{border:1px solid var(--border-color,#d7dde5);border-radius:8px;padding:16px;background:var(--card-bg,#fff)}
.umec-section h2,.umec-section h3{margin:0 0 14px;font-size:20px;font-weight:600}.umec-heading{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;margin-bottom:14px}.umec-heading h2{margin:12px 0 0}
.umec-language{display:inline-flex;align-items:center;flex:none}.umec-language>span{margin-right:8px;font-size:12px;color:var(--text-muted,#667085)}
.umec-page button{min-height:36px;border:1px solid var(--primary-color,#2f80ed);border-radius:6px;background:var(--primary-color,#2f80ed);color:#fff;padding:6px 12px;white-space:nowrap}.umec-page button.umec-secondary{background:transparent;color:var(--primary-color,#2f80ed)}
.umec-language button{min-height:30px;border-radius:0;background:transparent;color:inherit;padding:3px 8px}.umec-language button:nth-of-type(1){border-radius:6px 0 0 6px}.umec-language button:nth-of-type(2){margin-left:-1px;border-radius:0 6px 6px 0}.umec-language button.umec-language-active{position:relative;background:var(--primary-color,#2f80ed);color:#fff}
.umec-grid,.umec-form-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}.umec-field,.umec-form-grid label{display:flex;flex-direction:column;gap:6px;min-width:0}.umec-field span,.umec-form-grid span,.umec-mobile-label{font-size:12px;color:var(--text-muted,#667085)}.umec-field b{font-size:14px;overflow-wrap:anywhere}
.umec-guide>p{margin:0 0 14px;color:var(--text-muted,#667085);line-height:1.45}.umec-guide-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin-bottom:16px}.umec-guide-card{border:1px solid var(--border-color,#d7dde5);border-radius:8px;padding:12px;background:var(--input-bg,#fff);min-width:0}.umec-guide h4{margin:0 0 8px;font-size:14px}.umec-guide-card p{margin:0;line-height:1.4}.umec-guide-list{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px;margin:0 0 16px}.umec-guide-list div{min-width:0}.umec-guide-list dt{font-weight:600}.umec-guide-list dd{margin:3px 0 0;color:var(--text-muted,#667085);line-height:1.4;overflow-wrap:anywhere}.umec-guide-bullets{margin:0;padding-left:20px}.umec-guide-bullets li{margin:5px 0;line-height:1.4}
.umec-page input,.umec-page select{min-height:36px;border:1px solid var(--border-color,#cbd5e1);border-radius:6px;padding:6px 8px;background:var(--input-bg,#fff);color:inherit;box-sizing:border-box}.umec-check{justify-content:end}.umec-check input{width:18px;min-height:18px}
.umec-page button:disabled,.umec-page input:disabled{opacity:.55}.umec-page button:focus-visible,.umec-page input:focus-visible,.umec-page select:focus-visible{outline:2px solid var(--primary-color,#2f80ed);outline-offset:2px}.umec-toolbar{display:flex;gap:10px;margin-bottom:12px;flex-wrap:wrap}.umec-toolbar input{flex:1 1 220px}.umec-control-toolbar button{flex:none}
.umec-table{display:flex;flex-direction:column;border-top:1px solid var(--border-color,#d7dde5)}.umec-row{display:grid;gap:8px;align-items:center;padding:10px 0;border-bottom:1px solid var(--border-color,#d7dde5)}.umec-device-row{grid-template-columns:1.25fr .85fr 1.2fr .65fr 86px 150px}.umec-control-row{grid-template-columns:64px 1.15fr 1.2fr .65fr 1fr 120px 145px}.umec-row>span{overflow-wrap:anywhere}.umec-head{font-weight:600;color:var(--text-muted,#667085)}
.umec-control-row label{display:flex;flex-direction:column;gap:4px;min-width:0}.umec-control-row input[type=number]{width:100%}.umec-publish-check{align-items:center}.umec-publish-check input{width:20px;min-height:20px}.umec-control-row small{display:block;margin-top:3px;color:var(--text-muted,#667085)}.umec-native-id{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:12px}.umec-error{color:var(--error-color,#b42318)}.umec-mobile-label{display:none}.umec-actions{display:flex;justify-content:flex-end;margin-top:14px}.umec-message,.umec-readonly,.umec-empty{margin:0;padding:8px 0}.umec-message{padding:8px 16px}.umec-readonly{color:var(--text-muted,#667085)}
.umec-visually-hidden{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
@media(max-width:900px){.umec-control-row{grid-template-columns:52px 1fr 1fr}.umec-control-row>*:nth-child(n+4){grid-column:2/4}.umec-control-row label:nth-last-child(-n+2){grid-column:auto}.umec-mobile-label{display:block}.umec-head.umec-control-row{display:none}}
@media(max-width:760px){.umec-device-row{grid-template-columns:1fr}.umec-head.umec-device-row{display:none}.umec-page{padding:8px}.umec-section{padding:12px}.umec-heading{align-items:flex-start}.umec-language>span{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}.umec-control-toolbar button{flex:1 1 auto}}
@media(max-width:520px){.umec-heading{flex-direction:column-reverse}.umec-control-row{grid-template-columns:44px 1fr}.umec-control-row>*:nth-child(n+3){grid-column:2}.umec-control-row label:nth-last-child(-n+2){grid-column:2}.umec-toolbar>*{width:100%}.umec-actions button{width:100%}}
`;

export default UmecPage;
