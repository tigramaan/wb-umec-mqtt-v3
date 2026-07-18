from __future__ import annotations

import json
import math
import re
import time
from datetime import datetime, timezone
from dataclasses import dataclass, field
from typing import Any

from .config import ControlPolicy, ModulePolicy


CONTROL_VALUE_RE = re.compile(r"^/devices/([^/]+)/controls/([^/]+)$")
CONTROL_META_JSON_RE = re.compile(r"^/devices/([^/]+)/controls/([^/]+)/meta$")
CONTROL_META_RE = re.compile(r"^/devices/([^/]+)/controls/([^/]+)/meta/([^/]+)$")
DEVICE_META_JSON_RE = re.compile(r"^/devices/([^/]+)/meta$")
DEVICE_META_RE = re.compile(r"^/devices/([^/]+)/meta/([^/]+)$")
SERVICE_DEVICES = frozenset(
    (
        "alarms",
        "buzzer",
        "codex_exec",
        "codex_patch_service",
        "hwmon",
        "knx",
        "metrics",
        "network",
        "power_status",
        "system",
        "wbrules",
    )
)
SERVICE_DEVICE_PREFIXES = ("system__",)
BUILTIN_PHYSICAL_DEVICES = frozenset(("wb-adc", "wb-gpio"))
PHYSICAL_DRIVERS = frozenset(
    (
        "modbus",
        "serial",
        "wb-adc",
        "wb-gpio",
        "wb-modbus",
        "wb-mqtt-serial",
        "wb-mqtt-serial-client",
    )
)
SERVICE_DRIVERS = frozenset(
    (
        "knx",
        "virtual",
        "wb-cloud-agent",
        "wb-rules",
        "wbrules",
    )
)
WB_SERIAL_DEVICE_RE = re.compile(r"^wb-[a-z0-9]+(?:-[a-z0-9]+)*_\d+$")
WB_MODEL_DEVICE_RE = re.compile(r"^wb-[a-z0-9]+v\d+$")
WB_MODBUS_SLOT_RE = re.compile(r"^wb-modbus-\d+-\d+$")
DEVICE_INVENTORY_META_KEYS = frozenset(
    ("device_type", "driver", "firmware", "fw_version", "hardware", "hw", "name", "title")
)
NUMBER_CONTROL_TYPES = frozenset(
    (
        "angle",
        "co2",
        "concentration",
        "current",
        "energy",
        "frequency",
        "humidity",
        "lux",
        "power",
        "pressure",
        "range",
        "resistance",
        "rpm",
        "sound_level",
        "temperature",
        "value",
        "voltage",
    )
)
BOOL_CONTROL_TYPES = frozenset(("alarm", "switch"))
WB_SCALAR_CONTROL_TYPES = frozenset(
    (
        "alarm",
        "angle",
        "atmospheric_pressure",
        "co2",
        "concentration",
        "current",
        "energy",
        "frequency",
        "heat_energy",
        "heat_power",
        "humidity",
        "lux",
        "power",
        "power_consumption",
        "pressure",
        "pushbutton",
        "rainfall",
        "range",
        "rel_humidity",
        "resistance",
        "rgb",
        "rpm",
        "sound_level",
        "switch",
        "temperature",
        "text",
        "unixtime",
        "value",
        "voltage",
        "w1-id",
        "water_consumption",
        "water_flow",
        "wind_speed",
    )
)


class SnapshotError(ValueError):
    pass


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
        if any(ch in stripped for ch in ".eE"):
            value = float(stripped)
            return value if math.isfinite(value) else stripped
        return int(stripped)
    except ValueError:
        return stripped


def truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on", "error", "disconnected")
    return bool(value)


def _iso_timestamp(value: float) -> str | None:
    if value <= 0:
        return None
    return datetime.fromtimestamp(value, timezone.utc).isoformat().replace("+00:00", "Z")


