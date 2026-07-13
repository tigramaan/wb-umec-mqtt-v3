const messages = {
  en: {
    access: "Through WirenBoard WebUI",
    all: "All",
    configured: "configured",
    connection: "Connection",
    deviceId: "Device",
    filter: "Filter",
    host: "Host",
    loading: "Loading",
    language: "Language",
    login: "Login",
    model: "Model",
    mqtt: "MQTT",
    name: "Name",
    no: "no",
    other: "Other",
    password: "Password",
    passwordHint: "leave blank to keep current",
    physical: "Physical",
    port: "Port",
    published: "Published",
    save: "Save",
    saved: "Saved",
    search: "Search",
    services: "Services",
    stableId: "Stable ID",
    status: "Status",
    tenant: "Tenant",
    tls: "TLS",
    type: "Type",
    yes: "yes"
  },
  ru: {
    access: "Через WirenBoard WebUI",
    all: "Все",
    configured: "задан",
    connection: "Подключение",
    deviceId: "Устройство",
    filter: "Фильтр",
    host: "Хост",
    loading: "Загрузка",
    language: "Язык",
    login: "Логин",
    model: "Модель",
    mqtt: "MQTT",
    name: "Имя",
    no: "нет",
    other: "Другое",
    password: "Пароль",
    passwordHint: "оставьте пустым, чтобы сохранить текущий",
    physical: "Физические",
    port: "Порт",
    published: "Публикуется",
    save: "Сохранить",
    saved: "Сохранено",
    search: "Поиск",
    services: "Сервисы",
    stableId: "Стабильный ID",
    status: "Статус",
    tenant: "Тенант",
    tls: "TLS",
    type: "Тип",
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
  const state = { status: null, config: null, modules: [], filter: "all", search: "", saving: false, message: "", messageKey: "", language: initialLanguage };
  const t = (key) => messages[state.language][key] || messages.en[key] || key;

  root.innerHTML = `<style>${styles}</style><div class="umec-page"><p>${escapeHtml(t("loading"))}</p></div>`;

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
      username: "",
      password: ""
    };
    render();
  };

  const saveConfig = async (event) => {
    event.preventDefault();
    if (!context.isAdmin) return;
    state.saving = true;
    state.message = "";
    state.messageKey = "";
    readForm(root, state.form);
    render();
    try {
      const credentials = {};
      if (state.form.username) credentials.platform = { username: state.form.username };
      if (state.form.password) credentials.platform = { ...(credentials.platform || {}), password: state.form.password };
      await context.api.put("/config", {
        config: {
          platform: {
            host: state.form.platformHost,
            port: Number(state.form.platformPort),
            tenant: state.form.tenant,
            device_id: state.form.deviceId,
            tls: Boolean(state.form.tls)
          }
        },
        credentials
      });
      state.messageKey = "saved";
      await load();
    } catch (error) {
      state.message = error.message;
    } finally {
      state.saving = false;
      render();
    }
  };

  const toggleModule = async (id, published) => {
    if (!context.isAdmin) return;
    state.saving = true;
    state.message = "";
    state.messageKey = "";
    render();
    try {
      const response = await context.api.put("/modules", { overrides: { [id]: !published } });
      state.modules = Array.isArray(response.modules) ? response.modules : state.modules;
      state.messageKey = "saved";
    } catch (error) {
      state.message = error.message;
    } finally {
      state.saving = false;
      render();
    }
  };

  const render = () => {
    if (!state.status || !state.config) return;
    const visible = state.modules.filter((item) => {
      const needle = state.search.trim().toLowerCase();
      if (state.filter !== "all" && item.type !== state.filter) return false;
      return !needle || [item.name, item.model, item.stableId, item.type].some((value) => String(value || "").toLowerCase().includes(needle));
    });
    root.querySelector(".umec-page").innerHTML = `
      <section class="umec-section">
        <div class="umec-heading">
          <h2>UMEC MQTT v3</h2>
          <div class="umec-language" role="group" aria-label="${escapeHtml(t("language"))}">
            <span>${escapeHtml(t("language"))}</span>
            <button type="button" data-language="ru" aria-pressed="${state.language === "ru"}" class="${state.language === "ru" ? "umec-language-active" : ""}">RU</button>
            <button type="button" data-language="en" aria-pressed="${state.language === "en"}" class="${state.language === "en" ? "umec-language-active" : ""}">EN</button>
          </div>
        </div>
        <div class="umec-grid">
          ${field(t("access"), t("access"))}
          ${field(t("mqtt"), `${state.status.localMqttStatus || ""} / ${state.status.platformMqttStatus || ""}`)}
          ${field(t("tenant"), state.config.platform.tenant)}
          ${field(t("deviceId"), state.config.platform.device_id)}
          ${field(t("tls"), state.config.platform.tls ? t("yes") : t("no"))}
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
          ${input(t("login"), "username", state.form.username, context.isAdmin, "text", state.config.platform.username_configured ? t("configured") : "")}
          ${input(t("password"), "password", state.form.password, context.isAdmin, "password", state.config.platform.password_configured ? t("passwordHint") : "")}
          <label class="umec-check"><input name="tls" type="checkbox" ${state.form.tls ? "checked" : ""} ${context.isAdmin ? "" : "disabled"}><span>${escapeHtml(t("tls"))}</span></label>
        </div>
        <button type="submit" ${!context.isAdmin || state.saving ? "disabled" : ""}>${escapeHtml(state.saving ? t("loading") : t("save"))}</button>
      </form>
      <section class="umec-section">
        <div class="umec-toolbar">
          <input name="search" aria-label="${escapeHtml(t("search"))}" placeholder="${escapeHtml(t("search"))}" value="${escapeHtml(state.search)}">
          <select name="filter" aria-label="${escapeHtml(t("filter"))}">
            ${option("all", t("all"), state.filter)}
            ${option("physical", t("physical"), state.filter)}
            ${option("service", t("services"), state.filter)}
            ${option("other", t("other"), state.filter)}
          </select>
        </div>
        <div class="umec-table" role="table">
          <div class="umec-row umec-head" role="row"><span>${t("name")}</span><span>${t("model")}</span><span>${t("stableId")}</span><span>${t("type")}</span><span>${t("published")}</span></div>
          ${visible.map((item) => row(item, t, context.isAdmin, state.saving)).join("")}
        </div>
      </section>
      ${state.messageKey || state.message ? `<p role="status" class="umec-message">${escapeHtml(state.messageKey ? t(state.messageKey) : state.message)}</p>` : ""}
    `;
    root.querySelector("#umec-config-form").addEventListener("submit", saveConfig);
    root.querySelector("[name=search]").addEventListener("input", (event) => { state.search = event.target.value; render(); });
    root.querySelector("[name=filter]").addEventListener("change", (event) => { state.filter = event.target.value; render(); });
    for (const button of root.querySelectorAll("[data-language]")) {
      button.addEventListener("click", () => {
        readForm(root, state.form);
        state.language = button.dataset.language;
        render();
      });
    }
    for (const button of root.querySelectorAll("[data-module-id]")) {
      button.addEventListener("click", () => toggleModule(button.dataset.moduleId, button.dataset.published === "true"));
    }
  };

  load().catch((error) => {
    root.querySelector(".umec-page").innerHTML = `<p role="alert">${escapeHtml(error.message)}</p>`;
  });
}

