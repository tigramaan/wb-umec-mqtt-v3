import json
import re
from pathlib import Path


MANIFEST = Path("packaging/root/usr/share/wb-mqtt-homeui/extensions.d/umec-mqtt-v3.json")
ENTRY = Path("packaging/root/usr/share/wb-mqtt-homeui/extensions/umec-mqtt-v3/entry.js")


def _validate_trusted_manifest(manifest):
    api = manifest.get("api")
    if not isinstance(api, list) or not api:
        raise ValueError("api must be a non-empty list")


def test_homeui_extension_manifest_contract():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert manifest["id"] == "umec-mqtt-v3"
    assert manifest["route"] == "integrations/umec-mqtt-v3"
    assert manifest["entry"] == "/extensions/umec-mqtt-v3/entry.js"
    assert manifest["socket"] == "/run/wb-umec-mqtt-v3-agent/homeui.sock"
    assert manifest["minimum_write_role"] == "admin"
    assert {f'{rule["method"]} {rule["path"]}' for rule in manifest["api"]} == {
        "GET /status",
        "GET /config",
        "GET /modules",
        "POST /controls/query",
        "PUT /config",
        "PUT /modules",
            "PUT /controls",
            "GET /provisioning-status",
            "POST /provisioning-start",
            "POST /provisioning-retry",
            "POST /provisioning-reset",
    }


def test_homeui_has_one_manifest_and_no_separate_help_bundle():
    assert list(MANIFEST.parent.glob("umec-mqtt-v3*.json")) == [MANIFEST]
    assert not ENTRY.with_name("help.js").exists()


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
    assert "MQTT Port" not in js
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
    assert "platformOriginValue" in js
    assert "https://iot.umec.space" in js
    assert "renderDiagnosticsPanel" in js
    assert "activationHref" in js
    assert "activationUrl" in js
    assert "cancelActivation" in js
    assert "Отменить подключение" in js
    assert "scheduleProvisioningPoll" in js
    assert "refreshProvisioningOnly" in js
    assert 'context.api.post("/provisioning-start"' in js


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
