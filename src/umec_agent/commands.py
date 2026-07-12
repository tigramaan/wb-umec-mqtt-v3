from __future__ import annotations

from typing import Any


class CommandError(ValueError):
    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def extract_command_writes(message: dict[str, Any]) -> list[tuple[str, str]]:
    if message.get("jsonrpc") != "2.0":
        raise CommandError(-32600, "Invalid JSON-RPC version")
    method = message.get("method")
    if method not in ("commands", "config"):
        raise CommandError(-32601, "Method not found")
    params = message.get("params")
    if not isinstance(params, dict):
        raise CommandError(-32602, "params must be an object")

    if method == "config":
        return []

    writes: list[tuple[str, str]] = []
    for entry in _iter_entries(params):
        code = entry.get("code")
        if not isinstance(code, str) or not code:
            raise CommandError(-32602, "command entry code is required")
        if "str" in entry:
            writes.append((code, str(entry["str"])))
        elif "number" in entry:
            writes.append((code, str(entry["number"])))
        elif "flag" in entry:
            writes.append((code, "1" if bool(entry["flag"]) else "0"))
        elif "args" in entry and isinstance(entry["args"], list):
            writes.append((code, _args_to_value(entry["args"])))
        else:
            raise CommandError(-32602, "command value is required")
    if not writes:
        raise CommandError(-32602, "at least one command entry is required")
    return writes


def _iter_entries(params: dict[str, Any]) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    device = params.get("device")
    if isinstance(device, dict):
        entries.extend(_entries_from_container(device))
    modules = params.get("modules")
    if isinstance(modules, list):
        for module in modules:
            if isinstance(module, dict):
                entries.extend(_entries_from_container(module))
    return entries


def _entries_from_container(container: dict[str, Any]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for key in ("parameters", "commands"):
        raw = container.get(key)
        if isinstance(raw, list):
            result.extend(item for item in raw if isinstance(item, dict))
    return result


def _args_to_value(args: list[Any]) -> str:
    if not args:
        return ""
    first = args[0]
    if isinstance(first, bool):
        return "1" if first else "0"
    return str(first)
