import json
import re
from pathlib import Path


ENTRY = Path("packaging/root/usr/share/wb-mqtt-homeui/extensions/umec-mqtt-v3/entry.js")
INDEX = ENTRY.with_name("index.html")
CUSTOM_MENU = Path("packaging/root/usr/share/wb-mqtt-homeui/custom-menu/umec-mqtt-v3-navigation.json")
NGINX = Path("packaging/root/usr/share/wb-mqtt-homeui/nginx/includes/wb-umec-mqtt-v3-nginx.conf")
HOMEUI_BRIDGE = ENTRY.with_name("homeui-bridge.js")


def test_homeui_208_custom_menu_and_nginx_contract():
    menu = json.loads(CUSTOM_MENU.read_text(encoding="utf-8"))
    assert menu == {
        "id": "integrations",
        "children": [
            {
                "id": "umec-mqtt-v3",
                "url": "integrations/umec-mqtt-v3/",
                "title": {"ru": "UMEC MQTT v3", "en": "UMEC MQTT v3"},
            }
        ],
    }

    html = INDEX.read_text(encoding="utf-8")
    assert 'type="module"' in html
    assert 'import UmecPage from "./entry.js"' in html
    assert 'const apiBase = "/api/integrations/umec-mqtt-v3"' in html
    assert '/auth/who_am_i' not in html
    assert 'isAdmin: true' in html
    assert "8088" not in html
    assert "bearer" not in html.lower()

    conf = NGINX.read_text(encoding="utf-8")
    assert "location ^~ /integrations/umec-mqtt-v3/" in conf
    assert "location ^~ /api/integrations/umec-mqtt-v3/" in conf
    assert 'set $required_user_type "user";' in conf
    assert "auth_request /auth/check;" in conf
    assert "auth_request_set $umec_homeui_user_role $sent_http_wb_user_type;" in conf
    assert 'proxy_set_header X-Homeui-Extension-Id "umec-mqtt-v3";' in conf
    assert "proxy_set_header X-Homeui-User-Role $umec_homeui_user_role;" in conf
    assert "proxy_pass http://unix:/run/wb-umec-mqtt-v3-agent/homeui.sock:/;" in conf
    assert "/integrations/umec-mqtt-v3/homeui-bridge.js" in conf


def test_homeui_has_one_standalone_page_and_no_extension_manifest():
    manifest_dir = Path("packaging/root/usr/share/wb-mqtt-homeui/extensions.d")
    assert not (manifest_dir / "umec-mqtt-v3.json").exists()
    assert not ENTRY.with_name("help.js").exists()
    assert INDEX.exists()
    assert HOMEUI_BRIDGE.exists()


def test_homeui_bridge_embeds_custom_menu_inside_stock_shell():
    js = HOMEUI_BRIDGE.read_text(encoding="utf-8")
    assert '"#!/integrations/umec-mqtt-v3"' in js
    assert '"#!/integrations/umec-mqtt-v3/"' in js
    assert 'document.addEventListener("click"' in js
    assert 'event.stopImmediatePropagation()' in js
    assert 'document.querySelector(".wrapper-content")' in js
    assert 'host.className = "page-container umec-homeui-embedded"' in js
    assert 'style.setProperty("display", "none", "important")' in js
    assert 'target.parentElement !== wrapper' in js
    assert 'umec-homeui-bridge-style' in js
    assert 'host.style.width = "100%"' in js
    assert 'root.style.width = "100%"' in js
    assert 'closeMobileNavigation()' in js
    assert 'suppressNavigationRestore' in js
    assert 'document.querySelector("button.navigation-mobileButton")' in js
    assert 'style.display === "none"' in js
    assert '__umecHomeUiBridge' not in js
    assert 'await import("/integrations/umec-mqtt-v3/entry.js")' in js
    assert 'module.default({' in js
    assert 'restoreHomeUiContent()' in js
    assert 'window.location.assign("/integrations/umec-mqtt-v3/")' in js
    assert 'window.history.replaceState' not in js
    assert 'eval(' not in js
    assert 'token' not in js.lower()


