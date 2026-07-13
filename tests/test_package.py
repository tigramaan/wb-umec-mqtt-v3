import ast
import gzip
import io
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
    "bearer",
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
    assert "etc/systemd/system/wb-umec-mqtt-v3-agent.service" in data_members
    assert "etc/umec/wb-umec-mqtt-v3-agent.json.example" in data_members
    assert "usr/share/wb-mqtt-homeui/extensions.d/umec-mqtt-v3.json" in data_members
    assert "usr/share/wb-mqtt-homeui/extensions/umec-mqtt-v3/entry.js" in data_members
    assert not any("__pycache__" in name or name.endswith(".pyc") for name in data_members)
    control_text = _control_text(members["control.tar.gz"])
    assert f"Version: {_project_version()}" in control_text
    assert "python3-paho-mqtt (>= 1.5.1-1)" in control_text
    assert "wb-mqtt-homeui (>= 2.238.3)" in control_text
    assert "wb-homeui-backend" not in control_text
    assert "python3-paho-mqtt (>= 1.6)" not in control_text
    assert "python3-paho-mqtt (>= 2.0)" not in control_text
    postinst_text = _control_member_text(members["control.tar.gz"], "postinst")
    assert "rm -rf /usr/lib/python3/dist-packages/umec_agent/__pycache__" in postinst_text
    assert "find /usr/lib/python3/dist-packages" not in postinst_text
    assert "rm -rf /usr/lib/python3/dist-packages/__pycache__" not in postinst_text


def test_debian_package_apt_dependency_resolution(tmp_path):
    out = tmp_path / "dist"
    deb = _built_deb(out)
    fixtures = Path(__file__).parent / "fixtures/apt"

    compatible = _simulate_apt_install(deb, fixtures / "compatible.Packages", tmp_path / "compatible")
    assert compatible.returncode == 0, compatible.stderr
    assert "Inst wb-mqtt-homeui (2.238.3" in compatible.stdout
    assert "Inst wb-homeui-backend (2.238.3" in compatible.stdout

    old = _simulate_apt_install(deb, fixtures / "old-homeui.Packages", tmp_path / "old")
    assert old.returncode != 0
    assert "wb-mqtt-homeui (>= 2.238.3)" in old.stdout + old.stderr


def test_debian_package_systemd_entrypoint_runs_from_clean_extracted_tree(tmp_path):
    out = tmp_path / "dist"
    deb = _built_deb(out)

    root = tmp_path / "installed"
    _extract_data_tree(deb, root)
    package_dir = root / "usr/lib/python3/dist-packages/umec_agent"
    assert (package_dir / "http.py").is_file()
    assert not (package_dir / ("http_" + "api.py")).exists()

    unit = (root / "etc/systemd/system/wb-umec-mqtt-v3-agent.service").read_text(encoding="utf-8")
    exec_start = re.search(r"^ExecStart=(\S+)$", unit, re.MULTILINE).group(1)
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


def test_debian_package_wb8_bullseye_python39_syntax_and_import_smoke(tmp_path):
    deb = _built_deb(tmp_path / "dist")
    root = tmp_path / "bullseye-root"
    _extract_data_tree(deb, root)
    package_dir = root / "usr/lib/python3/dist-packages/umec_agent"

    # CPython's feature_version checks the 3.9 grammar; this is a syntax gate,
    # not an emulation of the WB8/Bullseye runtime.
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
    manifest = _control_member_text(members["data.tar.gz"], "usr/share/wb-mqtt-homeui/extensions.d/umec-mqtt-v3.json")
    assert '"route": "integrations/umec-mqtt-v3"' in manifest
    assert '"/run/wb-umec-mqtt-v3-agent/homeui.sock"' in manifest
    assert '"minimum_write_role": "admin"' in manifest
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
