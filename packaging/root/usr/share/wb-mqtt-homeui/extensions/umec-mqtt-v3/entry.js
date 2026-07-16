const messages = {
  en: {
    access: "Through WirenBoard WebUI",
    all: "All",
    backToDevices: "Back to devices",
    clearSelection: "Clear selection",
    command: "Command",
    configured: "configured",
    connection: "Connection",
    connect: "Connect",
    controlCount: "Controls",
    controlsLoadFailed: "Controls could not be loaded. The device remains discovered; retry from the devices page.",
    disconnect: "Disconnect",
    controls: "Select controls",
    controlsFor: "Controls for",
    deviceError: "Device error",
    deviceStale: "Device data stale",
    deviceId: "Device",
    error: "Error",
    help: "Help",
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
    noControls: "No controls match the current search",
    noDiscoveredControls: "This discovered device currently reports no controls (metadata/error-only discovery).",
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
    publishing: "Publishing",
    receivedAt: "Received",
    retainedNotDeleted: "Retained on platform; assets and history are not deleted",
    source: "Last source",
    sourceLive: "Live WB MQTT",
    sourceRetained: "Retained WB MQTT",
    sourceUnknown: "No value received",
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
    stableId: "Stable ID",
    status: "Status",
    statusConnected: "connected",
    statusConnecting: "connecting",
    statusDisconnected: "disconnected",
    tenant: "Tenant",
    threshold: "Threshold",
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
    ,platformOrigin: "HTTPS platform address", continue: "Continue", activate: "Open activation page",
    activationCode: "Activation code", resetLocal: "Disconnect device", provisioning: "Device activation",
    connectedManual: "Connected with an existing local profile", diagnostics: "Advanced diagnostics", authMode: "Authentication", passwordProfile: "Username/password", mtlsProfile: "Client certificate", d2pAck: "Telemetry ACK",
    mainTab: "Connection", devicesTab: "Devices", helpTab: "Help", helpTitle: "Connect a device or gateway to UMEC MQTT v3",
    helpIntro: "Enter one HTTPS platform address, approve the displayed Device Authorization code, and the device securely obtains its own MQTT identity.",
    helpIdentityTitle: "Device and platform identity", helpIdentity: "This WirenBoard package reports the physical gateway identity. The platform binds it and issues the logical UMEC MQTT v3 device ID; do not invent that ID in HomeUI.",
    helpOperatorTitle: "Operator", helpOperator: "Install the approved package, open this integration, complete device activation, select physical devices and their controls, then confirm that local and platform MQTT are connected.",
    helpAdminTitle: "Platform administrator", helpAdmin: "Bind the reported device identity to the intended tenant, issue a unique MQTT identity with exact per-device permissions, and verify the root Hub asset, child assets, current state, and history.",
    helpResetTitle: "Reset and revocation", helpReset: "Local reset removes only the local identity and pending state. The platform administrator must revoke the issued identity separately.",
    provisioningUnavailable: "Device activation status is temporarily unavailable. Diagnostics and devices remain available.",
    wizardTitle: "Connect to platform", wizardIntro: "Enter the public HTTPS address of the UMEC platform. The device will request an activation code and then receive its MQTT profile from the platform.",
    wizardStepPlatform: "1. Platform address", wizardStepApprove: "2. Approve the code", wizardStepConnect: "3. Automatic MQTT connection",
    wizardPending: "Activation is in progress. Open the activation page, approve the code, then return here.", wizardConnected: "Connection profile is active",
    defaultPlatform: "Default: https://iot.umec.space", cancelActivation: "Cancel connection",
    newCode: "Get a new code", stateDiscovering: "Requesting an activation code", stateAwaitingUser: "Sign in and approve the device", stateAuthorized: "Getting the connection profile", stateExchanging: "Installing the secure profile", stateMqttConnecting: "MQTT is connecting and sending devices", stateConnected: "Device connected", stateAccessDenied: "Activation was cancelled or denied", stateExpired: "The activation code expired", stateFailed: "Activation failed. Request a new code."
  },
  ru: {
    access: "Через WirenBoard WebUI",
    all: "Все",
    backToDevices: "Назад к устройствам",
    clearSelection: "Снять выделение",
    command: "Команда",
    configured: "задан",
    connection: "Подключение",
    connect: "Подключить",
    controlCount: "Каналы",
    controlsLoadFailed: "Не удалось загрузить каналы. Устройство остаётся обнаруженным; повторите из списка устройств.",
    disconnect: "Отключить",
    controls: "Выбрать каналы",
    controlsFor: "Каналы устройства",
    deviceError: "Ошибка устройства",
    deviceStale: "Данные устройства устарели",
    deviceId: "Устройство",
    error: "Ошибка",
    help: "Помощь",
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
    noControls: "Нет каналов, соответствующих текущему поиску",
    noDiscoveredControls: "Обнаруженное устройство пока не сообщает каналов (получены только метаданные или ошибка).",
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
    publishing: "Публикуется",
    receivedAt: "Получено",
    retainedNotDeleted: "Сохранено на платформе; assets и история не удаляются",
    source: "Последний источник",
    sourceLive: "Текущее WB MQTT",
    sourceRetained: "Retained WB MQTT",
    sourceUnknown: "Значение не получено",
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
    stableId: "Стабильный ID",
    status: "Статус",
    statusConnected: "подключено",
    statusConnecting: "подключение",
    statusDisconnected: "отключено",
    tenant: "Тенант",
    threshold: "Порог",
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
    ,platformOrigin: "HTTPS-адрес платформы", continue: "Продолжить", activate: "Открыть страницу активации",
    activationCode: "Код активации", resetLocal: "Отключить устройство", provisioning: "Активация устройства",
    connectedManual: "Подключено существующим локальным профилем", diagnostics: "Расширенная диагностика", authMode: "Аутентификация", passwordProfile: "Логин/пароль", mtlsProfile: "Клиентский сертификат", d2pAck: "ACK телеметрии",
    mainTab: "Подключение", devicesTab: "Устройства", helpTab: "Помощь", helpTitle: "Подключение устройства или шлюза к UMEC MQTT v3",
    helpIntro: "Введите один HTTPS-адрес платформы и подтвердите показанный Device Authorization код: устройство безопасно получит собственную MQTT identity.",
    helpIdentityTitle: "Идентичность устройства и платформы", helpIdentity: "Этот пакет WirenBoard сообщает физическую идентичность шлюза. Платформа связывает её и выдаёт логический UMEC MQTT v3 device ID; не придумывайте этот ID в HomeUI.",
    helpOperatorTitle: "Оператор", helpOperator: "Установите утверждённый пакет, откройте эту интеграцию, выполните активацию, выберите физические устройства и каналы, затем проверьте подключение local и platform MQTT.",
    helpAdminTitle: "Администратор платформы", helpAdmin: "Привяжите identity устройства к нужному tenant, выдайте уникальную MQTT identity с точными правами устройства и проверьте root Hub asset, дочерние assets, текущее состояние и историю.",
    helpResetTitle: "Reset и отзыв", helpReset: "Локальный reset удаляет только локальную identity и pending state. Выданную identity отдельно отзывает администратор платформы.",
    provisioningUnavailable: "Статус активации временно недоступен. Диагностика и устройства остаются доступны.",
    wizardTitle: "Подключение к платформе", wizardIntro: "Введите публичный HTTPS-адрес платформы UMEC. Устройство запросит код активации, а затем получит MQTT-профиль от платформы.",
    wizardStepPlatform: "1. Адрес платформы", wizardStepApprove: "2. Подтверждение кода", wizardStepConnect: "3. Автоматическое MQTT-подключение",
    wizardPending: "Активация выполняется. Откройте страницу активации, подтвердите код и вернитесь сюда.", wizardConnected: "Профиль подключения активен",
    defaultPlatform: "По умолчанию: https://iot.umec.space", cancelActivation: "Отменить подключение",
    newCode: "\u041f\u043e\u043b\u0443\u0447\u0438\u0442\u044c \u043d\u043e\u0432\u044b\u0439 \u043a\u043e\u0434", stateDiscovering: "\u0417\u0430\u043f\u0440\u043e\u0441 \u043a\u043e\u0434\u0430 \u0430\u043a\u0442\u0438\u0432\u0430\u0446\u0438\u0438", stateAwaitingUser: "\u0412\u043e\u0439\u0434\u0438\u0442\u0435 \u0438 \u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0434\u0438\u0442\u0435 \u0443\u0441\u0442\u0440\u043e\u0439\u0441\u0442\u0432\u043e", stateAuthorized: "\u041f\u043e\u043b\u0443\u0447\u0435\u043d\u0438\u0435 \u043f\u0440\u043e\u0444\u0438\u043b\u044f \u043f\u043e\u0434\u043a\u043b\u044e\u0447\u0435\u043d\u0438\u044f", stateExchanging: "\u0423\u0441\u0442\u0430\u043d\u043e\u0432\u043a\u0430 \u0437\u0430\u0449\u0438\u0449\u0451\u043d\u043d\u043e\u0433\u043e \u043f\u0440\u043e\u0444\u0438\u043b\u044f", stateMqttConnecting: "MQTT \u043f\u043e\u0434\u043a\u043b\u044e\u0447\u0430\u0435\u0442\u0441\u044f \u0438 \u043e\u0442\u043f\u0440\u0430\u0432\u043b\u044f\u0435\u0442 \u0443\u0441\u0442\u0440\u043e\u0439\u0441\u0442\u0432\u0430", stateConnected: "\u0423\u0441\u0442\u0440\u043e\u0439\u0441\u0442\u0432\u043e \u043f\u043e\u0434\u043a\u043b\u044e\u0447\u0435\u043d\u043e", stateAccessDenied: "\u0410\u043a\u0442\u0438\u0432\u0430\u0446\u0438\u044f \u043e\u0442\u043c\u0435\u043d\u0435\u043d\u0430 \u0438\u043b\u0438 \u043e\u0442\u043a\u043b\u043e\u043d\u0435\u043d\u0430", stateExpired: "\u0421\u0440\u043e\u043a \u0434\u0435\u0439\u0441\u0442\u0432\u0438\u044f \u043a\u043e\u0434\u0430 \u0438\u0441\u0442\u0451\u043a", stateFailed: "\u0410\u043a\u0442\u0438\u0432\u0430\u0446\u0438\u044f \u043d\u0435 \u0432\u044b\u043f\u043e\u043b\u043d\u0435\u043d\u0430. \u041f\u043e\u043b\u0443\u0447\u0438\u0442\u0435 \u043d\u043e\u0432\u044b\u0439 \u043a\u043e\u0434."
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
  const isAdmin = context.contractVersion === 1 && context.role === "admin";
  const initialLanguage = "ru";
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
    controlsLoadError: false,
    messageKey: "",
    language: initialLanguage,
    provisioning: null,
    provisioningUnavailable: false,
    activeTab: "main",
    provisioningPollTimer: null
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
    try {
      state.provisioning = await context.api.get("/provisioning-status");
      state.provisioningUnavailable = false;
    } catch (_error) {
      state.provisioning = null;
      state.provisioningUnavailable = true;
    }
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
    if (!isAdmin) return;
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
    if (!isAdmin) return;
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
    state.controlsLoadError = false;
    state.controlSearch = "";
    state.messageKey = "";
    render();
    try {
      const response = await context.api.post("/controls/query", { deviceId });
      state.selectedDevice = { ...state.selectedDevice, ...(response.device || {}) };
      state.controls = Array.isArray(response.controls) ? response.controls.map((item) => ({ ...item })) : [];
    } catch (_error) {
      state.controlsLoadError = true;
      state.messageKey = "requestFailed";
    } finally {
      state.loadingControls = false;
      render();
    }
  };

  const saveControls = async () => {
    if (!isAdmin || !state.selectedDevice) return;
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

  const provisioningNeedsPolling = (payload) => {
    if (!payload || !payload.state) return false;
    return ["discovering", "authorizing", "awaiting_user", "authorized", "exchanging", "mqtt_connecting"].includes(payload.state);
  };

  const clearProvisioningPoll = () => {
    if (state.provisioningPollTimer) {
      clearTimeout(state.provisioningPollTimer);
      state.provisioningPollTimer = null;
    }
  };

  const refreshProvisioningOnly = async () => {
    try {
      const next = await context.api.get("/provisioning-status");
      state.provisioning = next;
      state.provisioningUnavailable = false;
      if (["connected", "connected_manual_or_imported", "provisioned"].includes(next.state)) {
        await load();
        return;
      }
      render();
    } catch (_error) {
      state.provisioningUnavailable = true;
      render();
    }
  };

  const scheduleProvisioningPoll = () => {
    clearProvisioningPoll();
    if (!provisioningNeedsPolling(state.provisioning)) return;
    const delayMs = state.provisioning && state.provisioning.userCode ? 5000 : 1000;
    state.provisioningPollTimer = setTimeout(refreshProvisioningOnly, delayMs);
  };

  const bulkSelect = (selected) => {
    if (!isAdmin) return;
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
    page.innerHTML = state.selectedDevice ? renderControlView() : (state.activeTab === "help" ? renderHelpView() : renderDeviceView());
    bindCommonHandlers();
    if (state.selectedDevice) bindControlHandlers();
    else if (state.activeTab === "main") bindDeviceHandlers();
    scheduleProvisioningPoll();
  };

  const languageControl = () => `<div class="umec-language" role="group" aria-label="${escapeHtml(t("language"))}">
    <span>${escapeHtml(t("language"))}</span>
    <button type="button" data-language="ru" aria-pressed="${state.language === "ru"}" class="${state.language === "ru" ? "umec-language-active" : ""}">RU</button>
    <button type="button" data-language="en" aria-pressed="${state.language === "en"}" class="${state.language === "en" ? "umec-language-active" : ""}">EN</button>
  </div>`;

  const tabs = () => `<nav class="umec-tabs" aria-label="UMEC MQTT v3">
    <button type="button" data-tab="main" class="${state.activeTab === "main" ? "umec-tab-active" : "umec-secondary"}">${escapeHtml(t(mainTabKey(state)))}</button>
    <button type="button" data-tab="help" class="${state.activeTab === "help" ? "umec-tab-active" : "umec-secondary"}">${escapeHtml(t("helpTab"))}</button>
  </nav>`;

  const renderHelpView = () => `<section class="umec-section">
    <div class="umec-heading"><h2>UMEC MQTT v3</h2>${languageControl()}</div>${tabs()}
    <div class="umec-help-panel"><h3>${escapeHtml(t("helpTitle"))}</h3><p>${escapeHtml(t("helpIntro"))}</p>
      <h3>${escapeHtml(t("helpIdentityTitle"))}</h3><p>${escapeHtml(t("helpIdentity"))}</p>
      <h3>${escapeHtml(t("helpOperatorTitle"))}</h3><p>${escapeHtml(t("helpOperator"))}</p>
      <h3>${escapeHtml(t("helpAdminTitle"))}</h3><p>${escapeHtml(t("helpAdmin"))}</p>
      <aside><h3>${escapeHtml(t("helpResetTitle"))}</h3><p>${escapeHtml(t("helpReset"))}</p></aside>
    </div>
  </section>`;

  const renderDeviceView = () => {
    const p = state.provisioning;
    const provisioningPanel = provisioningStatusPanel(p, state, t, context);
    const diagnosticsPanel = renderDiagnosticsPanel(state, t, context);
    const needsWizard = isProvisioningWizardState(p, state.status);
    if (needsWizard) {
      return `
        <section class="umec-section umec-wizard-shell">
          <div class="umec-heading"><h2>UMEC MQTT v3</h2>${languageControl()}</div>
          <div class="umec-wizard-intro"><h3>${escapeHtml(t("wizardTitle"))}</h3><p>${escapeHtml(t("wizardIntro"))}</p></div>
        </section>
        ${provisioningPanel}
        ${statusMessage(state, t, isAdmin)}
      `;
    }
    const authMode = state.config.platform.mtls_configured ? t("mtlsProfile") : t("passwordProfile");
    const visible = state.modules.filter((item) => {
      const needle = state.search.trim().toLowerCase();
      if (state.filter !== "all" && item.type !== state.filter) return false;
      return !needle || [item.name, item.model, item.stableId, item.type].some((value) => String(value || "").toLowerCase().includes(needle));
    });
    return `
      <section class="umec-section">
        <div class="umec-heading"><h2>UMEC MQTT v3</h2>${languageControl()}</div>${tabs()}
        <div class="umec-grid">
          ${field(t("access"), t("access"))}
          ${field(t("mqtt"), `${translatedStatus(state.status.localMqttStatus, t)} / ${translatedStatus(state.status.platformMqttStatus, t)}`)}
          ${field(t("tenant"), state.config.platform.tenant)}
          ${field(t("deviceId"), state.config.platform.device_id)}
          ${field(t("tls"), state.config.platform.tls ? t("yes") : t("no"))}
          ${field(t("transport"), state.config.platform.transport === "websocket" ? t("secureWebsocket") : t("secureTcp"))}
          ${field(t("authMode"), authMode)}
          ${field(t("d2pAck"), state.status.d2pAckMode ? t("yes") : t("no"))}
          ${field(t("status"), `${state.status.moduleCount || 0}/${state.status.discoveredModuleCount || 0}`)}
        </div>
      </section>
      ${provisioningPanel}
      ${diagnosticsPanel}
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
          ${visible.map((item) => deviceRow(item, t, isAdmin, state.saving)).join("")}
        </div>
      </section>
      ${statusMessage(state, t, isAdmin)}
    `;
  };

  const renderControlView = () => {
    const controls = visibleControls();
    const deviceId = state.selectedDevice.stableId || state.selectedDevice.id;
    const deviceErrors = Array.isArray(state.selectedDevice.errors) ? state.selectedDevice.errors : [];
    const emptyDiagnostic = state.controlsLoadError
      ? t("controlsLoadFailed")
      : (state.controls.length === 0 ? t("noDiscoveredControls") : t("noControls"));
    return `
      <section class="umec-section">
        <div class="umec-heading"><div><button type="button" class="umec-secondary" data-back>${escapeHtml(t("backToDevices"))}</button><h2>${escapeHtml(t("controlsFor"))}: ${escapeHtml(state.selectedDevice.name || deviceId)}</h2></div>${languageControl()}</div>
        <div class="umec-grid">
          ${field(t("stableId"), deviceId)}
          ${field(t("model"), state.selectedDevice.model || "")}
          ${field(t("status"), state.selectedDevice.online ? t("online") : t("offline"))}
          ${field(t("published"), state.selectedDevice.published ? t("publishing") : t("retainedNotDeleted"))}
          ${field(t("deviceError"), deviceErrors.length ? deviceErrors.map((code) => translatedError(code, t)).join(", ") : t("noError"))}
          ${field(t("controlCount"), state.controls.length)}
        </div>
      </section>
      <section class="umec-section">
        <div class="umec-toolbar umec-control-toolbar">
          <label class="umec-visually-hidden" for="umec-control-search">${escapeHtml(t("searchControls"))}</label>
          <input id="umec-control-search" name="controlSearch" placeholder="${escapeHtml(t("searchControls"))}" value="${escapeHtml(state.controlSearch)}">
          <button type="button" class="umec-secondary" data-select-all ${!isAdmin || state.saving ? "disabled" : ""}>${escapeHtml(t("selectAll"))}</button>
          <button type="button" class="umec-secondary" data-clear-selection ${!isAdmin || state.saving ? "disabled" : ""}>${escapeHtml(t("clearSelection"))}</button>
        </div>
        ${!isAdmin ? `<p class="umec-readonly">${escapeHtml(t("operatorReadOnly"))}</p>` : ""}
        ${state.loadingControls ? `<p role="status">${escapeHtml(t("loading"))}</p>` : `
          <div class="umec-table umec-controls-table" role="table">
            <div class="umec-row umec-control-row umec-head" role="row"><span>${t("publish")}</span><span>${t("name")}</span><span>${t("stableId")}</span><span>${t("type")}</span><span>${t("liveState")}</span><span>${t("threshold")}</span><span>${t("heartbeat")}</span></div>
            ${controls.map((control) => controlRow(control, t, isAdmin, state.saving, Boolean(state.selectedDevice.online))).join("")}
          </div>
          ${controls.length ? "" : `<p class="umec-empty" role="status">${escapeHtml(emptyDiagnostic)}</p>`}
          <div class="umec-actions"><button type="button" data-save-controls ${!isAdmin || state.saving ? "disabled" : ""}>${escapeHtml(state.saving ? t("loading") : t("save"))}</button></div>
        `}
      </section>
      ${statusMessage(state, t, isAdmin)}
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
    for (const button of root.querySelectorAll("[data-tab]")) {
      button.addEventListener("click", () => { state.activeTab = button.dataset.tab; render(); });
    }
  };

  const bindDeviceHandlers = () => {
    const provisionForm = root.querySelector("#umec-provisioning-form");
    if (provisionForm) {
      provisionForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        state.messageKey = "";
        try {
          state.provisioning = await context.api.post("/provisioning-start", {origin: provisionForm.elements.origin.value});
          state.provisioningUnavailable = false;
        } catch (_error) {
          state.messageKey = "requestFailed";
        }
        render();
      });
    }
    const provisioningReset = root.querySelector("[data-reset-provisioning]");
    if (provisioningReset) {
      provisioningReset.addEventListener("click", async () => {
        state.messageKey = "";
        try {
          state.provisioning = await context.api.post("/provisioning-reset", {});
          state.provisioningUnavailable = false;
          await load();
        } catch (_error) {
          state.messageKey = "requestFailed";
          render();
        }
      });
    }
    const configForm = root.querySelector("#umec-config-form");
    if (configForm) configForm.addEventListener("submit", saveConfig);
    const searchInput = root.querySelector("[name=search]");
    if (searchInput) searchInput.addEventListener("input", (event) => { state.search = event.target.value; render(); });
    const filterInput = root.querySelector("[name=filter]");
    if (filterInput) filterInput.addEventListener("change", (event) => { state.filter = event.target.value; render(); });
    const transportInput = root.querySelector("[name=transport]");
    if (transportInput) transportInput.addEventListener("change", (event) => { readConfigForm(root, state.form); state.form.transport = event.target.value; render(); });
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

function provisioningStatusPanel(p, state, t, context) {
  const isAdmin = context.contractVersion === 1 && context.role === "admin";
  if (state.provisioningUnavailable) return `<p class="umec-readonly" role="status">${escapeHtml(t("provisioningUnavailable"))}</p>`;
  if (!p) return "";
  const connected = hasProvisionedIdentity(p, state.status);
  const wizard = isProvisioningWizardState(p, state.status);
  const statusText = provisioningStatusText(p, t);
  const originValue = platformOriginValue(state.config);
  const terminalFailure = p.state === "unconfigured" && Boolean(p.errorCode);
  const form = p.state === "unconfigured"
    ? `<form id="umec-provisioning-form" class="umec-wizard-form"><label><span>${escapeHtml(t("platformOrigin"))}</span><input name="origin" type="url" required value="${escapeHtml(originValue)}" placeholder="https://iot.umec.space"><small>${escapeHtml(t("defaultPlatform"))}</small></label><button ${!isAdmin ? "disabled" : ""}>${escapeHtml(t(terminalFailure ? "newCode" : "continue"))}</button></form>`
    : "";
  const activation = !connected && p.userCode
    ? `<div class="umec-activation-code"><span>${escapeHtml(t("activationCode"))}</span><b>${escapeHtml(p.userCode)}</b></div><a class="umec-button" target="_blank" rel="noopener noreferrer" href="${escapeHtml(activationHref(p))}">${escapeHtml(t("activate"))}</a><p>${escapeHtml(t("wizardPending"))}</p>`
    : "";
  const steps = wizard ? `<ol class="umec-wizard-steps"><li>${escapeHtml(t("wizardStepPlatform"))}</li><li>${escapeHtml(t("wizardStepApprove"))}</li><li>${escapeHtml(t("wizardStepConnect"))}</li></ol>` : "";
  const reset = connected
    ? `<button type="button" data-reset-provisioning ${!isAdmin ? "disabled" : ""}>${escapeHtml(t("resetLocal"))}</button>`
    : "";
  return `<section class="umec-section ${wizard ? "umec-provisioning-wizard" : ""}"><h3>${escapeHtml(t("provisioning"))}</h3>
    ${steps}<p role="status">${escapeHtml(statusText)}</p>${activation}${form}${reset}
  </section>`;
}

function renderDiagnosticsPanel(state, t, context) {
  const isAdmin = context.contractVersion === 1 && context.role === "admin";
  return `<details class="umec-section umec-diagnostics">
    <summary>${escapeHtml(t("diagnostics"))}</summary>
    <form id="umec-config-form">
      <h3>${escapeHtml(t("connection"))}</h3>
      <div class="umec-form-grid">
        ${input(t("host"), "platformHost", state.form.platformHost, isAdmin)}
        ${input(t("port"), "platformPort", state.form.platformPort, isAdmin, "number")}
        ${input(t("tenant"), "tenant", state.form.tenant, isAdmin)}
        ${input(t("deviceId"), "deviceId", state.form.deviceId, isAdmin)}
        ${selectInput(t("transport"), "transport", [["tcp", t("secureTcp")], ["websocket", t("secureWebsocket")]], state.form.transport, isAdmin)}
        ${selectInput(t("protocolVersion"), "protocolVersion", [["3.1.1", "3.1.1"], ["5.0", "5.0"]], state.form.protocolVersion, isAdmin)}
        ${state.form.transport === "websocket" ? input(t("websocketPath"), "websocketPath", state.form.websocketPath, isAdmin) : ""}
        ${field(t("mtls"), state.config.platform.mtls_configured ? t("configured") : t("notConfigured"))}
      </div>
      <button type="submit" ${!isAdmin || state.saving ? "disabled" : ""}>${escapeHtml(state.saving ? t("loading") : t("save"))}</button>
    </form>
  </details>`;
}

function isProvisioningWizardState(p, status) {
  if (!p) return false;
  if (p.state === "connected_manual_or_imported" || p.state === "connected" || p.state === "provisioned") return false;
  if (status && status.platformMqttConnected) return false;
  return p.state === "unconfigured" || ["discovering", "authorizing", "awaiting_user", "authorized", "exchanging", "mqtt_connecting"].includes(p.state);
}

function hasProvisionedIdentity(p, status) {
  if (!p) return Boolean(status && status.platformMqttConnected);
  return Boolean(status && status.platformMqttConnected)
    || ["connected_manual_or_imported", "connected", "provisioned"].includes(p.state);
}

function mainTabKey(state) {
  return hasProvisionedIdentity(state.provisioning, state.status) ? "devicesTab" : "mainTab";
}

function provisioningStatusText(payload, t) {
  if (payload.state === "connected_manual_or_imported") return t("connectedManual");
  if (payload.state === "connected" || payload.state === "provisioned") return t("stateConnected");
  if (payload.errorCode === "access_denied") return t("stateAccessDenied");
  if (payload.errorCode && payload.errorCode.includes("expired")) return t("stateExpired");
  if (payload.errorCode) return t("stateFailed");
  const key = {
    discovering: "stateDiscovering",
    authorizing: "stateDiscovering",
    awaiting_user: "stateAwaitingUser",
    authorized: "stateAuthorized",
    exchanging: "stateExchanging",
    mqtt_connecting: "stateMqttConnecting"
  }[payload.state];
  return key ? t(key) : payload.state;
}

function activationHref(payload) {
  if (payload.activationUrl && payload.userCode) {
    const url = new URL(payload.activationUrl);
    url.searchParams.set("user_code", payload.userCode);
    return url.toString();
  }
  return payload.verificationUriComplete || "#";
}

function platformOriginValue(config) {
  const platform = config && config.platform ? config.platform : {};
  const host = platform.host ? String(platform.host).trim() : "";
  const tenant = platform.tenant ? String(platform.tenant).trim() : "";
  const deviceId = platform.device_id ? String(platform.device_id).trim() : "";
  const isPlaceholder = !host || host === "127.0.0.1" || host === "localhost" || tenant === "unconfigured" || deviceId === "unconfigured";
  const origin = isPlaceholder ? "iot.umec.space" : host;
  return origin.startsWith("http://") || origin.startsWith("https://") ? origin : `https://${origin}`;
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

function option(value, label, current) {
  return `<option value="${value}" ${value === current ? "selected" : ""}>${escapeHtml(label)}</option>`;
}

function deviceRow(item, t, enabled, saving) {
  return `<div class="umec-row umec-device-row" role="row">
    <span>${escapeHtml(item.name)}</span>
    <span>${escapeHtml(item.model)}</span>
    <span class="umec-native-id">${escapeHtml(item.stableId)}</span>
    <span>${escapeHtml(t(item.type) || item.type)}</span>
    <button type="button" data-module-id="${escapeHtml(item.stableId)}" data-published="${item.published ? "true" : "false"}" ${!enabled || saving ? "disabled" : ""}>${escapeHtml(item.published ? t("disconnect") : t("connect"))}</button>
    <button type="button" class="umec-secondary" data-controls-id="${escapeHtml(item.stableId)}" ${saving ? "disabled" : ""}>${escapeHtml(t("controls"))}</button>
  </div>`;
}

function controlRow(control, t, enabled, saving, deviceOnline) {
  const disabled = !enabled || saving;
  const errors = Array.isArray(control.errors) ? control.errors : [];
  const availability = errors.length ? errors.map((code) => translatedError(code, t)).join(", ") : (!deviceOnline ? t("offline") : (control.hasValue ? t("valueAvailable") : t("noValue")));
  const source = control.lastSource === "wb_retained" ? t("sourceRetained") : (control.lastSource === "wb_live" ? t("sourceLive") : t("sourceUnknown"));
  const received = control.receivedAt ? formatReceivedAt(control.receivedAt) : t("notApplicable");
  const retention = control.platformRetention === "publishing" ? t("publishing") : t("retainedNotDeleted");
  const live = `${availability}; ${t("source")}: ${source}; ${t("receivedAt")}: ${received}; ${retention}`;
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

function formatReceivedAt(value) {
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? String(value) : parsed.toISOString().replace("T", " ").replace(".000Z", "Z");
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
.umec-page button{cursor:pointer;min-height:36px;border:1px solid var(--primary-color,#2f80ed);border-radius:6px;background:var(--primary-color,#2f80ed);color:#fff;padding:6px 12px;white-space:nowrap}.umec-page button.umec-secondary{background:transparent;color:var(--primary-color,#2f80ed)}
.umec-language button{min-height:30px;border-radius:0;background:transparent;color:inherit;padding:3px 8px}.umec-language button:nth-of-type(1){border-radius:6px 0 0 6px}.umec-language button:nth-of-type(2){margin-left:-1px;border-radius:0 6px 6px 0}.umec-language button.umec-language-active{position:relative;background:var(--primary-color,#2f80ed);color:#fff}
.umec-grid,.umec-form-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}.umec-field,.umec-form-grid label{display:flex;flex-direction:column;gap:6px;min-width:0}.umec-field span,.umec-form-grid span,.umec-mobile-label{font-size:12px;color:var(--text-muted,#667085)}.umec-field b{font-size:14px;overflow-wrap:anywhere}
.umec-diagnostics summary{cursor:pointer}.umec-tabs{display:flex;gap:8px;margin-bottom:16px;flex-wrap:wrap}.umec-wizard-intro{max-width:70ch}.umec-wizard-intro p{line-height:1.55}.umec-wizard-steps{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:0 0 14px;padding:0;list-style:none}.umec-wizard-steps li{border:1px solid var(--border-color,#d7dde5);border-radius:8px;padding:10px;background:var(--input-bg,#fff)}.umec-wizard-form{display:flex;flex-direction:column;align-items:flex-start;gap:12px;max-width:760px}.umec-wizard-form label{display:flex;flex-direction:column;gap:6px;width:100%;min-width:0}.umec-wizard-form button{align-self:flex-start}.umec-wizard-form small{color:var(--text-muted,#667085)}.umec-activation-code{display:inline-flex;align-items:center;gap:10px;margin:8px 12px 8px 0}.umec-activation-code b{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:24px;letter-spacing:1px}.umec-tabs .umec-tab-active{font-weight:600}.umec-help-panel{max-width:78ch}.umec-help-panel h3{margin-top:20px}.umec-help-panel p{line-height:1.55}.umec-help-panel aside{margin-top:20px;padding:12px;border-left:4px solid #b45309;background:#fffbeb;color:#713f12}
.umec-page input,.umec-page select{min-height:36px;border:1px solid var(--border-color,#cbd5e1);border-radius:6px;padding:6px 8px;background:var(--input-bg,#fff);color:inherit;box-sizing:border-box}.umec-check{justify-content:end}.umec-check input{width:18px;min-height:18px}
.umec-page button:disabled,.umec-page input:disabled{cursor:not-allowed;opacity:.55}.umec-page button:focus-visible,.umec-page input:focus-visible,.umec-page select:focus-visible{outline:2px solid var(--primary-color,#2f80ed);outline-offset:2px}.umec-toolbar{display:flex;gap:10px;margin-bottom:12px;flex-wrap:wrap}.umec-toolbar input{flex:1 1 220px}.umec-control-toolbar button{flex:none}
.umec-table{display:flex;flex-direction:column;border-top:1px solid var(--border-color,#d7dde5)}.umec-row{display:grid;gap:8px;align-items:center;padding:10px 0;border-bottom:1px solid var(--border-color,#d7dde5)}.umec-device-row{grid-template-columns:1.25fr .85fr 1.2fr .65fr 86px 150px}.umec-control-row{grid-template-columns:64px 1.15fr 1.2fr .65fr 1fr 120px 145px}.umec-row>span{overflow-wrap:anywhere}.umec-head{font-weight:600;color:var(--text-muted,#667085)}
.umec-control-row label{display:flex;flex-direction:column;gap:4px;min-width:0}.umec-control-row input[type=number]{width:100%}.umec-publish-check{align-items:center}.umec-publish-check input{width:20px;min-height:20px}.umec-control-row small{display:block;margin-top:3px;color:var(--text-muted,#667085)}.umec-native-id{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:12px}.umec-error{color:var(--error-color,#b42318)}.umec-mobile-label{display:none}.umec-actions{display:flex;justify-content:flex-end;margin-top:14px}.umec-message,.umec-readonly,.umec-empty{margin:0;padding:8px 0}.umec-message{padding:8px 16px}.umec-readonly{color:var(--text-muted,#667085)}
.umec-visually-hidden{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
@media(max-width:900px){.umec-control-row{grid-template-columns:52px 1fr 1fr}.umec-control-row>*:nth-child(n+4){grid-column:2/4}.umec-control-row label:nth-last-child(-n+2){grid-column:auto}.umec-mobile-label{display:block}.umec-head.umec-control-row{display:none}}
@media(max-width:760px){.umec-wizard-steps{grid-template-columns:1fr}.umec-wizard-form{grid-template-columns:1fr}.umec-device-row{grid-template-columns:1fr}.umec-head.umec-device-row{display:none}.umec-page{padding:8px}.umec-section{padding:12px}.umec-heading{align-items:flex-start}.umec-language>span{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}.umec-control-toolbar button{flex:1 1 auto}}
@media(max-width:520px){.umec-heading{flex-direction:column-reverse}.umec-heading>div{max-width:100%}.umec-control-row{grid-template-columns:44px 1fr}.umec-control-row>*:nth-child(n+3){grid-column:2}.umec-control-row label:nth-last-child(-n+2){grid-column:2}.umec-toolbar>*{width:100%}.umec-actions button{width:100%}}
`;

export default UmecPage;
