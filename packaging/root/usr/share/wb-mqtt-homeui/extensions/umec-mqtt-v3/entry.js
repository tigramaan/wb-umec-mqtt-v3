import {createTranslator} from "./messages.js";
import {styles} from "./styles.js";
import {
  STEP_KEYS,
  activationHref,
  canonicalAssetUrl,
  deriveUiState,
  interpolate,
  platformOriginValue,
  pollDelay,
  progressState,
  provisioningStatusKey,
  shouldPoll
} from "./ui-state.js";

const elementType = Symbol.for("react.element");
const initialized = new WeakSet();

function UmecPage(context) {
  let mountedNode = null;
  let dispose = null;
  return {
    $$typeof: elementType,
    type: "div",
    key: null,
    ref: (node) => {
      if (!node) {
        if (dispose) dispose();
        if (mountedNode) initialized.delete(mountedNode);
        mountedNode = null;
        dispose = null;
        return;
      }
      if (node && !initialized.has(node)) {
        initialized.add(node);
        mountedNode = node;
        dispose = mount(node, context);
      }
    },
    props: {className: "umec-extension-root"},
    _owner: null
  };
}

function mount(root, context) {
  let disposed = false;
  const isAdmin = context.contractVersion === 1 && context.role === "admin";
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
    language: "ru",
    provisioning: null,
    provisioningUnavailable: false,
    assetUrl: null,
    disconnectDialogOpen: false,
    disconnectError: false,
    activeView: "devices",
    provisioningPollTimer: null
  };
  const t = (key) => createTranslator(state.language)(key);

  root.innerHTML = `<style>${styles}</style><main class="umec-page"><p role="status">${escapeHtml(t("loading"))}</p></main>`;

  const rememberAssetUrl = (payload) => {
    const next = canonicalAssetUrl(payload, state.config);
    if (next) state.assetUrl = next;
  };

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
      rememberAssetUrl(state.provisioning);
    } catch (_error) {
      state.provisioning = null;
      state.provisioningUnavailable = true;
    }
    render();
  };

  const toggleModule = async (id, desired) => {
    if (!isAdmin || state.saving) return;
    const previous = state.modules.map((item) => ({...item}));
    state.modules = state.modules.map((item) => item.stableId === id ? {...item, published: desired} : item);
    state.saving = true;
    state.messageKey = "";
    render();
    try {
      const response = await context.api.put("/modules", {overrides: {[id]: desired}});
      state.modules = Array.isArray(response.modules) ? response.modules : state.modules;
      state.messageKey = "saved";
    } catch (_error) {
      state.modules = previous;
      state.messageKey = "requestFailed";
    } finally {
      state.saving = false;
      render();
    }
  };

  const openControls = async (deviceId) => {
    state.loadingControls = true;
    state.selectedDevice = state.modules.find((item) => item.stableId === deviceId)
      || {stableId: deviceId, name: deviceId};
    state.controls = [];
    state.controlsLoadError = false;
    state.controlSearch = "";
    state.messageKey = "";
    render();
    try {
      const response = await context.api.post("/controls/query", {deviceId});
      state.selectedDevice = {...state.selectedDevice, ...(response.device || {})};
      state.controls = Array.isArray(response.controls)
        ? response.controls.map((item) => ({...item}))
        : [];
    } catch (_error) {
      state.controlsLoadError = true;
      state.messageKey = "requestFailed";
    } finally {
      state.loadingControls = false;
      render();
    }
  };

  const saveControls = async () => {
    if (!isAdmin || !state.selectedDevice || state.saving) return;
    if (!readControlForm(root, state.controls, true)) {
      render();
      return;
    }
    state.saving = true;
    state.messageKey = "";
    render();
    try {
      const controls = state.controls.map((control) => {
        const payload = {id: control.id, selected: Boolean(control.selected)};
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
      state.selectedDevice = {...state.selectedDevice, ...(response.device || {})};
      state.controls = Array.isArray(response.controls)
        ? response.controls.map((item) => ({...item}))
        : state.controls;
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
    return state.controls.filter((control) => !needle || [
      control.name,
      control.stableId,
      control.type,
      control.kind,
      control.code
    ].some((value) => String(value || "").toLowerCase().includes(needle)));
  };

  const clearProvisioningPoll = () => {
    if (!state.provisioningPollTimer) return;
    clearTimeout(state.provisioningPollTimer);
    state.provisioningPollTimer = null;
  };

  const refreshProvisioning = async () => {
    try {
      const [status, provisioning, modules] = await Promise.all([
        context.api.get("/status"),
        context.api.get("/provisioning-status"),
        context.api.get("/modules")
      ]);
      if (disposed) return;
      state.status = status;
      state.provisioning = provisioning;
      state.modules = Array.isArray(modules.modules) ? modules.modules : state.modules;
      state.provisioningUnavailable = false;
      rememberAssetUrl(provisioning);
    } catch (_error) {
      if (disposed) return;
      state.provisioningUnavailable = true;
    }
    render();
  };

  const scheduleProvisioningPoll = () => {
    clearProvisioningPoll();
    if (disposed) return;
    const flow = deriveUiState(state);
    if (!shouldPoll(flow)) return;
    state.provisioningPollTimer = setTimeout(refreshProvisioning, pollDelay(state.provisioning));
  };

  const startProvisioning = async (origin) => {
    if (!isAdmin || state.saving) return;
    state.saving = true;
    state.messageKey = "";
    render();
    try {
      state.provisioning = await context.api.post("/provisioning-start", {origin});
      state.provisioningUnavailable = false;
    } catch (_error) {
      state.messageKey = "requestFailed";
    } finally {
      state.saving = false;
      render();
    }
  };

  const cancelProvisioning = async () => {
    if (!isAdmin || state.saving) return;
    state.saving = true;
    state.messageKey = "";
    render();
    try {
      state.provisioning = await context.api.post("/provisioning-reset", {});
      state.provisioningUnavailable = false;
    } catch (_error) {
      state.messageKey = "requestFailed";
    } finally {
      state.saving = false;
      render();
    }
  };

  const bulkSelect = (selected) => {
    if (!isAdmin) return;
    readControlForm(root, state.controls, false);
    const visibleIds = new Set(visibleControls().map((control) => control.id));
    state.controls.forEach((control) => {
      if (visibleIds.has(control.id)) control.selected = selected;
    });
    render();
  };

  const render = () => {
    if (disposed) return;
    if (!state.status || !state.config) return;
    const page = root.querySelector(".umec-page");
    if (state.selectedDevice) page.innerHTML = renderControlView();
    else {
      const flow = deriveUiState(state);
      const operational = flow.phase === "connected" || flow.phase === "offline";
      page.innerHTML = operational
        ? (state.activeView === "help" ? renderHelpView() : renderConnectedView(flow))
        : renderOnboardingView(flow);
    }
    if (state.disconnectDialogOpen) page.insertAdjacentHTML("beforeend", disconnectDialog());
    bindCommonHandlers();
    if (state.selectedDevice) bindControlHandlers();
    else bindMainHandlers();
    bindDisconnectDialog();
    scheduleProvisioningPoll();
  };

  const languageControl = () => `<div class="umec-language" role="group" aria-label="${escapeHtml(t("language"))}">
    <span class="umec-visually-hidden">${escapeHtml(t("language"))}</span>
    <button type="button" data-language="ru" aria-pressed="${state.language === "ru"}" class="${state.language === "ru" ? "umec-language-active" : ""}">RU</button>
    <button type="button" data-language="en" aria-pressed="${state.language === "en"}" class="${state.language === "en" ? "umec-language-active" : ""}">EN</button>
  </div>`;

  const header = (subtitle = "") => `<div class="umec-heading">
    <div class="umec-heading-copy"><h2>UMEC MQTT v3</h2>${subtitle ? `<p>${escapeHtml(subtitle)}</p>` : ""}</div>
    ${languageControl()}
  </div>`;

  const tabs = () => `<nav class="umec-tabs" aria-label="UMEC MQTT v3">
    <button type="button" data-view="devices" class="${state.activeView === "devices" ? "umec-tab-active" : "umec-secondary"}">${escapeHtml(t("devices"))}</button>
    <button type="button" data-view="help" class="${state.activeView === "help" ? "umec-tab-active" : "umec-secondary"}">${escapeHtml(t("help"))}</button>
  </nav>`;

  const renderOnboardingView = (flow) => `<section class="umec-section" data-view="onboarding" data-flow-phase="${flow.phase}">
    ${header(t("connection"))}
    ${connectionSummary(flow, t)}
    <div class="umec-onboarding">
      ${progress(flow)}
      ${onboardingContent(flow)}
      ${statusMessage(state, t, isAdmin)}
    </div>
  </section>`;

  const onboardingContent = (flow) => {
    const status = `<p class="umec-onboarding-status" role="status" aria-live="polite">${escapeHtml(t(provisioningStatusKey(flow)))}</p>`;
    if (state.provisioningUnavailable) {
      return `${status}<p class="umec-error" role="alert">${escapeHtml(t("requestFailed"))}</p>`;
    }
    if (flow.phase === "unconfigured" || flow.phase === "error") {
      const label = flow.phase === "error" ? "retryConnection" : "connectDevice";
      return `${status}${flow.phase === "error" ? `<p class="umec-error">${escapeHtml(t("connectionErrorReason"))}</p>` : ""}
        <form id="umec-provisioning-form" class="umec-form">
          <label><span>${escapeHtml(t("platformAddress"))}</span>
            <input name="origin" type="url" required autocomplete="url" value="${escapeHtml(platformOriginValue(state.config))}" placeholder="https://iot.umec.space">
            <small>${escapeHtml(t("platformAddressHint"))}</small>
          </label>
          <button type="submit" data-connect-action ${!isAdmin || state.saving ? "disabled" : ""} aria-busy="${state.saving ? "true" : "false"}">${escapeHtml(t(label))}</button>
        </form>`;
    }
    if (flow.phase === "awaiting_approval") {
      const href = activationHref(state.provisioning);
      return `${status}<div class="umec-activation">
        <div class="umec-activation-code"><span>${escapeHtml(t("activationCode"))}</span><b>${escapeHtml(state.provisioning?.userCode || "")}</b></div>
        <p>${escapeHtml(t("activationHint"))}</p>
        <div class="umec-action-row">
          ${href ? `<a class="umec-button" data-activation-link target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer" href="${escapeHtml(href)}">${escapeHtml(t("openActivation"))}</a>` : ""}
          ${isAdmin ? `<button type="button" class="umec-secondary" data-cancel-provisioning ${state.saving ? "disabled" : ""}>${escapeHtml(t("cancelConnection"))}</button>` : ""}
        </div>
      </div>`;
    }
    return `${status}${isAdmin ? `<button type="button" class="umec-secondary" data-cancel-provisioning ${state.saving ? "disabled" : ""}>${escapeHtml(t("cancelConnection"))}</button>` : ""}`;
  };

  const progress = (flow) => `<ol class="umec-progress" aria-label="${escapeHtml(t("connection"))}">
    ${STEP_KEYS.map((key, index) => {
      const step = progressState(flow, index);
      const label = t({complete: "stageComplete", current: "stageCurrent", pending: "stagePending"}[step]);
      return `<li data-step-state="${step}" ${step === "current" ? 'aria-current="step"' : ""}><span class="umec-step-index">${index + 1}</span><span>${escapeHtml(t(key))}<small>${escapeHtml(label)}</small></span></li>`;
    }).join("")}
  </ol>`;

  const renderConnectedView = (flow) => {
    const visible = state.modules.filter((item) => {
      const needle = state.search.trim().toLowerCase();
      if (state.filter !== "all" && item.type !== state.filter) return false;
      return !needle || [item.name, item.model, item.stableId, item.type]
        .some((value) => String(value || "").toLowerCase().includes(needle));
    });
    return `<section class="umec-section" data-view="devices">
        ${header(t("connectedTitle"))}${tabs()}
        ${connectionSummary(flow, t)}
        ${flow.phase === "offline" ? `<p class="umec-error">${escapeHtml(t("connectionOfflineReason"))}</p>` : ""}
        ${publicationSummary(state, t)}
        <div class="umec-completion-actions">
          ${state.assetUrl ? `<a class="umec-button" data-asset-link target="_blank" rel="noopener noreferrer" href="${escapeHtml(state.assetUrl)}">${escapeHtml(t("openOnPlatform"))}</a>` : "<span></span>"}
          ${isAdmin ? `<button type="button" class="umec-danger-secondary" data-reset-provisioning ${state.saving ? "disabled" : ""} aria-busy="${state.saving ? "true" : "false"}">${escapeHtml(t("disconnectFromPlatform"))}</button>` : ""}
        </div>
      </section>
      <section class="umec-section">
        <div class="umec-toolbar">
          <label class="umec-visually-hidden" for="umec-device-search">${escapeHtml(t("searchDevices"))}</label>
          <input id="umec-device-search" name="search" placeholder="${escapeHtml(t("searchDevices"))}" value="${escapeHtml(state.search)}">
          <label class="umec-visually-hidden" for="umec-device-filter">${escapeHtml(t("filter"))}</label>
          <select id="umec-device-filter" name="filter">
            ${option("all", t("all"), state.filter)}
            ${option("physical", t("physical"), state.filter)}
            ${option("service", t("services"), state.filter)}
            ${option("other", t("other"), state.filter)}
          </select>
        </div>
        <div class="umec-table" role="table">
          <div class="umec-row umec-device-row umec-head" role="row"><span>${escapeHtml(t("name"))}</span><span>${escapeHtml(t("model"))}</span><span>${escapeHtml(t("statusConnected"))}</span><span>${escapeHtml(t("publish"))}</span><span>${escapeHtml(t("channelCount"))}</span></div>
          ${visible.map((item) => deviceRow(item, t, isAdmin, state.saving)).join("")}
        </div>
        ${statusMessage(state, t, isAdmin)}
      </section>`;
  };

  const renderHelpView = () => `<section class="umec-section" data-view="help">
    ${header()}${tabs()}
    <div class="umec-help">
      <h3>${escapeHtml(t("helpTitle"))}</h3>
      <section><h3>${escapeHtml(t("helpConnectionTitle"))}</h3><p>${escapeHtml(t("helpConnection"))}</p></section>
      <section><h3>${escapeHtml(t("helpPublishingTitle"))}</h3><p>${escapeHtml(t("helpPublishing"))}</p></section>
      <section><h3>${escapeHtml(t("helpDisconnectTitle"))}</h3><p>${escapeHtml(t("helpDisconnect"))}</p></section>
    </div>
  </section>`;

  const renderControlView = () => {
    const controls = visibleControls();
    const deviceId = state.selectedDevice.stableId || state.selectedDevice.id;
    const errors = Array.isArray(state.selectedDevice.errors) ? state.selectedDevice.errors : [];
    const empty = state.controlsLoadError
      ? t("controlLoadFailed")
      : (state.controls.length === 0 ? t("noDeviceChannels") : t("noChannels"));
    return `<section class="umec-section" data-view="controls">
        <div class="umec-channel-heading"><div class="umec-channel-title"><button type="button" class="umec-secondary" data-back>${escapeHtml(t("backToDevices"))}</button><h2>${escapeHtml(t("controlsFor"))}: ${escapeHtml(state.selectedDevice.name || deviceId)}</h2></div>${languageControl()}</div>
        <div class="umec-grid">
          ${field(t("model"), state.selectedDevice.model || "")}
          ${field(t("statusConnected"), state.selectedDevice.online ? t("online") : t("offline"))}
          ${field(t("deviceError"), errors.length ? errors.map((code) => translatedError(code, t)).join(", ") : t("noDeviceError"))}
          ${field(t("channelCount"), state.controls.length)}
        </div>
      </section>
      <section class="umec-section">
        <div class="umec-toolbar">
          <label class="umec-visually-hidden" for="umec-control-search">${escapeHtml(t("searchChannels"))}</label>
          <input id="umec-control-search" name="controlSearch" placeholder="${escapeHtml(t("searchChannels"))}" value="${escapeHtml(state.controlSearch)}">
          <button type="button" class="umec-secondary" data-select-all ${!isAdmin || state.saving ? "disabled" : ""}>${escapeHtml(t("selectAll"))}</button>
          <button type="button" class="umec-secondary" data-clear-selection ${!isAdmin || state.saving ? "disabled" : ""}>${escapeHtml(t("clearSelection"))}</button>
        </div>
        ${!isAdmin ? `<p class="umec-readonly">${escapeHtml(t("operatorReadOnly"))}</p>` : ""}
        ${state.loadingControls ? `<p role="status">${escapeHtml(t("loading"))}</p>` : `<div class="umec-table" role="table">
          <div class="umec-row umec-control-row umec-head" role="row"><span>${escapeHtml(t("publish"))}</span><span>${escapeHtml(t("name"))}</span><span>${escapeHtml(t("statusConnected"))}</span><span>${escapeHtml(t("threshold"))}</span><span>${escapeHtml(t("heartbeat"))}</span></div>
          ${controls.map((control) => controlRow(control, t, isAdmin, state.saving, Boolean(state.selectedDevice.online))).join("")}
        </div>
        ${controls.length ? "" : `<p class="umec-empty" role="status">${escapeHtml(empty)}</p>`}
        <div class="umec-actions"><button type="button" data-save-controls ${!isAdmin || state.saving ? "disabled" : ""} aria-busy="${state.saving ? "true" : "false"}">${escapeHtml(t(state.saving ? "loading" : "save"))}</button></div>`}
        ${statusMessage(state, t, isAdmin)}
      </section>`;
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
      state.assetUrl = null;
      await load();
    } catch (_error) {
      state.disconnectError = true;
      state.saving = false;
      render();
    }
  };

  const bindCommonHandlers = () => {
    for (const button of root.querySelectorAll("[data-language]")) {
      button.addEventListener("click", () => {
        if (state.selectedDevice) readControlForm(root, state.controls, false);
        state.language = button.dataset.language;
        render();
      });
    }
    for (const button of root.querySelectorAll("[data-view]")) {
      if (button.tagName !== "BUTTON") continue;
      button.addEventListener("click", () => {
        state.activeView = button.dataset.view;
        render();
      });
    }
  };

  const bindMainHandlers = () => {
    const form = root.querySelector("#umec-provisioning-form");
    if (form) form.addEventListener("submit", (event) => {
      event.preventDefault();
      startProvisioning(form.elements.origin.value);
    });
    root.querySelector("[data-cancel-provisioning]")?.addEventListener("click", cancelProvisioning);
    root.querySelector("[data-reset-provisioning]")?.addEventListener("click", () => {
      state.disconnectError = false;
      state.disconnectDialogOpen = true;
      render();
    });
    root.querySelector("[name=search]")?.addEventListener("input", (event) => {
      state.search = event.target.value;
      render();
    });
    root.querySelector("[name=filter]")?.addEventListener("change", (event) => {
      state.filter = event.target.value;
      render();
    });
    for (const input of root.querySelectorAll("[data-module-id]")) {
      input.addEventListener("change", () => toggleModule(input.dataset.moduleId, input.checked));
    }
    for (const button of root.querySelectorAll("[data-controls-id]")) {
      button.addEventListener("click", () => openControls(button.dataset.controlsId));
    }
  };

  const bindControlHandlers = () => {
    root.querySelector("[data-back]")?.addEventListener("click", () => {
      state.selectedDevice = null;
      state.controls = [];
      state.messageKey = "";
      render();
    });
    root.querySelector("[name=controlSearch]")?.addEventListener("input", (event) => {
      readControlForm(root, state.controls, false);
      state.controlSearch = event.target.value;
      render();
    });
    root.querySelector("[data-save-controls]")?.addEventListener("click", saveControls);
    root.querySelector("[data-select-all]")?.addEventListener("click", () => bulkSelect(true));
    root.querySelector("[data-clear-selection]")?.addEventListener("click", () => bulkSelect(false));
    for (const checkbox of root.querySelectorAll("[data-control-selected]")) {
      checkbox.addEventListener("change", () => {
        readControlForm(root, state.controls, false);
        render();
      });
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
      if (event.key === "Escape" && !state.saving) {
        event.preventDefault();
        closeDisconnectDialog();
      }
      if (event.key !== "Tab") return;
      const controls = [...dialog.querySelectorAll("button:not(:disabled)")];
      if (!controls.length) {
        event.preventDefault();
        dialog.focus();
        return;
      }
      const first = controls[0];
      const last = controls[controls.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    });
    (root.querySelector("[data-disconnect-cancel]:not(:disabled)") || dialog).focus();
  };

  load().catch((_error) => {
    if (disposed) return;
    root.querySelector(".umec-page").innerHTML = `<p role="alert">${escapeHtml(t("requestFailed"))}</p>`;
  });
  return () => {
    disposed = true;
    clearProvisioningPoll();
  };
}

function connectionSummary(flow, t) {
  const key = {
    connected: "statusConnected",
    connecting: "statusConnecting",
    offline: "statusOffline",
    error: "statusError",
    unconfigured: "statusUnconfigured"
  }[flow.connection];
  return `<div class="umec-connection-summary" data-connection-state="${flow.connection}"><span>${escapeHtml(t("connection"))}</span><strong>${escapeHtml(t(key))}</strong></div>`;
}

function publicationSummary(state, t) {
  const total = Number(state.status?.discoveredModuleCount ?? state.modules.length ?? 0);
  const published = Number(state.status?.moduleCount ?? state.modules.filter((item) => item.published).length);
  const errorCount = state.modules.filter((item) => Array.isArray(item.errors) && item.errors.length).length;
  const staleCount = state.modules.filter((item) => Array.isArray(item.errors) && item.errors.includes("device_stale")).length;
  return `<div class="umec-publication-summary"><strong>${escapeHtml(interpolate(t("publicationSummary"), {published, total}))}</strong>${errorCount ? `<span class="umec-error">${escapeHtml(interpolate(t("publicationErrors"), {count: errorCount}))}</span>` : ""}${staleCount ? `<span>${escapeHtml(interpolate(t("publicationStale"), {count: staleCount}))}</span>` : ""}</div>`;
}

function deviceRow(item, t, enabled, saving) {
  const errors = Array.isArray(item.errors) ? item.errors : [];
  const status = errors.length
    ? errors.map((code) => translatedError(code, t)).join(", ")
    : (item.online ? t("online") : t("offline"));
  const type = {physical: "physical", service: "services", other: "other"}[item.type] || "other";
  return `<div class="umec-row umec-device-row" role="row">
    <span class="umec-device-name"><b>${escapeHtml(item.name)}</b><small>${escapeHtml(t(type))}</small></span>
    <span>${escapeHtml(item.model)}</span>
    <span class="${errors.length ? "umec-error" : ""}">${escapeHtml(status)}</span>
    <label class="umec-switch"><input data-module-id="${escapeHtml(item.stableId)}" type="checkbox" role="switch" ${item.published ? "checked" : ""} ${!enabled || saving ? "disabled" : ""} aria-label="${escapeHtml(`${t("publish")}: ${item.name}`)}"><span>${escapeHtml(t("publish"))}</span></label>
    ${item.published ? `<button type="button" class="umec-secondary" data-controls-id="${escapeHtml(item.stableId)}">${escapeHtml(t("configureChannels"))}</button>` : "<span></span>"}
  </div>`;
}

function controlRow(control, t, enabled, saving, deviceOnline) {
  const validation = control.validation || {};
  const disabled = !enabled || saving;
  const policyDisabled = disabled || !control.selected;
  const errors = Array.isArray(control.errors) ? control.errors : [];
  const availability = errors.length
    ? errors.map((code) => translatedError(code, t)).join(", ")
    : (!deviceOnline ? t("offline") : (control.hasValue ? t("currentValueAvailable") : t("noCurrentValue")));
  const threshold = control.kind !== "command" && control.valueType === "number"
    ? `<label class="umec-policy-field"><span>${escapeHtml(t("threshold"))}</span><input data-threshold type="number" min="0" step="any" value="${escapeHtml(control.threshold)}" ${policyDisabled ? "disabled" : ""} aria-invalid="${validation.threshold ? "true" : "false"}">${validation.threshold ? `<small class="umec-error" role="alert">${escapeHtml(t(validation.threshold))}</small>` : ""}</label>`
    : "<span></span>";
  const heartbeat = control.kind !== "command"
    ? `<label class="umec-policy-field"><span>${escapeHtml(t("heartbeat"))}</span><input data-heartbeat type="number" min="1" max="86400" step="1" value="${escapeHtml(control.heartbeatSec)}" ${policyDisabled ? "disabled" : ""} aria-invalid="${validation.heartbeat ? "true" : "false"}">${validation.heartbeat ? `<small class="umec-error" role="alert">${escapeHtml(t(validation.heartbeat))}</small>` : ""}</label>`
    : "<span></span>";
  return `<div class="umec-row umec-control-row" role="row" data-control-row="${escapeHtml(control.id)}">
    <label class="umec-publish-check"><span class="umec-mobile-label">${escapeHtml(t("publish"))}</span><input data-control-selected type="checkbox" ${control.selected ? "checked" : ""} ${disabled ? "disabled" : ""}></label>
    <span><b>${escapeHtml(control.name)}</b><small>${escapeHtml(t(control.kind))}</small></span>
    <span class="${errors.length ? "umec-error" : ""}">${escapeHtml(availability)}</span>
    ${threshold}${heartbeat}
  </div>`;
}

function readControlForm(root, controls, validate) {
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
      if (heartbeat.value.trim() !== "" && Number.isInteger(value) && value >= 1 && value <= 86400) {
        control.heartbeatSec = value;
      } else if (validate) {
        control.validation.heartbeat = "heartbeatError";
        valid = false;
      }
    }
    const threshold = row.querySelector("[data-threshold]");
    if (threshold) {
      control.threshold = threshold.value;
      const value = Number(threshold.value);
      if (threshold.value.trim() !== "" && Number.isFinite(value) && value >= 0) {
        control.threshold = value;
      } else if (validate) {
        control.validation.threshold = "thresholdError";
        valid = false;
      }
    }
  }
  return valid;
}

function statusMessage(state, t, isAdmin) {
  const message = state.messageKey
    ? `<p role="${state.messageKey === "requestFailed" ? "alert" : "status"}" class="umec-message">${escapeHtml(t(state.messageKey))}</p>`
    : "";
  const readonly = !isAdmin && !state.selectedDevice
    ? `<p class="umec-readonly">${escapeHtml(t("operatorReadOnly"))}</p>`
    : "";
  return `${message}${readonly}`;
}

function translatedError(code, t) {
  const key = {
    sensor_disconnected: "sensorDisconnected",
    sensor_stale: "sensorStale",
    control_write_failure: "writeFailure",
    device_failure: "deviceFailure",
    device_stale: "deviceStale",
    device_write_failure: "writeFailure"
  }[code];
  return t(key || "error");
}

function field(label, value) {
  return `<div class="umec-field"><span>${escapeHtml(label)}</span><b>${escapeHtml(value)}</b></div>`;
}

function option(value, label, current) {
  return `<option value="${escapeHtml(value)}" ${value === current ? "selected" : ""}>${escapeHtml(label)}</option>`;
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  }[char]));
}

export {mount};
export default UmecPage;
