import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tools.release import build_release


def _release_repo(tmp_path: Path) -> tuple[Path, str]:
    repo = tmp_path / "repo"
    shutil.copytree(Path.cwd(), repo, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc", ".pytest_cache"))
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.invalid"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Release Test"], cwd=repo, check=True)
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "fixture"], cwd=repo, check=True)
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    return repo, revision


def test_release_builds_two_verified_archives_and_excludes_worktree_junk(tmp_path):
    repo, revision = _release_repo(tmp_path)
    (repo / "UNTRACKED").write_text("must not enter archive")
    cache = repo / "src/umec_agent/__pycache__"
    cache.mkdir()
    (cache / "injected.pyc").write_bytes(b"junk")
    output = tmp_path / "P35"
    deb, digest = build_release(repo, revision, output)
    assert deb.is_file() and len(list(output.iterdir())) == 3
    manifest = json.loads(next(output.glob("*.build-manifest.json")).read_text())
    assert manifest["source"] == {"revision": revision, "clean": True, "provenance": "verified-git-archive"}
    assert manifest["artifact"]["sha256"] == digest
    assert not any("pyc" in name or "UNTRACKED" in name for name in manifest["inputs_sha256"])


@pytest.mark.parametrize("kind", ["extra", "tampered", "revision-mismatch"])
def test_release_export_validation_fails_closed(tmp_path, kind):
    repo, revision = _release_repo(tmp_path)
    original = (repo / "pyproject.toml").read_text()
    current_version = next(line.split("=", 1)[1].strip().strip('"') for line in original.splitlines() if line.startswith("version ="))
    (repo / "pyproject.toml").write_text(original.replace(f'"{current_version}"', '"9.9.9"'))
    subprocess.run(["git", "add", "pyproject.toml"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "other revision"], cwd=repo, check=True)
    other = subprocess.check_output(["git", "show", "HEAD:pyproject.toml"], cwd=repo)

    def mutate(run, export):
        if kind == "extra":
            (export / "injected.pyc").write_bytes(b"junk")
        elif kind == "tampered":
            (export / "pyproject.toml").write_text("tampered")
        else:
            (export / "pyproject.toml").write_bytes(other)

    output = tmp_path / "blocked"
    with pytest.raises(RuntimeError, match="export (file set|content) mismatch"):
        build_release(repo, revision, output, mutate_export=mutate)
    assert not output.exists()
