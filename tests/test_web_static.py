import json
import re
from pathlib import Path


EXTENSION_DIR = Path("packaging/root/usr/share/wb-mqtt-homeui/extensions/umec-mqtt-v3")
ENTRY = EXTENSION_DIR / "entry.js"
MESSAGES = EXTENSION_DIR / "messages.js"
UI_STATE = EXTENSION_DIR / "ui-state.js"
STYLES = EXTENSION_DIR / "styles.js"
MENU = Path("packaging/root/usr/share/wb-mqtt-homeui/custom-menu/umec-mqtt-v3.json")
PROXY = Path("packaging/root/usr/share/wb-mqtt-homeui/nginx/includes/umec-mqtt-v3.conf")


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _bundle() -> str:
    return "\n".join(_text(path) for path in (ENTRY, MESSAGES, UI_STATE, STYLES))


def _catalog_keys(section: str) -> set[str]:
    return set(re.findall(r"^    ([a-zA-Z][a-zA-Z0-9]*):", section, re.MULTILINE))


def test_homeui_stock_integration_is_linked_and_uses_an_authenticated_unix_api():
    section, = json.loads(_text(MENU))
    assert section["id"] == "integrations"
    item, = section["children"]
    assert (item["id"], item["url"], item["requiredRole"]) == ("umec-mqtt-v3", "/umec-mqtt-v3/", "user")
    proxy = _text(PROXY)
    assert "auth_request /auth/check;" in proxy
    assert "proxy_pass_request_headers off;" in proxy
    assert "unix:/run/wb-umec-mqtt-v3-agent/homeui.sock" in proxy
    assert 'src="./app.js"' in _text(EXTENSION_DIR / "index.html")
    assert '"X-Umec-Request": "1"' in _text(EXTENSION_DIR / "app.js")


def test_homeui_bundle_is_package_owned_and_modular():
    assert {path.name for path in EXTENSION_DIR.iterdir() if path.is_file()} == {
        "entry.js",
        "app.js",
        "index.html",
        "messages.js",
        "styles.js",
        "ui-state.js",
    }
    entry = _text(ENTRY)
    assert 'from "./messages.js"' in entry
    assert 'from "./styles.js"' in entry
    assert 'from "./ui-state.js"' in entry
    assert "export default UmecPage" in entry
    assert not (EXTENSION_DIR / "homeui-bridge.js").exists()
    assert not (EXTENSION_DIR / "help.js").exists()


def test_homeui_bundle_has_no_admin_fallback_public_runtime_or_legacy_controls():
    bundle = _bundle()
    for forbidden in (
        "isAdmin: true",
        "X-Homeui-User-Role-Fallback",
        "homeui-bridge.js",
        "Authorization:",
        "bearer",
        "8088",
        "bind_host",
        "bindHost",
        "local_mqtt",
        "localHost",
        "localPort",
        "Advanced diagnostics",
        "Расширенная диагностика",
        "window.confirm",
    ):
        assert forbidden not in bundle
    assert 'context.contractVersion === 1 && context.role === "admin"' in bundle
    assert "context.isAdmin" not in bundle


def test_ru_en_catalogs_are_modular_complete_utf8_and_free_of_mojibake():
    source = _text(MESSAGES)
    en = source.split("  en: {", 1)[1].split("\n  },\n  ru: {", 1)[0]
    ru = source.split("\n  ru: {", 1)[1].split("\n  }\n};", 1)[0]
    assert _catalog_keys(en) == _catalog_keys(ru)
    assert len(_catalog_keys(en)) >= 80
    assert "Подключить устройство" in ru
    assert "Открыть контроллер на платформе" in ru
    assert "Connect device" in en
    assert "Open controller on platform" in en
    assert "РЎ" not in source
    assert "Рџ" not in source


def test_state_machine_separates_onboarding_operational_and_offline_identity():
    source = _text(UI_STATE)
    for phase in (
        "unconfigured",
        "requesting_code",
        "awaiting_approval",
        "profile",
        "mqtt",
        "inventory",
        "connected",
        "offline",
        "error",
    ):
        assert f'"{phase}"' in source
    assert 'Boolean(config?.platform?.provisioned)' in source
    assert 'return flow("offline", "offline", 4, true, false)' in source
    assert 'return flow("inventory", "connecting", 3' in source
    assert "progressState" in source
    assert "shouldPoll" in source


