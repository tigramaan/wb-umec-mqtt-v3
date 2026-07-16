#!/usr/bin/env python3
"""Build a minimal signed APT repository from pre-built UMEC Debian packages."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import shutil
import subprocess
from datetime import UTC, datetime
from email.utils import format_datetime
from pathlib import Path


REQUIRED_PACKAGES = {"wb-mqtt-homeui", "wb-homeui-backend", "wb-umec-mqtt-v3-agent"}


def run(*args: str) -> str:
    return subprocess.run(args, check=True, text=True, capture_output=True).stdout


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def control_fields(deb: Path) -> str:
    fields = run("dpkg-deb", "-f", str(deb))
    package = next((line.partition(": ")[2] for line in fields.splitlines() if line.startswith("Package: ")), "")
    if package not in REQUIRED_PACKAGES:
        raise ValueError(f"unexpected package {package!r} in {deb.name}")
    return fields.rstrip() + "\n"


def package_index(debs: list[Path], pool: Path, relative_pool: str) -> str:
    records = []
    for deb in sorted(debs):
        destination = pool / deb.name
        shutil.copy2(deb, destination)
        record = control_fields(destination)
        record += f"Filename: {relative_pool}/{destination.name}\n"
        record += f"Size: {destination.stat().st_size}\n"
        record += f"SHA256: {sha256(destination)}\n"
        records.append(record)
    return "\n".join(records)


def release(index_path: Path, suite: str, component: str, architecture: str) -> str:
    payload = index_path.read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    now = format_datetime(datetime.now(UTC), usegmt=True)
    relative = f"{component}/binary-{architecture}/Packages"
    return (
        "Origin: UMEC\n"
        "Label: UMEC WirenBoard packages\n"
        f"Suite: {suite}\n"
        f"Codename: {suite}\n"
        f"Date: {now}\n"
        f"Architectures: {architecture}\n"
        f"Components: {component}\n"
        "Description: UMEC MQTT v3 packages for WirenBoard\n"
        "SHA256:\n"
        f" {digest} {len(payload)} {relative}\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--packages", type=Path, required=True, help="directory with exactly the three .deb artifacts")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--suite", default="wb-2606")
    parser.add_argument("--component", default="main")
    parser.add_argument("--architecture", default="all")
    parser.add_argument("--signing-key", help="GPG key fingerprint; required unless --unsigned is explicit")
    parser.add_argument("--unsigned", action="store_true")
    args = parser.parse_args()
    if args.unsigned == bool(args.signing_key):
        parser.error("provide exactly one of --signing-key or --unsigned")

    debs = sorted(args.packages.glob("*.deb"))
    names = {next((line.partition(": ")[2] for line in control_fields(deb).splitlines() if line.startswith("Package: ")), "") for deb in debs}
    if names != REQUIRED_PACKAGES:
        raise SystemExit(f"expected {sorted(REQUIRED_PACKAGES)}, got {sorted(names)}")

    pool = args.output / "pool" / args.component
    index_dir = args.output / "dists" / args.suite / args.component / f"binary-{args.architecture}"
    pool.mkdir(parents=True, exist_ok=True)
    index_dir.mkdir(parents=True, exist_ok=True)
    relative_pool = f"pool/{args.component}"
    packages = index_dir / "Packages"
    packages.write_text(package_index(debs, pool, relative_pool), encoding="utf-8")
    with gzip.GzipFile(str(packages) + ".gz", "wb", mtime=0) as archive:
        archive.write(packages.read_bytes())
    release_path = args.output / "dists" / args.suite / "Release"
    release_path.write_text(release(packages, args.suite, args.component, args.architecture), encoding="utf-8")
    if args.signing_key:
        run("gpg", "--batch", "--local-user", args.signing_key, "--armor", "--detach-sign", "--output", str(release_path) + ".gpg", str(release_path))
        run("gpg", "--batch", "--local-user", args.signing_key, "--clearsign", "--output", str(release_path.parent / "InRelease"), str(release_path))
    print(args.output)


if __name__ == "__main__":
    main()
