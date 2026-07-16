from __future__ import annotations

import json
import math
import os
import stat
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .config_pair_store import load_config_pair


DEFAULT_CONFIG_PATH = Path("/etc/umec/wb-umec-mqtt-v3-agent.json")
DEFAULT_SECRET_PATH = Path("/etc/umec/wb-umec-mqtt-v3-agent.secret.json")
MAX_SECRET_LENGTH = 4096
DEFAULT_CONTROL_HEARTBEAT_SEC = 60
DEFAULT_NUMERIC_MIN_INTERVAL_SEC = 5
DEFAULT_PLATFORM_RESPONSE_TIMEOUT_SEC = 60
MAX_CONTROL_POLICY_DEVICES = 4096
MAX_CONTROL_POLICY_ENTRIES = 16384
MAX_WEBSOCKET_PATH_LENGTH = 255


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
    transport: str = "tcp"
    websocket_path: str = "/mqtt"
    protocol_version: str = "3.1.1"
    client_cert_file: str | None = None
    client_key_file: str | None = None
    client_key_password: str | None = None
    assigned_d2p_topic: str | None = None
    assigned_p2d_topic: str | None = None
    provisioned: bool = False

    @property
    def mtls_configured(self) -> bool:
        return bool(self.client_cert_file and self.client_key_file)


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
class ControlPolicyEntry:
    selected: bool | None = None
    heartbeat_sec: int | None = None
    threshold: float | None = None


@dataclass(frozen=True)
class ControlPolicy:
    default_selected: bool = True
    default_heartbeat_sec: int = DEFAULT_CONTROL_HEARTBEAT_SEC
    default_numeric_min_interval_sec: int = DEFAULT_NUMERIC_MIN_INTERVAL_SEC
    devices: dict[str, dict[str, ControlPolicyEntry]] = field(default_factory=dict)

    def entry(self, device_id: str, control_id: str) -> ControlPolicyEntry:
        return self.devices.get(device_id, {}).get(control_id, ControlPolicyEntry())

    def selected(self, device_id: str, control_id: str) -> bool:
        selected = self.entry(device_id, control_id).selected
        return self.default_selected if selected is None else selected

    def heartbeat_sec(self, device_id: str, control_id: str) -> int:
        heartbeat = self.entry(device_id, control_id).heartbeat_sec
        return self.default_heartbeat_sec if heartbeat is None else heartbeat

    def threshold(self, device_id: str, control_id: str) -> float:
        threshold = self.entry(device_id, control_id).threshold
        return 0.0 if threshold is None else threshold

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
    control_policy: ControlPolicy = field(default_factory=ControlPolicy)
    max_modules: int = 256
    max_controls_per_module: int = 512
    max_pending_requests: int = 128
    platform_response_timeout_sec: int = DEFAULT_PLATFORM_RESPONSE_TIMEOUT_SEC
    max_payload_bytes: int = 65536
    max_p2d_entries: int = 128

    @property
    def d2p_topic(self) -> str:
        return self.platform.assigned_d2p_topic or f"{self.platform.tenant}/{self.platform.device_id}/d2p"

    @property
    def p2d_topic(self) -> str:
        return self.platform.assigned_p2d_topic or f"{self.platform.tenant}/{self.platform.device_id}/p2d"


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
            "transport": config.platform.transport,
            "websocket_path": config.platform.websocket_path,
            "protocol_version": config.platform.protocol_version,
            "mtls_configured": config.platform.mtls_configured,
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
        "control_policy": _control_policy_payload(config.control_policy),
        "limits": {
            "max_modules": config.max_modules,
            "max_controls_per_module": config.max_controls_per_module,
            "max_pending_requests": config.max_pending_requests,
            "platform_response_timeout_sec": config.platform_response_timeout_sec,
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
    transport = _choice(platform_raw.get("transport", "tcp"), "platform.transport", {"tcp", "websocket"})
    websocket_path = _websocket_path(platform_raw.get("websocket_path", "/mqtt"))
    protocol_version = _choice(
        platform_raw.get("protocol_version", "3.1.1"),
        "platform.protocol_version",
        {"3.1.1", "5.0"},
    )
    client_cert_file = _optional_private_file_path(platform_raw.get("client_cert_file"), "platform.client_cert_file")
    client_key_file = _optional_private_file_path(platform_raw.get("client_key_file"), "platform.client_key_file")
    client_key_password = _optional_secret_string(platform_raw.get("client_key_password"), "platform.client_key_password")
    if not platform_tls and ca_file:
        raise ValueError("platform.ca_file requires platform.tls")
    if not platform_tls and insecure_tls:
        raise ValueError("platform.insecure_tls requires platform.tls")
    if bool(client_cert_file) != bool(client_key_file):
        raise ValueError("platform.client_cert_file and platform.client_key_file must be configured together")
    if client_key_password and not client_key_file:
        raise ValueError("platform.client_key_password requires client certificate and key files")
    if not platform_tls and (client_cert_file or client_key_file or client_key_password):
        raise ValueError("platform mTLS requires platform.tls")
    if client_cert_file and client_key_file:
        validate_mtls_file(client_cert_file, "platform.client_cert_file")
        validate_mtls_file(client_key_file, "platform.client_key_file")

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
        transport=transport,
        websocket_path=websocket_path,
        protocol_version=protocol_version,
        client_cert_file=client_cert_file,
        client_key_file=client_key_file,
        client_key_password=client_key_password,
        assigned_d2p_topic=_optional_topic(platform_raw.get("assigned_d2p_topic"), "platform.assigned_d2p_topic"),
        assigned_p2d_topic=_optional_topic(platform_raw.get("assigned_p2d_topic"), "platform.assigned_p2d_topic"),
        provisioned=_bool(platform_raw.get("provisioned", False), "platform.provisioned"),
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
    control_policy = _control_policy(raw)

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
        control_policy=control_policy,
        max_modules=_positive_int(raw.get("max_modules", 256), "max_modules", 4096),
        max_controls_per_module=_positive_int(raw.get("max_controls_per_module", 512), "max_controls_per_module", 4096),
        max_pending_requests=_positive_int(raw.get("max_pending_requests", 128), "max_pending_requests", 4096),
        platform_response_timeout_sec=_positive_int(
            raw.get("platform_response_timeout_sec", DEFAULT_PLATFORM_RESPONSE_TIMEOUT_SEC),
            "platform_response_timeout_sec",
            3600,
        ),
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
            "transport": config.platform.transport,
            "websocket_path": config.platform.websocket_path,
            "protocol_version": config.platform.protocol_version,
            "client_cert_file": config.platform.client_cert_file,
            "client_key_file": config.platform.client_key_file,
            "assigned_d2p_topic": config.platform.assigned_d2p_topic,
            "assigned_p2d_topic": config.platform.assigned_p2d_topic,
            "provisioned": config.platform.provisioned,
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
        "control_policy": _control_policy_payload(config.control_policy),
        "max_modules": config.max_modules,
        "max_controls_per_module": config.max_controls_per_module,
        "max_pending_requests": config.max_pending_requests,
        "platform_response_timeout_sec": config.platform_response_timeout_sec,
        "max_payload_bytes": config.max_payload_bytes,
        "max_p2d_entries": config.max_p2d_entries,
    }


