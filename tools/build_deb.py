#!/usr/bin/env python3
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import gzip
import io
import os
import re
import shutil
import stat
import tarfile
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "wb-umec-mqtt-v3-agent"
SOURCE_DATE_EPOCH = int(os.environ.get("SOURCE_DATE_EPOCH", "1704067200"))


def version() -> str:
    import tomllib

    with (ROOT / "pyproject.toml").open("rb") as fh:
        return tomllib.load(fh)["project"]["version"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Debian package without dpkg")
    parser.add_argument("--output-dir", default=str(ROOT / "dist"))
    parser.add_argument("--manifest", help="write reproducibility/provenance JSON (defaults next to the package)")
    parser.add_argument("--source-revision", help="revision of an exported tracked-source checkout")
    parser.add_argument("--source-clean", action="store_true", help="assert the input is an export of that revision")
    args = parser.parse_args()

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    package_path = out_dir / f"{PACKAGE}_{version()}_all.deb"

    with tempfile.TemporaryDirectory(prefix="wb-umec-mqtt-v3-agent-deb-") as tmp_name:
        tmp = Path(tmp_name)
        data_root = tmp / "data"
        control_root = tmp / "control"
        data_root.mkdir()
        control_root.mkdir()
        _stage_data(data_root)
        _stage_control(control_root)
        control_tar = _tar_gz(control_root, ".")
        data_tar = _tar_gz(data_root, ".")
        _write_deb(package_path, control_tar, data_tar)

    manifest_path = Path(args.manifest) if args.manifest else out_dir / f"{PACKAGE}_{version()}_all.build-manifest.json"
    _write_manifest(manifest_path, package_path, args.source_revision, args.source_clean)
    print(package_path)
    print(manifest_path)


def _stage_data(data_root: Path) -> None:
    shutil.copytree(ROOT / "packaging" / "root", data_root, dirs_exist_ok=True, ignore=_copy_ignore)
    package_dst = data_root / "usr" / "lib" / "python3" / "dist-packages" / "umec_agent"
    package_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / "src" / "umec_agent", package_dst, dirs_exist_ok=True, ignore=_copy_ignore)
    _validate_staged_python_package(package_dst)
    for path in (
        data_root / "usr" / "bin" / "wb-umec-mqtt-v3-agent",
        data_root / "usr" / "bin" / "wb-umec-mqtt-v3-agent-setup",
        data_root / "usr" / "lib" / "wb-umec-mqtt-v3-agent" / "check-compatibility",
    ):
        path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _validate_staged_python_package(package_dir: Path) -> None:
    """Reject a release whose staged internal imports are not packaged."""
    for source_path in sorted(package_dir.rglob("*.py")):
        tree = ast.parse(source_path.read_text(encoding="utf-8"), filename=str(source_path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or not node.level or not node.module:
                continue
            relative_base = source_path.parent
            for _ in range(node.level - 1):
                relative_base = relative_base.parent
            module_path = relative_base / Path(*node.module.split("."))
            if not module_path.with_suffix(".py").is_file() and not (module_path / "__init__.py").is_file():
                relative_source = source_path.relative_to(package_dir)
                raise RuntimeError(
                    f"staged package misses internal module {node.module!r} imported by {relative_source}"
                )


def _stage_control(control_root: Path) -> None:
    for name in ("control", "postinst", "prerm", "postrm"):
        src = ROOT / "packaging" / "debian" / name
        dst = control_root / name
        shutil.copy2(src, dst)
        if name != "control":
            dst.chmod(dst.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    control = control_root / "control"
    text = control.read_text(encoding="utf-8")
    text = re.sub(r"^Version: .*$", f"Version: {version()}", text, flags=re.MULTILINE)
    control.write_text(text, encoding="utf-8")


def _copy_ignore(_dir: str, names: list[str]) -> set[str]:
    return {
        name
        for name in names
        if name == "__pycache__" or name.endswith(".pyc") or name.endswith(".pyo")
    }


def _tar_gz(root: Path, arc_prefix: str) -> bytes:
    tar_stream = io.BytesIO()
    with tarfile.open(fileobj=tar_stream, mode="w", format=tarfile.GNU_FORMAT) as tar:
        for path in sorted(root.rglob("*")):
            arcname = str(Path(arc_prefix) / path.relative_to(root)).replace("\\", "/")
            info = tar.gettarinfo(str(path), arcname)
            info.uid = 0
            info.gid = 0
            info.uname = "root"
            info.gname = "root"
            info.mtime = SOURCE_DATE_EPOCH
            if arcname in ("usr/bin/wb-umec-mqtt-v3-agent", "usr/bin/wb-umec-mqtt-v3-agent-setup", "usr/lib/wb-umec-mqtt-v3-agent/check-compatibility"):
                info.mode = 0o755
            elif arcname in ("postinst", "prerm", "postrm"):
                info.mode = 0o755
            elif path.is_dir():
                info.mode = 0o755
            else:
                info.mode = 0o644
            if path.is_file():
                with path.open("rb") as fh:
                    tar.addfile(info, fh)
            else:
                tar.addfile(info)
    stream = io.BytesIO()
    with gzip.GzipFile(fileobj=stream, mode="wb", mtime=SOURCE_DATE_EPOCH) as gz:
        gz.write(tar_stream.getvalue())
    return stream.getvalue()


def _write_deb(path: Path, control_tar: bytes, data_tar: bytes) -> None:
    with path.open("wb") as fh:
        fh.write(b"!<arch>\n")
        _write_ar_member(fh, "debian-binary", b"2.0\n")
        _write_ar_member(fh, "control.tar.gz", control_tar)
        _write_ar_member(fh, "data.tar.gz", data_tar)


def _write_ar_member(fh, name: str, data: bytes) -> None:
    if len(name) > 15:
        ar_name = f"{name}/"
    else:
        ar_name = name
    header = (
        f"{ar_name:<16}"
        f"{SOURCE_DATE_EPOCH:<12}"
        f"{0:<6}"
        f"{0:<6}"
        f"{0o100644:<8o}"
        f"{len(data):<10}"
        "`\n"
    ).encode("ascii")
    if len(header) != 60:
        raise RuntimeError("invalid ar header")
    fh.write(header)
    fh.write(data)
    if len(data) % 2:
        fh.write(b"\n")


def _write_manifest(path: Path, package_path: Path, exported_revision: str | None = None, exported_clean: bool = False) -> None:
    """Record immutable source metadata and hashes without source contents."""
    revision = exported_revision or _git("rev-parse", "HEAD")
    if exported_clean and not exported_revision:
        raise RuntimeError("--source-clean requires --source-revision")
    tracked = _tracked_files(exported=bool(exported_revision))
    inputs = {}
    prefixes = ("packaging/debian/", "packaging/root/", "src/umec_agent/")
    for relative in sorted(name for name in tracked if name == "pyproject.toml" or name.startswith(prefixes)):
        source_path = ROOT / relative
        if source_path.is_file():
            inputs[relative] = _sha256(source_path)
    clean = exported_clean or (not exported_revision and _git("status", "--porcelain", "--untracked-files=all") == "")
    manifest = {"schema_version": 1, "package": PACKAGE, "version": version(), "architecture": "all", "source_date_epoch": SOURCE_DATE_EPOCH, "source": {"revision": revision, "tag": None if exported_revision else _git("describe", "--tags", "--exact-match"), "clean": clean, "provenance": "git-archive" if exported_revision else "git-index"}, "artifact": {"filename": package_path.name, "sha256": _sha256(package_path), "size": package_path.stat().st_size}, "inputs_sha256": inputs}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

def _git(*args: str) -> str | None:
    import subprocess
    result = subprocess.run(["git", *args], cwd=ROOT, check=False, text=True, capture_output=True)
    return result.stdout.strip() if result.returncode == 0 else None

def _tracked_files(exported: bool) -> set[str]:
    if exported:
        # The caller proves this tree came from `git archive <revision>`; every
        # regular file in such a checkout is tracked at that exact revision.
        return {
            path.relative_to(ROOT).as_posix()
            for prefix in ("packaging/debian", "packaging/root", "src/umec_agent")
            for path in (ROOT / prefix).rglob("*") if path.is_file()
        } | {"pyproject.toml"}
    output = _git("ls-files")
    if output is None:
        raise RuntimeError("build manifest requires git metadata or an explicit exported revision")
    return set(output.splitlines())

def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


if __name__ == "__main__":
    main()
