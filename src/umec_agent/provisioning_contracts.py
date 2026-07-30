from __future__ import annotations

import ipaddress
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.parse import urlsplit, urlunsplit


CLIENT_ID = "umec-mqtt-v3-device"
SCOPE = "umec-device-provisioning"
DISCOVERY_SCHEMA = "umec.iot.discovery.v1"
EXCHANGE_SCHEMA = "umec.device-provisioning.exchange.v1"
HARDWARE_IDENTITY_SCHEMA = "umec.hardware-identity"
_HARDWARE_IDENTITY_TOKEN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")


class ContractError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Discovery:
    origin: str
    issuer: str
    activation_url: str
    provisioning_api: str
    mqtt_host: str
    mqtt_port: int

    @property
    def exchange_url(self) -> str:
        return self.provisioning_api + "/exchange"


@dataclass(frozen=True)
class OidcMetadata:
    device_authorization_endpoint: str
    token_endpoint: str


@dataclass(frozen=True)
class ExchangeIdentity:
    device_id: str
    host: str
    port: int
    client_id: str
    tenant_id: str
    d2p_topic: str
    p2d_topic: str
    certificate_pem: str
    ca_certificate_pem: str
    serial: str
    expires_in_seconds: int
    expires_at: str
    credential_generation: int = 1
    profile_id: str = "mqtts-mtls"
    auth: str = "mtls"
    principal: str | None = None
    username: str | None = None
    password: str | None = None


