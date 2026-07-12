from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from .protocol import validate_jsonrpc_id


MAX_PAYLOAD_BYTES = 65536
MAX_ENTRIES = 128
MAX_TARGET_ID_LENGTH = 255
MAX_CODE_LENGTH = 80
MAX_TEXT_LENGTH = 2048


class CommandError(ValueError):
    def __init__(self, code: int, message: str, request_id: int | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.request_id = request_id


@dataclass(frozen=True)
class CommandArg:
    code: str
    value: str


@dataclass(frozen=True)
class P2dWrite:
    module_id: str | None
    code: str
    value: str
    kind: str
    args: tuple[CommandArg, ...] = ()


@dataclass(frozen=True)
class FirmwareTarget:
    module_id: str | None
    firmware: dict[str, Any]


@dataclass(frozen=True)
class P2dAction:
    request_id: int | None = None
    writes: tuple[P2dWrite, ...] = ()
    ack_enabled: int | None = None
    firmware: tuple[FirmwareTarget, ...] = ()


@dataclass(frozen=True)
class PlatformResponse:
    response_id: int
    result: dict[str, Any] | None = None
    error: dict[str, Any] | None = None


def parse_platform_payload(
    payload: bytes,
    *,
    ack_enabled: int,
    max_payload_bytes: int = MAX_PAYLOAD_BYTES,
    max_entries: int = MAX_ENTRIES,
) -> P2dAction | PlatformResponse:
    if len(payload) > max_payload_bytes:
        raise CommandError(-32600, "payload exceeds configured limit")
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise CommandError(-32700, "payload is not valid UTF-8") from exc
    try:
        message = json.loads(text)
    except json.JSONDecodeError as exc:
        raise CommandError(-32700, "Malformed JSON") from exc
    if not isinstance(message, dict):
        raise CommandError(-32600, "JSON-RPC message must be an object")
    return parse_platform_message(message, ack_enabled=ack_enabled, max_entries=max_entries)


def parse_platform_message(
    message: dict[str, Any],
    *,
    ack_enabled: int,
    max_entries: int = MAX_ENTRIES,
) -> P2dAction | PlatformResponse:
    request_id = _safe_request_id(message)
    if message.get("jsonrpc") != "2.0":
        raise CommandError(-32600, "Invalid JSON-RPC version", request_id)
    has_method = "method" in message
    has_result = "result" in message
    has_error = "error" in message
    if has_method and (has_result or has_error):
        raise CommandError(-32600, "request cannot contain result or error", request_id)
    if not has_method and (has_result or has_error):
        return _parse_response(message)
    if not has_method:
        raise CommandError(-32600, "method is required", request_id)
    request_id = _request_id(message, ack_enabled=ack_enabled)
    method = message.get("method")
    try:
        if method == "commands":
            return _parse_commands(message.get("params"), request_id, max_entries=max_entries)
        if method == "config":
            return _parse_config(message.get("params"), request_id)
        raise CommandError(-32601, "Method not found")
    except CommandError as exc:
        if exc.request_id is None:
            exc.request_id = request_id
        raise


def extract_p2d_action(message: dict[str, Any]) -> P2dAction:
    parsed = parse_platform_message(message, ack_enabled=0)
    if isinstance(parsed, PlatformResponse):
        raise CommandError(-32600, "response is not an action")
    return parsed


def extract_command_writes(message: dict[str, Any]) -> list[tuple[str, str]]:
    return [(write.code, write.value) for write in extract_p2d_action(message).writes]


def _parse_response(message: dict[str, Any]) -> PlatformResponse:
    if "id" not in message:
        raise CommandError(-32600, "response id is required")
    try:
        response_id = validate_jsonrpc_id(message["id"])
    except ValueError as exc:
        raise CommandError(-32600, str(exc)) from exc
    if ("result" in message) == ("error" in message):
        raise CommandError(-32600, "response must contain exactly one of result or error")
    result = message.get("result")
    error = message.get("error")
    if result is not None and not isinstance(result, dict):
        raise CommandError(-32600, "response result must be an object")
    if error is not None and not isinstance(error, dict):
        raise CommandError(-32600, "response error must be an object")
    return PlatformResponse(response_id=response_id, result=result, error=error)


def _request_id(message: dict[str, Any], *, ack_enabled: int) -> int | None:
    if "id" not in message:
        if ack_enabled:
            raise CommandError(-32600, "id is required when ACK is enabled")
        return None
    try:
        return validate_jsonrpc_id(message["id"])
    except ValueError as exc:
        raise CommandError(-32600, str(exc)) from exc


def _safe_request_id(message: dict[str, Any]) -> int | None:
    if "id" not in message:
        return None
    try:
        return validate_jsonrpc_id(message["id"])
    except ValueError:
        return None


def _parse_commands(params: Any, request_id: int | None, *, max_entries: int) -> P2dAction:
    params = _params_object(params)
    _reject_unknown_keys(params, {"timestamp", "parameters", "commands", "modules"})
    _timestamp(params)
    writes: list[P2dWrite] = []
    seen: set[tuple[str | None, str, str]] = set()
    _extend_command_entries(writes, seen, None, params, max_entries=max_entries)
    modules = params.get("modules", [])
    if modules is not None:
        if not isinstance(modules, list):
            raise CommandError(-32602, "modules must be an array")
        module_ids: set[str] = set()
        for module in modules:
            if not isinstance(module, dict):
                raise CommandError(-32602, "module entry must be an object")
            _reject_unknown_keys(module, {"id", "parameters", "commands"})
            module_id = _target_id(module.get("id"))
            if module_id in module_ids:
                raise CommandError(-32602, "duplicate module id")
            module_ids.add(module_id)
            _extend_command_entries(writes, seen, module_id, module, max_entries=max_entries)
    if not writes:
        raise CommandError(-32602, "at least one command entry is required")
    if len(writes) > max_entries:
        raise CommandError(-32602, "too many command entries")
    return P2dAction(request_id=request_id, writes=tuple(writes))


def _parse_config(params: Any, request_id: int | None) -> P2dAction:
    params = _params_object(params)
    _reject_unknown_keys(params, {"timestamp", "firmware", "ack", "modules"})
    _timestamp(params)
    ack_enabled = None
    if "ack" in params:
        ack = params["ack"]
        if not isinstance(ack, dict):
            raise CommandError(-32602, "ack must be an object")
        _reject_unknown_keys(ack, {"enabled"})
        enabled = ack.get("enabled")
        if enabled not in (0, 1):
            raise CommandError(-32602, "ack.enabled must be 0 or 1")
        ack_enabled = enabled
    firmware: list[FirmwareTarget] = []
    if "firmware" in params:
        firmware.append(FirmwareTarget(module_id=None, firmware=_firmware(params["firmware"])))
    modules = params.get("modules", [])
    if modules is not None:
        if not isinstance(modules, list):
            raise CommandError(-32602, "modules must be an array")
        module_ids: set[str] = set()
        for module in modules:
            if not isinstance(module, dict):
                raise CommandError(-32602, "module entry must be an object")
            _reject_unknown_keys(module, {"id", "firmware"})
            module_id = _target_id(module.get("id"))
            if module_id in module_ids:
                raise CommandError(-32602, "duplicate module id")
            module_ids.add(module_id)
            if "firmware" not in module:
                raise CommandError(-32602, "module firmware is required")
            firmware.append(FirmwareTarget(module_id=module_id, firmware=_firmware(module["firmware"])))
    if firmware:
        raise CommandError(-32010, "Unsupported mode")
    if ack_enabled is None:
        raise CommandError(-32602, "config requires ack or firmware")
    return P2dAction(request_id=request_id, ack_enabled=ack_enabled)


def _params_object(params: Any) -> dict[str, Any]:
    if not isinstance(params, dict):
        raise CommandError(-32602, "params must be an object")
    return params


def _reject_unknown_keys(value: dict[str, Any], allowed: set[str]) -> None:
    unknown = set(value) - allowed
    if unknown:
        raise CommandError(-32602, "Invalid params")


def _timestamp(params: dict[str, Any]) -> None:
    value = params.get("timestamp")
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise CommandError(-32602, "timestamp is required")


def _extend_command_entries(
    writes: list[P2dWrite],
    seen: set[tuple[str | None, str, str]],
    module_id: str | None,
    container: dict[str, Any],
    *,
    max_entries: int,
) -> None:
    for key in ("parameters", "commands"):
        raw = container.get(key, [])
        if raw is None:
            continue
        if not isinstance(raw, list):
            raise CommandError(-32602, f"{key} must be an array")
        for entry in raw:
            if not isinstance(entry, dict):
                raise CommandError(-32602, f"{key} entry must be an object")
            code = _code(entry.get("code"))
            duplicate_key = (module_id, key, code)
            if duplicate_key in seen:
                raise CommandError(-32602, "duplicate target entry")
            seen.add(duplicate_key)
            if key == "parameters":
                if set(entry) != {"code", "str"}:
                    raise CommandError(-32602, "parameter entries require only code and str")
                writes.append(P2dWrite(module_id=module_id, code=code, value=_text(entry.get("str")), kind="parameter"))
            else:
                writes.append(_command_write(entry, module_id=module_id, code=code, max_entries=max_entries))


def _command_args(args: list[Any], *, max_entries: int) -> tuple[CommandArg, ...]:
    if len(args) > max_entries:
        raise CommandError(-32602, "too many command arguments")
    result: list[CommandArg] = []
    seen: set[str] = set()
    for arg in args:
        if not isinstance(arg, dict):
            raise CommandError(-32602, "command arguments require code and str")
        _reject_unknown_keys(arg, {"code", "str"})
        if "code" not in arg or "str" not in arg:
            raise CommandError(-32602, "command arguments require code and str")
        code = _code(arg.get("code"))
        value = _text(arg.get("str"))
        if code in seen:
            raise CommandError(-32602, "duplicate command argument")
        seen.add(code)
        result.append(CommandArg(code=code, value=value))
    return tuple(result)


def _command_write(entry: dict[str, Any], *, module_id: str | None, code: str, max_entries: int) -> P2dWrite:
    allowed = {"code", "args"}
    if not set(entry).issubset(allowed):
        raise CommandError(-32602, "command entries allow only code and args")
    args = entry.get("args", [])
    if args is None:
        args = []
    if not isinstance(args, list):
        raise CommandError(-32602, "command args must be an array")
    parsed_args = _command_args(args, max_entries=max_entries)
    value = "1" if not parsed_args else (parsed_args[0].value if len(parsed_args) == 1 else "")
    return P2dWrite(module_id=module_id, code=code, value=value, kind="command", args=parsed_args)


def _firmware(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise CommandError(-32602, "firmware must be an object")
    _reject_unknown_keys(raw, {"url", "hash"})
    firmware = {"url": _text(raw.get("url"))}
    if "hash" in raw:
        firmware["hash"] = _text(raw["hash"])
    return firmware


def _bounded_string(value: Any, *, max_length: int) -> str:
    if not isinstance(value, str) or not value or len(value) > max_length:
        raise CommandError(-32602, "Invalid params")
    return value


def _target_id(value: Any) -> str:
    return _bounded_string(value, max_length=MAX_TARGET_ID_LENGTH)


def _code(value: Any) -> str:
    return _bounded_string(value, max_length=MAX_CODE_LENGTH)


def _text(value: Any) -> str:
    return _bounded_string(value, max_length=MAX_TEXT_LENGTH)
