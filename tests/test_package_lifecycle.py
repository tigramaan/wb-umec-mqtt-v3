from pathlib import Path


ROOT = Path(__file__).parents[1]
AUTOPKGTEST = ROOT / "packaging" / "debian" / "tests"


def test_package_lifecycle_entrypoint_runs_existing_regression_suites():
    script = (AUTOPKGTEST / "package-lifecycle").read_text(encoding="utf-8")

    assert "tests/test_package.py" in script
    assert "tests/test_package_lifecycle.py" in script
    assert (ROOT / "tests" / "test_package.py").is_file()
    assert (ROOT / "tests" / "test_package_lifecycle.py").is_file()


def test_clean_install_gate_verifies_extension_contract_after_boot():
    script = (AUTOPKGTEST / "clean-install").read_text(encoding="utf-8")

    assert "WB_ACCEPT_PHYSICAL_CLEAN_INSTALL" in script
    assert "systemctl is-enabled wb-umec-mqtt-v3-agent.service" in script
    assert "systemctl is-active wb-umec-mqtt-v3-agent.service" in script
    assert "nginx -t" in script
    assert "/extensions/umec-mqtt-v3" in script
    assert "/api/integrations/umec-mqtt-v3/context" in script
    assert "X-Homeui-Extension-Id" in script
    assert "X-Homeui-User-Role" in script


def test_package_control_template_version_matches_project_source_of_truth():
    import tomllib

    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    control = (ROOT / "packaging" / "debian" / "control").read_text(encoding="utf-8")

    assert f"Version: {version}" in control
