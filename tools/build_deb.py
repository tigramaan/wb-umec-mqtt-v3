#!/usr/bin/env python3
from __future__ import annotations

import argparse
import io
import os
import shutil
import stat
import tarfile
import tempfile
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "wb-umec-mqtt-v3-agent"
VERSION = "0.1.0"


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Debian package without dpkg")
    parser.add_argument("--output-dir", default=str(ROOT / "dist"))
    args = parser.parse_args()

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    package_path = out_dir / f"{PACKAGE}_{VERSION}_all.deb"

    with tempfile.TemporaryDirectory(prefix="umec-deb-") as tmp_name:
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

    print(package_path)


def _stage_data(data_root: Path) -> None:
    shutil.copytree(ROOT / "packaging" / "root", data_root, dirs_exist_ok=True)
    package_dst = data_root / "usr" / "lib" / "python3" / "dist-packages" / "umec_agent"
    package_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / "src" / "umec_agent", package_dst, dirs_exist_ok=True)
    for path in (
        data_root / "usr" / "bin" / "umec-agent",
        data_root / "usr" / "bin" / "umec-agent-setup",
    ):
        path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _stage_control(control_root: Path) -> None:
    for name in ("control", "postinst", "prerm", "postrm"):
        src = ROOT / "packaging" / "debian" / name
        dst = control_root / name
        shutil.copy2(src, dst)
        if name != "control":
            dst.chmod(dst.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _tar_gz(root: Path, arc_prefix: str) -> bytes:
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w:gz", format=tarfile.GNU_FORMAT) as tar:
        for path in sorted(root.rglob("*")):
            arcname = str(Path(arc_prefix) / path.relative_to(root)).replace("\\", "/")
            info = tar.gettarinfo(str(path), arcname)
            info.uid = 0
            info.gid = 0
            info.uname = "root"
            info.gname = "root"
            info.mtime = int(os.environ.get("SOURCE_DATE_EPOCH", str(int(time.time()))))
            if arcname in ("usr/bin/umec-agent", "usr/bin/umec-agent-setup"):
                info.mode = 0o755
            elif arcname in ("postinst", "prerm", "postrm"):
                info.mode = 0o755
            if path.is_file():
                with path.open("rb") as fh:
                    tar.addfile(info, fh)
            else:
                tar.addfile(info)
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
        f"{int(time.time()):<12}"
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


if __name__ == "__main__":
    main()
