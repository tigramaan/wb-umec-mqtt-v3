import ast
import gzip
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

from tools.build_deb import _validate_staged_python_package


def _ar_members(path):
    data = path.read_bytes()
    assert data.startswith(b"!<arch>\n")
    offset = 8
    members = {}
    while offset < len(data):
        header = data[offset : offset + 60]
        name = header[:16].decode("ascii").strip().rstrip("/")
        size = int(header[48:58].decode("ascii").strip())
        offset += 60
        members[name] = data[offset : offset + size]
        offset += size + (size % 2)
    return members


def _tar_names(blob):
    with gzip.GzipFile(fileobj=io.BytesIO(blob)) as gz:
        tar_bytes = gz.read()
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:") as tar:
        return {member.name: member for member in tar.getmembers()}


def _control_text(blob):
    with tarfile.open(fileobj=io.BytesIO(gzip.decompress(blob))) as tar:
        return tar.extractfile("control").read().decode("utf-8")


def _control_member_text(blob, name):
    with tarfile.open(fileobj=io.BytesIO(gzip.decompress(blob))) as tar:
        return tar.extractfile(name).read().decode("utf-8")


def _extract_data_tree(deb: Path, dest: Path) -> None:
    members = _ar_members(deb)
    with tarfile.open(fileobj=io.BytesIO(gzip.decompress(members["data.tar.gz"]))) as tar:
        tar.extractall(dest)


def _write_paho_stub(root: Path) -> Path:
    package = root / "paho/mqtt"
    package.mkdir(parents=True)
    (root / "paho/__init__.py").write_text("", encoding="utf-8")
    (package / "__init__.py").write_text("", encoding="utf-8")
    (package / "client.py").write_text(
        "MQTT_ERR_SUCCESS = 0\n"
        "MQTT_ERR_NO_CONN = 4\n"
        "class Client:\n"
        "    def __init__(self, *args, **kwargs):\n"
        "        pass\n",
        encoding="utf-8",
    )
    return root


def _project_version() -> str:
    text = Path("pyproject.toml").read_text(encoding="utf-8")
    return re.search(r'^version = "([^"]+)"$', text, re.MULTILINE).group(1)


def _built_deb(out: Path) -> Path:
    subprocess.run([sys.executable, "tools/build_deb.py", "--output-dir", str(out)], check=True)
    return out / f"wb-umec-mqtt-v3-agent_{_project_version()}_all.deb"


def test_ignored_bytecode_does_not_change_artifact(tmp_path):
    first = tmp_path / "first"
    second = tmp_path / "second"
    deb1 = _built_deb(first)
    cache = Path("src/umec_agent/__pycache__")
    cache.mkdir(exist_ok=True)
    injected = cache / "injected.cpython-999.pyc"
    injected.write_bytes(b"local-bytecode-must-never-be-an-input")
    try:
        deb2 = _built_deb(second)
    finally:
        injected.unlink()
    assert deb1.read_bytes() == deb2.read_bytes()


def _write_maintainer_command_stub(bin_dir: Path, name: str) -> None:
    variable = "STUB_" + name.upper().replace("-", "_") + "_EXIT"
    script = (
        "#!/bin/sh\n"
        f"printf '{name}' >> \"$COMMAND_LOG\"\n"
        "for arg do printf ' <%s>' \"$arg\" >> \"$COMMAND_LOG\"; done\n"
        "printf '\\n' >> \"$COMMAND_LOG\"\n"
    )
    if name == "deb-systemd-helper":
        script += (
            "action=$1\n"
            "[ \"$action\" = --quiet ] && action=$2\n"
            "if [ \"$action\" = was-enabled ]; then\n"
            "  exit \"${STUB_WAS_ENABLED_EXIT:-0}\"\n"
            "fi\n"
        )
    script += f'exit "${{{variable}:-0}}"\n'
    path = bin_dir / name
    path.write_text(script, encoding="utf-8")
    path.chmod(0o755)


