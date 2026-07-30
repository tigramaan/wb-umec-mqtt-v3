import os
import shutil
import subprocess
from pathlib import Path

import pytest


def test_homeui_behavior_in_real_chromium_dom():
    candidates = [
        os.environ.get("CHROMIUM"),
        shutil.which("google-chrome"),
        shutil.which("google-chrome-stable"),
        shutil.which("chromium"),
        "/opt/dev-tools/bin/chromium",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ]
    chromium = next((candidate for candidate in candidates if candidate and Path(candidate).exists()), None)
    if chromium is None:
        pytest.skip("Chromium is unavailable")
    result = subprocess.run(
        ["node", "tests/homeui_browser_test.mjs"],
        env={**os.environ, "CHROMIUM": chromium},
        text=True,
        capture_output=True,
        timeout=180,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "7 passed" in result.stdout