def secret_config_payload(config: AgentConfig) -> dict[str, Any]:
    return {
        "platform": {
            "username": config.platform.username,
            "password": config.platform.password,
            "client_key_password": config.platform.client_key_password,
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


def _choice(value: Any, field: str, allowed: set[str]) -> str:
    if not isinstance(value, str) or value not in allowed:
        raise ValueError(f"{field} must be one of: {', '.join(sorted(allowed))}")
    return value


def _websocket_path(value: Any) -> str:
    if not isinstance(value, str) or not value.startswith("/") or len(value) > MAX_WEBSOCKET_PATH_LENGTH:
        raise ValueError("platform.websocket_path must be a bounded absolute path")
    if "\x00" in value or "#" in value or "?" in value or "\\" in value or ".." in value.split("/"):
        raise ValueError("platform.websocket_path must be a safe path without query or fragment")
    return value


def _optional_private_file_path(value: Any, field: str) -> str | None:
    value = _optional_string(value, field)
    if value is None:
        return None
    path = os.path.abspath(value)
    if path != value or "\x00" in value or ".." in value.split(os.sep):
        raise ValueError(f"{field} must be an absolute normalized local file path")
    return value


def _optional_topic(value: Any, field: str) -> str | None:
    value = _optional_string(value, field)
    if value is not None and (not value or "+" in value or "#" in value or value.startswith("/") or value.endswith("/")):
        raise ValueError(f"{field} must be one exact MQTT topic")
    return value


def validate_mtls_file(path_value: str, field: str) -> None:
    """Validate mTLS material immediately before handing its path to OpenSSL."""
    try:
        info = os.lstat(path_value)
    except OSError as exc:
        raise ValueError(f"{field} is not an accessible private file") from exc
    if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise ValueError(f"{field} must be a regular non-symlink file")
    if info.st_uid not in {0, os.geteuid()} or info.st_mode & 0o077:
        raise ValueError(f"{field} must be service-owned and not accessible by group or others")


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


def _control_policy(raw: dict[str, Any]) -> ControlPolicy:
    policy_raw = raw.get("control_policy")
    if policy_raw is None:
        return ControlPolicy()
    if not isinstance(policy_raw, dict):
        raise ValueError("control_policy must be an object")
    unknown = sorted(
        set(policy_raw) - {"default_selected", "default_heartbeat_sec", "default_numeric_min_interval_sec", "devices"}
    )
    if unknown:
        raise ValueError(f"control_policy contains unknown field: {unknown[0]}")
    devices_raw = policy_raw.get("devices", {})
    if not isinstance(devices_raw, dict):
        raise ValueError("control_policy.devices must be an object")
    if len(devices_raw) > MAX_CONTROL_POLICY_DEVICES:
        raise ValueError("control_policy contains too many devices")
    devices: dict[str, dict[str, ControlPolicyEntry]] = {}
    entry_count = 0
    for device_id, controls_raw in devices_raw.items():
        _policy_id(device_id, "control_policy device id")
        if not isinstance(controls_raw, dict):
            raise ValueError(f"control_policy.devices.{device_id} must be an object")
        controls: dict[str, ControlPolicyEntry] = {}
        for control_id, entry_raw in controls_raw.items():
            _policy_id(control_id, "control_policy control id")
            if not isinstance(entry_raw, dict):
                raise ValueError(f"control_policy entry for {device_id}/{control_id} must be an object")
            entry_unknown = sorted(set(entry_raw) - {"selected", "heartbeat_sec", "threshold"})
            if entry_unknown:
                raise ValueError(f"control_policy entry contains unknown field: {entry_unknown[0]}")
            selected = entry_raw.get("selected")
            if selected is not None:
                selected = _bool(selected, f"control_policy {device_id}/{control_id} selected")
            heartbeat = entry_raw.get("heartbeat_sec")
            if heartbeat is not None:
                heartbeat = _positive_int(heartbeat, f"control_policy {device_id}/{control_id} heartbeat_sec", 86400)
            threshold = entry_raw.get("threshold")
            if threshold is not None:
                threshold = _non_negative_finite_number(
                    threshold,
                    f"control_policy {device_id}/{control_id} threshold",
                )
            controls[control_id] = ControlPolicyEntry(
                selected=selected,
                heartbeat_sec=heartbeat,
                threshold=threshold,
            )
            entry_count += 1
            if entry_count > MAX_CONTROL_POLICY_ENTRIES:
                raise ValueError("control_policy contains too many controls")
        if controls:
            devices[device_id] = dict(sorted(controls.items()))
    return ControlPolicy(
        default_selected=_bool(policy_raw.get("default_selected", True), "control_policy.default_selected"),
        default_heartbeat_sec=_positive_int(
            policy_raw.get("default_heartbeat_sec", DEFAULT_CONTROL_HEARTBEAT_SEC),
            "control_policy.default_heartbeat_sec",
            86400,
        ),
        default_numeric_min_interval_sec=_positive_int(
            policy_raw.get("default_numeric_min_interval_sec", DEFAULT_NUMERIC_MIN_INTERVAL_SEC),
            "control_policy.default_numeric_min_interval_sec",
            3600,
        ),
        devices=dict(sorted(devices.items())),
    )


def _control_policy_payload(policy: ControlPolicy) -> dict[str, Any]:
    devices: dict[str, dict[str, dict[str, Any]]] = {}
    for device_id, controls in sorted(policy.devices.items()):
        device_payload: dict[str, dict[str, Any]] = {}
        for control_id, entry in sorted(controls.items()):
            entry_payload: dict[str, Any] = {}
            if entry.selected is not None:
                entry_payload["selected"] = entry.selected
            if entry.heartbeat_sec is not None:
                entry_payload["heartbeat_sec"] = entry.heartbeat_sec
            if entry.threshold is not None:
                entry_payload["threshold"] = entry.threshold
            if entry_payload:
                device_payload[control_id] = entry_payload
        if device_payload:
            devices[device_id] = device_payload
    return {
        "default_selected": policy.default_selected,
        "default_heartbeat_sec": policy.default_heartbeat_sec,
        "default_numeric_min_interval_sec": policy.default_numeric_min_interval_sec,
        "devices": devices,
    }


def _policy_id(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value or len(value) > 255 or "/" in value or "\x00" in value:
        raise ValueError(f"{field} must be a non-empty bounded native id")
    return value


def _non_negative_finite_number(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be a number")
    result = float(value)
    if not math.isfinite(result) or result < 0:
        raise ValueError(f"{field} must be finite and non-negative")
    return result