def _run_postinst(
    tmp_path: Path,
    *args: str,
    systemctl: bool = True,
    systemd_running: str = "0",
    was_enabled: bool = True,
    failures: tuple[str, ...] = (),
):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    commands = ["adduser", "deb-systemd-helper", "deb-systemd-invoke", "getent", "nginx", "rm"]
    if systemctl:
        commands.append("systemctl")
    for name in commands:
        _write_maintainer_command_stub(bin_dir, name)

    log = tmp_path / "commands.log"
    env = {
        "PATH": str(bin_dir),
        "COMMAND_LOG": str(log),
        "STUB_WAS_ENABLED_EXIT": "0" if was_enabled else "1",
        "WB_SYSTEMD_RUNNING": systemd_running,
    }
    for name in failures:
        env["STUB_" + name.upper().replace("-", "_") + "_EXIT"] = "1"
    result = subprocess.run(
        ["/bin/sh", "packaging/debian/postinst", *args],
        check=False,
        text=True,
        capture_output=True,
        env=env,
    )
    return result, log.read_text(encoding="utf-8").splitlines()


def _run_lifecycle_script(tmp_path: Path, script: str, *args: str, systemd_running: str = "0"):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name in ("deb-systemd-helper", "deb-systemd-invoke", "systemctl", "nginx", "rm"):
        _write_maintainer_command_stub(bin_dir, name)
    log = tmp_path / "commands.log"
    result = subprocess.run(
        ["/bin/sh", f"packaging/debian/{script}", *args],
        check=False,
        text=True,
        capture_output=True,
        env={"PATH": str(bin_dir), "COMMAND_LOG": str(log), "WB_SYSTEMD_RUNNING": systemd_running},
    )
    return result, log.read_text(encoding="utf-8").splitlines()


def _clean_package_env(root: Path, paho_stub: Path, home: Path) -> dict[str, str]:
    return {
        "HOME": str(home),
        "LC_ALL": "C",
        "PATH": "/usr/bin:/bin",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONNOUSERSITE": "1",
        "PYTHONPATH": os.pathsep.join([str(root / "usr/lib/python3/dist-packages"), str(paho_stub)]),
    }


def _simulate_apt_install(deb: Path, packages_fixture: Path, tmp_path: Path):
    repo = tmp_path / "repo"
    lists = tmp_path / "state/lists"
    archives = tmp_path / "cache/archives"
    repo.mkdir(parents=True)
    (lists / "partial").mkdir(parents=True)
    (archives / "partial").mkdir(parents=True)
    shutil.copy2(packages_fixture, repo / "Packages")
    sources = tmp_path / "sources.list"
    sources.write_text(f"deb [trusted=yes] file:{repo} ./\n", encoding="utf-8")
    status = tmp_path / "status"
    status.write_text("", encoding="utf-8")
    options = [
        "-o", f"Dir::Etc::sourcelist={sources}",
        "-o", "Dir::Etc::sourceparts=-",
        "-o", f"Dir::State::status={status}",
        "-o", f"Dir::State::lists={lists}",
        "-o", f"Dir::Cache::archives={archives}",
        "-o", f"Dir::Cache::pkgcache={tmp_path / 'cache/pkgcache.bin'}",
        "-o", f"Dir::Cache::srcpkgcache={tmp_path / 'cache/srcpkgcache.bin'}",
        "-o", "APT::Get::List-Cleanup=0",
    ]
    subprocess.run(
        ["apt-get", *options, "update"],
        check=True,
        text=True,
        capture_output=True,
    )
    return subprocess.run(
        ["apt-get", *options, "--simulate", "--no-download", "install", str(deb)],
        check=False,
        text=True,
        capture_output=True,
    )


REMOVED_PACKAGE_PATHS = (
    "etc/" + "wb-" + "rules/" + "umec_agent_" + "control.js",
    "usr/lib/python3/dist-packages/umec_agent/" + "http_" + "api.py",
    "usr/bin/umec-agent",
    "usr/bin/umec-agent-setup",
    "etc/systemd/system/umec-agent.service",
    "usr/share/umec-agent/web/index.html",
    "usr/share/wb-umec-mqtt-v3-agent",
    "usr/share/wb-umec-mqtt-v3-agent/web",
    "usr/share/wb-umec-mqtt-v3-agent/web/assets",
    "usr/share/wb-umec-mqtt-v3-agent/web/index.html",
)

REMOVED_METADATA_TERMS = (
    "cu" + "rl",
    "v" + "1",
    "leg" + "acy",
)

REMOVED_TREE_TERMS = (
    "ble_" + "advertising",
    "cloud_" + "connected",
    "mqtt_" + "connected",
    "included_" + "map",
    "umec_agent_" + "control",
    "http_" + "api",
)


def _tracked_product_files():
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        ["git", "ls-files", "README.md", "docs", "packaging", "src", "tools"],
        cwd=root,
        check=True,
        text=True,
        capture_output=True,
    )
    return [path for line in result.stdout.splitlines() if (path := root / line).exists()]


