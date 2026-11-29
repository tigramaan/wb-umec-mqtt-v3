from __future__ import annotations

import html.parser
import re
import shutil
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"


class Document(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = []
        self.languages = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if "id" in values:
            self.ids.add(values["id"])
        if tag in {"a", "link", "script"}:
            target = values.get("href") or values.get("src")
            if target:
                self.links.append(target)
        if tag == "html":
            self.languages.append(values.get("lang"))


def parse(path: Path) -> Document:
    document = Document()
    document.feed(path.read_text(encoding="utf-8"))
    return document


def test_public_pages_are_bilingual_and_have_local_assets():
    russian = parse(SITE / "index.html")
    english = parse(SITE / "en" / "index.html")

    assert russian.languages == ["ru"]
    assert english.languages == ["en"]
    assert {"content", "install", "connect", "security"} <= russian.ids
    assert {"content", "install", "connect", "security"} <= english.ids
    assert "./assets/styles.css" in russian.links
    assert "../assets/styles.css" in english.links
    assert "./assets/site.js" in russian.links
    assert "../assets/site.js" in english.links


def test_pages_use_exact_public_release_and_install_urls():
    content = "\n".join(
        [
            (SITE / "index.html").read_text(encoding="utf-8"),
            (SITE / "en" / "index.html").read_text(encoding="utf-8"),
        ]
    )

    assert content.count(
        "releases/latest/download/wb-umec-mqtt-v3-agent_0.6.4_all.deb"
    ) == 2
    assert (
        content.count(
            "https://tigramaan.github.io/wb-umec-mqtt-v3/install.sh"
        )
        >= 4
    )


def test_installer_is_syntax_valid_and_fail_closed():
    installer = SITE / "install.sh"
    shell = next(
        (
            str(candidate)
            for candidate in (
                shutil.which("sh"),
                Path(r"D:\Program Files\Git\bin\sh.exe"),
                Path(r"C:\Program Files\Git\bin\sh.exe"),
            )
            if candidate and Path(candidate).is_file()
        ),
        None,
    )
    assert shell is not None
    result = subprocess.run(
        [shell, "-n", str(installer)],
        text=True,
        capture_output=True,
    )
    assert result.returncode == 0, result.stderr
    source = installer.read_text(encoding="utf-8")
    assert "set -eu" in source
    assert "--proto '=https'" in source
    assert "--tlsv1.2" in source
    assert 'dpkg --compare-versions "$HOMEUI_VERSION" ge "$MIN_HOMEUI_VERSION"' in source
    assert 'dpkg --compare-versions "$HOMEUI_VERSION" lt "$NEXT_HOMEUI_VERSION"' in source
    assert 'ACTUAL" != "$EXPECTED' in source
    assert "apt-get install -y" in source
    assert "--force-depends" not in source
    assert not re.search(r"https?://(?!github\.com|tigramaan\.github\.io)", source)


def test_mit_license_is_in_source_and_debian_payload():
    license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    debian_text = (
        ROOT
        / "packaging"
        / "root"
        / "usr"
        / "share"
        / "doc"
        / "wb-umec-mqtt-v3-agent"
        / "copyright"
    ).read_text(encoding="utf-8")

    assert license_text.startswith("MIT License")
    assert "Copyright (c) 2026 UMEC" in license_text
    assert "License: MIT" in debian_text


def test_action_dependencies_are_pinned_to_full_commits():
    for workflow in (ROOT / ".github" / "workflows").glob("*.yml"):
        source = workflow.read_text(encoding="utf-8")
        for reference in re.findall(r"uses:\s+[^@\s]+@([^\s]+)", source):
            assert re.fullmatch(r"[0-9a-f]{40}", reference), (
                workflow.name,
                reference,
            )
