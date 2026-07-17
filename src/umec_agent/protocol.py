from __future__ import annotations

import base64
import binascii
import hashlib
import itertools
import math
import time
import unicodedata
from dataclasses import dataclass, field
from typing import Any

from .config import AgentConfig
from .local_wb import ControlState, DeviceState, WirenBoardSnapshot, stable_code


JSONRPC_VERSION = "2.0"
PROTOCOL_NAME = "mqtt-connector-v3"
SAFE_JSONRPC_ID_MAX = 9_007_199_254_740_991
DISPLAY_TITLE_MAX_LENGTH = 128


class ProtocolError(ValueError):
    pass


class MessageIds:
    def __init__(self, start: int = 1) -> None:
        self._counter = itertools.count(start)

    def next(self) -> int:
        return next(self._counter)


@dataclass
class StateTracker:
    sent_values: dict[tuple[str, str, str], Any] = field(default_factory=dict)
    sent_at: dict[tuple[str, str, str], float] = field(default_factory=dict)
    sent_online: dict[tuple[str, str], int] = field(default_factory=dict)
    active_errors: set[tuple[str, str]] = field(default_factory=set)

    def reset(self) -> None:
        self.sent_values.clear()
        self.sent_at.clear()
        self.sent_online.clear()
        self.active_errors.clear()

    def clone(self) -> "StateTracker":
        return StateTracker(
            sent_values=dict(self.sent_values),
            sent_at=dict(self.sent_at),
            sent_online=dict(self.sent_online),
            active_errors=set(self.active_errors),
        )

    def heartbeat_due(self, config: AgentConfig, snapshot: WirenBoardSnapshot, now: float) -> bool:
        for device in snapshot.module_devices(config.module_policy):
            for control in snapshot.selected_controls(device, config.control_policy):
                if control.is_command or not control.has_value:
                    continue
                section = "sensor" if control.is_sensor else "parameter"
                key = (device.id, section, control.code)
                sent_at = self.sent_at.get(key)
                if sent_at is None or now - sent_at >= config.control_policy.heartbeat_sec(device.id, control.control_id):
                    return True
        return False

    def numeric_coalescing_due(self, config: AgentConfig, snapshot: WirenBoardSnapshot, now: float) -> bool:
        for device in snapshot.module_devices(config.module_policy):
            for control in snapshot.selected_controls(device, config.control_policy):
                if control.schema_type != "number" or not control.has_value:
                    continue
                section = "sensor" if control.is_sensor else "parameter"
                key = (device.id, section, control.code)
                sent_at = self.sent_at.get(key)
                if sent_at is None or now - sent_at < config.control_policy.default_numeric_min_interval_sec:
                    continue
                if self.sent_values.get(key) != _comparison_value(control):
                    return True
        return False


def build_inventory(
    config: AgentConfig,
    snapshot: WirenBoardSnapshot,
    *,
    message_id: int | None,
    ack_enabled: int = 1,
    now: float | None = None,
    controller_display_name: str | None = None,
) -> dict[str, Any]:
    current_time = float(time.time() if now is None else now)
    ts = int(current_time)
    devices = snapshot.module_devices(config.module_policy)
    model_codes = _resolved_model_codes(devices, snapshot, config)
    modules = [_device_info(device, model_codes[device.id]) for device in devices]
    message = _request("inventory", message_id)
    message["params"] = {
        "protocol": PROTOCOL_NAME,
        "protocols": [PROTOCOL_NAME],
        "ack": {"enabled": 1 if ack_enabled else 0},
        "timestamp": ts,
        "device": {
            "id": config.platform.device_id,
            "modelCode": "wirenboard-controller",
            **({"displayName": _display_title(controller_display_name)} if _display_title(controller_display_name) else {}),
        },
        "modules": modules,
        "models": _build_models(
            devices,
            snapshot,
            config,
            model_codes,
            root_model_code="wirenboard-controller",
        ),
    }
    return message


