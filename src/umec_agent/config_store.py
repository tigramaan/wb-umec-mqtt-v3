from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import (
    AgentConfig,
    load_config_from_raw,
    public_config_payload,
    secret_config_payload,
)
from .config_pair_store import write_config_pair


PUBLIC_TOP_LEVEL = {
    "local_mqtt",
    "platform",
    "web",
    "inventory_interval_sec",
    "state_interval_sec",
    "include_virtual_devices",
    "ignored_devices",
    "service_devices",
    "module_policy",
    "control_policy",
    "max_modules",
    "max_controls_per_module",
    "max_pending_requests",
    "platform_response_timeout_sec",
    "max_payload_bytes",
    "max_p2d_entries",
}
PUBLIC_SECTION_KEYS = {
    "local_mqtt": {"host", "port"},
    "platform": {
        "host", "port", "tenant", "device_id", "tls", "ca_file", "insecure_tls",
        "transport", "websocket_path", "protocol_version", "client_cert_file", "client_key_file",
        "assigned_d2p_topic", "assigned_p2d_topic", "provisioned",
    },
    "web": {"enabled", "socket_path"},
}
CREDENTIAL_SECTIONS = {
    "local_mqtt": {"username", "password"},
    "platform": {"username", "password", "client_key_password"},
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
