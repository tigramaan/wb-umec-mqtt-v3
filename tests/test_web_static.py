import re
import os
import shutil
from pathlib import Path

import pytest

from umec_agent.config import AgentConfig, LocalMqttConfig, PlatformMqttConfig, WebUiConfig
from umec_agent.http import UmecHttpServer


WEB_ROOT = Path("packaging/root/usr/share/wb-umec-mqtt-v3-agent/web").resolve()
VISUAL_DESKTOP = Path("/tmp/umec-task-066-webui-desktop.png")
VISUAL_MOBILE = Path("/tmp/umec-task-066-webui-mobile.png")


def test_static_ui_has_complete_language_catalog_and_no_external_assets():
    html = (WEB_ROOT / "index.html").read_text(encoding="utf-8")
    js = (WEB_ROOT / "assets/app.js").read_text(encoding="utf-8")

    keys = set(re.findall(r'data-i18n="([^"]+)"', html))
    en = set(re.findall(r"\n    ([a-zA-Z][a-zA-Z0-9]*):", js.split("  ru: {", 1)[0]))
    ru = set(re.findall(r"\n    ([a-zA-Z][a-zA-Z0-9]*):", js.split("  ru: {", 1)[1].split("\n  }", 1)[0]))

    assert keys <= en
    assert keys <= ru
    assert en == ru
    assert "http://" not in html + js
    assert "https://" not in html + js
    assert "/api/v1" not in html + js
    assert "/v1" not in html + js
    assert "AbortController" in js
    assert "state.loadController" in js
    assert "setInterval(loadAll" in js
    assert "visibilitychange" in js


def test_static_ui_visual_smoke_desktop_and_mobile(tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")

    server = UmecHttpServer(
        config=AgentConfig(
            local_mqtt=LocalMqttConfig(),
            platform=PlatformMqttConfig(host="iot.umec.space", tenant="tenant-a", device_id="wb", tls=False),
            web=WebUiConfig(enabled=True, host="127.0.0.1", port=0, token="web-token"),
        ),
        config_path=tmp_path / "config.json",
        secret_path=tmp_path / "secret.json",
        status_provider=lambda: {},
        web_root=WEB_ROOT,
    )
    server.start()
    try:
        host, port = server.server_address
        with playwright.sync_playwright() as p:
            executable = os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE") or shutil.which("chromium")
            launch_args = {"executable_path": executable} if executable else {}
            browser = p.chromium.launch(**launch_args)
            page = browser.new_page(viewport={"width": 1366, "height": 900})
            page.goto(f"http://{host}:{port}/")
            page.screenshot(path=str(VISUAL_DESKTOP), full_page=True)
            assert page.locator("h1").bounding_box()["width"] > 100
            page.set_viewport_size({"width": 390, "height": 844})
            page.screenshot(path=str(VISUAL_MOBILE), full_page=True)
            assert page.locator("form").bounding_box()["width"] <= 390
            browser.close()
    finally:
        server.stop()
