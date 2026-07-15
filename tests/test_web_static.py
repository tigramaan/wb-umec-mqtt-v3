import json
import re
from pathlib import Path


MANIFEST = Path("packaging/root/usr/share/wb-mqtt-homeui/extensions.d/umec-mqtt-v3.json")
ENTRY = Path("packaging/root/usr/share/wb-mqtt-homeui/extensions/umec-mqtt-v3/entry.js")
HELP_MANIFEST = Path("packaging/root/usr/share/wb-mqtt-homeui/extensions.d/umec-mqtt-v3-help.json")
HELP_ENTRY = Path("packaging/root/usr/share/wb-mqtt-homeui/extensions/umec-mqtt-v3/help.js")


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
            "GET /provisioning/status",
            "POST /provisioning/start",
            "POST /provisioning/retry",
            "POST /provisioning/reset",
    }


def test_homeui_help_extension_manifest_contract():
    manifest = json.loads(HELP_MANIFEST.read_text(encoding="utf-8"))
    _validate_trusted_manifest(manifest)
    assert manifest == {
        "id": "umec-mqtt-v3-help",
        "route": "integrations/umec-mqtt-v3-help",
        "title": {"ru": "UMEC MQTT v3: Помощь", "en": "UMEC MQTT v3: Help"},
        "entry": "/extensions/umec-mqtt-v3/help.js",
        "socket": "/run/wb-umec-mqtt-v3-agent/homeui.sock",
        "api": [{"method": "GET", "path": "/status"}],
        "minimum_write_role": "admin",
    }


def test_homeui_help_extension_manifest_rejects_empty_api():
    manifest = json.loads(HELP_MANIFEST.read_text(encoding="utf-8"))
    manifest["api"] = []

    try:
        _validate_trusted_manifest(manifest)
    except ValueError as error:
        assert str(error) == "api must be a non-empty list"
    else:
        raise AssertionError("empty api unexpectedly accepted")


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
    assert "export default UmecPage" in js
    assert 'context.api.post("/controls/query", { deviceId })' in js
    assert "/controls?deviceId" not in js
    assert 'context.api.put("/controls"' in js
    assert 'href="#/integrations/umec-mqtt-v3-help"' in js
    assert "renderSetupGuide" not in js
    assert "umec-guide-card" not in js
    assert "setupStepCredentialsText" not in js


def test_help_bundle_has_localized_guide_and_safe_back_navigation():
    js = HELP_ENTRY.read_text(encoding="utf-8")
    en = set(re.findall(r"\n    ([a-zA-Z][a-zA-Z0-9]*):", js.split("  ru: {", 1)[0]))
    ru = set(re.findall(r"\n    ([a-zA-Z][a-zA-Z0-9]*):", js.split("  ru: {", 1)[1].split("\n  }", 1)[0]))
    assert en == ru
    assert 'String(context.i18n.language || "").toLowerCase().startsWith("en") ? "en" : "ru"' in js
    for marker in (
        "Platform administrator",
        "Controller operator",
        "Администратор платформы",
        "Оператор контроллера",
        "physical WirenBoard identity",
        "физическую идентичность WirenBoard",
        "platform-issued v3 logical device ID",
        "выданный платформой логический v3 device ID",
        "materialize:device-identities",
        "wirenboard-wifi-publisher-runbook.md",
            "generates a local P-256 key",
            "Reset and revocation boundary",
            "Граница Reset и отзыва",
        "troubleConnection",
        "troubleAuth",
        "troubleInventory",
        "troubleTree",
        "troubleStale",
    ):
        assert marker in js
    assert "<ol>" in js
    assert 'href="#/integrations/umec-mqtt-v3"' in js
    assert "context.api" not in js
    assert "window.location" not in js
    assert "Authorization:" not in js
    assert "bearer" not in js.lower()
    assert "export default UmecHelpPage" in js
    assert "overflow-wrap:anywhere" in js
    assert "@media(max-width:620px)" in js


def test_help_bundle_rejects_misleading_self_service_and_identity_claims():
    js = HELP_ENTRY.read_text(encoding="utf-8")

    for forbidden in (
        "integration card",
        "карточки интеграции",
        "object or gateway card",
        "project integration settings",
        "Use a unique ID from",
        "Используйте уникальный ID",
    ):
        assert forbidden not in js
    assert "approve the displayed Device Authorization code" in js
    assert "подтвердите показанный Device Authorization код" in js
    assert "controller securely obtains its own MQTT identity" in js
    assert "контроллер безопасно получит собственную MQTT identity" in js
    assert "This is tooling, not a Manager screen" in js
    assert "Это tooling, а не экран Manager" in js


def test_extension_language_control_follows_homeui_and_switches_locally_for_all_roles():
    js = ENTRY.read_text(encoding="utf-8")

    assert 'String(context.i18n.language || "").toLowerCase().startsWith("en") ? "en" : "ru"' in js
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
