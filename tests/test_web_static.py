import json
import re
from pathlib import Path


MANIFEST = Path("packaging/root/usr/share/wb-mqtt-homeui/extensions.d/umec-mqtt-v3.json")
ENTRY = Path("packaging/root/usr/share/wb-mqtt-homeui/extensions/umec-mqtt-v3/entry.js")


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
        "PUT /config",
        "PUT /modules",
    }


def test_extension_bundle_i18n_payload_and_no_legacy_terms():
    js = ENTRY.read_text(encoding="utf-8")
    en = set(re.findall(r"\n    ([a-zA-Z][a-zA-Z0-9]*):", js.split("  ru: {", 1)[0]))
    ru = set(re.findall(r"\n    ([a-zA-Z][a-zA-Z0-9]*):", js.split("  ru: {", 1)[1].split("\n  }", 1)[0]))
    assert en == ru
    assert "api/v3" not in js
    assert "Authorization" not in js
    assert "token" not in js.lower()
    assert "8088" not in js
    assert "socket_path" not in js
    assert "local_mqtt" not in js
    assert "localHost" not in js
    assert "localPort" not in js
    assert "MQTT Host" not in js
    assert "MQTT Port" not in js
    assert js.count('input(t("host")') == 1
    assert js.count('input(t("port")') == 1
    assert "export default UmecPage" in js
