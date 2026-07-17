import json
import re
from pathlib import Path


ENTRY = Path("packaging/root/usr/share/wb-mqtt-homeui/extensions/umec-mqtt-v3/entry.js")
HOMEUI_BRIDGE = ENTRY.with_name("homeui-bridge.js")
EXTENSION_MANIFEST = Path("packaging/root/usr/share/wb-mqtt-homeui/extensions.d/umec-mqtt-v3.json")


def test_homeui_native_versioned_extension_contract():
    manifest = json.loads(EXTENSION_MANIFEST.read_text(encoding="utf-8"))
    assert manifest["id"] == "umec-mqtt-v3"
    assert manifest["route"] == "integrations/umec-mqtt-v3"
    assert manifest["entry"] == "/extensions/umec-mqtt-v3/entry.js"
    assert manifest["socket"] == "/run/wb-umec-mqtt-v3-agent/homeui.sock"
    assert manifest["contract_version"] == 1
    assert manifest["minimum_write_role"] == "admin"
    assert {rule["method"] for rule in manifest["api"]} == {"GET", "POST", "PUT"}


def test_homeui_static_artifacts_have_no_admin_fallback():
    artifacts = [path for path in ENTRY.parent.rglob("*") if path.is_file()]
    contents = "\n".join(path.read_text(encoding="utf-8") for path in artifacts)
    for forbidden in (
        "isAdmin: true",
        "X-Homeui-User-Role-Fallback",
        "homeui-bridge.js",
    ):
        assert forbidden not in contents


def test_homeui_has_one_native_page_without_unsupported_dom_bridge():
    assert not ENTRY.with_name("help.js").exists()
    assert not ENTRY.with_name("index.html").exists()
    assert not HOMEUI_BRIDGE.exists()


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
    assert "location.hash" not in js
    assert "MutationObserver" not in js
    assert "local_mqtt" not in js
    assert "localHost" not in js
    assert "localPort" not in js
    assert "MQTT Host" not in js
    assert 'input(t("host")' not in js
    assert 'input(t("port")' not in js
    assert "umec-diagnostics" not in js
    assert "connected_manual_or_imported" in js
    assert "d2pAckMode" not in js
    assert "export default UmecPage" in js
    assert 'context.contractVersion === 1 && context.role === "admin"' in js
    assert "context.isAdmin" not in js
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
    assert 'devicesTab: "Devices and channels"' in js
    assert 'devicesTab: "Устройства и каналы"' in js
    assert "isProvisioningWizardState" in js
    assert "hasProvisionedIdentity" in js
    assert "umec-wizard-form" in js
    assert 't(terminalFailure ? "newCode" : "continue")' in js
    assert ".umec-wizard-form{display:flex;flex-direction:column;align-items:flex-start" in js
    assert "platformOriginValue" in js
    assert "https://iot.umec.space" in js
    assert 'host === "127.0.0.1"' in js
    assert 'tenant === "unconfigured"' in js
    assert 'deviceId === "unconfigured"' in js
    assert "renderDiagnosticsPanel" not in js
    assert "Advanced diagnostics" not in js
    assert "Расширенная диагностика" not in js
    assert "Через WirenBoard WebUI" not in js
    assert "activationHref" in js
    assert "activationUrl" in js
    assert "cancelActivation" in js
    assert "Отменить подключение" in js
    assert "scheduleProvisioningPoll" in js
    assert "refreshProvisioningOnly" in js


def test_internal_help_is_localized_and_safe():
    js = ENTRY.read_text(encoding="utf-8")
    assert "If connection fails" in js
    assert "Если нет подключения" in js
    assert "device or gateway" in js
    assert "устройства или шлюза" in js
    assert "Disconnecting" in js
    assert "Отключение" in js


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
    assert "readConfigForm" not in handler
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
        "data-save-controls",
        "data-back",
        "@media(max-width:900px)",
        "@media(max-width:520px)",
        "focus-visible",
        "role=\"switch\"",
        "data-module-id",
        "configureChannels",
        "controlsLoadError",
        't("controlsLoadFailed")',
        't("noDiscoveredControls")',
        "umec-error",
    ):
        assert marker in js
    assert 'data-threshold' in js
    assert 'data-heartbeat' in js
    assert 'min="1" max="86400" step="1"' in js
    assert 'min="0" step="any"' in js
    assert "if (!isAdmin" in js
    assert "operatorReadOnly" in js
    assert "requestFailed" in js
    assert "error.message" not in js
    assert "—" not in js
    assert "–" not in js


def test_p24_connected_surface_has_only_user_decisions_and_accessible_layout_contract():
    js = ENTRY.read_text(encoding="utf-8")
    connected_renderer = js.split("const renderDeviceView = () => {", 1)[1].split("const renderControlView", 1)[0]

    for forbidden in ("tenant", "device_id", "d2pAck", "mtls", "transport", "tls", "stableId\")}</span>"):
        assert forbidden not in connected_renderer
    for required in (
        "connectionSummary(state, t)",
        "publicationSummary(state, t)",
        "data-connection-state",
        "disconnectConfirm",
        "Disconnect from platform",
        "Отключить от платформы",
        "Publishing devices: {published} of {total}",
        "Публикуется устройств: {published} из {total}",
        "min-height:44px",
        "font-family:var(--font-family,system-ui,-apple-system,BlinkMacSystemFont,\"Segoe UI\",Arial,sans-serif)",
        "letter-spacing:0",
        "overflow-wrap:anywhere",
        "focus-visible",
        "aria-busy",
    ):
        assert required in js
    assert "window.confirm" not in js
    assert 'role="dialog"' in js
    assert 'aria-modal="true"' in js


def test_p24_connection_state_matrix_is_exclusive():
    js = ENTRY.read_text(encoding="utf-8")
    assert 'const label = t({connected: "statusConnected", connecting: "statusConnecting", disconnected: "statusDisconnected", error: "statusError"}[value]);' in js
    assert "localMqttStatus" not in js
    assert "translatedStatus" not in js
    assert " / ${" not in js
    assert 'showConnectionTab(state) ?' in js
    assert 'connectionState(state) !== "connected"' in js


def test_p24_device_publication_toggle_and_channel_action_are_unambiguous():
    js = ENTRY.read_text(encoding="utf-8")
    row = js.split("function deviceRow", 1)[1].split("function controlRow", 1)[0]
    assert 'type="checkbox" role="switch"' in row
    assert 'item.published ? "checked"' in row
    assert 'item.published ? `<button' in row
    assert 't("configureChannels")' in row
    assert 'item.stableId)}</span>' not in row
    assert 't("connect")' not in row
    assert 't("disconnect")' not in row