function readForm(root, target) {
  const form = root.querySelector("#umec-config-form");
  for (const key of ["platformHost", "platformPort", "tenant", "deviceId", "username", "password"]) {
    target[key] = form.elements[key].value;
  }
  target.tls = form.elements.tls.checked;
}

function field(label, value) {
  return `<div class="umec-field"><span>${escapeHtml(label)}</span><b>${escapeHtml(value)}</b></div>`;
}

function input(label, name, value, enabled, type = "text", placeholder = "") {
  return `<label><span>${escapeHtml(label)}</span><input name="${name}" type="${type}" value="${escapeHtml(value)}" placeholder="${escapeHtml(placeholder)}" ${enabled ? "" : "disabled"}></label>`;
}

function option(value, label, current) {
  return `<option value="${value}" ${value === current ? "selected" : ""}>${escapeHtml(label)}</option>`;
}

function row(item, t, enabled, saving) {
  return `<div class="umec-row" role="row">
    <span>${escapeHtml(item.name)}</span>
    <span>${escapeHtml(item.model)}</span>
    <span>${escapeHtml(item.stableId)}</span>
    <span>${escapeHtml(t(item.type) || item.type)}</span>
    <button type="button" data-module-id="${escapeHtml(item.stableId)}" data-published="${item.published ? "true" : "false"}" ${!enabled || saving ? "disabled" : ""}>${item.published ? t("yes") : t("no")}</button>
  </div>`;
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));
}

