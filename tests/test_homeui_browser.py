import os
import shutil
import subprocess

import pytest


def test_homeui_behavior_in_real_chromium_dom():
    chromium = shutil.which("chromium") or "/opt/dev-tools/bin/chromium"
    if not os.path.exists(chromium):
        pytest.skip("Chromium is unavailable")
    result = subprocess.run(
        ["node", "tests/homeui_browser_test.mjs"],
        env={**os.environ, "CHROMIUM": chromium},
        text=True,
        capture_output=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "10 passed" in result.stdout
