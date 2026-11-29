from pathlib import Path
import os
import subprocess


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
    assert "/umec-mqtt-v3/entry.js" in script
    assert "/umec-mqtt-v3/api/context" in script
    assert "X-Umec-Request: 1" in script
    assert "check-compatibility" in script
    assert "--unix-socket" not in script


def test_package_control_template_version_matches_project_source_of_truth():
    import tomllib

    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    control = (ROOT / "packaging" / "debian" / "control").read_text(encoding="utf-8")

    assert f"Version: {version}" in control


def test_compatibility_requires_stock_wb_2609_and_homeui_2_248_1(tmp_path):
    root = tmp_path / "root"
    launcher = root / "usr/bin/wb-homeui-backend"
    nginx_config = root / "usr/share/wb-mqtt-homeui/nginx/default.conf"
    launcher.parent.mkdir(parents=True)
    launcher.write_text("#!/bin/sh\n", encoding="utf-8")
    launcher.chmod(0o755)
    nginx_config.parent.mkdir(parents=True)
    nginx_config.write_text("# HomeUI\n", encoding="utf-8")
    release = tmp_path / "wb-release"
    release.write_text('RELEASE_NAME="wb-2609"\nTARGET="wb8/trixie"\n', encoding="utf-8")
    script = ROOT / "packaging/root/usr/lib/wb-umec-mqtt-v3-agent/check-compatibility"

    def run(version):
        return subprocess.run(
            ["/bin/sh", str(script)],
            text=True,
            capture_output=True,
            env={**os.environ, "WB_RELEASE_FILE": str(release), "WB_COMPAT_ROOT": str(root), "WB_HOMEUI_VERSION": version},
        )

    assert run("2.248.1-wb104").returncode == 0
    assert run("2.248.1-wb105").returncode == 0
    assert run("2.248.1-wb103").returncode == 78
    assert run("2.248.2").returncode == 78
    assert run("2.238.6").returncode == 78
    release.write_text('RELEASE_NAME="wb-2606"\nTARGET="wb8/bullseye"\n', encoding="utf-8")
    assert run("2.248.1-wb104").returncode == 78
    release.write_text('RELEASE_NAME="wb-2609"\nTARGET="wb8/trixie"\n', encoding="utf-8")
    nginx_config.unlink()
    assert run("2.248.1-wb104").returncode == 78