def test_debian_package_content_modes_version_and_reproducibility(tmp_path):
    out = tmp_path / "dist"
    deb = _built_deb(out)
    first = deb.read_bytes()
    deb = _built_deb(out)
    assert deb.read_bytes() == first

    members = _ar_members(deb)
    assert set(members) == {"debian-binary", "control.tar.gz", "data.tar.gz"}
    control_members = _tar_names(members["control.tar.gz"])
    data_members = _tar_names(members["data.tar.gz"])
    assert control_members["control"].mode == 0o644
    assert control_members["postinst"].mode == 0o755
    assert data_members["usr/bin/wb-umec-mqtt-v3-agent"].mode == 0o755
    assert data_members["usr/bin/wb-umec-mqtt-v3-agent-setup"].mode == 0o755
    assert "usr/lib/python3/dist-packages/umec_agent/protocol.py" in data_members
    assert "usr/lib/python3/dist-packages/umec_agent/http.py" in data_members
    assert "lib/systemd/system/wb-umec-mqtt-v3-agent.service" in data_members
    assert data_members["usr/lib/wb-umec-mqtt-v3-agent/check-compatibility"].mode == 0o755
    assert "etc/umec/wb-umec-mqtt-v3-agent.json.example" in data_members
    assert "usr/share/wb-mqtt-homeui/extensions.d/umec-mqtt-v3.json" not in data_members
    assert "usr/share/wb-mqtt-homeui/custom-menu/umec-mqtt-v3.json" in data_members
    assert "usr/share/wb-mqtt-homeui/extensions.d/umec-mqtt-v3-help.json" not in data_members
    assert "usr/share/wb-mqtt-homeui/custom-menu/umec-mqtt-v3-navigation.json" not in data_members
    assert "usr/share/wb-mqtt-homeui/extensions/umec-mqtt-v3/homeui-bridge.js" not in data_members
    assert "usr/share/wb-mqtt-homeui/nginx/includes/wb-umec-mqtt-v3-nginx.conf" not in data_members
    assert "usr/share/wb-mqtt-homeui/nginx/includes/umec-mqtt-v3.conf" in data_members
    assert "usr/share/wb-mqtt-homeui/extensions/umec-mqtt-v3/index.html" in data_members
    assert "usr/share/wb-mqtt-homeui/extensions/umec-mqtt-v3/app.js" in data_members
    assert "usr/share/wb-mqtt-homeui/extensions/umec-mqtt-v3/entry.js" in data_members
    assert "usr/share/wb-mqtt-homeui/extensions/umec-mqtt-v3/messages.js" in data_members
    assert "usr/share/wb-mqtt-homeui/extensions/umec-mqtt-v3/styles.js" in data_members
    assert "usr/share/wb-mqtt-homeui/extensions/umec-mqtt-v3/ui-state.js" in data_members
    assert "usr/share/wb-mqtt-homeui/extensions/umec-mqtt-v3/help.js" not in data_members
    agent_service_text = _control_member_text(
        members["data.tar.gz"],
        "usr/lib/python3/dist-packages/umec_agent/service.py",
    )
    assert "from .http import UmecHomeUiSocketServer" in agent_service_text
    assert "from .provisioning import ProvisioningCoordinator" in agent_service_text
    assert "http_api" not in agent_service_text
    assert "AgentHttpServer" not in agent_service_text
    assert "umec-agent" not in agent_service_text
    homeui_text = "\n".join(
        _control_member_text(
            members["data.tar.gz"],
            f"usr/share/wb-mqtt-homeui/extensions/umec-mqtt-v3/{name}",
        )
        for name in ("entry.js", "messages.js", "styles.js", "ui-state.js")
    )
    assert "Disconnecting" in homeui_text
    assert "Отключение" in homeui_text
    assert "Advanced diagnostics" not in homeui_text
    assert "Расширенная диагностика" not in homeui_text
    assert "local_mqtt" not in homeui_text
    assert "localHost" not in homeui_text
    assert "localPort" not in homeui_text
    assert not any("__pycache__" in name or name.endswith(".pyc") for name in data_members)
    service_text = _control_member_text(
        members["data.tar.gz"],
        "lib/systemd/system/wb-umec-mqtt-v3-agent.service",
    )
    assert "RestartPreventExitStatus=78" in service_text
    control_text = _control_text(members["control.tar.gz"])
    assert f"Version: {_project_version()}" in control_text
    assert "python3-paho-mqtt (>= 1.5.1-1)" in control_text
    assert "python3-cryptography" in control_text
    dependencies = re.search(r"^Depends: (.+)$", control_text, re.MULTILINE).group(1).split(", ")
    assert [dependency for dependency in dependencies if dependency.startswith("wb-")] == [
        "wb-mqtt-homeui (>= 2.248.1-wb104)",
        "wb-mqtt-homeui (<< 2.248.2~)",
    ]
    assert "python3-paho-mqtt (>= 1.6)" not in control_text
    assert "python3-paho-mqtt (>= 2.0)" not in control_text
    postinst_text = _control_member_text(members["control.tar.gz"], "postinst")
    assert "rm -rf /usr/lib/python3/dist-packages/umec_agent/__pycache__" in postinst_text
    assert "find /usr/lib/python3/dist-packages" not in postinst_text
    assert "rm -rf /usr/lib/python3/dist-packages/__pycache__" not in postinst_text