def test_canonical_asset_and_activation_links_are_server_driven_and_guarded():
    state_source = _text(UI_STATE)
    entry = _text(ENTRY)
    assert "provisioning?.assetUrl" in state_source
    assert 'url.protocol !== "https:"' in state_source
    assert "url.origin !== platform.origin" in state_source
    assert "canonicalAssetUrl(payload, state.config)" in entry
    assert "data-asset-link" in entry
    assert "data-activation-link" in entry
    assert 'referrerpolicy="no-referrer"' in entry
    assert 'href="/manager"' not in entry
    assert "window.location" not in entry


def test_primary_flow_has_only_state_relevant_lifecycle_actions():
    entry = _text(ENTRY)
    onboarding = entry.split("const renderOnboardingView", 1)[1].split("const renderConnectedView", 1)[0]
    connected = entry.split("const renderConnectedView", 1)[1].split("const renderHelpView", 1)[0]
    assert "data-connect-action" in onboarding
    assert "data-cancel-provisioning" in onboarding
    assert "data-reset-provisioning" not in onboarding
    assert "data-reset-provisioning" in connected
    assert "data-connect-action" not in connected
    assert "data-view=\"onboarding\"" in entry
    assert "data-flow-phase" in entry
    assert "data-connection-state" in entry
    assert "renderDiagnosticsPanel" not in entry


def test_homeui_role_and_language_controls_are_explicit():
    entry = _text(ENTRY)
    assert 'language: "ru"' in entry
    assert 'role="group" aria-label="${escapeHtml(t("language"))}"' in entry
    assert 'data-language="ru"' in entry
    assert 'data-language="en"' in entry
    assert 'aria-pressed="${state.language === "ru"}"' in entry
    assert 'aria-pressed="${state.language === "en"}"' in entry
    assert "if (!isAdmin || state.saving) return" in entry
    assert 'context.api.post("/provisioning-start", {origin})' in entry
    assert 'context.api.post("/provisioning-reset", {})' in entry
    assert 'context.api.post("/controls/query", {deviceId})' in entry
    assert 'context.api.put("/controls"' in entry


def test_device_and_channel_controls_are_accessible_and_unambiguous():
    entry = _text(ENTRY)
    for marker in (
        'type="checkbox" role="switch"',
        "data-module-id",
        "data-controls-id",
        "data-control-selected",
        "data-threshold",
        "data-heartbeat",
        'min="1" max="86400" step="1"',
        'min="0" step="any"',
        "data-select-all",
        "data-clear-selection",
        "data-save-controls",
        "data-back",
        "aria-busy",
    ):
        assert marker in entry
    row = entry.split("function deviceRow", 1)[1].split("function controlRow", 1)[0]
    assert "configureChannels" in row
    assert 'item.published ? `<button' in row
    assert 't("connectDevice")' not in row
    assert 't("disconnect")' not in row


def test_layout_contract_covers_accessibility_overflow_and_reduced_motion():
    css = _text(STYLES)
    for marker in (
        "font-family:var(--font-family,system-ui,-apple-system,BlinkMacSystemFont",
        "letter-spacing:0",
        "min-height:44px",
        "max-width:100%",
        "overflow-wrap:anywhere",
        "focus-visible",
        "@media(max-width:900px)",
        "@media(max-width:760px)",
        "@media(max-width:520px)",
        "@media(prefers-reduced-motion:reduce)",
    ):
        assert marker in css
    assert "width:100vw" not in css
    assert "font-size:" in css
    assert "vw" not in css


def test_disconnect_dialog_is_accessible_and_retains_failure_state():
    entry = _text(ENTRY)
    assert 'role="dialog"' in entry
    assert 'aria-modal="true"' in entry
    assert "data-disconnect-cancel" in entry
    assert "data-disconnect-confirm" in entry
    assert 'event.key === "Escape"' in entry
    assert 'event.key !== "Tab"' in entry
    assert "state.disconnectError = true" in entry
    assert "dialog.showModal()" in entry
