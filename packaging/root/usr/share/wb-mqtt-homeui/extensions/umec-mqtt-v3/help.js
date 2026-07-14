const messages = {
  en: {
    back: "Back to UMEC MQTT v3 settings",
    deviceId: "Device",
    fieldGuide: "Field reference",
    fieldGuideCredentials: "MQTT username and password are not edited here. Set them with wb-umec-mqtt-v3-agent-setup or the root-only secret config from the integration card.",
    fieldGuideDeviceId: "Device is the stable controller ID in UMEC. Use a unique ID from the object or gateway card.",
    fieldGuideHost: "Host is the UMEC MQTT broker host from the project integration settings.",
    fieldGuidePort: "Port is the broker port from the same settings. Usually 8883 for secure MQTT TCP.",
    fieldGuideTenant: "Tenant is the namespace used in MQTT topics. It is issued by the UMEC platform for the project.",
    fieldGuideTransport: "Transport selects secure MQTT TCP or secure WebSocket. Use WebSocket only when the platform card explicitly gives a WSS path.",
    helpTitle: "UMEC MQTT v3: Help",
    host: "Host",
    language: "Language",
    login: "Login",
    port: "Port",
    setupIntro: "Fill the settings page from the UMEC project integration card, then publish only the devices and controls that must be visible in the platform.",
    setupStepCredentialsText: "Copy broker host, port, tenant, controller ID, MQTT username and password from the UMEC integration card. Do not send credentials to chat logs.",
    setupStepCredentialsTitle: "1. Get integration data",
    setupStepDevicesText: "Use the device table to enable physical devices. Open controls to select values, heartbeat and numeric threshold. Service devices stay off unless the project explicitly needs them.",
    setupStepDevicesTitle: "3. Select telemetry",
    setupStepFieldsText: "Write host, port, tenant, device ID, transport and MQTT version on the settings page. Save as Administrator. Secret credentials are configured outside HomeUI.",
    setupStepFieldsTitle: "2. Fill connection fields",
    setupStepVerifyText: "Status should show local MQTT and platform MQTT as connected. If data is missing, check DNS, time/NTP, TLS certificates, credentials and selected controls.",
    setupStepVerifyTitle: "4. Verify status",
    tenant: "Tenant",
    transport: "Transport",
    troubleshooting: "Troubleshooting",
    troubleshootingAuth: "Authentication errors usually mean wrong username/password or tenant/device pair.",
    troubleshootingData: "No telemetry usually means the device or its controls are not selected, or WB has not published a current value yet.",
    troubleshootingNetwork: "Connection errors usually mean DNS, firewall, port, TLS certificate or controller time problem."
  },
  ru: {
    back: "Назад к настройкам UMEC MQTT v3",
    deviceId: "Устройство",
    fieldGuide: "Справочник полей",
    fieldGuideCredentials: "MQTT логин и пароль здесь не меняются. Их задают через wb-umec-mqtt-v3-agent-setup или root-only secret config из карточки интеграции.",
    fieldGuideDeviceId: "Устройство - стабильный ID контроллера в UMEC. Используйте уникальный ID из карточки объекта или шлюза.",
    fieldGuideHost: "Хост - адрес UMEC MQTT broker из настроек интеграции проекта.",
    fieldGuidePort: "Порт - порт broker из тех же настроек. Обычно 8883 для secure MQTT TCP.",
    fieldGuideTenant: "Тенант - namespace для MQTT topics. Его выдает UMEC platform для проекта.",
    fieldGuideTransport: "Транспорт выбирает secure MQTT TCP или secure WebSocket. WebSocket нужен только если в карточке platform явно указан WSS path.",
    helpTitle: "UMEC MQTT v3: Помощь",
    host: "Хост",
    language: "Язык",
    login: "Логин",
    port: "Порт",
    setupIntro: "Заполните страницу настроек данными из карточки интеграции UMEC проекта, затем включите только те устройства и каналы, которые должны быть видны на platform.",
    setupStepCredentialsText: "Скопируйте broker host, port, tenant, controller ID, MQTT логин и пароль из карточки интеграции UMEC. Не отправляйте учетные данные в чаты и логи.",
    setupStepCredentialsTitle: "1. Получить данные интеграции",
    setupStepDevicesText: "В таблице устройств включите физические устройства. В каналах выберите значения, heartbeat и числовой threshold. Сервисные устройства оставляйте выключенными, если проект явно их не требует.",
    setupStepDevicesTitle: "3. Выбрать телеметрию",
    setupStepFieldsText: "Запишите host, port, tenant, device ID, transport и MQTT version на странице настроек. Сохраняет Administrator. Секретные учетные данные настраиваются вне HomeUI.",
    setupStepFieldsTitle: "2. Заполнить поля подключения",
    setupStepVerifyText: "Статус должен показывать local MQTT и platform MQTT как подключенные. Если данных нет, проверьте DNS, время/NTP, TLS certificates, учетные данные и выбранные каналы.",
    setupStepVerifyTitle: "4. Проверить статус",
    tenant: "Тенант",
    transport: "Транспорт",
    troubleshooting: "Диагностика",
    troubleshootingAuth: "Ошибки authentication обычно означают неверный username/password или пару tenant/device.",
    troubleshootingData: "Нет телеметрии обычно означает, что устройство или каналы не выбраны, либо WB еще не опубликовал текущее значение.",
    troubleshootingNetwork: "Ошибки подключения обычно связаны с DNS, firewall, port, TLS certificate или временем контроллера."
  }
};

