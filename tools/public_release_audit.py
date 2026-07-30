#!/usr/bin/env python3
"""Scan the current tree and reachable Git history before making a repository public.

The scanner never prints matched values. It reports only category, path, line,
and object identity. High-confidence credentials fail the command; explicit
low-entropy test/example literals are counted separately.

Examples:
    python tools/public_release_audit.py --scope all
    python tools/public_release_audit.py --scope history --json
"""
from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path


HIGH_CONFIDENCE = {
    "private_key": re.compile(
        rb"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"
    ),
    "github_token": re.compile(
        rb"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})\b"
    ),
    "aws_access_key": re.compile(rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "google_api_key": re.compile(rb"\bAIza[0-9A-Za-z_-]{35}\b"),
    "slack_token": re.compile(rb"\bxox[baprs]-[A-Za-z0-9-]{20,}\b"),
    "npm_token": re.compile(rb"\bnpm_[A-Za-z0-9]{30,}\b"),
    "jwt": re.compile(
        rb"\beyJ[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{12,}\b"
    ),
}

ASSIGNMENT = re.compile(
    rb"""(?ix)
    \b(password|passwd|secret|token|api[_-]?key|client[_-]?secret)
    \s*[:=]\s*
    ["']?([A-Za-z0-9_./+=:@-]{4,})["']?
    """
)

SENSITIVE_PATH = re.compile(
    r"(?i)(^|/)(?:\.env(?:\..*)?|id_(?:rsa|ed25519)|.*\.(?:p12|pfx|key))$"
)

PLACEHOLDER_PARTS = (
    b"example",
    b"placeholder",
    b"dummy",
    b"test",
    b"secret",
    b"password",
    b"redacted",
    b"changeme",
    b"invalid",
    b"fixture",
)


@dataclass(frozen=True)
class Match:
    category: str
    path: str
    line: int | None
    source: str


def run_git(repo: Path, *args: str, input_bytes: bytes | None = None) -> bytes:
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        input=input_bytes,
        capture_output=True,
    ).stdout


def shannon_entropy(value: bytes) -> float:
    if not value:
        return 0.0
    counts = Counter(value)
    return -sum(
        (count / len(value)) * math.log2(count / len(value))
        for count in counts.values()
    )


def looks_like_placeholder(value: bytes, path: str) -> bool:
    lowered = value.lower()
    if any(part in lowered for part in PLACEHOLDER_PARTS):
        return True
    return path.startswith(("tests/", "test/", "docs/")) and len(value) < 32


def scan_bytes(data: bytes, path: str, source: str) -> tuple[list[Match], int]:
    if b"\0" in data:
        return [], 0
    matches: list[Match] = []
    low_entropy_literals = 0
    lines = data.splitlines()
    for line_number, line in enumerate(lines, 1):
        line_has_high_confidence_match = False
        for category, pattern in HIGH_CONFIDENCE.items():
            if pattern.search(line):
                matches.append(Match(category, path, line_number, source))
                line_has_high_confidence_match = True
        if line_has_high_confidence_match:
            continue
        for assignment in ASSIGNMENT.finditer(line):
            value = assignment.group(2)
            if value.startswith((b"self.", b"outer.", b"config.", b"args.", b"os.")):
                continue
            if looks_like_placeholder(value, path) or len(value) < 20:
                low_entropy_literals += 1
                continue
            if shannon_entropy(value) >= 3.5:
                matches.append(Match("high_entropy_credential", path, line_number, source))
            else:
                low_entropy_literals += 1
    return matches, low_entropy_literals


def history_blobs(repo: Path):
    objects = run_git(repo, "rev-list", "--objects", "--all").decode(
        "utf-8", "surrogateescape"
    )
    paths: dict[str, set[str]] = {}
    for record in objects.splitlines():
        oid, separator, path = record.partition(" ")
        if separator:
            paths.setdefault(oid, set()).add(path)

    process = subprocess.Popen(
        ["git", "cat-file", "--batch"],
        cwd=repo,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    assert process.stdin is not None and process.stdout is not None
    try:
        for oid, names in paths.items():
            process.stdin.write((oid + "\n").encode())
            process.stdin.flush()
            header = process.stdout.readline().decode().strip().split()
            if len(header) != 3:
                raise RuntimeError(f"unexpected git cat-file header for {oid}")
            _, kind, size_text = header
            size = int(size_text)
            data = process.stdout.read(size)
            process.stdout.read(1)
            if kind == "blob" and size <= 2_000_000:
                for name in sorted(names):
                    yield oid, name, data
    finally:
        process.stdin.close()
        process.wait(timeout=30)
        if process.returncode:
            error = process.stderr.read().decode("utf-8", "replace")
            raise RuntimeError(f"git cat-file failed: {error}")


def worktree_files(repo: Path):
    raw = run_git(
        repo,
        "ls-files",
        "-z",
        "--cached",
        "--others",
        "--exclude-standard",
    )
    for encoded in raw.split(b"\0"):
        if not encoded:
            continue
        name = encoded.decode("utf-8", "surrogateescape")
        path = repo / name
        if path.is_file() and path.stat().st_size <= 2_000_000:
            yield name, path.read_bytes()


def audit(repo: Path, scope: str) -> dict:
    high: set[Match] = set()
    sensitive_paths: set[str] = set()
    low_entropy_literals = 0
    blobs_scanned = 0
    files_scanned = 0

    if scope in {"history", "all"}:
        for oid, path, data in history_blobs(repo):
            blobs_scanned += 1
            if SENSITIVE_PATH.search(path):
                sensitive_paths.add(path)
            found, low = scan_bytes(data, path, f"blob:{oid}")
            high.update(found)
            low_entropy_literals += low

    if scope in {"worktree", "all"}:
        for path, data in worktree_files(repo):
            files_scanned += 1
            if SENSITIVE_PATH.search(path):
                sensitive_paths.add(path)
            found, low = scan_bytes(data, path, "worktree")
            high.update(found)
            low_entropy_literals += low

    ordered = sorted(high, key=lambda item: (item.path, item.line or 0, item.category))
    return {
        "status": "PASS" if not ordered and not sensitive_paths else "FAIL",
        "scope": scope,
        "blobs_scanned": blobs_scanned,
        "files_scanned": files_scanned,
        "high_confidence_matches": len(ordered),
        "sensitive_path_matches": len(sensitive_paths),
        "low_entropy_test_or_example_literals": low_entropy_literals,
        "matches": [asdict(item) for item in ordered],
        "sensitive_paths": sorted(sensitive_paths),
        "values_disclosed": 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", type=Path, default=Path.cwd())
    parser.add_argument(
        "--scope", choices=("history", "worktree", "all"), default="all"
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    repo = Path(
        run_git(args.repository.resolve(), "rev-parse", "--show-toplevel")
        .decode()
        .strip()
    )
    result = audit(repo, args.scope)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(
            f"{result['status']}: history blobs={result['blobs_scanned']}, "
            f"worktree files={result['files_scanned']}, "
            f"high-confidence={result['high_confidence_matches']}, "
            f"sensitive-paths={result['sensitive_path_matches']}, "
            f"test/example literals={result['low_entropy_test_or_example_literals']}"
        )
        for match in result["matches"]:
            print(
                f"- {match['category']}: {match['path']}:{match['line']} "
                f"({match['source']})"
            )
        for path in result["sensitive_paths"]:
            print(f"- sensitive path: {path}")
    raise SystemExit(0 if result["status"] == "PASS" else 2)


if __name__ == "__main__":
    main()