def test_postinst_first_install_enables_reloads_and_starts(tmp_path):
    result, commands = _run_postinst(tmp_path, "configure")

    assert result.returncode == 0, result.stderr
    assert commands == [
        "deb-systemd-helper <enable> <wb-umec-mqtt-v3-agent.service>",
        "systemctl <--system> <daemon-reload>",
        "deb-systemd-invoke <start> <wb-umec-mqtt-v3-agent.service>",
        "rm <-rf> </usr/lib/python3/dist-packages/umec_agent/__pycache__>",
    ]


def test_postinst_reinstall_after_remove_enables_service_again(tmp_path):
    result, commands = _run_postinst(tmp_path, "configure", was_enabled=False)

    assert result.returncode == 0, result.stderr
    assert "deb-systemd-helper <enable> <wb-umec-mqtt-v3-agent.service>" in commands
    assert not any("was-enabled" in command for command in commands)


def test_postinst_upgrade_reloads_and_restarts_enabled_service(tmp_path):
    result, commands = _run_postinst(tmp_path, "configure", "0.2.5")

    assert result.returncode == 0, result.stderr
    assert "deb-systemd-helper <enable> <wb-umec-mqtt-v3-agent.service>" in commands
    assert "systemctl <--system> <daemon-reload>" in commands
    assert "deb-systemd-invoke <restart> <wb-umec-mqtt-v3-agent.service>" in commands
    assert "systemctl <reload> <nginx.service>" not in commands
    assert not any("<start>" in command for command in commands)


def test_postinst_validates_and_reloads_nginx_on_running_systemd(tmp_path):
    result, commands = _run_postinst(tmp_path, "configure", "0.5.10", systemd_running="1")

    assert result.returncode == 0, result.stderr
    assert commands.index("nginx <-t>") < commands.index("systemctl <reload> <nginx.service>")
    assert not any("wb-homeui-backend.service" in command for command in commands)


def test_postinst_rejects_invalid_nginx_configuration_before_reload(tmp_path):
    result, commands = _run_postinst(tmp_path, "configure", systemd_running="1", failures=("nginx",))
    assert result.returncode != 0
    assert "nginx <-t>" in commands
    assert "systemctl <reload> <nginx.service>" not in commands


def test_postinst_upgrade_preserves_disabled_or_masked_policy(tmp_path):
    result, commands = _run_postinst(tmp_path, "configure", "0.2.5", was_enabled=False)

    assert result.returncode == 0, result.stderr
    assert "deb-systemd-helper <update-state> <wb-umec-mqtt-v3-agent.service>" in commands
    assert not any("<enable>" in command for command in commands)
    # deb-systemd-invoke applies policy-rc.d and skips a disabled/masked inactive unit.
    assert "deb-systemd-invoke <restart> <wb-umec-mqtt-v3-agent.service>" in commands


def test_postinst_without_systemctl_is_nonfatal_and_does_not_invoke_service(tmp_path):
    result, commands = _run_postinst(tmp_path, "configure", systemctl=False)

    assert result.returncode == 0, result.stderr
    assert "deb-systemd-helper <enable> <wb-umec-mqtt-v3-agent.service>" in commands
    assert not any(command.startswith("systemctl ") for command in commands)
    assert not any(command.startswith("deb-systemd-invoke ") for command in commands)