def build_state(
    config: AgentConfig,
    snapshot: WirenBoardSnapshot,
    *,
    message_id: int | None,
    mode: int = 0,
    tracker: StateTracker | None = None,
    now: float | None = None,
    root_online: int = 1,
) -> dict[str, Any]:
    if mode not in (0, 1):
        raise ProtocolError("state mode must be 0 or 1")
    if mode == 1 and tracker:
        tracker.reset()
    current_time = float(time.time() if now is None else now)
    ts = int(current_time)
    if root_online not in (0, 1):
        raise ProtocolError("root_online must be 0 or 1")
    device_state: dict[str, Any] = {"id": config.platform.device_id}
    if tracker is not None and mode == 1:
        tracker.sent_online[("root", config.platform.device_id)] = root_online
    if mode == 1 or tracker is None or _online_changed(tracker, "root", config.platform.device_id, root_online):
        device_state["online"] = root_online
    modules = []
    for device in snapshot.module_devices(config.module_policy):
        entry = _module_state(
            device,
            snapshot=snapshot,
            config=config,
            mode=mode,
            tracker=tracker,
            root_online=root_online,
            now=current_time,
        )
        if mode == 1 or _has_delta_content(entry):
            modules.append(entry)
    message = _request("state", message_id)
    message["params"] = {
        "mode": mode,
        "timestamp": ts,
        "device": device_state,
        "modules": modules,
    }
    return message


def build_success_response(request_id: Any) -> dict[str, Any]:
    return {"jsonrpc": JSONRPC_VERSION, "id": request_id, "result": {"accepted": 1}}


