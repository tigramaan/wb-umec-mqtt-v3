#!/usr/bin/env python3
"""Build and atomically publish a release proven from an immutable Git tree."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

PACKAGE = "wb-umec-mqtt-v3-agent"
REPO = Path(__file__).resolve().parents[1]
INPUT_PREFIXES = ("packaging/debian/", "packaging/root/", "src/umec_agent/")


def git(repo: Path, *args: str, text: bool = True):
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=text).stdout


def tree_blobs(repo: Path, revision: str) -> dict[str, tuple[str, str]]:
    raw = git(repo, "ls-tree", "-r", "-z", revision, text=False)
    result = {}
    for record in raw.split(b"\0"):
        if not record:
            continue
        metadata, name = record.split(b"\t", 1)
        mode, kind, oid = metadata.decode().split()
        if kind != "blob" or mode not in {"100644", "100755", "120000"}:
            raise RuntimeError(f"unsupported tracked entry: {name!r} ({mode} {kind})")
        result[name.decode()] = (mode, oid)
    return result


def validate_export(repo: Path, export: Path, revision: str, expected: dict[str, tuple[str, str]]) -> dict[str, str]:
    actual = {p.relative_to(export).as_posix() for p in export.rglob("*") if p.is_file() or p.is_symlink()}
    if actual != set(expected):
        raise RuntimeError(f"export file set mismatch: extra={sorted(actual-set(expected))}, missing={sorted(set(expected)-actual)}")
    hashes = {}
    for name, (mode, oid) in sorted(expected.items()):
        path = export / name
        data = os.readlink(path).encode() if mode == "120000" else path.read_bytes()
        source = git(repo, "show", f"{revision}:{name}", text=False)
        if data != source or hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() != oid:
            raise RuntimeError(f"export content mismatch: {name}")
        if name == "pyproject.toml" or name.startswith(INPUT_PREFIXES):
            hashes[name] = hashlib.sha256(data).hexdigest()
    return hashes


def build_release(repo: Path, revision: str, output: Path, *, mutate_export=None) -> tuple[Path, str]:
    output = output.resolve()
    commit = git(repo, "rev-parse", "--verify", f"{revision}^{{commit}}").strip()
    epoch = git(repo, "show", "-s", "--format=%ct", commit).strip()
    expected = tree_blobs(repo, commit)
    parent = output.parent
    parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise RuntimeError(f"output must not exist: {output}")
    stage = Path(tempfile.mkdtemp(prefix=f".{output.name}-", dir=parent))
    try:
        products = []
        for run in (1, 2):
            export = stage / f"export-{run}"
            build = stage / f"build-{run}"
            export.mkdir(); build.mkdir()
            archive = subprocess.Popen(["git", "archive", "--format=tar", commit], cwd=repo, stdout=subprocess.PIPE)
            with tarfile.open(fileobj=archive.stdout, mode="r|") as tar:
                tar.extractall(export, filter="data")
            if archive.wait() != 0:
                raise RuntimeError("git archive failed")
            if mutate_export:
                mutate_export(run, export)
            inputs = validate_export(repo, export, commit, expected)
            env = {**os.environ, "SOURCE_DATE_EPOCH": epoch, "PYTHONDONTWRITEBYTECODE": "1"}
            subprocess.run([os.environ.get("PYTHON", "python3"), "tools/build_deb.py", "--output-dir", str(build)], cwd=export, env=env, check=True)
            deb = next(build.glob("*.deb"))
            version = deb.name.removeprefix(PACKAGE + "_").removesuffix("_all.deb")
            digest = hashlib.sha256(deb.read_bytes()).hexdigest()
            manifest = {"schema_version": 2, "package": PACKAGE, "version": version, "architecture": "all", "source_date_epoch": int(epoch), "source": {"revision": commit, "clean": True, "provenance": "verified-git-archive"}, "artifact": {"filename": deb.name, "sha256": digest, "size": deb.stat().st_size}, "inputs_sha256": inputs}
            manifest_bytes = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
            products.append((deb, deb.read_bytes(), manifest_bytes, digest))
        if products[0][1:] != products[1][1:]:
            raise RuntimeError("independent release builds differ")
        deb, deb_bytes, manifest_bytes, digest = products[0]
        publish = stage / "publish"; publish.mkdir()
        (publish / deb.name).write_bytes(deb_bytes)
        manifest_name = deb.name.removesuffix(".deb") + ".build-manifest.json"
        (publish / manifest_name).write_bytes(manifest_bytes)
        (publish / "SHA256SUMS").write_text(f"{digest}  {deb.name}\n{hashlib.sha256(manifest_bytes).hexdigest()}  {manifest_name}\n")
        os.replace(publish, output)
        return output / deb.name, digest
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--revision", default="HEAD")
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    deb, digest = build_release(REPO, args.revision, args.output_dir)
    print(f"{deb}\n{digest}")


if __name__ == "__main__":
    main()