const elementType = Symbol.for("react.element");
const initialized = new WeakSet();

function UmecHelpPage(context) {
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
    props: { className: "umec-help-extension-root" },
    _owner: null
  };
}

function mount(root, context) {
  const initialLanguage = context.i18n && String(context.i18n.language || "").toLowerCase().startsWith("en") ? "en" : "ru";
  let language = initialLanguage;
  const t = (key) => messages[language][key] || messages.en[key] || key;

  const render = () => {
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
    root.innerHTML = `<style>${styles}</style><main class="umec-help-page">
      <section class="umec-help-section">
        <div class="umec-help-heading">
          <div><a class="umec-back-link" href="#/integrations/umec-mqtt-v3">${escapeHtml(t("back"))}</a><h2>${escapeHtml(t("helpTitle"))}</h2></div>
          <div class="umec-language" role="group" aria-label="${escapeHtml(t("language"))}">
            <span>${escapeHtml(t("language"))}</span>
            <button type="button" data-language="ru" aria-pressed="${language === "ru"}" class="${language === "ru" ? "umec-language-active" : ""}">RU</button>
            <button type="button" data-language="en" aria-pressed="${language === "en"}" class="${language === "en" ? "umec-language-active" : ""}">EN</button>
          </div>
        </div>
        <p class="umec-intro">${escapeHtml(t("setupIntro"))}</p>
        <div class="umec-guide-grid">${steps.map(([title, text]) => guideCard(t(title), t(text))).join("")}</div>
        <h3>${escapeHtml(t("fieldGuide"))}</h3>
        <dl class="umec-guide-list">${fields.map(([label, text]) => `<div><dt>${escapeHtml(t(label))}</dt><dd>${escapeHtml(t(text))}</dd></div>`).join("")}</dl>
        <h3>${escapeHtml(t("troubleshooting"))}</h3>
        <ul class="umec-guide-bullets">${troubleshooting.map((key) => `<li>${escapeHtml(t(key))}</li>`).join("")}</ul>
        <a class="umec-back-link umec-back-bottom" href="#/integrations/umec-mqtt-v3">${escapeHtml(t("back"))}</a>
      </section>
    </main>`;
    for (const button of root.querySelectorAll("[data-language]")) {
      button.addEventListener("click", () => { language = button.dataset.language; render(); });
    }
  };
  render();
}

function guideCard(title, body) {
  return `<article class="umec-guide-card"><h3>${escapeHtml(title)}</h3><p>${escapeHtml(body)}</p></article>`;
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));
}

const styles = `
.umec-help-page{max-width:1000px;margin:0 auto;padding:16px;color:var(--text-color,#1f2933);box-sizing:border-box;overflow-wrap:anywhere}
.umec-help-section{border:1px solid var(--border-color,#d7dde5);border-radius:8px;padding:16px;background:var(--card-bg,#fff);min-width:0}.umec-help-heading{display:flex;align-items:flex-start;justify-content:space-between;gap:12px}.umec-help-heading h2{margin:12px 0 14px;font-size:20px}.umec-help-section>h3{margin:18px 0 10px;font-size:17px}.umec-intro{margin:0 0 14px;color:var(--text-muted,#667085);line-height:1.45}
.umec-back-link{display:inline-flex;align-items:center;min-height:36px;border:1px solid var(--primary-color,#2f80ed);border-radius:6px;padding:0 12px;color:var(--primary-color,#2f80ed);text-decoration:none;box-sizing:border-box;max-width:100%}.umec-back-bottom{margin-top:12px}
.umec-language{display:inline-flex;align-items:center;flex:none}.umec-language>span{margin-right:8px;font-size:12px;color:var(--text-muted,#667085)}.umec-language button{min-height:30px;border:1px solid var(--primary-color,#2f80ed);border-radius:0;background:transparent;color:inherit;padding:3px 8px}.umec-language button:nth-of-type(1){border-radius:6px 0 0 6px}.umec-language button:nth-of-type(2){margin-left:-1px;border-radius:0 6px 6px 0}.umec-language button.umec-language-active{position:relative;background:var(--primary-color,#2f80ed);color:#fff}.umec-language button:focus-visible,.umec-back-link:focus-visible{outline:2px solid var(--primary-color,#2f80ed);outline-offset:2px}
.umec-guide-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(220px,100%),1fr));gap:12px}.umec-guide-card{border:1px solid var(--border-color,#d7dde5);border-radius:8px;padding:12px;background:var(--input-bg,#fff);min-width:0}.umec-guide-card h3{margin:0 0 8px;font-size:14px}.umec-guide-card p{margin:0;line-height:1.4}.umec-guide-list{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(240px,100%),1fr));gap:10px;margin:0}.umec-guide-list div{min-width:0}.umec-guide-list dt{font-weight:600}.umec-guide-list dd{margin:3px 0 0;color:var(--text-muted,#667085);line-height:1.4}.umec-guide-bullets{margin:0;padding-left:20px}.umec-guide-bullets li{margin:5px 0;line-height:1.4}
@media(max-width:520px){.umec-help-page{padding:8px}.umec-help-section{padding:12px}.umec-help-heading{flex-direction:column-reverse}.umec-help-heading>div{max-width:100%}.umec-language>span{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}}
`;

export default UmecHelpPage;
