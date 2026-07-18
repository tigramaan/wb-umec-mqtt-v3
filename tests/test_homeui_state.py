import shutil
import subprocess

import pytest


def test_homeui_state_machine_contract():
    if shutil.which("node") is None:
        pytest.skip("Node.js is unavailable")
    result = subprocess.run(
        ["node", "tests/homeui_state_test.mjs"],
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "9 states passed" in result.stdout
