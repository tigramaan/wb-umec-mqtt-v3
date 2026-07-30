from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


def load(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


audit = load("public_release_audit", "tools/public_release_audit.py")
publisher = load("github_publish", "tools/github_publish.py")


def test_secret_scanner_never_returns_secret_values():
    secret = b"ghp_" + b"A" * 36
    matches, low = audit.scan_bytes(b"token=" + secret, "src/config.py", "worktree")

    assert low == 0
    assert [match.category for match in matches] == ["github_token"]
    assert all(secret.decode() not in repr(match) for match in matches)


def test_secret_scanner_classifies_test_literals_separately():
    matches, low = audit.scan_bytes(
        b'password = "test-secret"\ntoken = "placeholder-token"\n',
        "tests/test_config.py",
        "worktree",
    )

    assert matches == []
    assert low == 2


@pytest.mark.parametrize(
    "value",
    ("owner/repo", "owner-name/repo.name", "Owner_1/Repo-2"),
)
def test_github_repository_validator_accepts_canonical_names(value):
    assert publisher.validate_repository(value) == value


@pytest.mark.parametrize(
    "value",
    ("repo", "/repo", "owner/", "owner/repo/extra", "owner name/repo"),
)
def test_github_repository_validator_rejects_invalid_names(value):
    with pytest.raises(Exception):
        publisher.validate_repository(value)