def test_postinst_service_management_failures_are_nonfatal(tmp_path):
    result, commands = _run_postinst(
        tmp_path,
        "configure",
        failures=("deb-systemd-helper", "systemctl", "deb-systemd-invoke"),
    )

    assert result.returncode == 0, result.stderr
    assert "deb-systemd-helper <enable> <wb-umec-mqtt-v3-agent.service>" in commands
    assert "systemctl <--system> <daemon-reload>" in commands
    assert "deb-systemd-invoke <start> <wb-umec-mqtt-v3-agent.service>" in commands
    assert commands[-1] == "rm <-rf> </usr/lib/python3/dist-packages/umec_agent/__pycache__>"


def test_postrm_purge_removes_atomic_configuration_state():
    postrm = Path("packaging/debian/postrm").read_text(encoding="utf-8")

    assert 'if [ "$1" = "purge" ]; then' in postrm
    assert "rm -f /etc/umec/.wb-umec-mqtt-v3-agent.json.current" in postrm
    assert "rm -rf /etc/umec/.wb-umec-mqtt-v3-agent.json.generations" in postrm


def test_prerm_remove_stops_service_and_preserves_enable_policy(tmp_path):
    result, commands = _run_lifecycle_script(tmp_path, "prerm", "remove")

    assert result.returncode == 0, result.stderr
    assert commands == ["deb-systemd-invoke <stop> <wb-umec-mqtt-v3-agent.service>"]


def test_remove_is_fail_closed_until_server_accepts_identity_revocation():
    prerm = Path("packaging/debian/prerm").read_text(encoding="utf-8")
    postrm = Path("packaging/debian/postrm").read_text(encoding="utf-8")

    assert "python3 -m umec_agent.self_revocation" in prerm
    remove_block = prerm.split("remove)", 1)[1].split(";;", 1)[0]
    assert remove_block.index("decommission_identity") < remove_block.index("stop_agent")
    assert "WB_UMEC_FORCE_LOCAL_PURGE" in prerm
    assert "WB_UMEC_FORCE_LOCAL_PURGE" in postrm
    assert "Refusing to purge an active UMEC identity" in postrm


def test_prerm_upgrade_stops_but_does_not_disable_service(tmp_path):
    result, commands = _run_lifecycle_script(tmp_path, "prerm", "upgrade", "0.5.9")

    assert result.returncode == 0, result.stderr
    assert commands == ["deb-systemd-invoke <stop> <wb-umec-mqtt-v3-agent.service>"]


def test_postrm_remove_reloads_nginx_without_the_removed_include(tmp_path):
    result, commands = _run_lifecycle_script(tmp_path, "postrm", "remove", systemd_running="1")

    assert result.returncode == 0, result.stderr
    assert commands == [
        "systemctl <daemon-reload>",
        "nginx <-t>",
        "systemctl <reload> <nginx.service>",
    ]


def test_postrm_purge_refreshes_stock_services_then_removes_identity(tmp_path):
    result, commands = _run_lifecycle_script(tmp_path, "postrm", "purge", systemd_running="1")

    assert result.returncode == 0, result.stderr
    assert commands[:3] == [
        "systemctl <daemon-reload>",
        "nginx <-t>",
        "systemctl <reload> <nginx.service>",
    ]
    assert commands[3:] == [
        "deb-systemd-helper <disable> <wb-umec-mqtt-v3-agent.service>",
        "rm <-rf> </var/lib/wb-umec-mqtt-v3-agent>",
        "rm <-f> </etc/umec/wb-umec-mqtt-v3-agent.json>",
        "rm <-f> </etc/umec/wb-umec-mqtt-v3-agent.secret.json>",
        "rm <-f> </etc/umec/.wb-umec-mqtt-v3-agent.json.current>",
        "rm <-rf> </etc/umec/.wb-umec-mqtt-v3-agent.json.generations>",
    ]


def test_debian_package_apt_dependency_resolution(tmp_path):
    out = tmp_path / "dist"
    deb = _built_deb(out)
    fixtures = Path(__file__).parent / "fixtures/apt"

    compatible = _simulate_apt_install(deb, fixtures / "compatible.Packages", tmp_path / "compatible")
    assert compatible.returncode == 0, compatible.stderr

    old = _simulate_apt_install(deb, fixtures / "old-homeui.Packages", tmp_path / "old")
    assert old.returncode != 0
    assert "wb-mqtt-homeui" in old.stdout + old.stderr
    assert "2.248.1-wb104" in old.stdout + old.stderr