def wb_read_error(value: Any) -> bool:
    # Wiren Board MQTT Conventions: /meta/error flags include "r" for read/device error.
    # See https://github.com/wirenboard/conventions#errors.
    return "r" in wb_error_flags(value)


def wb_error_flags(value: Any) -> frozenset[str]:
    """Normalize WB r/w/p metadata while retaining legacy boolean errors."""
    if isinstance(value, str):
        stripped = value.strip().lower()
        if stripped in ("", "0", "false", "no", "off", "null", "none"):
            return frozenset()
        flags = stripped.translate(str.maketrans("", "", " ,;|"))
        if flags and set(flags) <= {"r", "w", "p"}:
            return frozenset(flags)
        if stripped in ("error", "disconnected", "offline", "unavailable"):
            return frozenset(("r",))
        if stripped == "stale":
            return frozenset(("p",))
        return frozenset(("r",))
    return frozenset(("r",)) if truthy(value) else frozenset()


@dataclass
class ControlState:
    device_id: str
    control_id: str
    code: str
    value: Any = None
    has_value: bool = False
    meta: dict[str, Any] = field(default_factory=dict)
    last_seen: float = 0.0
    last_source: str = "unknown"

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
        return str(self.meta.get("type") or "text").lower()

    @property
    def is_pushbutton(self) -> bool:
        return self.control_type in ("pushbutton", "button", "action")

    @property
    def is_writable(self) -> bool:
        return not self.readonly or self.is_pushbutton

    @property
    def is_sensor(self) -> bool:
        return self.readonly and not self.is_pushbutton

    @property
    def is_parameter(self) -> bool:
        return self.is_writable and not self.is_pushbutton

    @property
    def is_command(self) -> bool:
        return self.is_pushbutton

    @property
    def schema_type(self) -> str:
        if self.control_type in NUMBER_CONTROL_TYPES:
            return "number"
        if self.control_type in BOOL_CONTROL_TYPES:
            return "bool"
        if self.control_type == "base64":
            return "base64"
        return "string"

    @property
    def active_errors(self) -> tuple[str, ...]:
        flags = set(wb_error_flags(self.meta.get("error")))
        if truthy(self.meta.get("disconnected")):
            flags.add("r")
        errors = []
        if "r" in flags:
            errors.append("sensor_disconnected")
        if "p" in flags:
            errors.append("sensor_stale")
        if "w" in flags:
            errors.append("control_write_failure")
        return tuple(errors)

    def label_key(self) -> str:
        return f"wb.{stable_code(self.device_id)}.{self.code}"


@dataclass
class DeviceState:
    id: str
    title: str | None = None
    meta: dict[str, Any] = field(default_factory=dict)
    controls: dict[str, ControlState] = field(default_factory=dict)

    @property
    def virtual(self) -> bool:
        return str(self.meta.get("driver") or "").lower() == "virtual"

    @property
    def failed(self) -> bool:
        return "r" in self.error_flags

    @property
    def error_flags(self) -> frozenset[str]:
        flags = set(wb_error_flags(self.meta.get("error")))
        if truthy(self.meta.get("disconnected")):
            flags.add("r")
        return frozenset(flags)

    @property
    def online(self) -> int:
        return 0 if self.failed else 1

    @property
    def active_errors(self) -> tuple[str, ...]:
        errors = []
        if "r" in self.error_flags:
            errors.append("device_failure")
        if "p" in self.error_flags:
            errors.append("device_stale")
        if "w" in self.error_flags:
            errors.append("device_write_failure")
        return tuple(errors)

    def display_name(self) -> str:
        return self.title or self.id

    def model_code(self) -> str:
        return stable_code(str(self.meta.get("device_type") or self.meta.get("hw") or self.id))

    def discovery_type(self, service_devices: set[str]) -> str:
        device_id = self.id.lower()
        driver = str(self.meta.get("driver") or "").strip().lower()
        device_type = str(self.meta.get("device_type") or "").strip().lower()
        hw = str(self.meta.get("hw") or "").strip().lower()
        name = self.display_name().strip().lower()

        configured_services = {item.lower() for item in service_devices}
        if device_id in configured_services or any(device_id.startswith(prefix) for prefix in SERVICE_DEVICE_PREFIXES):
            return "service"
        if driver in SERVICE_DRIVERS:
            if device_id in SERVICE_DEVICES or any(device_id.startswith(prefix) for prefix in SERVICE_DEVICE_PREFIXES):
                return "service"
            return "other"
        if device_id in BUILTIN_PHYSICAL_DEVICES:
            return "physical"
        if driver in PHYSICAL_DRIVERS:
            return "physical"
        wb_hardware_id = (
            WB_SERIAL_DEVICE_RE.match(device_id)
            or WB_MODEL_DEVICE_RE.match(device_id)
            or WB_MODBUS_SLOT_RE.match(device_id)
        )
        if wb_hardware_id and (
            not driver
            or driver in PHYSICAL_DRIVERS
            or device_type.startswith("wb-")
            or hw.startswith("wb-")
            or name.startswith("wb-")
        ):
            return "physical"
        return "other"