def normalize_origin(value: Any) -> str:
    if not isinstance(value, str) or not value or len(value) > 2048 or value.strip() != value:
        raise ContractError("invalid_platform_url", "Platform must be one HTTPS origin")
    parsed = urlsplit(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None or parsed.password is not None:
        raise ContractError("invalid_platform_url", "Platform must be one HTTPS origin")
    if parsed.query or parsed.fragment or parsed.path not in ("", "/"):
        raise ContractError("invalid_platform_url", "Platform URL cannot contain path, query, or fragment")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ContractError("invalid_platform_url", "Platform port is invalid") from exc
    host = parsed.hostname.lower()
    try:
        host = f"[{ipaddress.ip_address(host).compressed}]"
    except ValueError:
        host = host.encode("idna").decode("ascii")
    netloc = host if port in (None, 443) else f"{host}:{port}"
    return urlunsplit(("https", netloc, "", "", ""))


def normalize_hardware_identity(value: Any) -> dict[str, Any]:
    required = {"schema", "version", "product", "model", "hardwareId"}
    if not isinstance(value, dict) or set(value) != required:
        raise ContractError("invalid_hardware_identity", "Hardware identity shape is invalid")
    if value.get("schema") != HARDWARE_IDENTITY_SCHEMA or value.get("version") != 1:
        raise ContractError("invalid_hardware_identity", "Hardware identity schema is invalid")
    return {
        "schema": HARDWARE_IDENTITY_SCHEMA,
        "version": 1,
        "product": _hardware_identity_token(value.get("product"), 2, 64, lower=True),
        "model": _hardware_identity_token(value.get("model"), 2, 64, lower=True),
        "hardwareId": _hardware_identity_token(value.get("hardwareId"), 3, 256, lower=False),
    }


def _same_origin(url: Any, origin: str, field: str) -> str:
    if not isinstance(url, str) or len(url) > 4096:
        raise ContractError("invalid_discovery", f"{field} must be a URL")
    parsed = urlsplit(url)
    if parsed.username is not None or parsed.password is not None or parsed.query or parsed.fragment:
        raise ContractError("cross_origin_discovery", f"{field} is outside the platform boundary")
    candidate = urlunsplit((parsed.scheme, parsed.netloc, "", "", ""))
    if normalize_origin(candidate) != origin:
        raise ContractError("cross_origin_discovery", f"{field} is outside the platform boundary")
    return url


def parse_discovery(origin_value: str, raw: Any) -> Discovery:
    origin = normalize_origin(origin_value)
    if not isinstance(raw, dict) or raw.get("schema") != DISCOVERY_SCHEMA:
        raise ContractError("invalid_discovery", "Unsupported discovery document")
    if raw.get("oauthClientId") != CLIENT_ID or raw.get("scope") != SCOPE:
        raise ContractError("invalid_discovery", "Discovery OAuth profile is not supported")
    issuer = _same_origin(raw.get("issuer"), origin, "issuer").rstrip("/")
    activation = _same_origin(raw.get("activationUrl"), origin, "activationUrl")
    provisioning = _same_origin(raw.get("provisioningApi"), origin, "provisioningApi").rstrip("/")
    if urlsplit(activation).path != "/activate":
        raise ContractError("invalid_discovery", "activationUrl must be the platform activation route")
    if urlsplit(provisioning).path != "/api/v1/device-provisioning":
        raise ContractError("invalid_discovery", "provisioningApi must be the exact API base")
    mqtt = raw.get("mqtt")
    if not isinstance(mqtt, dict) or mqtt.get("transport") != "mqtts":
        raise ContractError("invalid_discovery", "MQTT transport must be mqtts")
    host = mqtt.get("host")
    port = mqtt.get("port")
    if not isinstance(host, str) or not host or "/" in host or isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
        raise ContractError("invalid_discovery", "MQTT endpoint is invalid")
    if host.rstrip(".").lower() != (urlsplit(origin).hostname or "").rstrip(".").lower():
        raise ContractError("cross_origin_discovery", "MQTT host is outside the platform boundary")
    return Discovery(origin, issuer, activation, provisioning, host, port)


def parse_oidc(discovery: Discovery, raw: Any) -> OidcMetadata:
    if not isinstance(raw, dict) or raw.get("issuer", "").rstrip("/") != discovery.issuer:
        raise ContractError("invalid_oidc", "OIDC issuer does not match discovery")
    device = _same_origin(raw.get("device_authorization_endpoint"), discovery.origin, "device authorization endpoint")
    token = _same_origin(raw.get("token_endpoint"), discovery.origin, "token endpoint")
    return OidcMetadata(device, token)


def parse_exchange(raw: Any, discovery: Discovery) -> ExchangeIdentity:
    allowed = {"schema", "status", "deviceId", "credentialGeneration", "mqtt", "certificate", "password"}
    required = {"schema", "status", "deviceId", "mqtt", "certificate", "password"}
    if not isinstance(raw, dict) or not required <= set(raw) or not set(raw) <= allowed:
        raise ContractError("invalid_exchange", "Exchange response shape is invalid")
    if raw["schema"] != EXCHANGE_SCHEMA or raw["status"] != "pending_inventory":
        raise ContractError("invalid_exchange", "Exchange response state is invalid")
    mqtt, cert, password = raw["mqtt"], raw["certificate"], raw["password"]
    if not isinstance(mqtt, dict) or not isinstance(cert, dict) or not isinstance(password, dict):
        raise ContractError("invalid_exchange", "Exchange response sections are invalid")
    required_mqtt = {"profileId", "host", "port", "transport", "auth", "clientId", "tenantId", "deviceId", "principal", "d2pTopic", "p2dTopic"}
    allowed_mqtt = required_mqtt | {"path"}
    required_cert = {"certificatePem", "caCertificatePem", "serial", "expiresInSeconds", "expiresAt"}
    if not required_mqtt <= set(mqtt) or not set(mqtt) <= allowed_mqtt or not required_cert <= set(cert):
        raise ContractError("invalid_exchange", "Exchange response fields are invalid")
    if mqtt.get("profileId") != "mqtts-mtls" or mqtt.get("transport") != "mqtts" or mqtt.get("auth") != "mtls" or "path" in mqtt:
        raise ContractError("invalid_exchange", "Exchange response fields are invalid")
    device_id = _bounded(raw["deviceId"], "deviceId")
    generation = raw.get("credentialGeneration", 1)
    if isinstance(generation, bool) or not isinstance(generation, int) or generation < 1:
        raise ContractError("invalid_exchange", "Credential generation is invalid")
    if mqtt.get("deviceId") != device_id:
        raise ContractError("invalid_exchange", "Assigned device identities disagree")
    principal = _bounded(mqtt["principal"], "principal")
    if set(password) != {"username", "password"}:
        raise ContractError("invalid_exchange", "Exchange password fields are invalid")
    username = _bounded(password.get("username"), "password.username")
    secret = _bounded(password.get("password"), "password.password", 4096)
    if username != principal:
        raise ContractError("invalid_exchange", "Assigned MQTT identities disagree")
    host = _bounded(mqtt["host"], "mqtt.host")
    if host.rstrip(".").lower() != discovery.mqtt_host.rstrip(".").lower():
        raise ContractError("cross_origin_exchange", "Returned MQTT host differs from discovery")
    port = mqtt["port"]
    if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
        raise ContractError("invalid_exchange", "mqtt.port is invalid")
    if port != discovery.mqtt_port:
        raise ContractError("invalid_exchange", "Returned MQTT port differs from discovery")
    d2p, p2d = _topic(mqtt["d2pTopic"], "d2pTopic"), _topic(mqtt["p2dTopic"], "p2dTopic")
    expires = _bounded(cert["expiresAt"], "expiresAt", 128)
    try:
        datetime.fromisoformat(expires.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ContractError("invalid_exchange", "Certificate expiry is invalid") from exc
    seconds = cert["expiresInSeconds"]
    if isinstance(seconds, bool) or not isinstance(seconds, int) or seconds <= 0:
        raise ContractError("invalid_exchange", "Certificate lifetime is invalid")
    certificate = _pem(cert["certificatePem"], "CERTIFICATE")
    ca = _pem(cert["caCertificatePem"], "CERTIFICATE")
    return ExchangeIdentity(device_id, host, port, _bounded(mqtt["clientId"], "clientId"),
                            _bounded(mqtt["tenantId"], "tenantId"), d2p, p2d, certificate, ca,
                            _bounded(cert["serial"], "serial"), seconds, expires,
                            generation, "mqtts-mtls", "mtls", principal, username, secret)


def _bounded(value: Any, field: str, limit: int = 255) -> str:
    if not isinstance(value, str) or not value or len(value) > limit or "\x00" in value:
        raise ContractError("invalid_exchange", f"{field} is invalid")
    return value


def _topic(value: Any, field: str) -> str:
    value = _bounded(value, field, 1024)
    if "+" in value or "#" in value or value.startswith("/") or value.endswith("/"):
        raise ContractError("invalid_exchange", f"{field} must be one exact topic")
    return value


def _pem(value: Any, label: str) -> str:
    value = _bounded(value, label, 65536)
    if not value.startswith(f"-----BEGIN {label}-----\n") or f"\n-----END {label}-----" not in value:
        raise ContractError("invalid_exchange", f"{label} PEM is invalid")
    return value


def _hardware_identity_token(value: Any, minimum: int, maximum: int, *, lower: bool) -> str:
    if not isinstance(value, str):
        raise ContractError("invalid_hardware_identity", "Hardware identity token is invalid")
    normalized = unicodedata.normalize("NFC", value).strip()
    if not minimum <= len(normalized) <= maximum or _HARDWARE_IDENTITY_TOKEN.fullmatch(normalized) is None:
        raise ContractError("invalid_hardware_identity", "Hardware identity token is invalid")
    return normalized.lower() if lower else normalized
