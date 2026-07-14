const messages = {
  en: {
    back: "Back to UMEC MQTT v3 settings",
    helpTitle: "Connect this controller to UMEC MQTT v3",
    language: "Language",
    intro: "Two roles complete this connection. The platform administrator provisions and secures the identity; the controller operator applies the issued connection profile and selects telemetry.",
    identityTitle: "Two different identities",
    identityText: "The controller reports its physical WirenBoard identity, such as its hostname or hardware serial. Do not invent a platform device ID. During provisioning, the platform binds that physical identity and issues the logical UMEC MQTT v3 device ID used in MQTT topics.",
    adminTitle: "Platform administrator",
    admin1: "Choose the target tenant in the OpenRemote-backed UMEC platform.",
    admin2: "Read and register the physical controller identity reported by the WirenBoard controller, then bind it to that tenant.",
    admin3: "Create or confirm the provisioned OpenRemote root Hub asset and the platform-issued v3 logical device ID. These are platform records, not values invented in HomeUI.",
    admin4: "Use the platform runbook wirenboard-wifi-publisher-runbook.md and the operator-run tool npm run materialize:device-identities -- --manifest <approved-manifest>. As an authorized platform administrator, materialize a unique MQTT principal and concrete ACL: write only <tenant>/<logical-device-id>/d2p and read only <tenant>/<logical-device-id>/p2d. This is tooling, not a Manager screen and not a controller action.",
    admin5: "Deliver one connection profile to the controller operator. It contains exactly: host; secure transport with port and, for WSS, path; tenant; platform-issued v3 logical device ID; MQTT login; and secret. Transfer the secret through the approved secure channel, never through tickets, chat, screenshots, or logs.",
    operatorTitle: "Controller operator",
    operator1: "Install the approved package: apt install ./wb-umec-mqtt-v3-agent_<version>_all.deb. Then open WirenBoard HomeUI → UMEC MQTT v3.",
    operator2: "Copy the non-secret profile values into Connection: host, port, tenant, platform-issued v3 logical device ID, and the profile-selected transport. For WSS also copy its path. Select WSS or TLS/TCP only as specified by the profile; do not try transports until one works.",
    operator3: "As root, run wb-umec-mqtt-v3-agent-setup with the same host, port, tenant, logical device ID and MQTT login. Supply the secret with --password-stdin or the interactive hidden prompt. The tool writes the secret into the root-only 0600 configuration store. HomeUI intentionally never returns, displays, or edits it, so a browser session cannot expose it. The setup tool initializes secure TLS/TCP; after it runs, return to HomeUI and reapply/save WSS and its path when the issued profile specifies WSS.",
    operator4: "On the settings page, enable the required physical devices. Service devices remain off unless the project explicitly requires them.",
    operator5: "Open Select controls for each enabled device. Select individual controls, set heartbeat, set a non-negative threshold for numeric controls, and save the controls. Then save the connection settings.",
    operator6: "Check Status: local MQTT and platform MQTT must both be connected, and the published/discovered module count must reflect the selection.",
    operator7: "Ask the platform administrator to confirm inventory, the root Hub asset and child asset tree, current state, and history in OpenRemote. A disconnected input can correctly have no fresh history until the physical sensor reports a value.",
    cannotTitle: "What this page cannot do yet",
    cannotText: "This release does not implement self-service activation from a code or QR, and it cannot issue platform credentials automatically. This page only explains and applies an already provisioned profile; an authorized platform administrator must perform provisioning. The remaining P0 work is tracked in docs/P0-SELF-SERVICE-PROVISIONING.md.",
    troubleTitle: "Troubleshooting decision tree",
    troubleConnection: "No platform connection → Controller operator: check platform MQTT status, controller DNS/time, and the exact profile host, port, transport, WSS path, and TLS trust. If the endpoint is reachable but still unavailable, platform administrator checks broker and provisioning status.",
    troubleAuth: "Authentication denied → Controller operator: do not reveal the secret; confirm the profile was applied to the intended controller and report the physical identity plus non-secret tenant/logical ID. Platform administrator verifies the binding, principal state, and exact per-device ACL, then rotates/reissues credentials if required.",
    troubleInventory: "Connected, but inventory/state absent → Controller operator: check local MQTT status, enabled physical devices, selected controls, live WB values, and agent service status. Platform administrator checks D2P receipt for the provisioned tenant/logical ID.",
    troubleTree: "Inventory arrives, but asset tree is absent → Platform administrator: verify the provisioned OpenRemote root Hub asset, logical-ID binding, bridge health, and inventory reconciliation. The controller operator must not create platform assets or change IDs to compensate.",
    troubleStale: "Sensor is stale/disconnected → Controller operator: inspect the device/control live state, wiring, WB error, heartbeat, and last value. Platform administrator checks the child asset freshness/status and history. Increasing heartbeat or lowering threshold does not repair a physically disconnected sensor."
  },
  ru: {
    back: "Назад к настройкам UMEC MQTT v3",
    helpTitle: "Подключение контроллера к UMEC MQTT v3",
    language: "Язык",
    intro: "Подключение выполняют две роли. Администратор платформы создает и защищает identity, а оператор контроллера применяет выданный профиль подключения и выбирает телеметрию.",
    identityTitle: "Две разные идентичности",
    identityText: "Контроллер сообщает свою физическую идентичность WirenBoard, например hostname или аппаратный serial. Не придумывайте platform device ID. При provisioning платформа связывает физическую идентичность и выдает логический UMEC MQTT v3 device ID, используемый в MQTT topics.",
    adminTitle: "Администратор платформы",
    admin1: "Выбрать целевой tenant в UMEC platform на базе OpenRemote.",
    admin2: "Получить и зарегистрировать физическую идентичность, которую сообщает контроллер WirenBoard, затем привязать ее к этому tenant.",
    admin3: "Создать или подтвердить provisioned root Hub asset в OpenRemote и выданный платформой логический v3 device ID. Это записи платформы, а не значения, придуманные в HomeUI.",
    admin4: "Использовать platform runbook wirenboard-wifi-publisher-runbook.md и операторский инструмент npm run materialize:device-identities -- --manifest <approved-manifest>. Авторизованный администратор платформы материализует уникальный MQTT principal и точный ACL: запись только в <tenant>/<logical-device-id>/d2p и чтение только из <tenant>/<logical-device-id>/p2d. Это tooling, а не экран Manager и не действие на контроллере.",
    admin5: "Передать оператору контроллера один профиль подключения. Он содержит ровно: host; защищенный transport с port и, для WSS, path; tenant; выданный платформой логический v3 device ID; MQTT login; secret. Secret передают только через утвержденный защищенный канал, не через tickets, чаты, screenshots или logs.",
    operatorTitle: "Оператор контроллера",
    operator1: "Установить утвержденный пакет: apt install ./wb-umec-mqtt-v3-agent_<version>_all.deb. Затем открыть WirenBoard HomeUI → UMEC MQTT v3.",
    operator2: "Скопировать в раздел «Подключение» несекретные значения профиля: host, port, tenant, выданный платформой логический v3 device ID и выбранный в профиле transport. Для WSS также скопировать path. Выбирать WSS или TLS/TCP только по профилю, а не перебирать варианты до подключения.",
    operator3: "От root запустить wb-umec-mqtt-v3-agent-setup с теми же host, port, tenant, логическим device ID и MQTT login. Передать secret через --password-stdin или скрытый интерактивный prompt. Tool записывает secret в root-only хранилище с mode 0600. HomeUI намеренно никогда не возвращает, не показывает и не редактирует его, чтобы browser session не могла его раскрыть. Setup tool инициализирует защищенный TLS/TCP; после его запуска нужно вернуться в HomeUI и повторно применить/сохранить WSS и его path, если в выданном профиле указан WSS.",
    operator4: "На странице настроек включить требуемые физические устройства. Сервисные устройства оставить выключенными, если проект явно их не требует.",
    operator5: "Для каждого включенного устройства открыть «Выбрать каналы». Выбрать отдельные каналы, задать heartbeat, неотрицательный threshold для числовых каналов и сохранить каналы. Затем сохранить настройки подключения.",
    operator6: "Проверить «Статус»: local MQTT и platform MQTT должны быть подключены, а количество опубликованных/обнаруженных модулей должно соответствовать выбору.",
    operator7: "Попросить администратора платформы подтвердить inventory, root Hub asset и дерево дочерних assets, текущее state и history в OpenRemote. У отключенного входа может корректно отсутствовать свежая history, пока физический датчик не передаст значение.",
    cannotTitle: "Чего эта страница пока не умеет",
    cannotText: "В этом релизе не реализованы self-service activation по коду или QR и автоматическая выдача platform credentials. Страница только объясняет и применяет уже provisioned профиль; provisioning выполняет авторизованный администратор платформы. Оставшаяся P0-задача описана в docs/P0-SELF-SERVICE-PROVISIONING.md.",
    troubleTitle: "Дерево диагностики",
    troubleConnection: "Нет подключения к платформе → Оператор контроллера: проверить platform MQTT status, DNS/время контроллера и точные host, port, transport, WSS path и TLS trust из профиля. Если endpoint доступен, но подключения нет, администратор платформы проверяет broker и provisioning status.",
    troubleAuth: "Отказ в аутентификации → Оператор контроллера: не раскрывать secret; подтвердить применение профиля к нужному контроллеру и сообщить физическую идентичность, несекретные tenant и logical ID. Администратор платформы проверяет binding, состояние principal и точный per-device ACL, при необходимости отзывает и перевыпускает credentials.",
    troubleInventory: "Подключение есть, но нет inventory/state → Оператор контроллера: проверить local MQTT status, включенные физические устройства, выбранные каналы, живые WB values и состояние сервиса агента. Администратор платформы проверяет прием D2P для provisioned tenant/logical ID.",
    troubleTree: "Inventory приходит, но нет дерева assets → Администратор платформы: проверить provisioned root Hub asset в OpenRemote, binding logical ID, bridge health и inventory reconciliation. Оператор контроллера не должен создавать platform assets или менять ID для обхода проблемы.",
    troubleStale: "Датчик stale/disconnected → Оператор контроллера: проверить live state устройства/канала, проводку, WB error, heartbeat и последнее значение. Администратор платформы проверяет freshness/status дочернего asset и history. Увеличение heartbeat или уменьшение threshold не исправляет физически отключенный датчик."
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
  let language = context.i18n && String(context.i18n.language || "").toLowerCase().startsWith("en") ? "en" : "ru";
  const t = (key) => messages[language][key] || messages.en[key] || key;
  const numbered = (prefix, count) => `<ol>${Array.from({ length: count }, (_, index) => `<li>${escapeHtml(t(`${prefix}${index + 1}`))}</li>`).join("")}</ol>`;

  const render = () => {
    root.innerHTML = `<style>${styles}</style><main class="umec-help-page">
      <nav><a class="umec-back-link" href="#/integrations/umec-mqtt-v3">${escapeHtml(t("back"))}</a></nav>
      <header class="umec-help-header">
        <div><h2>${escapeHtml(t("helpTitle"))}</h2><p>${escapeHtml(t("intro"))}</p></div>
        <div class="umec-language" role="group" aria-label="${escapeHtml(t("language"))}">
          <span>${escapeHtml(t("language"))}</span>
          <button type="button" data-language="ru" aria-pressed="${language === "ru"}" class="${language === "ru" ? "active" : ""}">RU</button>
          <button type="button" data-language="en" aria-pressed="${language === "en"}" class="${language === "en" ? "active" : ""}">EN</button>
        </div>
      </header>
      <section class="umec-identity"><h3>${escapeHtml(t("identityTitle"))}</h3><p>${escapeHtml(t("identityText"))}</p></section>
      <section><h3>${escapeHtml(t("adminTitle"))}</h3>${numbered("admin", 5)}</section>
      <section><h3>${escapeHtml(t("operatorTitle"))}</h3>${numbered("operator", 7)}</section>
      <aside class="umec-limit" role="note"><h3>${escapeHtml(t("cannotTitle"))}</h3><p>${escapeHtml(t("cannotText"))}</p></aside>
      <section><h3>${escapeHtml(t("troubleTitle"))}</h3><div class="umec-decisions">
        ${["troubleConnection", "troubleAuth", "troubleInventory", "troubleTree", "troubleStale"].map((key) => `<p>${escapeHtml(t(key))}</p>`).join("")}
      </div></section>
      <nav class="umec-bottom-nav"><a class="umec-back-link" href="#/integrations/umec-mqtt-v3">${escapeHtml(t("back"))}</a></nav>
    </main>`;
    for (const button of root.querySelectorAll("[data-language]")) {
      button.addEventListener("click", () => { language = button.dataset.language; render(); });
    }
  };
  render();
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));
}