class WirenBoardSnapshot:
    def __init__(
        self,
        *,
        ignored_devices: tuple[str, ...] = (),
        include_virtual_devices: bool = False,
        service_devices: tuple[str, ...] = tuple(SERVICE_DEVICES),
        max_modules: int = 256,
        max_controls_per_module: int = 512,
    ) -> None:
        self.devices: dict[str, DeviceState] = {}
        self.ignored_devices = set(ignored_devices)
        self.include_virtual_devices = include_virtual_devices
        self.service_devices = set(SERVICE_DEVICES).union(service_devices)
        self.max_modules = max_modules
        self.max_controls_per_module = max_controls_per_module
        self.inventory_dirty = True
        self.inventory_revision = 0

    def update_topic(
        self,
        topic: str,
        payload: bytes | str,
        ts: float | None = None,
        *,
        retain: bool = False,
    ) -> bool:
        ts = ts or time.time()
        value = coerce_payload(payload)
        changed = False
        if match := CONTROL_VALUE_RE.match(topic):
            device_id, control_id = match.groups()
            control = self._ensure_control(device_id, control_id)
            changed = not control.has_value or control.value != value
            control.value = value
            control.has_value = True
            control.last_seen = ts
            control.last_source = "wb_retained" if retain else "wb_live"
            return changed
        if match := CONTROL_META_JSON_RE.match(topic):
            device_id, control_id = match.groups()
            metadata = self._control_metadata(payload, topic)
            return self._update_control_metadata(device_id, control_id, metadata)
        if match := CONTROL_META_RE.match(topic):
            device_id, control_id, meta_key = match.groups()
            return self._update_control_metadata(device_id, control_id, {meta_key: value})
        if match := DEVICE_META_JSON_RE.match(topic):
            (device_id,) = match.groups()
            metadata = self._metadata_object(payload, topic)
            return self._update_device_metadata(device_id, metadata)
        if match := DEVICE_META_RE.match(topic):
            device_id, meta_key = match.groups()
            return self._update_device_metadata(device_id, {meta_key: value})
        return False

    def discovered_devices(self) -> list[DeviceState]:
        result: list[DeviceState] = []
        for device in self.devices.values():
            if device.id in self.ignored_devices:
                continue
            if device.virtual and not self.include_virtual_devices and device.id not in self.service_devices:
                continue
            if not device.controls and not {"error", "disconnected"}.intersection(device.meta):
                continue
            if len(device.controls) > self.max_controls_per_module:
                raise SnapshotError(f"module {device.id} exceeds max_controls_per_module")
            self._check_control_code_collisions(device)
            result.append(device)
        if len(result) > self.max_modules:
            raise SnapshotError("snapshot exceeds max_modules")
        return sorted(result, key=lambda item: item.id)

    def module_devices(self, policy: ModulePolicy | None = None) -> list[DeviceState]:
        devices = self.discovered_devices()
        if policy is None:
            return devices
        return [device for device in devices if self.is_published(device, policy)]

    def excluded_devices(self, policy: ModulePolicy | None = None) -> list[DeviceState]:
        if policy is None:
            return []
        return [device for device in self.discovered_devices() if not self.is_published(device, policy)]

    def module_summaries(self, policy: ModulePolicy | None = None) -> list[dict[str, Any]]:
        result = []
        for device in self.discovered_devices():
            discovery_type = device.discovery_type(self.service_devices)
            result.append(
                {
                    "id": device.id,
                    "stableId": device.id,
                    "name": device.display_name(),
                    "model": device.model_code(),
                    "type": discovery_type,
                    "rawType": str(device.meta.get("device_type") or device.meta.get("driver") or "device"),
                    "online": bool(device.online),
                    "published": True if policy is None else self.is_published(device, policy),
                    "controlCount": len(device.controls),
                }
            )
        return result

    def is_published(self, device: DeviceState, policy: ModulePolicy) -> bool:
        override = policy.overrides.get(device.id)
        if override is not None:
            return override
        discovery_type = device.discovery_type(self.service_devices)
        if discovery_type == "physical":
            return policy.physical_default
        if discovery_type == "service":
            return policy.service_default
        return False

    def selected_controls(self, device: DeviceState, policy: ControlPolicy | None = None) -> list[ControlState]:
        controls = sorted(device.controls.values(), key=lambda item: item.control_id)
        if policy is None:
            return controls
        return [control for control in controls if policy.selected(device.id, control.control_id)]

    def control_summaries(
        self,
        device_id: str,
        policy: ControlPolicy,
        module_policy: ModulePolicy | None = None,
    ) -> dict[str, Any]:
        device = next((item for item in self.discovered_devices() if item.id == device_id), None)
        if device is None:
            raise SnapshotError("unknown device")
        controls = []
        for control in sorted(device.controls.values(), key=lambda item: item.control_id):
            selected = policy.selected(device.id, control.control_id)
            summary: dict[str, Any] = {
                "id": control.control_id,
                "stableId": control.control_id,
                "code": control.code,
                "name": self._control_title(control),
                "type": control.control_type,
                "valueType": control.schema_type,
                "kind": "command" if control.is_command else ("parameter" if control.is_parameter else "sensor"),
                "selected": selected,
                "hasValue": control.has_value,
                "lastSource": control.last_source,
                "receivedAt": _iso_timestamp(control.last_seen),
                "platformRetention": "publishing" if selected else "retained_not_deleted",
                "errors": list(control.active_errors),
            }
            if not control.is_command:
                summary["heartbeatSec"] = policy.heartbeat_sec(device.id, control.control_id)
                if control.schema_type == "number":
                    summary["threshold"] = policy.threshold(device.id, control.control_id)
            controls.append(summary)
        return {
            "device": {
                "id": device.id,
                "stableId": device.id,
                "name": device.display_name(),
                "model": device.model_code(),
                "online": bool(device.online),
                "published": True if module_policy is None else self.is_published(device, module_policy),
                "errors": list(device.active_errors),
            },
            "controls": controls,
        }

    def command_map(
        self,
        policy: ModulePolicy | None = None,
        control_policy: ControlPolicy | None = None,
    ) -> dict[tuple[str | None, str], tuple[str, str, str]]:
        mapping: dict[tuple[str | None, str], tuple[str, str, str]] = {}
        for device in self.module_devices(policy):
            for control in self.selected_controls(device, control_policy):
                if control.is_parameter:
                    mapping[(device.id, control.code)] = (device.id, control.control_id, "parameter")
                elif control.is_command:
                    mapping[(device.id, control.code)] = (device.id, control.control_id, "command")
        return mapping

    def mark_inventory_clean(self) -> None:
        self.inventory_dirty = False

    def _ensure_device(self, device_id: str) -> DeviceState:
        if device_id not in self.devices:
            self.devices[device_id] = DeviceState(id=device_id)
            self._mark_inventory_dirty()
        return self.devices[device_id]

    def _ensure_control(self, device_id: str, control_id: str) -> ControlState:
        device = self._ensure_device(device_id)
        if control_id not in device.controls:
            device.controls[control_id] = ControlState(
                device_id=device_id,
                control_id=control_id,
                code=stable_code(control_id),
            )
            self._mark_inventory_dirty()
        return device.controls[control_id]

    def _metadata_object(self, payload: bytes | str, topic: str) -> dict[str, Any]:
        text = payload.decode("utf-8", errors="replace") if isinstance(payload, bytes) else payload
        if text.strip() == "":
            return {}
        try:
            value = json.loads(text)
        except json.JSONDecodeError as exc:
            raise SnapshotError(f"invalid metadata JSON on {topic}") from exc
        if not isinstance(value, dict):
            raise SnapshotError(f"metadata on {topic} must be an object")
        return value

    def _control_metadata(self, payload: bytes | str, topic: str) -> dict[str, Any]:
        """Parse current JSON metadata and the legacy WB scalar control type."""
        text = payload.decode("utf-8", errors="replace") if isinstance(payload, bytes) else payload
        stripped = text.strip()
        if stripped == "":
            return {}
        try:
            value = json.loads(text)
        except json.JSONDecodeError as exc:
            if stripped.lower() in WB_SCALAR_CONTROL_TYPES:
                return {"type": stripped.lower()}
            raise SnapshotError(f"invalid metadata JSON on {topic}") from exc
        if isinstance(value, dict):
            return value
        if isinstance(value, str) and value.strip().lower() in WB_SCALAR_CONTROL_TYPES:
            return {"type": value.strip().lower()}
        raise SnapshotError(f"metadata on {topic} must be an object or WB control type")

    def _update_control_metadata(
        self,
        device_id: str,
        control_id: str,
        metadata: dict[str, Any],
    ) -> bool:
        control = self._ensure_control(device_id, control_id)
        changed = False
        for key, value in metadata.items():
            if control.meta.get(key) != value:
                control.meta[key] = value
                changed = True
                if key in ("readonly", "type"):
                    self._mark_inventory_dirty()
        return changed

    def _update_device_metadata(self, device_id: str, metadata: dict[str, Any]) -> bool:
        device = self._ensure_device(device_id)
        changed = False
        for key, value in metadata.items():
            if key in ("name", "title"):
                title = self._metadata_title(value)
                if title is not None and device.title != title:
                    device.title = title
                    changed = True
                    self._mark_inventory_dirty()
                continue
            if device.meta.get(key) != value:
                device.meta[key] = value
                changed = True
                if key in DEVICE_INVENTORY_META_KEYS:
                    self._mark_inventory_dirty()
        return changed

    def _mark_inventory_dirty(self) -> None:
        self.inventory_dirty = True
        self.inventory_revision += 1

    @staticmethod
    def _metadata_title(value: Any) -> str | None:
        if isinstance(value, str):
            return value
        if isinstance(value, dict):
            for key in ("en", "ru"):
                if isinstance(value.get(key), str):
                    return value[key]
            return next((item for item in value.values() if isinstance(item, str)), None)
        return None

    def _check_control_code_collisions(self, device: DeviceState) -> None:
        seen: dict[str, str] = {}
        for control in sorted(device.controls.values(), key=lambda item: item.control_id):
            previous = seen.setdefault(control.code, control.control_id)
            if previous != control.control_id:
                raise SnapshotError(
                    f"module {device.id} has duplicate normalized control code {control.code}"
                )

    @staticmethod
    def _control_title(control: ControlState) -> str:
        title = control.meta.get("title") or control.meta.get("name")
        if isinstance(title, str) and title.strip():
            return title.strip()
        if isinstance(title, dict):
            for language in ("en", "ru"):
                value = title.get(language)
                if isinstance(value, str) and value.strip():
                    return value.strip()
        return control.control_id
