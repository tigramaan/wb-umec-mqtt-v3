from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .config_pair_store import load_config_pair


DEFAULT_CONFIG_PATH = Path("/etc/umec/wb-umec-mqtt-v3-agent.json")
DEFAULT_SECRET_PATH = Path("/etc/umec/wb-umec-mqtt-v3-agent.secret.json")
MAX_SECRET_LENGTH = 4096


@dataclass(frozen=True)
class LocalMqttConfig:
    host: str = "127.0.0.1"
    port: int = 1883
    username: str | None = None
    password: str | None = None


@dataclass(frozen=True)
class PlatformMqttConfig:
    host: str
    port: int = 8883
    tenant: str = "umec"
    device_id: str = ""
    username: str | None = None
    password: str | None = None
    tls: bool = True
    ca_file: str | None = None
    insecure_tls: bool = False


@dataclass(frozen=True)
class WebUiConfig:
    enabled: bool = True
    socket_path: str = "/run/wb-umec-mqtt-v3-agent/homeui.sock"


@dataclass(frozen=True)
class ModulePolicy:
    physical_default: bool = True
    service_default: bool = False
    overrides: dict[str, bool] = field(default_factory=dict)


@dataclass(frozen=True)
class AgentConfig:
    local_mqtt: LocalMqttConfig
    platform: PlatformMqttConfig
    web: WebUiConfig = field(default_factory=WebUiConfig)
    inventory_interval_sec: int = 300
    state_interval_sec: int = 30
    include_virtual_devices: bool = False
    ignored_devices: tuple[str, ...] = field(default_factory=tuple)
    service_devices: tuple[str, ...] = field(default=("system", "network"))
    module_policy: ModulePolicy = field(default_factory=ModulePolicy)
    max_modules: int = 256
    max_controls_per_module: int = 512
    max_pending_requests: int = 128
    max_payload_bytes: int = 65536
    max_p2d_entries: int = 128

    @property
    def d2p_topic(self) -> str:
        return f"{self.platform.tenant}/{self.platform.device_id}/d2p"

    @property
    def p2d_topic(self) -> str:
        return f"{self.platform.tenant}/{self.platform.device_id}/p2d"


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


def _merge_secret(config: dict[str, Any], secret: dict[str, Any]) -> dict[str, Any]:
    merged = dict(config)
    platform = dict(merged.get("platform") or {})
    secret_platform = secret.get("platform") or {}
    if not isinstance(secret_platform, dict):
        raise ValueError("secret platform section must be an object")
    platform.update({k: v for k, v in secret_platform.items() if v is not None})
    merged["platform"] = platform
    local_mqtt = dict(merged.get("local_mqtt") or {})
    secret_local = secret.get("local_mqtt") or {}
    if not isinstance(secret_local, dict):
        raise ValueError("secret local_mqtt section must be an object")
    local_mqtt.update({k: v for k, v in secret_local.items() if v is not None})
    merged["local_mqtt"] = local_mqtt
    merged["web"] = dict(merged.get("web") or {})
    return merged


def redacted_config(config: AgentConfig) -> dict[str, Any]:
    return {
        "local_mqtt": {
            "host": config.local_mqtt.host,
            "port": config.local_mqtt.port,
            "username_configured": bool(config.local_mqtt.username),
            "password_configured": bool(config.local_mqtt.password),
        },
        "platform": {
            "host": config.platform.host,
            "port": config.platform.port,
            "tenant": config.platform.tenant,
            "device_id": config.platform.device_id,
            "username_configured": bool(config.platform.username),
            "password_configured": bool(config.platform.password),
            "tls": config.platform.tls,
            "ca_file": config.platform.ca_file,
            "insecure_tls": config.platform.insecure_tls,
        },
        "web": {
            "enabled": config.web.enabled,
            "access": "homeui",
        },
        "inventory_interval_sec": config.inventory_interval_sec,
        "state_interval_sec": config.state_interval_sec,
        "include_virtual_devices": config.include_virtual_devices,
        "ignored_devices": list(config.ignored_devices),
        "service_devices": list(config.service_devices),
        "module_policy": {
            "physical_default": config.module_policy.physical_default,
            "service_default": config.module_policy.service_default,
            "overrides": dict(sorted(config.module_policy.overrides.items())),
        },
        "limits": {
            "max_modules": config.max_modules,
            "max_controls_per_module": config.max_controls_per_module,
            "max_pending_requests": config.max_pending_requests,
            "max_payload_bytes": config.max_payload_bytes,
            "max_p2d_entries": config.max_p2d_entries,
        },
    }


