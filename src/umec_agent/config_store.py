from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import (
    AgentConfig,
    load_config_from_raw,
    public_config_payload,
    secret_config_payload,
)


PUBLIC_TOP_LEVEL = {
    "local_mqtt",
    "platform",
    "web",
    "inventory_interval_sec",
    "state_interval_sec",
    "include_virtual_devices",
    "ignored_devices",
    "service_devices",
    "max_modules",
    "max_controls_per_module",
    "max_pending_requests",
    "max_payload_bytes",
    "max_p2d_entries",
}
PUBLIC_SECTION_KEYS = {
    "local_mqtt": {"host", "port"},
    "platform": {"host", "port", "tenant", "device_id", "tls", "ca_file", "insecure_tls"},
    "web": {"enabled", "host", "port"},
}
CREDENTIAL_SECTIONS = {
    "local_mqtt": {"username", "password"},
    "platform": {"username", "password"},
    "web": {"token"},
}


@dataclass(frozen=True)
class ConfigUpdateResult:
    config: AgentConfig
    restart_required: bool


def apply_config_update(
    *,
    current: AgentConfig,
    payload: dict[str, Any],
    config_path: Path,
    secret_path: Path,
    replace_file: Any | None = None,
) -> ConfigUpdateResult:
    _reject_unknown(payload, {"config", "credentials"}, "request")
    public = public_config_payload(current)
    secret = secret_config_payload(current)

    public_patch = payload.get("config", {})
    if public_patch is None:
        public_patch = {}
    if not isinstance(public_patch, dict):
        raise ValueError("config must be an object")
    _apply_public_patch(public, public_patch)

    credentials = payload.get("credentials", {})
    if credentials is None:
        credentials = {}
    if not isinstance(credentials, dict):
        raise ValueError("credentials must be an object")
    _apply_credential_patch(secret, credentials)

    updated = load_config_from_raw(public, secret)
    restart_required = updated != current
    if restart_required:
        write_config_pair(
            config_path,
            public_config_payload(updated),
            0o644,
            secret_path,
            secret_config_payload(updated),
            0o600,
            replace_file=replace_file,
        )
    return ConfigUpdateResult(config=updated, restart_required=restart_required)


def write_config_pair(
    public_path: Path,
    public_payload: dict[str, Any],
    public_mode: int,
    secret_path: Path,
    secret_payload: dict[str, Any],
    secret_mode: int,
    *,
    replace_file: Any | None = None,
) -> None:
    replace = replace_file or os.replace
    targets = [
        _Target(path=public_path, payload=public_payload, mode=public_mode),
        _Target(path=secret_path, payload=secret_payload, mode=secret_mode),
    ]
    for target in targets:
        target.path.parent.mkdir(parents=True, exist_ok=True)
        target.previous = _read_existing(target.path)
        target.temp_path = _stage_json(target.path, target.payload, target.mode)

    committed: list[_Target] = []
    try:
        for target in targets:
            replace(target.temp_path, target.path)
            committed.append(target)
            _fsync_dir(target.path.parent)
    except Exception:
        _rollback_targets(targets, committed, replace)
        raise
    finally:
        for target in targets:
            if target.temp_path is not None:
                _unlink_missing_ok(target.temp_path)


@dataclass
class _Existing:
    present: bool
    data: bytes = b""
    mode: int = 0


@dataclass
class _Target:
    path: Path
    payload: dict[str, Any]
    mode: int
    previous: _Existing | None = None
    temp_path: Path | None = None


def _read_existing(path: Path) -> _Existing:
    try:
        st = path.stat()
    except FileNotFoundError:
        return _Existing(False)
    return _Existing(True, path.read_bytes(), st.st_mode & 0o777)


def _stage_json(path: Path, payload: dict[str, Any], mode: int) -> Path:
    fd, name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    temp_path = Path(name)
    try:
        os.fchmod(fd, mode)
        data = (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        os.write(fd, data)
        os.fsync(fd)
    except Exception:
        os.close(fd)
        _unlink_missing_ok(temp_path)
        raise
    else:
        os.close(fd)
    return temp_path


def _rollback_targets(targets: list[_Target], committed: list[_Target], replace: Any) -> None:
    for target in reversed(committed):
        previous = target.previous
        if previous is None:
            continue
        try:
            if previous.present:
                restore = _stage_bytes(target.path, previous.data, previous.mode)
                try:
                    replace(restore, target.path)
                finally:
                    _unlink_missing_ok(restore)
            else:
                _unlink_missing_ok(target.path)
            _fsync_dir(target.path.parent)
        except Exception:
            pass


def _stage_bytes(path: Path, data: bytes, mode: int) -> Path:
    fd, name = tempfile.mkstemp(prefix=f".{path.name}.rollback.", suffix=".tmp", dir=path.parent)
    temp_path = Path(name)
    try:
        os.fchmod(fd, mode)
        os.write(fd, data)
        os.fsync(fd)
    except Exception:
        os.close(fd)
        _unlink_missing_ok(temp_path)
        raise
    else:
        os.close(fd)
    return temp_path


def _fsync_dir(path: Path) -> None:
    try:
        fd = os.open(path, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def _unlink_missing_ok(path: Path) -> None:
    try:
        path.unlink()
    except FileNotFoundError:
        pass


def _apply_public_patch(target: dict[str, Any], patch: dict[str, Any]) -> None:
    _reject_unknown(patch, PUBLIC_TOP_LEVEL, "config")
    for key, value in patch.items():
        if key in PUBLIC_SECTION_KEYS:
            if not isinstance(value, dict):
                raise ValueError(f"config.{key} must be an object")
            _reject_unknown(value, PUBLIC_SECTION_KEYS[key], f"config.{key}")
            section = dict(target[key])
            section.update(value)
            target[key] = section
        else:
            target[key] = value


def _apply_credential_patch(target: dict[str, Any], patch: dict[str, Any]) -> None:
    _reject_unknown(patch, set(CREDENTIAL_SECTIONS), "credentials")
    for section_name, section_patch in patch.items():
        if not isinstance(section_patch, dict):
            raise ValueError(f"credentials.{section_name} must be an object")
        allowed = CREDENTIAL_SECTIONS[section_name]
        remove_keys = {f"remove_{name}" for name in allowed}
        _reject_unknown(section_patch, allowed | remove_keys, f"credentials.{section_name}")
        section = dict(target.get(section_name) or {})
        for name in allowed:
            remove_name = f"remove_{name}"
            if remove_name in section_patch:
                if not isinstance(section_patch[remove_name], bool):
                    raise ValueError(f"credentials.{section_name}.{remove_name} must be a boolean")
                if section_patch[remove_name]:
                    section[name] = None
            if name in section_patch:
                value = section_patch[name]
                if value == "":
                    continue
                if value is not None and not isinstance(value, str):
                    raise ValueError(f"credentials.{section_name}.{name} must be a string")
                section[name] = value
        target[section_name] = section


def _reject_unknown(payload: dict[str, Any], allowed: set[str], label: str) -> None:
    unknown = sorted(set(payload) - allowed)
    if unknown:
        raise ValueError(f"{label} contains unknown field: {unknown[0]}")