const styles = `
.umec-help-page{max-width:960px;margin:0 auto;padding:16px;color:var(--text-color,#1f2933);box-sizing:border-box;overflow-wrap:anywhere;word-break:normal}.umec-help-page *{box-sizing:border-box;min-width:0}.umec-help-page section,.umec-help-page aside{margin-top:14px;border:1px solid var(--border-color,#d7dde5);border-radius:8px;padding:16px;background:var(--card-bg,#fff)}.umec-help-page h2{margin:0 0 8px;font-size:22px;line-height:1.25}.umec-help-page h3{margin:0 0 10px;font-size:17px;line-height:1.3}.umec-help-page p{margin:0;line-height:1.5}.umec-help-page ol{margin:0;padding-left:24px}.umec-help-page li{padding-left:4px;line-height:1.5}.umec-help-page li+li{margin-top:10px}
.umec-back-link{display:inline-flex;align-items:center;min-height:36px;max-width:100%;border:1px solid var(--primary-color,#2f80ed);border-radius:6px;padding:6px 12px;color:var(--primary-color,#2f80ed);text-decoration:none}.umec-help-header{display:flex;align-items:flex-start;justify-content:space-between;gap:16px;margin-top:14px}.umec-help-header p{max-width:68ch;color:var(--text-muted,#667085)}.umec-language{display:inline-flex;align-items:center;flex:none}.umec-language span{margin-right:8px;font-size:12px;color:var(--text-muted,#667085)}.umec-language button{min-height:32px;border:1px solid var(--primary-color,#2f80ed);background:transparent;color:inherit;padding:4px 9px}.umec-language button:first-of-type{border-radius:6px 0 0 6px}.umec-language button:last-of-type{margin-left:-1px;border-radius:0 6px 6px 0}.umec-language button.active{position:relative;background:var(--primary-color,#2f80ed);color:#fff}.umec-identity{border-left:4px solid var(--primary-color,#2f80ed)!important}.umec-limit{border-color:#b45309!important;background:#fffbeb!important;color:#713f12}.umec-decisions{display:grid;gap:0}.umec-decisions p{padding:10px 0}.umec-decisions p+p{border-top:1px solid var(--border-color,#d7dde5)}.umec-bottom-nav{margin-top:14px}.umec-language button:focus-visible,.umec-back-link:focus-visible{outline:2px solid var(--primary-color,#2f80ed);outline-offset:2px}
@media(max-width:620px){.umec-help-page{padding:8px}.umec-help-page section,.umec-help-page aside{padding:12px}.umec-help-header{flex-direction:column}.umec-language span{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}.umec-help-page ol{padding-left:20px}}
`;

export default UmecHelpPage;
