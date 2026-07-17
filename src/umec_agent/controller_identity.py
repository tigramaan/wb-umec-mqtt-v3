from __future__ import annotations

import re
import socket
from pathlib import Path


MAX_DISPLAY_NAME = 128
_SAFE_PART = re.compile(r"^[^/\x00-\x1f\x7f]{1,128}$")


def controller_display_name(*, hostname: str = "", model: str = "", serial: str = "") -> str:
    """Return a human controller name without deriving it from a logical device ID."""
    clean_hostname = _clean(hostname)
    clean_model = _clean(model)
    clean_serial = _clean(serial)
    if clean_model and clean_serial:
        candidate = f"{clean_model} {clean_serial}"
    elif clean_hostname:
        candidate = clean_hostname
    elif clean_model:
        candidate = clean_model
    else:
        candidate = "Wiren Board controller"
    return candidate[:MAX_DISPLAY_NAME].rstrip()


def read_controller_display_name(
    *,
    hostname_path: Path = Path("/etc/hostname"),
    release_path: Path = Path("/etc/wb-release"),
    serial_paths: tuple[Path, ...] = (
        Path("/var/lib/wirenboard/serial"),
        Path("/sys/firmware/devicetree/base/serial-number"),
    ),
) -> str:
    hostname = _read(hostname_path) or socket.gethostname()
    release = _release_values(_read(release_path))
    model = release.get("PRETTY_NAME") or release.get("MODEL") or release.get("WB_MODEL") or ""
    serial = ""
    for path in serial_paths:
        serial = _read(path)
        if serial:
            break
    return controller_display_name(hostname=hostname, model=model, serial=serial)


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="strict").strip().strip("\x00")
    except (OSError, UnicodeError):
        return ""


def _release_values(payload: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in payload.splitlines():
        if "=" not in line or line.lstrip().startswith("#"):
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"\'')
    return values


def _clean(value: str) -> str:
    normalized = " ".join(str(value or "").split())
    return normalized if _SAFE_PART.fullmatch(normalized) else ""
