const messages = {
  en: {
    all: "All",
    backToDevices: "Back to devices",
    clearSelection: "Clear selection",
    command: "Command",
    connection: "Connection",
    connect: "Connect",
    controlCount: "Controls",
    controlsLoadFailed: "Controls could not be loaded. The device remains discovered; retry from the devices page.",
    disconnect: "Disconnect",
    controls: "Select controls",
    controlsFor: "Controls for",
    deviceError: "Device error",
    deviceStale: "Device data stale",
    error: "Error",
    help: "Help",
    filter: "Filter",
    heartbeat: "Heartbeat, seconds",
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
    statusConnected: "Connected",
    statusConnecting: "Connecting",
    statusDisconnected: "Disconnected",
    statusError: "Error",
    connectionReason: "The platform connection is unavailable. Try again or open Help.",
    publicationSummary: "Publishing devices: {published} of {total}",
    publicationErrors: "Devices with errors: {count}",
    publicationStale: "Devices with stale data: {count}",
    devicesAndChannels: "Devices and channels",
    configureChannels: "Configure channels",
    disconnectPlatform: "Disconnect from platform",
    cancel: "Cancel",
    disconnectDialogTitle: "Disconnect controller?",
    disconnectConfirm: "Disconnect this controller from the platform? You will need to activate it again to resume publication.",
    disconnecting: "Disconnecting...",
    publishDevice: "Publish",
    threshold: "Threshold",
    thresholdError: "Enter a finite number greater than or equal to 0",
    heartbeatError: "Enter a whole number from 1 to 86400",
    type: "Type",
    valueAvailable: "Current value available",
    writeFailure: "Write failure",
    yes: "yes"
    ,platformOrigin: "HTTPS platform address", continue: "Continue", activate: "Open activation page",
    activationCode: "Activation code", resetLocal: "Disconnect device", provisioning: "Device activation",
    connectedManual: "Connected",
    mainTab: "Connection", devicesTab: "Devices and channels", helpTab: "Help", helpTitle: "Connect a device or gateway to UMEC MQTT v3",
    helpIntro: "Enter one HTTPS platform address, approve the displayed Device Authorization code, and the device securely obtains its own MQTT identity.",
    helpIdentityTitle: "Controller name", helpIdentity: "The platform receives the controller's stable human name separately from its technical identity. Renaming it on the platform is preserved.",
    helpOperatorTitle: "Publishing", helpOperator: "Enable Publish for each required device, then configure which channels it sends.",
    helpAdminTitle: "If connection fails", helpAdmin: "Open Connection and repeat activation. If the error remains, provide the support bundle to your administrator.",
    helpResetTitle: "Disconnecting", helpReset: "Disconnecting stops publication. Existing platform data and history are not deleted.",
    provisioningUnavailable: "Connection status is temporarily unavailable. Try again later.",
    wizardTitle: "Connect to platform", wizardIntro: "Enter the public HTTPS address of the UMEC platform. The device will request an activation code and then receive its MQTT profile from the platform.",
    wizardStepPlatform: "1. Platform address", wizardStepApprove: "2. Approve the code", wizardStepConnect: "3. Automatic MQTT connection",
    wizardPending: "Activation is in progress. Open the activation page, approve the code, then return here.", wizardConnected: "Connection profile is active",
    defaultPlatform: "Default: https://iot.umec.space", cancelActivation: "Cancel connection",
    newCode: "Get a new code", stateDiscovering: "Requesting an activation code", stateAwaitingUser: "Sign in and approve the device", stateAuthorized: "Getting the connection profile", stateExchanging: "Installing the secure profile", stateMqttConnecting: "MQTT is connecting and sending devices", stateConnected: "Device connected", stateAccessDenied: "Activation was cancelled or denied", stateExpired: "The activation code expired", stateFailed: "Activation failed. Request a new code."
  },
  ru: {
    all: "Все",
    backToDevices: "Назад к устройствам",
    clearSelection: "Снять выделение",
    command: "Команда",
    connection: "Подключение",
    connect: "Подключить",
    controlCount: "Каналы",
    controlsLoadFailed: "Не удалось загрузить каналы. Устройство остаётся обнаруженным; повторите из списка устройств.",
    disconnect: "Отключить",
    controls: "Выбрать каналы",
    controlsFor: "Каналы устройства",
    deviceError: "Ошибка устройства",
    deviceStale: "Данные устройства устарели",
    error: "Ошибка",
    help: "Помощь",
    filter: "Фильтр",
    heartbeat: "Период heartbeat, секунд",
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
    statusConnected: "Подключено",
    statusConnecting: "Подключается",
    statusDisconnected: "Отключено",
    statusError: "Ошибка",
    connectionReason: "Нет связи с платформой. Повторите попытку или откройте раздел «Помощь».",
    publicationSummary: "Публикуется устройств: {published} из {total}",
    publicationErrors: "Устройств с ошибками: {count}",
    publicationStale: "Устройств с устаревшими данными: {count}",
    devicesAndChannels: "Устройства и каналы",
    configureChannels: "Настроить каналы",
    disconnectPlatform: "Отключить от платформы",
    cancel: "Отменить",
    disconnectDialogTitle: "Отключить контроллер?",
    disconnectConfirm: "Отключить этот контроллер от платформы? Чтобы возобновить публикацию, потребуется повторная активация.",
    disconnecting: "Отключение...",
    publishDevice: "Публиковать",
    threshold: "Порог",
    thresholdError: "Введите конечное число не меньше 0",
    heartbeatError: "Введите целое число от 1 до 86400",
    type: "Тип",
    valueAvailable: "Текущее значение получено",
    writeFailure: "Ошибка записи",
    yes: "да"
    ,platformOrigin: "HTTPS-адрес платформы", continue: "Продолжить", activate: "Открыть страницу активации",
    activationCode: "Код активации", resetLocal: "Отключить устройство", provisioning: "Активация устройства",
    connectedManual: "Подключено",
    mainTab: "Подключение", devicesTab: "Устройства и каналы", helpTab: "Помощь", helpTitle: "Подключение устройства или шлюза к UMEC MQTT v3",
    helpIntro: "Введите один HTTPS-адрес платформы и подтвердите показанный Device Authorization код: устройство безопасно получит собственную MQTT identity.",
    helpIdentityTitle: "Имя контроллера", helpIdentity: "Платформа получает стабильное человеческое имя контроллера отдельно от его технической идентичности. Переименование на платформе сохраняется.",
    helpOperatorTitle: "Публикация", helpOperator: "Включите «Публиковать» для нужных устройств, затем настройте передаваемые каналы.",
    helpAdminTitle: "Если нет подключения", helpAdmin: "Откройте раздел «Подключение» и повторите активацию. Если ошибка осталась, передайте администратору пакет поддержки.",
    helpResetTitle: "Отключение", helpReset: "Отключение останавливает публикацию. Существующие данные и история на платформе не удаляются.",
    provisioningUnavailable: "Статус подключения временно недоступен. Повторите попытку позже.",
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
    disconnectDialogOpen: false,
    disconnectError: false,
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
    if (!readControlForm(root, state.controls, t)) {
      render();
      return;
    }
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
    if (state.disconnectDialogOpen) page.insertAdjacentHTML("beforeend", disconnectDialog());
    bindCommonHandlers();
    if (state.selectedDevice) bindControlHandlers();
    else if (state.activeTab === "main") bindDeviceHandlers();
    bindDisconnectDialog();
    scheduleProvisioningPoll();
  };

  const disconnectDialog = () => `<dialog class="umec-dialog" data-disconnect-dialog role="dialog" aria-modal="true" tabindex="-1" aria-labelledby="umec-disconnect-title" aria-describedby="umec-disconnect-description">
      <h3 id="umec-disconnect-title">${escapeHtml(t("disconnectDialogTitle"))}</h3>
      <p id="umec-disconnect-description">${escapeHtml(t("disconnectConfirm"))}</p>
      ${state.disconnectError ? `<p class="umec-error" role="alert">${escapeHtml(t("requestFailed"))}</p>` : ""}
      <div class="umec-dialog-actions">
        <button type="button" class="umec-secondary" data-disconnect-cancel ${state.saving ? "disabled" : ""}>${escapeHtml(t("cancel"))}</button>
        <button type="button" class="umec-danger" data-disconnect-confirm ${state.saving ? "disabled" : ""} aria-busy="${state.saving ? "true" : "false"}">${escapeHtml(t(state.saving ? "disconnecting" : "disconnect"))}</button>
      </div>
  </dialog>`;

  const closeDisconnectDialog = () => {
    if (state.saving) return;
    state.disconnectDialogOpen = false;
    state.disconnectError = false;
    render();
    root.querySelector("[data-reset-provisioning]")?.focus();
  };

  const confirmDisconnect = async () => {
    if (state.saving) return;
    state.disconnectError = false;
    state.messageKey = "";
    state.saving = true;
    render();
    try {
      state.provisioning = await context.api.post("/provisioning-reset", {});
      state.provisioningUnavailable = false;
      state.disconnectDialogOpen = false;
      state.saving = false;
      await load();
    } catch (_error) {
      state.disconnectError = true;
      state.saving = false;
      render();
    }
  };

  const bindDisconnectDialog = () => {
    if (!state.disconnectDialogOpen) return;
    const dialog = root.querySelector("[data-disconnect-dialog]");
    if (!dialog.open) dialog.showModal();
    root.querySelector("[data-disconnect-cancel]")?.addEventListener("click", closeDisconnectDialog);
    root.querySelector("[data-disconnect-confirm]")?.addEventListener("click", confirmDisconnect);
    dialog.addEventListener("cancel", (event) => {
      event.preventDefault();
      if (!state.saving) closeDisconnectDialog();
    });
    dialog.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && !state.saving) { event.preventDefault(); closeDisconnectDialog(); }
      if (event.key === "Tab") {
        const controls = [...dialog.querySelectorAll("button:not(:disabled)")];
        if (!controls.length) { event.preventDefault(); dialog.focus(); return; }
        const first = controls[0], last = controls[controls.length - 1];
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
      }
    });
    (root.querySelector("[data-disconnect-cancel]:not(:disabled)") || dialog).focus();
  };

  const languageControl = () => `<div class="umec-language" role="group" aria-label="${escapeHtml(t("language"))}">
    <span>${escapeHtml(t("language"))}</span>
    <button type="button" data-language="ru" aria-pressed="${state.language === "ru"}" class="${state.language === "ru" ? "umec-language-active" : ""}">RU</button>
    <button type="button" data-language="en" aria-pressed="${state.language === "en"}" class="${state.language === "en" ? "umec-language-active" : ""}">EN</button>
  </div>`;

  const tabs = () => `<nav class="umec-tabs" aria-label="UMEC MQTT v3">
    ${showConnectionTab(state) ? `<button type="button" data-tab="main" class="${state.activeTab === "main" ? "umec-tab-active" : "umec-secondary"}">${escapeHtml(t("mainTab"))}</button>` : `<button type="button" data-tab="main" class="${state.activeTab === "main" ? "umec-tab-active" : "umec-secondary"}">${escapeHtml(t("devicesTab"))}</button>`}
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
    const needsWizard = isProvisioningWizardState(p, state.status);
    if (needsWizard) {
      return `
        <section class="umec-section umec-wizard-shell">
          <div class="umec-heading"><h2>UMEC MQTT v3</h2>${languageControl()}</div>${tabs()}
          ${connectionSummary(state, t)}
          <div class="umec-wizard-intro"><h3>${escapeHtml(t("wizardTitle"))}</h3><p>${escapeHtml(t("wizardIntro"))}</p></div>
        </section>
        ${provisioningPanel}
        ${statusMessage(state, t, isAdmin)}
      `;
    }
    const visible = state.modules.filter((item) => {
      const needle = state.search.trim().toLowerCase();
      if (state.filter !== "all" && item.type !== state.filter) return false;
      return !needle || [item.name, item.model, item.stableId, item.type].some((value) => String(value || "").toLowerCase().includes(needle));
    });
    return `
      <section class="umec-section">
        <div class="umec-heading"><h2>UMEC MQTT v3</h2>${languageControl()}</div>${tabs()}
        ${connectionSummary(state, t)}
        ${publicationSummary(state, t)}
      </section>
      ${provisioningPanel}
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
          <div class="umec-row umec-device-row umec-head" role="row"><span>${t("name")}</span><span>${t("model")}</span><span>${t("status")}</span><span>${t("publishDevice")}</span><span>${t("controls")}</span></div>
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
        <div class="umec-grid umec-channel-summary">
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
          <button type="button" class="umec-secondary" data-select-all ${!isAdmin || state.saving ? "disabled" : ""}>${escapeHtml(t("selectAll"))}</button>
          <button type="button" class="umec-secondary" data-clear-selection ${!isAdmin || state.saving ? "disabled" : ""}>${escapeHtml(t("clearSelection"))}</button>
        </div>
        ${!isAdmin ? `<p class="umec-readonly">${escapeHtml(t("operatorReadOnly"))}</p>` : ""}
        ${state.loadingControls ? `<p role="status">${escapeHtml(t("loading"))}</p>` : `
          <div class="umec-table umec-controls-table" role="table">
            <div class="umec-row umec-control-row umec-head" role="row"><span>${t("publish")}</span><span>${t("name")}</span><span>${t("status")}</span></div>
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
      provisioningReset.addEventListener("click", () => {
        state.disconnectError = false;
        state.disconnectDialogOpen = true;
        render();
      });
    }
    const searchInput = root.querySelector("[name=search]");
    if (searchInput) searchInput.addEventListener("input", (event) => { state.search = event.target.value; render(); });
    const filterInput = root.querySelector("[name=filter]");
    if (filterInput) filterInput.addEventListener("change", (event) => { state.filter = event.target.value; render(); });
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
    ? `<div class="umec-disconnect-action"><button type="button" class="umec-danger-secondary" data-reset-provisioning ${!isAdmin || state.saving ? "disabled" : ""} aria-busy="${state.saving ? "true" : "false"}">${escapeHtml(t(state.saving ? "disconnecting" : "disconnectPlatform"))}</button></div>`
    : "";
  if (connected) return `<section class="umec-connection-action">${reset}</section>`;
  return `<section class="umec-section ${wizard ? "umec-provisioning-wizard" : ""}"><h3>${escapeHtml(t("provisioning"))}</h3>
    ${steps}<p role="status">${escapeHtml(statusText)}</p>${activation}${form}${reset}
  </section>`;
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

function showConnectionTab(state) {
  return connectionState(state) !== "connected";
}

function connectionState(state) {
  const p = state.provisioning || {};
  if (p.errorCode || ["access_denied", "expired", "failed"].includes(p.state)) return "error";
  if (state.status && state.status.platformMqttConnected) return "connected";
  if (["discovering", "authorizing", "awaiting_user", "authorized", "exchanging", "mqtt_connecting"].includes(p.state)
      || (state.status && state.status.platformMqttStatus === "connecting")) return "connecting";
  if (["connected", "connected_manual_or_imported", "provisioned"].includes(p.state)) return "disconnected";
  return "disconnected";
}

function connectionSummary(state, t) {
  const value = connectionState(state);
  const label = t({connected: "statusConnected", connecting: "statusConnecting", disconnected: "statusDisconnected", error: "statusError"}[value]);
  const reason = value === "error" ? `<p class="umec-status-reason">${escapeHtml(t("connectionReason"))}</p>` : "";
  return `<div class="umec-connection-summary" data-connection-state="${value}"><span>${escapeHtml(t("connection"))}</span><strong>${escapeHtml(label)}</strong>${reason}</div>`;
}

function interpolate(template, values) {
  return Object.entries(values).reduce((text, [key, value]) => text.replace(`{${key}}`, String(value)), template);
}

function publicationSummary(state, t) {
  const total = Number(state.status.discoveredModuleCount ?? state.modules.length ?? 0);
  const published = Number(state.status.moduleCount ?? state.modules.filter((item) => item.published).length);
  const errorCount = state.modules.filter((item) => Array.isArray(item.errors) && item.errors.length).length;
  const staleCount = state.modules.filter((item) => Array.isArray(item.errors) && item.errors.includes("device_stale")).length;
  return `<div class="umec-publication-summary"><strong>${escapeHtml(interpolate(t("publicationSummary"), {published, total}))}</strong>${errorCount ? `<span class="umec-error">${escapeHtml(interpolate(t("publicationErrors"), {count: errorCount}))}</span>` : ""}${staleCount ? `<span>${escapeHtml(interpolate(t("publicationStale"), {count: staleCount}))}</span>` : ""}</div>`;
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

function readControlForm(root, controls) {
  let valid = true;
  const byId = new Map(controls.map((control) => [control.id, control]));
  for (const row of root.querySelectorAll("[data-control-row]")) {
    const control = byId.get(row.dataset.controlRow);
    if (!control) continue;
    const selected = row.querySelector("[data-control-selected]");
    if (selected) control.selected = selected.checked;
    control.validation = {};
    const heartbeat = row.querySelector("[data-heartbeat]");
    if (heartbeat) {
      control.heartbeatSec = heartbeat.value;
      const value = Number(heartbeat.value);
      if (heartbeat.value.trim() === "" || !Number.isInteger(value) || value < 1 || value > 86400) {
        control.validation.heartbeat = "heartbeatError";
        valid = false;
      } else {
        control.heartbeatSec = value;
      }
    }
    const threshold = row.querySelector("[data-threshold]");
    if (threshold) {
      control.threshold = threshold.value;
      const value = Number(threshold.value);
      if (threshold.value.trim() === "" || !Number.isFinite(value) || value < 0) {
        control.validation.threshold = "thresholdError";
        valid = false;
      } else {
        control.threshold = value;
      }
    }
  }
  return valid;
}

function field(label, value) {
  return `<div class="umec-field"><span>${escapeHtml(label)}</span><b>${escapeHtml(value)}</b></div>`;
}

function option(value, label, current) {
  return `<option value="${value}" ${value === current ? "selected" : ""}>${escapeHtml(label)}</option>`;
}

function deviceRow(item, t, enabled, saving) {
  return `<div class="umec-row umec-device-row" role="row">
    <span class="umec-device-name"><b>${escapeHtml(item.name)}</b><small>${escapeHtml(t(item.type) || item.type)}</small></span>
    <span>${escapeHtml(item.model)}</span>
    <span class="${Array.isArray(item.errors) && item.errors.length ? "umec-error" : ""}">${escapeHtml(Array.isArray(item.errors) && item.errors.length ? item.errors.map((code) => translatedError(code, t)).join(", ") : (item.online ? t("online") : t("offline")))}</span>
    <label class="umec-switch"><input type="checkbox" role="switch" aria-label="${escapeHtml(`${t("publishDevice")}: ${item.name}`)}" data-module-id="${escapeHtml(item.stableId)}" data-published="${item.published ? "true" : "false"}" ${item.published ? "checked" : ""} ${!enabled || saving ? "disabled" : ""}><span>${escapeHtml(t("publishDevice"))}</span></label>
    ${item.published ? `<button type="button" class="umec-secondary" data-controls-id="${escapeHtml(item.stableId)}" ${saving ? "disabled" : ""}>${escapeHtml(t("configureChannels"))}</button>` : `<span aria-hidden="true"></span>`}
  </div>`;
}

function controlRow(control, t, enabled, saving, deviceOnline) {
  const disabled = !enabled || saving;
  const policyDisabled = disabled || !control.selected;
  const errors = Array.isArray(control.errors) ? control.errors : [];
  const availability = errors.length ? errors.map((code) => translatedError(code, t)).join(", ") : (!deviceOnline ? t("offline") : (control.hasValue ? t("valueAvailable") : t("noValue")));
  const validation = control.validation || {};
  const threshold = control.kind !== "command" && control.valueType === "number" ? `<label class="umec-policy-field"><span>${escapeHtml(t("threshold"))}</span><input data-threshold type="number" min="0" step="any" value="${escapeHtml(control.threshold)}" ${policyDisabled ? "disabled" : ""} aria-invalid="${validation.threshold ? "true" : "false"}">${validation.threshold ? `<small class="umec-error" role="alert">${escapeHtml(t(validation.threshold))}</small>` : ""}</label>` : "";
  const heartbeat = control.kind !== "command" ? `<label class="umec-policy-field"><span>${escapeHtml(t("heartbeat"))}</span><input data-heartbeat type="number" min="1" max="86400" step="1" value="${escapeHtml(control.heartbeatSec)}" ${policyDisabled ? "disabled" : ""} aria-invalid="${validation.heartbeat ? "true" : "false"}">${validation.heartbeat ? `<small class="umec-error" role="alert">${escapeHtml(t(validation.heartbeat))}</small>` : ""}</label>` : "";
  return `<div class="umec-row umec-control-row" role="row" data-control-row="${escapeHtml(control.id)}">
    <label class="umec-publish-check"><span class="umec-mobile-label">${escapeHtml(t("publish"))}</span><input data-control-selected type="checkbox" ${control.selected ? "checked" : ""} ${disabled ? "disabled" : ""}></label>
    <span><b>${escapeHtml(control.name)}</b><small>${escapeHtml(t(control.kind))}</small></span>
    <span class="${errors.length ? "umec-error" : ""}">${escapeHtml(availability)}</span>
    ${threshold}
    ${heartbeat}
  </div>`;
}

function statusMessage(state, t, isAdmin) {
  const message = state.messageKey ? `<p role="${state.messageKey === "requestFailed" ? "alert" : "status"}" class="umec-message">${escapeHtml(t(state.messageKey))}</p>` : "";
  const readonly = !isAdmin && !state.selectedDevice ? `<p class="umec-readonly">${escapeHtml(t("operatorReadOnly"))}</p>` : "";
  return `${message}${readonly}`;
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
.umec-page{display:flex;flex-direction:column;gap:16px;max-width:1240px;width:100%;margin:0 auto;padding:16px;box-sizing:border-box;color:var(--text-color,var(--wb-text-color,#1f2933));font-family:var(--font-family,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif);font-size:14px;line-height:1.45;letter-spacing:0;overflow-wrap:break-word}
.umec-page *{box-sizing:border-box;letter-spacing:0}.umec-section{border:1px solid var(--border-color,var(--wb-border-color,#d7dde5));border-radius:8px;padding:16px;background:var(--card-bg,var(--wb-card-bg,#fff));min-width:0}
.umec-section h2,.umec-section h3{margin:0 0 14px;font-size:20px;line-height:1.25;font-weight:600}.umec-heading{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;margin-bottom:14px;min-width:0}.umec-heading h2{margin:10px 0 0;overflow-wrap:anywhere}
.umec-language{display:inline-flex;align-items:center;flex:none}.umec-language>span{margin-right:8px;font-size:12px;color:var(--text-muted,#667085)}
.umec-page button,.umec-button{cursor:pointer;min-height:44px;border:1px solid var(--primary-color,var(--wb-primary-color,#2768b2));border-radius:6px;background:var(--primary-color,var(--wb-primary-color,#2768b2));color:#fff;padding:9px 14px;line-height:1.25;text-decoration:none;white-space:nowrap;display:inline-flex;align-items:center;justify-content:center;font:inherit;font-weight:500}.umec-page button.umec-secondary{background:transparent;color:var(--primary-color,var(--wb-primary-color,#2768b2))}.umec-page button.umec-danger-secondary{background:transparent;border-color:var(--error-color,#b42318);color:var(--error-color,#b42318)}
.umec-page button.umec-danger{background:var(--error-color,#b42318);border-color:var(--error-color,#b42318);color:#fff}.umec-dialog{width:min(calc(100% - 32px),520px);max-height:calc(100vh - 32px);overflow:auto;border-radius:10px;padding:20px;background:var(--card-bg,var(--wb-card-bg,#fff));box-shadow:0 20px 45px rgba(0,0,0,.28)}.umec-dialog::backdrop{background:rgba(15,23,42,.56)}.umec-dialog h3{margin:0 0 12px;font-size:20px}.umec-dialog p{margin:0 0 16px}.umec-dialog-actions{display:flex;justify-content:flex-end;gap:10px;flex-wrap:wrap}
.umec-language button{min-height:36px;border-radius:0;background:transparent;color:inherit;padding:5px 10px}.umec-language button:nth-of-type(1){border-radius:6px 0 0 6px}.umec-language button:nth-of-type(2){margin-left:-1px;border-radius:0 6px 6px 0}.umec-language button.umec-language-active{position:relative;background:var(--primary-color,var(--wb-primary-color,#2768b2));color:#fff}
.umec-grid,.umec-form-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}.umec-field,.umec-form-grid label{display:flex;flex-direction:column;gap:6px;min-width:0}.umec-field span,.umec-form-grid span,.umec-mobile-label{font-size:12px;color:var(--text-muted,#667085)}.umec-field b{font-size:14px;overflow-wrap:anywhere}
.umec-tabs{display:flex;gap:8px;margin-bottom:16px;flex-wrap:wrap}.umec-tabs .umec-tab-active{font-weight:600}.umec-wizard-intro,.umec-help-panel{max-width:78ch}.umec-wizard-intro p,.umec-help-panel p{line-height:1.55}.umec-wizard-steps{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:0 0 14px;padding:0;list-style:none}.umec-wizard-steps li{border:1px solid var(--border-color,#d7dde5);border-radius:8px;padding:10px;background:var(--input-bg,#fff)}.umec-wizard-form{display:flex;flex-direction:column;align-items:flex-start;gap:12px;max-width:760px}.umec-wizard-form label{display:flex;flex-direction:column;gap:6px;width:100%;min-width:0}.umec-wizard-form small{color:var(--text-muted,#667085)}.umec-activation-code{display:inline-flex;align-items:center;gap:10px;margin:8px 12px 8px 0}.umec-activation-code b{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:24px}.umec-help-panel h3{margin-top:20px}.umec-help-panel aside{margin-top:20px;padding:12px;border-left:4px solid #b45309;background:#fffbeb;color:#713f12}
.umec-connection-summary{display:grid;grid-template-columns:auto 1fr;align-items:baseline;gap:6px 12px;margin-bottom:8px}.umec-connection-summary>span{color:var(--text-muted,#667085)}.umec-connection-summary strong{font-size:18px}.umec-status-reason{grid-column:1/-1;margin:0;color:var(--error-color,#b42318)}.umec-publication-summary{display:flex;gap:8px 18px;flex-wrap:wrap;align-items:center}.umec-publication-summary strong{font-size:16px}.umec-connection-action{display:flex;justify-content:flex-end}.umec-disconnect-action{padding:0 2px}
.umec-page input,.umec-page select{min-height:44px;max-width:100%;border:1px solid var(--border-color,#cbd5e1);border-radius:6px;padding:8px 10px;background:var(--input-bg,#fff);color:inherit;font:inherit}.umec-page button:disabled,.umec-page input:disabled{cursor:not-allowed;opacity:.55}.umec-page button:focus-visible,.umec-page input:focus-visible,.umec-page select:focus-visible,.umec-button:focus-visible{outline:3px solid var(--focus-color,var(--primary-color,#2768b2));outline-offset:2px}.umec-toolbar{display:flex;gap:10px;margin-bottom:12px;flex-wrap:wrap}.umec-toolbar input{flex:1 1 220px}.umec-control-toolbar button{flex:none}
.umec-table{display:flex;flex-direction:column;border-top:1px solid var(--border-color,#d7dde5);min-width:0}.umec-row{display:grid;gap:12px;align-items:center;padding:12px 0;border-bottom:1px solid var(--border-color,#d7dde5);min-width:0}.umec-device-row{grid-template-columns:minmax(150px,1.35fr) minmax(100px,.8fr) minmax(100px,.8fr) minmax(145px,.85fr) minmax(160px,auto)}.umec-control-row{grid-template-columns:minmax(90px,.4fr) minmax(150px,1.2fr) minmax(130px,1fr) minmax(120px,.8fr) minmax(160px,1fr)}.umec-row>span{min-width:0;overflow-wrap:anywhere}.umec-head{font-weight:600;color:var(--text-muted,#667085)}.umec-device-name small,.umec-control-row small{display:block;margin-top:3px;color:var(--text-muted,#667085)}.umec-policy-field{display:flex;flex-direction:column;gap:5px;min-width:0}.umec-policy-field>span{font-size:12px;color:var(--text-muted,#667085)}.umec-policy-field input{width:100%}.umec-policy-field small{overflow-wrap:anywhere}
.umec-switch{display:flex;align-items:center;gap:9px;min-height:44px;cursor:pointer}.umec-switch input{appearance:none;width:42px;height:24px;min-height:24px;flex:none;border:1px solid var(--border-color,#98a2b3);border-radius:999px;background:#98a2b3;padding:2px;transition:background-color .15s}.umec-switch input:before{content:"";display:block;width:18px;height:18px;border-radius:50%;background:#fff;transition:transform .15s}.umec-switch input:checked{background:var(--primary-color,#2768b2);border-color:var(--primary-color,#2768b2)}.umec-switch input:checked:before{transform:translateX(18px)}.umec-switch input:disabled{cursor:not-allowed}.umec-publish-check{display:flex;align-items:center;gap:8px}.umec-publish-check input{width:22px;min-height:22px}.umec-error{color:var(--error-color,#b42318)}.umec-mobile-label{display:none}.umec-actions{display:flex;justify-content:flex-end;margin-top:14px}.umec-message,.umec-readonly,.umec-empty{margin:0;padding:8px 0}.umec-message{padding:8px 16px}.umec-readonly{color:var(--text-muted,#667085)}
.umec-visually-hidden{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
@media(max-width:900px){.umec-device-row{grid-template-columns:minmax(150px,1.2fr) minmax(100px,.8fr) minmax(130px,.8fr)}.umec-device-row>*:nth-child(4){grid-column:1/2}.umec-device-row>*:nth-child(5){grid-column:2/4;justify-self:start}.umec-head.umec-device-row{display:none}.umec-control-row{grid-template-columns:1fr 1fr}.umec-control-row>*:nth-child(n){grid-column:auto}.umec-head.umec-control-row{display:none}.umec-mobile-label{display:block}}
@media(max-width:760px){.umec-wizard-steps{grid-template-columns:1fr}.umec-device-row,.umec-control-row{grid-template-columns:1fr}.umec-device-row>*:nth-child(n),.umec-control-row>*:nth-child(n){grid-column:1}.umec-head{display:none}.umec-page{padding:8px}.umec-section{padding:12px}.umec-heading{align-items:flex-start}.umec-language>span{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}.umec-control-toolbar button{flex:1 1 auto}.umec-device-row>button{width:100%;white-space:normal;text-align:center}.umec-connection-action{justify-content:stretch}.umec-disconnect-action,.umec-disconnect-action button{width:100%}}
@media(max-width:520px){.umec-heading{flex-direction:column-reverse}.umec-heading>div{max-width:100%}.umec-toolbar>*{width:100%}.umec-actions button{width:100%}.umec-tabs button{flex:1 1 100%;white-space:normal}.umec-publication-summary{flex-direction:column;align-items:flex-start}}
`;

export default UmecPage;