def load_config(
    config_path: Path = DEFAULT_CONFIG_PATH,
    secret_path: Path = DEFAULT_SECRET_PATH,
) -> AgentConfig:
    public, secret = load_config_pair(config_path, secret_path)
    return load_config_from_raw(public, secret)


def load_config_from_raw(public: dict[str, Any], secret: dict[str, Any] | None = None) -> AgentConfig:
    raw = _merge_secret(public, secret or {})
    platform_raw = raw.get("platform") or {}
    if not isinstance(platform_raw, dict):
        raise ValueError("platform section must be an object")
    local_raw = raw.get("local_mqtt") or {}
    if not isinstance(local_raw, dict):
        raise ValueError("local_mqtt section must be an object")
    web_raw = raw.get("web") or {}
    if not isinstance(web_raw, dict):
        raise ValueError("web section must be an object")

    platform_tls = _bool(platform_raw.get("tls", True), "platform.tls")
    insecure_tls = _bool(platform_raw.get("insecure_tls", False), "platform.insecure_tls")
    ca_file = _optional_string(platform_raw.get("ca_file"), "platform.ca_file")
    if not platform_tls and ca_file:
        raise ValueError("platform.ca_file requires platform.tls")
    if not platform_tls and insecure_tls:
        raise ValueError("platform.insecure_tls requires platform.tls")

    platform = PlatformMqttConfig(
        host=_identifier(platform_raw.get("host"), "platform.host", allow_dot=True),
        port=_port(platform_raw.get("port", 8883), "platform.port"),
        tenant=_identifier(platform_raw.get("tenant", "umec"), "platform.tenant"),
        device_id=_identifier(platform_raw.get("device_id"), "platform.device_id"),
        username=_optional_string(platform_raw.get("username"), "platform.username"),
        password=_optional_string(platform_raw.get("password"), "platform.password"),
        tls=platform_tls,
        ca_file=ca_file,
        insecure_tls=insecure_tls,
    )

    local_mqtt = LocalMqttConfig(
        host=_identifier(local_raw.get("host", "127.0.0.1"), "local_mqtt.host", allow_dot=True),
        port=_port(local_raw.get("port", 1883), "local_mqtt.port"),
        username=_optional_string(local_raw.get("username"), "local_mqtt.username"),
        password=_optional_string(local_raw.get("password"), "local_mqtt.password"),
    )
    web = WebUiConfig(
        enabled=_bool(web_raw.get("enabled", True), "web.enabled"),
        socket_path=_run_socket_path(web_raw.get("socket_path", "/run/wb-umec-mqtt-v3-agent/homeui.sock"), "web.socket_path"),
    )

    ignored = raw.get("ignored_devices")
    if ignored is None:
        ignored_tuple = ()
    elif isinstance(ignored, list) and all(isinstance(item, str) for item in ignored):
        ignored_tuple = tuple(ignored)
    else:
        raise ValueError("ignored_devices must be a string array")

    service_devices = raw.get("service_devices")
    if service_devices is None:
        service_tuple = ("system", "network")
    elif isinstance(service_devices, list) and all(isinstance(item, str) for item in service_devices):
        service_tuple = tuple(service_devices)
    else:
        raise ValueError("service_devices must be a string array")

    module_policy = _module_policy(raw)

    return AgentConfig(
        local_mqtt=local_mqtt,
        platform=platform,
        web=web,
        inventory_interval_sec=_positive_int(raw.get("inventory_interval_sec", 300), "inventory_interval_sec", 86400),
        state_interval_sec=_positive_int(raw.get("state_interval_sec", 30), "state_interval_sec", 86400),
        include_virtual_devices=_bool(raw.get("include_virtual_devices", False), "include_virtual_devices"),
        ignored_devices=ignored_tuple,
        service_devices=service_tuple,
        module_policy=module_policy,
        max_modules=_positive_int(raw.get("max_modules", 256), "max_modules", 4096),
        max_controls_per_module=_positive_int(raw.get("max_controls_per_module", 512), "max_controls_per_module", 4096),
        max_pending_requests=_positive_int(raw.get("max_pending_requests", 128), "max_pending_requests", 4096),
        max_payload_bytes=_positive_int(raw.get("max_payload_bytes", 65536), "max_payload_bytes", 1048576),
        max_p2d_entries=_positive_int(raw.get("max_p2d_entries", 128), "max_p2d_entries", 4096),
    )


