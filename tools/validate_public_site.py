#!/usr/bin/env python3
"""Render and validate the public GitHub Pages site across real viewports.

The tool starts a loopback-only HTTP server, opens both languages in Chromium,
checks DOM overflow/errors/assets, and writes screenshots plus JSON evidence.

Example:
    python tools/validate_public_site.py --output test_artifacts/public-pages
"""
from __future__ import annotations

import argparse
import contextlib
import json
import shutil
import socketserver
import threading
from http.server import SimpleHTTPRequestHandler
from pathlib import Path

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"

VIEWPORTS = (
    (320, 568),
    (360, 640),
    (375, 667),
    (390, 844),
    (414, 896),
    (430, 932),
    (768, 1024),
    (1024, 768),
    (1280, 720),
    (1366, 768),
    (1440, 900),
    (1536, 864),
    (1920, 1080),
    (2560, 1440),
    (3000, 1700),
    (3440, 1440),
    (3840, 2160),
    (1440, 1600),
    (1920, 1800),
    (2560, 2000),
)


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, _format: str, *_args) -> None:
        return


class ReusableTCPServer(socketserver.TCPServer):
    allow_reuse_address = True


@contextlib.contextmanager
def server():
    handler = lambda *args, **kwargs: QuietHandler(  # noqa: E731
        *args, directory=str(SITE), **kwargs
    )
    instance = ReusableTCPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=instance.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{instance.server_address[1]}"
    finally:
        instance.shutdown()
        instance.server_close()
        thread.join(timeout=5)


def chromium_path() -> str | None:
    candidates = (
        shutil.which("chrome"),
        shutil.which("chromium"),
        Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    )
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return str(candidate)
    return None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    executable = chromium_path()
    if not executable:
        raise SystemExit("Chrome/Chromium executable not found")

    results = []
    with server() as origin, sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=executable,
            headless=True,
            args=["--disable-gpu"],
        )
        try:
            for language, path in (("ru", "/"), ("en", "/en/")):
                for width, height in VIEWPORTS:
                    context = browser.new_context(
                        viewport={"width": width, "height": height},
                        device_scale_factor=1,
                        reduced_motion="reduce",
                    )
                    page = context.new_page()
                    console_errors: list[str] = []
                    request_failures: list[str] = []
                    http_errors: list[str] = []
                    page.on(
                        "console",
                        lambda message, sink=console_errors: (
                            sink.append(message.text) if message.type == "error" else None
                        ),
                    )
                    page.on(
                        "requestfailed",
                        lambda request, sink=request_failures: sink.append(request.url),
                    )
                    page.on(
                        "response",
                        lambda response, sink=http_errors: (
                            sink.append(f"{response.status} {response.url}")
                            if response.status >= 400
                            else None
                        ),
                    )
                    response = page.goto(
                        origin + path,
                        wait_until="networkidle",
                        timeout=30_000,
                    )
                    assert response is not None and response.ok
                    metrics = page.evaluate(
                        """() => ({
                          innerWidth: window.innerWidth,
                          scrollWidth: document.documentElement.scrollWidth,
                          h1: document.querySelector('h1')?.getBoundingClientRect().toJSON(),
                          primary: document.querySelector('.hero .button.primary')?.getBoundingClientRect().toJSON(),
                          header: document.querySelector('.site-header')?.getBoundingClientRect().toJSON(),
                          copyTargetSize: (() => {
                            const r = document.querySelector('.copy-button')?.getBoundingClientRect();
                            return r ? {width: r.width, height: r.height} : null;
                          })()
                        })"""
                    )
                    assert metrics["scrollWidth"] <= metrics["innerWidth"]
                    assert metrics["h1"] and metrics["h1"]["width"] > 0
                    assert metrics["primary"] and metrics["primary"]["height"] >= 44
                    assert metrics["copyTargetSize"] and metrics["copyTargetSize"]["height"] >= 44
                    assert not console_errors
                    assert not request_failures
                    assert not http_errors
                    screenshot = output / f"{language}-{width}x{height}.png"
                    page.screenshot(path=str(screenshot), full_page=True)
                    results.append(
                        {
                            "language": language,
                            "viewport": f"{width}x{height}",
                            "horizontal_overflow": False,
                            "console_errors": 0,
                            "request_failures": 0,
                            "http_errors": 0,
                            "primary_cta_height": metrics["primary"]["height"],
                            "copy_target_height": metrics["copyTargetSize"]["height"],
                            "screenshot": screenshot.name,
                        }
                    )
                    context.close()
        finally:
            browser.close()

    evidence = {
        "status": "PASS",
        "pages": 2,
        "viewports_per_page": len(VIEWPORTS),
        "rendered_cases": len(results),
        "p0": 0,
        "p1": 0,
        "results": results,
    }
    (output / "result.json").write_text(
        json.dumps(evidence, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({key: evidence[key] for key in ("status", "pages", "viewports_per_page", "rendered_cases", "p0", "p1")}))


if __name__ == "__main__":
    main()
