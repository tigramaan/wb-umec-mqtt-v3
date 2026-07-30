from __future__ import annotations

import re
import socket
import unicodedata
from pathlib import Path
from typing import Any


MAX_DISPLAY_NAME = 128
_SAFE_PART = re.compile(r"^[^/\x00-\x1f\x7f]{1,128}$")
_IDENTITY_TOKEN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")
_GENERIC_HOSTNAMES = {"localhost", "wirenboard"}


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


def controller_hardware_identity(*, hostname: str = "", model: str = "", serial: str = "") -> dict[str, Any]:
    """Return the canonical provisioning-only identity of one physical controller."""
    hardware_id = _identity_token(serial, 3, 256, lower=False)
    if not hardware_id:
        candidate = _identity_token(hostname, 3, 256, lower=False)
        if candidate and candidate.lower() not in _GENERIC_HOSTNAMES:
            hardware_id = candidate
    if not hardware_id:
        raise ValueError("hardware_identity_unavailable")
    return {
        "schema": "umec.hardware-identity",
        "version": 1,
        "product": "wirenboard",
        "model": _model_token(model),
        "hardwareId": hardware_id,
    }


def read_controller_hardware_identity(
    *,
    hostname_path: Path = Path("/etc/hostname"),
    release_path: Path = Path("/etc/wb-release"),
    serial_paths: tuple[Path, ...] = (
        Path("/var/lib/wirenboard/serial"),
        Path("/sys/firmware/devicetree/base/serial-number"),
        Path("/proc/device-tree/serial-number"),
    ),
) -> dict[str, Any]:
    hostname = _read(hostname_path) or socket.gethostname()
    release = _release_values(_read(release_path))
    model = release.get("WB_MODEL") or release.get("MODEL") or release.get("PRETTY_NAME") or ""
    serial = ""
    for path in serial_paths:
        serial = _read(path)
        if serial:
            break
    return controller_hardware_identity(hostname=hostname, model=model, serial=serial)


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


def _identity_token(value: str, minimum: int, maximum: int, *, lower: bool) -> str:
    normalized = unicodedata.normalize("NFC", str(value or "")).strip()
    if not minimum <= len(normalized) <= maximum or _IDENTITY_TOKEN.fullmatch(normalized) is None:
        return ""
    return normalized.lower() if lower else normalized


def _model_token(value: str) -> str:
    normalized = unicodedata.normalize("NFC", str(value or "")).strip()
    normalized = re.sub(r"(?i)^wiren[\s._:-]*board[\s._:-]*", "wb", normalized)
    normalized = re.sub(r"[^A-Za-z0-9._:-]+", "-", normalized).strip("._:-").lower()
    if normalized and normalized[0].isdigit():
        normalized = "wb" + normalized
    return _identity_token(normalized, 2, 64, lower=True) or "wb-controller"