def test_extension_bundle_i18n_payload_and_no_legacy_terms():
    js = ENTRY.read_text(encoding="utf-8")
    en = set(re.findall(r"\n    ([a-zA-Z][a-zA-Z0-9]*):", js.split("  ru: {", 1)[0]))
    ru = set(re.findall(r"\n    ([a-zA-Z][a-zA-Z0-9]*):", js.split("  ru: {", 1)[1].split("\n  }", 1)[0]))
    assert en == ru
    assert "api/v3" not in js
    assert "Authorization:" not in js
    assert "token" not in js.lower()
    assert "8088" not in js
    assert '"socket_path"' not in js
    assert 'name="socketPath"' not in js
    assert "bind_host" not in js
    assert "bindHost" not in js
    assert "bearer" not in js.lower()
    assert "local_mqtt" not in js
    assert "localHost" not in js
    assert "localPort" not in js
    assert "MQTT Host" not in js
    assert js.count('input(t("host")') == 1
    assert js.count('input(t("port")') == 1
    assert "umec-diagnostics" in js
    assert "connected_manual_or_imported" in js
    assert "d2pAckMode" in js
    assert "export default UmecPage" in js
    assert 'context.api.post("/controls/query", { deviceId })' in js
    assert "/controls?deviceId" not in js
    assert 'context.api.put("/controls"' in js
    assert "/provisioning/status" not in js
    assert 'context.api.get("/provisioning-status")' in js
    assert 'context.api.post("/provisioning-start"' in js
    assert 'context.api.post("/provisioning-reset"' in js
    assert "integrations/umec-mqtt-v3-help" not in js
    assert "renderHelpView" in js
    assert 'data-tab="help"' in js
    assert "isProvisioningWizardState" in js
    assert "umec-wizard-form" in js
    assert 't(terminalFailure ? "newCode" : "continue")' in js
    assert ".umec-wizard-form{display:flex;flex-direction:column;align-items:flex-start" in js
    assert "platformOriginValue" in js
    assert "https://iot.umec.space" in js
    assert 'host === "127.0.0.1"' in js
    assert 'tenant === "unconfigured"' in js
    assert 'deviceId === "unconfigured"' in js
    assert "renderDiagnosticsPanel" in js
    assert "activationHref" in js
    assert "activationUrl" in js
    assert "cancelActivation" in js
    assert "Отменить подключение" in js
    assert "scheduleProvisioningPoll" in js
    assert "refreshProvisioningOnly" in js


def test_internal_help_is_localized_and_safe():
    js = ENTRY.read_text(encoding="utf-8")
    assert "Platform administrator" in js
    assert "Администратор платформы" in js
    assert "device or gateway" in js
    assert "устройства или шлюза" in js
    assert "Reset and revocation" in js
    assert "Reset и отзыв" in js


def test_extension_language_control_follows_homeui_and_switches_locally_for_all_roles():
    js = ENTRY.read_text(encoding="utf-8")

    assert 'const initialLanguage = "ru";' in js
    assert 'language: initialLanguage' in js
    assert 'role="group" aria-label="${escapeHtml(t("language"))}"' in js
    assert 'data-language="ru"' in js
    assert 'data-language="en"' in js
    assert 'aria-pressed="${state.language === "ru"}"' in js
    assert 'aria-pressed="${state.language === "en"}"' in js

    handler = js.split('for (const button of root.querySelectorAll("[data-language]")) {', 1)[1]
    handler = handler.split("const bindDeviceHandlers", 1)[0]
    assert "context.isAdmin" not in handler
    assert "context.api" not in handler
    assert "readControlForm(root, state.controls);" in handler
    assert "readConfigForm(root, state.form);" in handler
    assert "state.language = button.dataset.language;" in handler
    assert "render();" in handler
    assert 'state.messageKey = "saved";' in js
    assert "state.messageKey ?" in js


def test_control_selector_has_large_device_ux_role_guards_and_responsive_inputs():
    js = ENTRY.read_text(encoding="utf-8")

    for marker in (
        'name="controlSearch"',
        "data-select-all",
        "data-clear-selection",
        "data-control-selected",
        "data-threshold",
        "data-heartbeat",
        "data-save-controls",
        "data-back",
        "@media(max-width:900px)",
        "@media(max-width:520px)",
        "focus-visible",
        "umec-native-id",
        "umec-error",
    ):
        assert marker in js
    assert 'control.valueType === "number"' in js
    assert 'control.kind !== "command"' in js
    assert "if (!context.isAdmin" in js
    assert "operatorReadOnly" in js
    assert "requestFailed" in js
    assert "error.message" not in js
    assert "—" not in js
    assert "–" not in js