def public_config_payload(config: AgentConfig) -> dict[str, Any]:
    return {
        "local_mqtt": {
            "host": config.local_mqtt.host,
            "port": config.local_mqtt.port,
        },
        "platform": {
            "host": config.platform.host,
            "port": config.platform.port,
            "tenant": config.platform.tenant,
            "device_id": config.platform.device_id,
            "tls": config.platform.tls,
            "ca_file": config.platform.ca_file,
            "insecure_tls": config.platform.insecure_tls,
        },
        "web": {
            "enabled": config.web.enabled,
            "socket_path": config.web.socket_path,
        },
        "inventory_interval_sec": config.inventory_interval_sec,
        "state_interval_sec": config.state_interval_sec,
        "include_virtual_devices": config.include_virtual_devices,
        "ignored_devices": list(config.ignored_devices),
        "service_devices": list(config.service_devices),
        "module_policy": {
            "physical_default": config.module_policy.physical_default,
            "service_default": config.module_policy.service_default,
            "overrides": dict(sorted(config.module_policy.overrides.items())),
        },
        "max_modules": config.max_modules,
        "max_controls_per_module": config.max_controls_per_module,
        "max_pending_requests": config.max_pending_requests,
        "max_payload_bytes": config.max_payload_bytes,
        "max_p2d_entries": config.max_p2d_entries,
    }


def secret_config_payload(config: AgentConfig) -> dict[str, Any]:
    return {
        "platform": {
            "username": config.platform.username,
            "password": config.platform.password,
        },
        "local_mqtt": {
            "username": config.local_mqtt.username,
            "password": config.local_mqtt.password,
        },
    }


def write_json_atomic(path: Path, payload: dict[str, Any], mode: int) -> None:
    import os

    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.chmod(tmp, mode)
    tmp.replace(path)


def _bool(value: Any, field: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{field} must be a boolean")
    return value


def _port(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 65535:
        raise ValueError(f"{field} must be an integer port 1..65535")
    return value


def _positive_int(value: Any, field: str, upper: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= upper:
        raise ValueError(f"{field} must be an integer 1..{upper}")
    return value


def _optional_string(value: Any, field: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or len(value) > MAX_SECRET_LENGTH:
        raise ValueError(f"{field} must be a bounded string")
    return value


def _optional_secret_string(value: Any, field: str) -> str | None:
    value = _optional_string(value, field)
    if value is not None and (value == "" or value.strip() == ""):
        raise ValueError(f"{field} must not be empty")
    return value


def _identifier(value: Any, field: str, *, allow_dot: bool = False) -> str:
    if not isinstance(value, str) or not value or len(value) > 255 or "/" in value:
        raise ValueError(f"{field} must be a non-empty bounded string without /")
    if not allow_dot and value.strip() != value:
        raise ValueError(f"{field} must not contain surrounding whitespace")
    return value


def _run_socket_path(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.startswith("/run/") or len(value) > 255:
        raise ValueError(f"{field} must be an absolute /run socket path")
    if "\x00" in value or "://" in value or ".." in value.split("/"):
        raise ValueError(f"{field} must be a local Unix socket path")
    if value.endswith("/"):
        raise ValueError(f"{field} must name a socket file")
    return value


def _module_policy(raw: dict[str, Any]) -> ModulePolicy:
    policy_raw = raw.get("module_policy")
    legacy_selected = raw.get("selected_modules")
    if policy_raw is None:
        overrides = {}
        if isinstance(legacy_selected, list) and all(isinstance(item, str) for item in legacy_selected):
            overrides = {item: True for item in legacy_selected}
        elif legacy_selected is not None:
            raise ValueError("selected_modules must be a string array or null")
        return ModulePolicy(overrides=overrides)
    if not isinstance(policy_raw, dict):
        raise ValueError("module_policy must be an object")
    unknown = sorted(set(policy_raw) - {"physical_default", "service_default", "overrides"})
    if unknown:
        raise ValueError(f"module_policy contains unknown field: {unknown[0]}")
    overrides_raw = policy_raw.get("overrides", {})
    if not isinstance(overrides_raw, dict) or not all(isinstance(k, str) and isinstance(v, bool) for k, v in overrides_raw.items()):
        raise ValueError("module_policy.overrides must be a boolean object")
    return ModulePolicy(
        physical_default=_bool(policy_raw.get("physical_default", True), "module_policy.physical_default"),
        service_default=_bool(policy_raw.get("service_default", False), "module_policy.service_default"),
        overrides=dict(sorted(overrides_raw.items())),
    )