def build_error_response(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {
        "jsonrpc": JSONRPC_VERSION,
        "id": request_id,
        "error": {"code": code, "message": message},
    }


def validate_jsonrpc_id(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ProtocolError("JSON-RPC id must be a safe numeric integer")
    if value < 0 or value > SAFE_JSONRPC_ID_MAX:
        raise ProtocolError("JSON-RPC id is outside safe numeric range")
    return value


def _request(method: str, message_id: int | None) -> dict[str, Any]:
    message: dict[str, Any] = {"jsonrpc": JSONRPC_VERSION, "method": method}
    if message_id is not None:
        message["id"] = validate_jsonrpc_id(message_id)
    return message


def _device_info(device: DeviceState, model_code: str) -> dict[str, Any]:
    info = {
        "id": device.id,
        "modelCode": model_code,
    }
    if display_name := _display_title(device.title):
        info["displayName"] = display_name
    if firmware := device.meta.get("fw_version") or device.meta.get("firmware"):
        info["firmwareVersion"] = str(firmware)
    if hw := device.meta.get("hw_version") or device.meta.get("hardware"):
        info["hardwareVersion"] = str(hw)
    return info


def _display_title(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    title = " ".join(value.split())
    if not title or len(title) > DISPLAY_TITLE_MAX_LENGTH:
        return None
    if any(unicodedata.category(ch)[0] == "C" for ch in title):
        return None
    if not any(ch.isalnum() for ch in title):
        return None
    for ch in title:
        if ch.isalnum() or ch in " ._:#,+()[]-":
            continue
        return None
    return title


def _model_code(device: DeviceState) -> str:
    return stable_code(str(device.meta.get("device_type") or device.meta.get("hw") or device.id))


def _build_models(
    devices: list[DeviceState],
    snapshot: WirenBoardSnapshot,
    config: AgentConfig,
    model_codes: dict[str, str],
    *,
    root_model_code: str,
) -> list[dict[str, Any]]:
    models: dict[str, dict[str, Any]] = {
        root_model_code: {
            "modelCode": root_model_code,
            "definition": {
                "sensorsSchema": {},
                "parametersSchema": {},
                "commandsSchema": {},
                "metadata": {"source": "wirenboard", "capabilities": {"firmwareUpdate": False}},
            },
        }
    }
    for device in devices:
        model_code = model_codes[device.id]
        model = models.setdefault(
            model_code,
            {
                "modelCode": model_code,
                "definition": {
                    "sensorsSchema": {},
                    "parametersSchema": {},
                    "commandsSchema": {},
                    "metadata": {"source": "wirenboard", "capabilities": {"firmwareUpdate": False}},
                },
            },
        )
        definition = model["definition"]
        for control in snapshot.selected_controls(device, config.control_policy):
            schema = _control_schema(control, config)
            if control.is_sensor:
                definition["sensorsSchema"].setdefault(control.code, schema)
            elif control.is_parameter:
                definition["parametersSchema"].setdefault(control.code, schema)
            elif control.is_command:
                definition["commandsSchema"].setdefault(control.code, schema)
    return [models[key] for key in sorted(models)]


def _control_schema(control: ControlState, config: AgentConfig) -> dict[str, Any]:
    metadata: dict[str, Any] = {
        "sourceId": control.control_id,
        "labelKey": control.label_key(),
    }
    if control.is_command:
        metadata["args"] = []
    else:
        publish_policy: dict[str, Any] = {
            "heartbeatSec": config.control_policy.heartbeat_sec(control.device_id, control.control_id),
        }
        if control.schema_type == "number":
            publish_policy["numericMinIntervalSec"] = config.control_policy.default_numeric_min_interval_sec
        metadata["publishPolicy"] = publish_policy
    return {
        "type": control.schema_type,
        "metadata": metadata,
    }


def _module_state(
    device: DeviceState,
    *,
    snapshot: WirenBoardSnapshot,
    config: AgentConfig,
    mode: int,
    tracker: StateTracker | None,
    root_online: int,
    now: float,
) -> dict[str, Any]:
    module_id = device.id
    module_online = device.online if root_online else 0
    entry: dict[str, Any] = {"id": module_id}
    if tracker is not None and mode == 1:
        tracker.sent_online[("module", module_id)] = module_online
    if mode == 1 or tracker is None or _online_changed(tracker, "module", module_id, module_online):
        entry["online"] = module_online
    sensors = []
    parameters = []
    errors = _device_errors(device, mode=mode, tracker=tracker)
    for control in snapshot.selected_controls(device, config.control_policy):
        control_errors = _control_errors(module_id, control, mode=mode, tracker=tracker)
        should_send_sensor = control.is_sensor and _should_send_value(
            module_id, "sensor", control, config, mode, tracker, now
        )
        if control.is_sensor and (should_send_sensor or control_errors):
            sensor_entry = _sensor_entry(control) if should_send_sensor else {"code": control.code}
            if control_errors:
                sensor_entry["errors"] = control_errors
            sensors.append(sensor_entry)
        elif control.is_parameter:
            if _should_send_value(module_id, "parameter", control, config, mode, tracker, now):
                parameters.append({"code": control.code, "str": _string_value(control.value)})
            if control_errors:
                errors.extend(control_errors)
        elif control_errors:
            errors.extend(control_errors)
    if sensors:
        entry["sensors"] = sensors
    if parameters:
        entry["parameters"] = parameters
    if mode == 1:
        entry["errors"] = errors
    elif errors:
        entry["errors"] = errors
    return entry


def _should_send_value(
    module_id: str,
    section: str,
    control: ControlState,
    config: AgentConfig,
    mode: int,
    tracker: StateTracker | None,
    now: float,
) -> bool:
    if not control.has_value:
        return False
    value = _comparison_value(control)
    key = (module_id, section, control.code)
    if mode == 1 or tracker is None:
        if tracker:
            tracker.sent_values[key] = value
            tracker.sent_at[key] = now
        return True
    previous = tracker.sent_values.get(key)
    changed = previous != value
    if control.schema_type == "number" and previous is not None:
        threshold = config.control_policy.threshold(module_id, control.control_id)
        difference = abs(float(value) - float(previous))
        changed = (difference > 0.0 if threshold == 0.0 else difference >= threshold) and (
            now - tracker.sent_at.get(key, 0.0) >= config.control_policy.default_numeric_min_interval_sec
        )
    heartbeat = now - tracker.sent_at.get(key, 0.0) >= config.control_policy.heartbeat_sec(
        module_id, control.control_id
    )
    if changed or heartbeat:
        tracker.sent_values[key] = value
        tracker.sent_at[key] = now
        return True
    return False


def _sensor_entry(control: ControlState) -> dict[str, Any]:
    value = control.value
    entry: dict[str, Any] = {"code": control.code}
    if control.control_type == "base64":
        text = str(value or "")
        try:
            base64.b64decode(text.encode("ascii"), validate=True)
        except (binascii.Error, UnicodeEncodeError) as exc:
            raise ProtocolError(f"invalid base64 for {control.device_id}/{control.control_id}") from exc
        entry["base64"] = text
    elif isinstance(value, bool):
        entry["flag"] = 1 if value else 0
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        if not math.isfinite(float(value)):
            raise ProtocolError(f"non-finite numeric value for {control.device_id}/{control.control_id}")
        entry["number"] = value
    else:
        entry["str"] = "" if value is None else str(value)
    return entry


def _normalized_value(control: ControlState) -> Any:
    if control.is_parameter:
        return _string_value(control.value)
    return tuple(sorted(_sensor_entry(control).items()))


def _comparison_value(control: ControlState) -> Any:
    if control.schema_type == "number":
        value = control.value
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
            raise ProtocolError(f"non-finite numeric value for {control.device_id}/{control.control_id}")
        return float(value)
    return _normalized_value(control)


def _resolved_model_codes(
    devices: list[DeviceState],
    snapshot: WirenBoardSnapshot,
    config: AgentConfig,
) -> dict[str, str]:
    grouped: dict[str, list[DeviceState]] = {}
    for device in devices:
        grouped.setdefault(_model_code(device), []).append(device)
    result: dict[str, str] = {}
    for base_code, group in grouped.items():
        signatures = {
            device.id: tuple(
                (
                    control.control_id,
                    control.code,
                    control.schema_type,
                    control.is_sensor,
                    control.is_parameter,
                    control.is_command,
                    None if control.is_command else config.control_policy.heartbeat_sec(device.id, control.control_id),
                    config.control_policy.default_numeric_min_interval_sec
                    if control.schema_type == "number" and not control.is_command else None,
                )
                for control in snapshot.selected_controls(device, config.control_policy)
            )
            for device in group
        }
        if len(set(signatures.values())) == 1:
            result.update({device.id: base_code for device in group})
            continue
        for device in group:
            digest = hashlib.sha256(device.id.encode("utf-8")).hexdigest()[:8]
            result[device.id] = f"{base_code}__{stable_code(device.id)[:48]}_{digest}"
    return result


def _string_value(value: Any) -> str:
    if isinstance(value, bool):
        return "1" if value else "0"
    if value is None:
        return ""
    return str(value)


def _device_errors(device: DeviceState, *, mode: int, tracker: StateTracker | None) -> list[dict[str, int | str]]:
    return _error_delta(device.id, device.active_errors, mode=mode, tracker=tracker)


def _control_errors(
    module_id: str,
    control: ControlState,
    *,
    mode: int,
    tracker: StateTracker | None,
) -> list[dict[str, int | str]]:
    return _error_delta(f"{module_id}:{control.code}", control.active_errors, mode=mode, tracker=tracker)


def _error_delta(
    scope: str,
    active_codes: tuple[str, ...],
    *,
    mode: int,
    tracker: StateTracker | None,
) -> list[dict[str, int | str]]:
    active = {(scope, code) for code in active_codes}
    if tracker is None:
        return [{"code": code, "state": 1} for code in active_codes]
    previous = {item for item in tracker.active_errors if item[0] == scope}
    if mode == 1:
        tracker.active_errors.difference_update(previous)
        tracker.active_errors.update(active)
        return [{"code": code, "state": 1} for code in active_codes]
    new_errors = active - previous
    clears = previous - active
    tracker.active_errors.difference_update(clears)
    tracker.active_errors.update(new_errors)
    result = [{"code": code, "state": 1} for _scope, code in sorted(new_errors)]
    result.extend({"code": code, "state": 0} for _scope, code in sorted(clears))
    return result


def _has_delta_content(entry: dict[str, Any]) -> bool:
    return any(key in entry for key in ("online", "sensors", "parameters", "errors"))


def _online_changed(tracker: StateTracker, scope: str, entity_id: str, online: int) -> bool:
    key = (scope, entity_id)
    if tracker.sent_online.get(key) != online:
        tracker.sent_online[key] = online
        return True
    return False
