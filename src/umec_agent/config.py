from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


DEFAULT_CONFIG_PATH = Path("/etc/umec/umec-agent.json")
DEFAULT_SECRET_PATH = Path("/etc/umec/umec-agent.secret.json")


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
class AgentConfig:
    local_mqtt: LocalMqttConfig
    platform: PlatformMqttConfig
    http_host: str = "127.0.0.1"
    http_port: int = 8088
    inventory_interval_sec: int = 300
    state_interval_sec: int = 30
    stale_after_sec: int = 120
    include_virtual_devices: bool = False
    ignored_devices: tuple[str, ...] = field(default=("umec_agent",))
    service_devices: tuple[str, ...] = field(default=("system", "network", "wbrules"))
    max_modules: int = 256
    max_controls_per_module: int = 512
    max_pending_requests: int = 128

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
    return merged


def redacted_config(config: AgentConfig) -> dict[str, Any]:
    return {
        "local_mqtt": {
            "host": config.local_mqtt.host,
            "port": config.local_mqtt.port,
            "username": bool(config.local_mqtt.username),
            "password": "***" if config.local_mqtt.password else None,
        },
        "platform": {
            "host": config.platform.host,
            "port": config.platform.port,
            "tenant": config.platform.tenant,
            "device_id": config.platform.device_id,
            "username": bool(config.platform.username),
            "password": "***" if config.platform.password else None,
            "tls": config.platform.tls,
            "ca_file": config.platform.ca_file,
            "insecure_tls": config.platform.insecure_tls,
        },
        "http_host": config.http_host,
        "http_port": config.http_port,
        "inventory_interval_sec": config.inventory_interval_sec,
        "state_interval_sec": config.state_interval_sec,
        "include_virtual_devices": config.include_virtual_devices,
        "ignored_devices": list(config.ignored_devices),
        "service_devices": list(config.service_devices),
    }


def load_config(
    config_path: Path = DEFAULT_CONFIG_PATH,
    secret_path: Path = DEFAULT_SECRET_PATH,
) -> AgentConfig:
    raw = _merge_secret(_read_json(config_path), _read_json(secret_path))
    platform_raw = raw.get("platform") or {}
    if not isinstance(platform_raw, dict):
        raise ValueError("platform section must be an object")
    local_raw = raw.get("local_mqtt") or {}
    if not isinstance(local_raw, dict):
        raise ValueError("local_mqtt section must be an object")

    platform = PlatformMqttConfig(
        host=str(platform_raw.get("host") or ""),
        port=int(platform_raw.get("port", 8883)),
        tenant=str(platform_raw.get("tenant") or "umec"),
        device_id=str(platform_raw.get("device_id") or ""),
        username=platform_raw.get("username"),
        password=platform_raw.get("password"),
        tls=bool(platform_raw.get("tls", True)),
        ca_file=platform_raw.get("ca_file"),
        insecure_tls=bool(platform_raw.get("insecure_tls", False)),
    )
    if not platform.host:
        raise ValueError("platform.host is required")
    if not platform.device_id:
        raise ValueError("platform.device_id is required")

    local_mqtt = LocalMqttConfig(
        host=str(local_raw.get("host") or "127.0.0.1"),
        port=int(local_raw.get("port", 1883)),
        username=local_raw.get("username"),
        password=local_raw.get("password"),
    )

    ignored = raw.get("ignored_devices")
    if ignored is None:
        ignored_tuple = ("umec_agent",)
    elif isinstance(ignored, list) and all(isinstance(item, str) for item in ignored):
        ignored_tuple = tuple(ignored)
    else:
        raise ValueError("ignored_devices must be a string array")

    service_devices = raw.get("service_devices")
    if service_devices is None:
        service_tuple = ("system", "network", "wbrules")
    elif isinstance(service_devices, list) and all(isinstance(item, str) for item in service_devices):
        service_tuple = tuple(service_devices)
    else:
        raise ValueError("service_devices must be a string array")

    return AgentConfig(
        local_mqtt=local_mqtt,
        platform=platform,
        http_host=str(raw.get("http_host") or "127.0.0.1"),
        http_port=int(raw.get("http_port", 8088)),
        inventory_interval_sec=int(raw.get("inventory_interval_sec", 300)),
        state_interval_sec=int(raw.get("state_interval_sec", 30)),
        stale_after_sec=int(raw.get("stale_after_sec", 120)),
        include_virtual_devices=bool(raw.get("include_virtual_devices", False)),
        ignored_devices=ignored_tuple,
        service_devices=service_tuple,
        max_modules=int(raw.get("max_modules", 256)),
        max_controls_per_module=int(raw.get("max_controls_per_module", 512)),
        max_pending_requests=int(raw.get("max_pending_requests", 128)),
    )
