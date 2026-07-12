from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any


CONTROL_VALUE_RE = re.compile(r"^/devices/([^/]+)/controls/([^/]+)$")
CONTROL_META_RE = re.compile(r"^/devices/([^/]+)/controls/([^/]+)/meta/([^/]+)$")
DEVICE_META_RE = re.compile(r"^/devices/([^/]+)/meta/([^/]+)$")


def stable_code(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9]+", "_", value)
    value = re.sub(r"_+", "_", value).strip("_")
    return value or "unnamed"


def coerce_payload(payload: bytes | str) -> Any:
    if isinstance(payload, bytes):
        text = payload.decode("utf-8", errors="replace")
    else:
        text = payload
    stripped = text.strip()
    if stripped == "":
        return ""
    lowered = stripped.lower()
    if lowered in ("true", "false"):
        return lowered == "true"
    try:
        if "." in stripped:
            return float(stripped)
        return int(stripped)
    except ValueError:
        return stripped


@dataclass
class ControlState:
    device_id: str
    control_id: str
    code: str
    value: Any = None
    meta: dict[str, Any] = field(default_factory=dict)
    last_seen: float = field(default_factory=time.time)

    @property
    def readonly(self) -> bool:
        value = self.meta.get("readonly")
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.lower() in ("1", "true", "yes", "readonly")
        return True

    @property
    def control_type(self) -> str:
        raw = self.meta.get("type")
        return str(raw or "text").lower()

    @property
    def is_switch_like(self) -> bool:
        return self.control_type in ("switch", "pushbutton")

    @property
    def is_writable(self) -> bool:
        return not self.readonly or self.is_switch_like

    def value_entry(self, now: float, stale_after_sec: int) -> dict[str, Any]:
        entry: dict[str, Any] = {
            "code": self.code,
            "status": freshness_status(self.last_seen, now, stale_after_sec),
            "lastSeen": int(self.last_seen),
        }
        value = self.value
        if isinstance(value, bool):
            entry["flag"] = 1 if value else 0
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            entry["number"] = value
        elif value is not None:
            entry["str"] = str(value)
        else:
            entry["str"] = ""
        return entry


@dataclass
class DeviceState:
    id: str
    title: str | None = None
    meta: dict[str, Any] = field(default_factory=dict)
    controls: dict[str, ControlState] = field(default_factory=dict)

    @property
    def virtual(self) -> bool:
        raw = self.meta.get("driver")
        return str(raw or "").lower() == "virtual"

    def display_name(self) -> str:
        return self.title or self.id


class WirenBoardSnapshot:
    def __init__(
        self,
        *,
        ignored_devices: tuple[str, ...] = (),
        include_virtual_devices: bool = False,
    ) -> None:
        self.devices: dict[str, DeviceState] = {}
        self.ignored_devices = set(ignored_devices)
        self.include_virtual_devices = include_virtual_devices

    def update_topic(self, topic: str, payload: bytes | str, ts: float | None = None) -> bool:
        ts = ts or time.time()
        value = coerce_payload(payload)
        if match := CONTROL_VALUE_RE.match(topic):
            device_id, control_id = match.groups()
            control = self._ensure_control(device_id, control_id)
            control.value = value
            control.last_seen = ts
            return True
        if match := CONTROL_META_RE.match(topic):
            device_id, control_id, meta_key = match.groups()
            control = self._ensure_control(device_id, control_id)
            control.meta[meta_key] = value
            control.last_seen = ts
            return True
        if match := DEVICE_META_RE.match(topic):
            device_id, meta_key = match.groups()
            device = self._ensure_device(device_id)
            if meta_key == "name":
                device.title = str(value)
            else:
                device.meta[meta_key] = value
            return True
        return False

    def module_devices(self) -> list[DeviceState]:
        result: list[DeviceState] = []
        for device in self.devices.values():
            if device.id in self.ignored_devices:
                continue
            if device.virtual and not self.include_virtual_devices:
                continue
            if not device.controls:
                continue
            result.append(device)
        return sorted(result, key=lambda item: item.id)

    def command_map(self) -> dict[str, tuple[str, str]]:
        mapping: dict[str, tuple[str, str]] = {}
        for device in self.module_devices():
            for control in device.controls.values():
                if control.is_writable:
                    target = (device.id, control.control_id)
                    mapping[control.code] = target
                    mapping[f"{stable_code(device.id)}.{control.code}"] = target
        return mapping

    def _ensure_device(self, device_id: str) -> DeviceState:
        if device_id not in self.devices:
            self.devices[device_id] = DeviceState(id=device_id)
        return self.devices[device_id]

    def _ensure_control(self, device_id: str, control_id: str) -> ControlState:
        device = self._ensure_device(device_id)
        if control_id not in device.controls:
            code = stable_code(f"{device_id}_{control_id}")
            device.controls[control_id] = ControlState(
                device_id=device_id,
                control_id=control_id,
                code=code,
            )
        return device.controls[control_id]


def freshness_status(last_seen: float, now: float, stale_after_sec: int) -> str:
    age = max(0.0, now - last_seen)
    if age > stale_after_sec:
        return "stale"
    return "ok"