const styles = `
.umec-page{display:flex;flex-direction:column;gap:16px;max-width:1180px;margin:0 auto;padding:16px;color:var(--text-color,#1f2933)}
.umec-section{border:1px solid var(--border-color,#d7dde5);border-radius:8px;padding:16px;background:var(--card-bg,#fff)}
.umec-section h2,.umec-section h3{margin:0 0 14px;font-size:20px;font-weight:600}
.umec-heading{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;margin-bottom:14px}.umec-heading h2{margin:0}
.umec-language{display:inline-flex;align-items:center;flex:none}.umec-language>span{margin-right:8px;font-size:12px;color:var(--text-muted,#667085)}
.umec-language button{min-height:30px;border-radius:0;background:transparent;color:inherit;padding:3px 8px}.umec-language button:nth-of-type(1){border-radius:6px 0 0 6px}.umec-language button:nth-of-type(2){margin-left:-1px;border-radius:0 6px 6px 0}.umec-language button.umec-language-active{position:relative;background:var(--primary-color,#2f80ed);color:#fff}
.umec-grid,.umec-form-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}
.umec-field,.umec-form-grid label{display:flex;flex-direction:column;gap:6px;min-width:0}
.umec-field span,.umec-form-grid span{font-size:12px;color:var(--text-muted,#667085)}
.umec-field b{font-size:14px;overflow-wrap:anywhere}
.umec-form-grid input,.umec-toolbar input,.umec-toolbar select{min-height:36px;border:1px solid var(--border-color,#cbd5e1);border-radius:6px;padding:6px 8px;background:var(--input-bg,#fff);color:inherit}
.umec-check{justify-content:end}.umec-check input{width:18px;min-height:18px}
button{min-height:36px;border:1px solid var(--primary-color,#2f80ed);border-radius:6px;background:var(--primary-color,#2f80ed);color:#fff;padding:6px 12px}
button:disabled{opacity:.55}button:focus-visible,input:focus-visible,select:focus-visible{outline:2px solid var(--primary-color,#2f80ed);outline-offset:2px}.umec-toolbar{display:flex;gap:10px;margin-bottom:12px;flex-wrap:wrap}.umec-toolbar input{flex:1 1 220px}
.umec-table{display:flex;flex-direction:column;border-top:1px solid var(--border-color,#d7dde5)}
.umec-row{display:grid;grid-template-columns:1.4fr 1fr 1.4fr .7fr 100px;gap:8px;align-items:center;padding:10px 0;border-bottom:1px solid var(--border-color,#d7dde5)}
.umec-row span{overflow-wrap:anywhere}.umec-head{font-weight:600;color:var(--text-muted,#667085)}
.umec-message{margin:0;padding:8px 16px}
@media(max-width:760px){.umec-row{grid-template-columns:1fr}.umec-head{display:none}.umec-page{padding:8px}.umec-section{padding:12px}.umec-heading{align-items:center}.umec-language>span{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}}
`;

export default UmecPage;
