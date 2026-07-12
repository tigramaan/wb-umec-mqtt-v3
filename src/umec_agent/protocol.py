from __future__ import annotations

import itertools
import time
from typing import Any

from .config import AgentConfig
from .local_wb import WirenBoardSnapshot, stable_code


JSONRPC_VERSION = "2.0"
PROTOCOL_NAME = "mqtt-connector-v3"


class MessageIds:
    def __init__(self, start: int = 1) -> None:
        self._counter = itertools.count(start)

    def next(self) -> int:
        return next(self._counter)


def build_inventory(
    config: AgentConfig,
    snapshot: WirenBoardSnapshot,
    *,
    message_id: int,
    now: float | None = None,
) -> dict[str, Any]:
    ts = int(now or time.time())
    modules = [
        {
            "id": module_id(config, device.id),
            "name": device.display_name(),
            "model": stable_code(device.meta.get("device_type") or device.id),
            "wbDeviceId": device.id,
            "controls": [
                {
                    "id": control.control_id,
                    "code": control.code,
                    "type": control.control_type,
                    "readonly": control.readonly,
                    "writable": control.is_writable,
                }
                for control in sorted(device.controls.values(), key=lambda item: item.control_id)
            ],
        }
        for device in snapshot.module_devices()
    ]
    return {
        "jsonrpc": JSONRPC_VERSION,
        "id": message_id,
        "method": "inventory",
        "params": {
            "protocol": PROTOCOL_NAME,
            "protocols": [PROTOCOL_NAME],
            "timestamp": ts,
            "ack": {"enabled": 1},
            "device": {
                "id": config.platform.device_id,
                "name": config.platform.device_id,
                "role": "wirenboard-hub",
            },
            "modules": modules,
            "models": build_models(modules),
        },
    }


def build_state(
    config: AgentConfig,
    snapshot: WirenBoardSnapshot,
    *,
    message_id: int,
    mode: int = 0,
    now: float | None = None,
) -> dict[str, Any]:
    now_ts = now or time.time()
    params: dict[str, Any] = {
        "timestamp": int(now_ts),
        "mode": mode,
        "ack": {"enabled": 1},
        "device": {
            "id": config.platform.device_id,
            "online": 1,
            "parameters": [
                {"code": "connection_profile", "str": "v3"},
                {"code": "controller_role", "str": "wirenboard-hub"},
            ],
        },
        "modules": [],
    }

    for device in snapshot.module_devices():
        sensors = []
        parameters = []
        for control in sorted(device.controls.values(), key=lambda item: item.control_id):
            entry = control.value_entry(now_ts, config.stale_after_sec)
            sensors.append(entry)
            if control.is_writable:
                parameters.append({"code": control.code, "str": _string_value(control.value)})
        params["modules"].append(
            {
                "id": module_id(config, device.id),
                "online": 1,
                "sensors": sensors,
                "parameters": parameters,
            }
        )
    return {
        "jsonrpc": JSONRPC_VERSION,
        "id": message_id,
        "method": "state",
        "params": params,
    }


def build_success_response(request_id: Any) -> dict[str, Any]:
    return {"jsonrpc": JSONRPC_VERSION, "id": request_id, "result": {"accepted": 1}}


def build_error_response(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {
        "jsonrpc": JSONRPC_VERSION,
        "id": request_id,
        "error": {"code": code, "message": message},
    }


def module_id(config: AgentConfig, wb_device_id: str) -> str:
    return f"{config.platform.device_id}-{stable_code(wb_device_id)}"


def build_models(modules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    model_ids = sorted({str(module.get("model")) for module in modules if module.get("model")})
    return [{"id": model_id, "name": model_id} for model_id in model_ids]


def _string_value(value: Any) -> str:
    if isinstance(value, bool):
        return "1" if value else "0"
    if value is None:
        return ""
    return str(value)