def test_debian_package_systemd_entrypoint_runs_from_clean_extracted_tree(tmp_path):
    out = tmp_path / "dist"
    deb = _built_deb(out)

    root = tmp_path / "installed"
    _extract_data_tree(deb, root)
    package_dir = root / "usr/lib/python3/dist-packages/umec_agent"
    assert (package_dir / "http.py").is_file()
    assert not (package_dir / ("http_" + "api.py")).exists()

    unit = (root / "lib/systemd/system/wb-umec-mqtt-v3-agent.service").read_text(encoding="utf-8")
    exec_start = re.search(r"^ExecStart=(\S+) --stock-homeui$", unit, re.MULTILINE).group(1)
    packaged_launcher = root / exec_start.removeprefix("/")
    assert packaged_launcher.is_file()
    assert packaged_launcher.read_text(encoding="utf-8").splitlines()[-1] == (
        'exec /usr/bin/python3 -m umec_agent.service "$@"'
    )

    paho_stub = _write_paho_stub(tmp_path / "paho-stub")
    result = subprocess.run(
        ["/bin/sh", str(packaged_launcher), "--help"],
        check=True,
        text=True,
        capture_output=True,
        cwd=tmp_path,
        env=_clean_package_env(root, paho_stub, tmp_path / "home"),
    )
    assert "Run UMEC MQTT v3 WirenBoard agent" in result.stdout


def test_debian_package_python39_syntax_and_import_smoke(tmp_path):
    deb = _built_deb(tmp_path / "dist")
    root = tmp_path / "extracted-root"
    _extract_data_tree(deb, root)
    package_dir = root / "usr/lib/python3/dist-packages/umec_agent"

    # The source retains its Python 3.9 syntax floor independently of OS packaging.
    sources = sorted(package_dir.glob("*.py"))
    assert sources
    for source in sources:
        compile(
            ast_parse_python39(source.read_text(encoding="utf-8"), str(source)),
            str(source),
            "exec",
        )

    python39 = shutil.which("python3.9")
    if python39 is None:
        return
    result = subprocess.run(
        [python39, "-m", "umec_agent.service", "--help"],
        check=True,
        text=True,
        capture_output=True,
        cwd=tmp_path,
        env=_clean_package_env(root, _write_paho_stub(tmp_path / "paho39-stub"), tmp_path / "home39"),
    )
    assert "Run UMEC MQTT v3 WirenBoard agent" in result.stdout


def ast_parse_python39(source: str, filename: str):
    return ast.parse(source, filename=filename, feature_version=(3, 9))


def test_package_builder_rejects_missing_internal_module(tmp_path):
    package = tmp_path / "umec_agent"
    package.mkdir()
    (package / "service.py").write_text("from .missing_runtime_module import Server\n", encoding="utf-8")

    with pytest.raises(RuntimeError, match="misses internal module 'missing_runtime_module'"):
        _validate_staged_python_package(package)


def test_debian_package_excludes_removed_control_surface(tmp_path):
    out = tmp_path / "dist"
    deb = _built_deb(out)

    members = _ar_members(deb)
    data_members = _tar_names(members["data.tar.gz"])
    control_text = _control_text(members["control.tar.gz"])

    assert not any(path in data_members for path in REMOVED_PACKAGE_PATHS)
    assert not any("/api/v1" in name or "/v1" in name for name in data_members)
    menu = json.loads(_control_member_text(
        members["data.tar.gz"], "usr/share/wb-mqtt-homeui/custom-menu/umec-mqtt-v3.json"
    ))
    assert menu[0]["children"][0]["url"] == "/umec-mqtt-v3/"
    proxy = _control_member_text(members["data.tar.gz"], "usr/share/wb-mqtt-homeui/nginx/includes/umec-mqtt-v3.conf")
    assert "unix:/run/wb-umec-mqtt-v3-agent/homeui.sock" in proxy
    lowered_control = control_text.lower()
    assert not any(term.lower() in lowered_control for term in REMOVED_METADATA_TERMS)


def test_product_tree_excludes_removed_control_surface_terms():
    pattern = re.compile("|".join(re.escape(term) for term in REMOVED_TREE_TERMS), re.IGNORECASE)
    hits = []
    for path in _tracked_product_files():
        text = path.read_text(encoding="utf-8")
        if pattern.search(text):
            hits.append(str(path))
    assert hits == []
