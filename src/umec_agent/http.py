from __future__ import annotations

import json
import math
import os
import socket
import socketserver
import threading
from dataclasses import replace
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit

from .config import AgentConfig, ControlPolicy, ControlPolicyEntry, ModulePolicy, redacted_config
from .config_store import apply_config_update
from .provisioning import ProvisioningCoordinator


EXTENSION_ID = "umec-mqtt-v3"
DEFAULT_SOCKET_PATH = Path("/run/wb-umec-mqtt-v3-agent/homeui.sock")
MAX_BODY_BYTES = 65536
MAX_REQUEST_THREADS = 8
REQUEST_BACKLOG = 16
CONNECTION_TIMEOUT_SEC = 2.0
ROLES = {"user", "operator", "admin"}
EXTENSION_CONTRACT_VERSION = "1"


class UmecHomeUiSocketServer:
    def __init__(
        self,
        *,
        config: AgentConfig,
        config_path: Path,
        secret_path: Path,
        status_provider: Callable[[], dict[str, Any]],
        modules_provider: Callable[[], list[dict[str, Any]]] | None = None,
        controls_provider: Callable[[str], dict[str, Any]] | None = None,
        config_updated: Callable[[AgentConfig], None] | None = None,
        provisioning: ProvisioningCoordinator | None = None,
        trusted_peer_uid: int = 0,
    ) -> None:
        self.config = config
        self.config_path = config_path
        self.secret_path = secret_path
        self.status_provider = status_provider
        self.modules_provider = modules_provider or (lambda: [])
        self.controls_provider = controls_provider or (lambda _device_id: {"device": {}, "controls": []})
        self.config_updated = config_updated
        self.provisioning = provisioning
        self.trusted_peer_uid = trusted_peer_uid
        self._lock = threading.RLock()
        self._httpd: BoundedUnixHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def socket_path(self) -> Path:
        with self._lock:
            return Path(self.config.web.socket_path)

    def provisioning_status(self) -> dict[str, Any]:
        payload = self.provisioning.public_status() if self.provisioning else {"state": "manual_configured"}
        if payload.get("state") == "unconfigured":
            status = self.status_provider()
            if status.get("platformMqttConnected") and (self.config.platform.username or self.config.platform.mtls_configured):
                return {
                    "state": "connected_manual_or_imported",
                    "errorCode": None,
                    "userCode": None,
                    "verificationUriComplete": None,
                    "activationUrl": None,
                    "expiresAt": None,
                }
        return payload

    def start(self) -> None:
        with self._lock:
            if self._httpd is not None or not self.config.web.enabled:
                return
            socket_path = Path(self.config.web.socket_path)
            _prepare_socket_path(socket_path)
            self._httpd = BoundedUnixHTTPServer(str(socket_path), self._handler_class())
            self._httpd.timeout = 0.5
            os.chmod(socket_path, 0o660)
            self._thread = threading.Thread(
                target=self._httpd.serve_forever,
                name="wb-umec-mqtt-v3-homeui",
                daemon=True,
            )
            self._thread.start()

    def stop(self, timeout: float = 3.0) -> None:
        with self._lock:
            httpd = self._httpd
            thread = self._thread
            socket_path = Path(self.config.web.socket_path)
            self._httpd = None
            self._thread = None
        if httpd is not None:
            httpd.shutdown()
            httpd.server_close()
        if thread is not None:
            thread.join(timeout)
        try:
            socket_path.unlink()
        except FileNotFoundError:
            pass

    def _handler_class(self) -> type[BaseHTTPRequestHandler]:
        outer = self

        class Handler(BaseHTTPRequestHandler):
            server_version = "wb-umec-mqtt-v3-homeui/3"
            sys_version = ""

            def setup(self) -> None:
                super().setup()
                self.connection.settimeout(CONNECTION_TIMEOUT_SEC)

            def log_message(self, _format: str, *_args: Any) -> None:
                return

            def do_GET(self) -> None:  # noqa: N802
                path = _path(self.path)
                if path == "/healthz":
                    self._send_json(HTTPStatus.OK, {"ok": True, "service": "wb-umec-mqtt-v3-agent", "protocol": "v3"})
                    return
                role = self._verified_role()
                if role is None:
                    return
                if path == "/context":
                    self._send_json(
                        HTTPStatus.OK,
                        {"role": role, "can_mutate": role == "admin"},
                        no_store=True,
                    )
                    return
                if path == "/status":
                    self._send_json(HTTPStatus.OK, outer.extension_status(), no_store=True)
                    return
                if path in {"/provisioning/status", "/provisioning-status"}:
                    self._send_json(HTTPStatus.OK, outer.provisioning_status(), no_store=True)
                    return
                if path == "/config":
                    with outer._lock:
                        self._send_json(HTTPStatus.OK, extension_config_payload(outer.config), no_store=True)
                    return
                if path == "/modules":
                    self._send_json(HTTPStatus.OK, {"modules": outer.modules_provider()}, no_store=True)
                    return
                self._send_error(HTTPStatus.NOT_FOUND, "not_found", "Not found")

            def do_PUT(self) -> None:  # noqa: N802
                path = _path(self.path)
                role = self._verified_role()
                if role is None:
                    return
                if role != "admin":
                    self._send_error(HTTPStatus.FORBIDDEN, "forbidden", "Admin role is required")
                    return
                if not _is_json_content_type(self.headers.get("Content-Type", "")):
                    self._send_error(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "unsupported_media_type", "Content-Type must be application/json")
                    return
                try:
                    payload = self._json_body()
                    if path == "/config":
                        result = outer.update_config(payload)
                        self._send_json(
                            HTTPStatus.OK,
                            {"restartRequired": result["restartRequired"], "config": extension_config_payload(result["config"])},
                            no_store=True,
                        )
                        return
                    if path == "/modules":
                        config = outer.update_modules(payload)
                        self._send_json(HTTPStatus.OK, {"config": extension_config_payload(config), "modules": outer.modules_provider()}, no_store=True)
                        return
                    if path == "/controls":
                        _config, controls = outer.update_controls(payload)
                        self._send_json(
                            HTTPStatus.OK,
                            {"controls": controls["controls"], "device": controls["device"]},
                            no_store=True,
                        )
                        return
                    self._send_error(HTTPStatus.NOT_FOUND, "not_found", "Not found")
                except json.JSONDecodeError:
                    self._send_error(HTTPStatus.BAD_REQUEST, "invalid_json", "Invalid JSON")
                except UnicodeDecodeError:
                    self._send_error(HTTPStatus.BAD_REQUEST, "invalid_utf8", "Request body must be UTF-8")
                except TimeoutError:
                    self._send_error(HTTPStatus.REQUEST_TIMEOUT, "request_timeout", "Request timed out")
                except (ValueError, TypeError, OverflowError) as exc:
                    self._send_error(HTTPStatus.BAD_REQUEST, "invalid_request", _safe_message(str(exc)))
                except Exception:
                    self._send_error(HTTPStatus.INTERNAL_SERVER_ERROR, "internal_error", "Internal server error")

            def do_POST(self) -> None:  # noqa: N802
                path = _path(self.path)
                role = self._verified_role()
                if role is None:
                    return
                provisioning_actions = {
                    "/provisioning/start": "start",
                    "/provisioning-start": "start",
                    "/provisioning/retry": "retry",
                    "/provisioning-retry": "retry",
                    "/provisioning/reset": "reset",
                    "/provisioning-reset": "reset",
                }
                if path in provisioning_actions:
                    if role != "admin":
                        self._send_error(HTTPStatus.FORBIDDEN, "forbidden", "Admin role is required")
                        return
                    if outer.provisioning is None:
                        self._send_error(HTTPStatus.CONFLICT, "provisioning_unavailable", "Provisioning is unavailable")
                        return
                    try:
                        if provisioning_actions[path] == "reset":
                            payload = self._json_body()
                            if payload: raise ValueError("reset request must be empty")
                            result = outer.reset_local_identity()
                        else:
                            payload = self._json_body()
                            if set(payload) != {"origin"}: raise ValueError("request must contain only origin")
                            result = outer.provisioning.start(payload["origin"])
                        self._send_json(HTTPStatus.ACCEPTED, result, no_store=True)
                    except (ValueError, TypeError) as exc:
                        self._send_error(HTTPStatus.BAD_REQUEST, "invalid_platform_url", _safe_message(str(exc)))
                    return
                if path != "/controls/query":
                    self._send_error(HTTPStatus.NOT_FOUND, "not_found", "Not found")
                    return
                if not _is_json_content_type(self.headers.get("Content-Type", "")):
                    self._send_error(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "unsupported_media_type", "Content-Type must be application/json")
                    return
                try:
                    device_id = _body_device_id(self._json_body())
                    self._send_json(HTTPStatus.OK, outer.controls_provider(device_id), no_store=True)
                except json.JSONDecodeError:
                    self._send_error(HTTPStatus.BAD_REQUEST, "invalid_json", "Invalid JSON")
                except UnicodeDecodeError:
                    self._send_error(HTTPStatus.BAD_REQUEST, "invalid_utf8", "Request body must be UTF-8")
                except TimeoutError:
                    self._send_error(HTTPStatus.REQUEST_TIMEOUT, "request_timeout", "Request timed out")
                except (ValueError, TypeError, OverflowError) as exc:
                    self._send_error(HTTPStatus.BAD_REQUEST, "invalid_request", _safe_message(str(exc)))
                except Exception:
                    self._send_error(HTTPStatus.INTERNAL_SERVER_ERROR, "internal_error", "Internal server error")

            def do_DELETE(self) -> None:  # noqa: N802
                self._send_error(HTTPStatus.METHOD_NOT_ALLOWED, "method_not_allowed", "Method not allowed")

            def _verified_role(self) -> str | None:
                try:
                    peer_uid = self.connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)[4:8]
                    peer_uid = int.from_bytes(peer_uid, byteorder="little")
                except (AttributeError, OSError):
                    peer_uid = -1
                if peer_uid != outer.trusted_peer_uid:
                    self._send_error(HTTPStatus.UNAUTHORIZED, "untrusted_homeui_peer", "Trusted HomeUI peer is required")
                    return None
                if self.headers.get("X-Homeui-Extension-Id") != EXTENSION_ID:
                    self._send_error(HTTPStatus.UNAUTHORIZED, "missing_homeui_context", "HomeUI context is required")
                    return None
                if self.headers.get("X-Homeui-Extension-Contract") != EXTENSION_CONTRACT_VERSION:
                    self._send_error(HTTPStatus.UNAUTHORIZED, "unsupported_homeui_contract", "HomeUI extension contract v1 is required")
                    return None
                role = self.headers.get("X-Homeui-User-Role")
                if role not in ROLES:
                    self._send_error(HTTPStatus.UNAUTHORIZED, "missing_homeui_context", "HomeUI role is required")
                    return None
                return role

            def _json_body(self) -> dict[str, Any]:
                length_header = self.headers.get("Content-Length")
                if length_header is None:
                    raise ValueError("Content-Length is required")
                try:
                    length = int(length_header, 10)
                except (TypeError, ValueError, OverflowError):
                    raise ValueError("Content-Length must be an integer") from None
                if length < 0 or length > MAX_BODY_BYTES:
                    raise ValueError("request body exceeds limit")
                body = self.rfile.read(length)
                if len(body) != length:
                    raise TimeoutError("request body was not completed")
                payload = json.loads(body.decode("utf-8"))
                if not isinstance(payload, dict):
                    raise ValueError("request must be an object")
                return payload

            def _send_json(self, status: HTTPStatus, payload: dict[str, Any], *, no_store: bool = False) -> None:
                data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                try:
                    self.send_response(status)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    if no_store:
                        self.send_header("Cache-Control", "no-store")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                except (BrokenPipeError, ConnectionError, OSError):
                    return

            def _send_error(self, status: HTTPStatus, code: str, message: str) -> None:
                self._send_json(status, {"error": {"code": code, "message": message}}, no_store=True)

        return Handler

    def extension_status(self) -> dict[str, Any]:
        with self._lock:
            config = self.config
        runtime = dict(self.status_provider())
        runtime["config"] = extension_config_payload(config)
        return runtime

    def update_config(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            sanitized = _ui_config_update(payload)
            result = apply_config_update(
                current=self.config,
                payload=sanitized,
                config_path=self.config_path,
                secret_path=self.secret_path,
            )
            self.config = result.config
            if self.config_updated is not None:
                self.config_updated(result.config)
            return {"restartRequired": result.restart_required, "config": result.config}

    def reset_local_identity(self) -> dict[str, Any]:
        result = self.provisioning.reset() if self.provisioning else {
            "state": "unconfigured",
            "errorCode": None,
            "userCode": None,
            "verificationUriComplete": None,
            "activationUrl": None,
            "expiresAt": None,
        }
        with self._lock:
            update = apply_config_update(
                current=self.config,
                payload={
                    "config": {
                        "platform": {
                            "assigned_d2p_topic": None,
                            "assigned_p2d_topic": None,
                            "ca_file": None,
                            "client_cert_file": None,
                            "client_key_file": None,
                            "provisioned": False,
                        }
                    },
                    "credentials": {
                        "platform": {
                            "remove_username": True,
                            "remove_password": True,
                            "remove_client_key_password": True,
                        }
                    },
                },
                config_path=self.config_path,
                secret_path=self.secret_path,
            )
            self.config = update.config
            if self.config_updated is not None:
                self.config_updated(update.config)
        return result

    def update_modules(self, payload: dict[str, Any]) -> AgentConfig:
        overrides = payload.get("overrides")
        if not isinstance(overrides, dict) or not all(isinstance(k, str) and isinstance(v, bool) for k, v in overrides.items()):
            raise ValueError("overrides must be a boolean object")
        with self._lock:
            new_overrides = dict(self.config.module_policy.overrides)
            new_overrides.update(overrides)
            updated = replace(
                self.config,
                module_policy=ModulePolicy(
                    physical_default=self.config.module_policy.physical_default,
                    service_default=self.config.module_policy.service_default,
                    overrides=dict(sorted(new_overrides.items())),
                ),
            )
            result = apply_config_update(
                current=self.config,
                payload={"config": {"module_policy": redacted_config(updated)["module_policy"]}},
                config_path=self.config_path,
                secret_path=self.secret_path,
            )
            self.config = result.config
            if self.config_updated is not None:
                self.config_updated(result.config)
            return result.config

    def update_controls(self, payload: dict[str, Any]) -> tuple[AgentConfig, dict[str, Any]]:
        unknown = sorted(set(payload) - {"deviceId", "controls"})
        if unknown:
            raise ValueError(f"request contains unknown field: {unknown[0]}")
        device_id = payload.get("deviceId")
        if not isinstance(device_id, str) or not device_id or len(device_id) > 255 or "/" in device_id:
            raise ValueError("deviceId must be a bounded native device id")
        updates = payload.get("controls")
        if not isinstance(updates, list) or not updates:
            raise ValueError("controls must be a non-empty array")
        with self._lock:
            current_summary = self.controls_provider(device_id)
            known = {item["id"]: item for item in current_summary.get("controls", [])}
            if len(updates) > len(known):
                raise ValueError("controls contains too many entries")
            seen: set[str] = set()
            parsed: dict[str, ControlPolicyEntry] = {}
            for index, update in enumerate(updates):
                if not isinstance(update, dict):
                    raise ValueError(f"controls[{index}] must be an object")
                control_id = update.get("id")
                if not isinstance(control_id, str) or control_id not in known:
                    raise ValueError(f"unknown control: {control_id}")
                if control_id in seen:
                    raise ValueError(f"duplicate control: {control_id}")
                seen.add(control_id)
                control = known[control_id]
                allowed = {"id", "selected"} if control["kind"] == "command" else {"id", "selected", "heartbeatSec"}
                if control.get("valueType") == "number" and control["kind"] != "command":
                    allowed.add("threshold")
                extra = sorted(set(update) - allowed)
                if extra:
                    raise ValueError(f"control {control_id} contains disallowed field: {extra[0]}")
                selected = update.get("selected")
                if not isinstance(selected, bool):
                    raise ValueError(f"control {control_id} selected must be a boolean")
                if control["kind"] == "command":
                    entry = ControlPolicyEntry(selected=selected)
                else:
                    heartbeat = update.get("heartbeatSec")
                    if isinstance(heartbeat, bool) or not isinstance(heartbeat, int) or not 1 <= heartbeat <= 86400:
                        raise ValueError(f"control {control_id} heartbeatSec must be an integer 1..86400")
                    threshold: float | None = None
                    if control.get("valueType") == "number":
                        raw_threshold = update.get("threshold")
                        if isinstance(raw_threshold, bool) or not isinstance(raw_threshold, (int, float)):
                            raise ValueError(f"control {control_id} threshold must be a number")
                        threshold = float(raw_threshold)
                        if not math.isfinite(threshold) or threshold < 0:
                            raise ValueError(f"control {control_id} threshold must be finite and non-negative")
                    entry = ControlPolicyEntry(
                        selected=selected,
                        heartbeat_sec=heartbeat,
                        threshold=threshold,
                    )
                parsed[control_id] = _canonical_control_entry(self.config.control_policy, entry)

            devices = {key: dict(value) for key, value in self.config.control_policy.devices.items()}
            device_entries = dict(devices.get(device_id, {}))
            for control_id, entry in parsed.items():
                if entry == ControlPolicyEntry():
                    device_entries.pop(control_id, None)
                else:
                    device_entries[control_id] = entry
            if device_entries:
                devices[device_id] = dict(sorted(device_entries.items()))
            else:
                devices.pop(device_id, None)
            updated = replace(
                self.config,
                control_policy=ControlPolicy(
                    default_selected=self.config.control_policy.default_selected,
                    default_heartbeat_sec=self.config.control_policy.default_heartbeat_sec,
                    default_numeric_min_interval_sec=self.config.control_policy.default_numeric_min_interval_sec,
                    devices=dict(sorted(devices.items())),
                ),
            )
            result = apply_config_update(
                current=self.config,
                payload={"config": {"control_policy": redacted_config(updated)["control_policy"]}},
                config_path=self.config_path,
                secret_path=self.secret_path,
            )
            self.config = result.config
            if self.config_updated is not None:
                self.config_updated(result.config)
            return result.config, self.controls_provider(device_id)


class BoundedUnixHTTPServer(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True
    block_on_close = False
    request_queue_size = REQUEST_BACKLOG

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._request_slots = threading.BoundedSemaphore(MAX_REQUEST_THREADS)

    def process_request(self, request: socket.socket, client_address: Any) -> None:
        if not self._request_slots.acquire(blocking=False):
            _send_overload(request)
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self._request_slots.release()
            raise

    def process_request_thread(self, request: socket.socket, client_address: Any) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._request_slots.release()


def extension_config_payload(config: AgentConfig) -> dict[str, Any]:
    return {
        "platform": {
            "host": config.platform.host,
            "port": config.platform.port,
            "tenant": config.platform.tenant,
            "device_id": config.platform.device_id,
            "tls": config.platform.tls,
            "transport": config.platform.transport,
            "websocket_path": config.platform.websocket_path,
            "protocol_version": config.platform.protocol_version,
            "mtls_configured": config.platform.mtls_configured,
            "username_configured": bool(config.platform.username),
            "password_configured": bool(config.platform.password),
        },
        "web": {"access": "Through WirenBoard WebUI"},
    }


def _prepare_socket_path(socket_path: Path) -> None:
    if not str(socket_path).startswith("/run/"):
        raise ValueError("HomeUI socket must be under /run")
    socket_path.parent.mkdir(parents=True, mode=0o750, exist_ok=True)
    try:
        mode = socket_path.stat().st_mode
    except FileNotFoundError:
        return
    if not stat_is_socket(mode):
        raise ValueError(f"{socket_path} exists and is not a socket")
    socket_path.unlink()


def stat_is_socket(mode: int) -> bool:
    return (mode & 0o170000) == 0o140000


def _ui_config_update(payload: dict[str, Any]) -> dict[str, Any]:
    credentials = payload.get("credentials")
    if credentials not in (None, {}):
        raise ValueError("credentials cannot be changed through HomeUI")
    allowed = {
        "config": {"host", "port", "tenant", "device_id", "tls", "transport", "websocket_path", "protocol_version"},
    }
    sanitized: dict[str, Any] = {}
    for request_key, section_keys in allowed.items():
        request_section = payload.get(request_key)
        if request_section is None:
            continue
        if not isinstance(request_section, dict):
            sanitized[request_key] = request_section
            continue
        platform = request_section.get("platform")
        if platform is None:
            continue
        if not isinstance(platform, dict):
            sanitized[request_key] = {"platform": platform}
            continue
        safe_platform = {key: platform[key] for key in section_keys if key in platform}
        sanitized[request_key] = {"platform": safe_platform}
    return sanitized


def _send_overload(request: socket.socket) -> None:
    body = b'{"error":{"code":"overloaded","message":"Server overloaded"}}'
    try:
        request.settimeout(CONNECTION_TIMEOUT_SEC)
        request.sendall(
            b"HTTP/1.1 503 Service Unavailable\r\n"
            b"Content-Type: application/json; charset=utf-8\r\n"
            b"Cache-Control: no-store\r\n"
            b"Connection: close\r\n"
            b"Content-Length: " + str(len(body)).encode("ascii") + b"\r\n\r\n" + body
        )
    except OSError:
        pass


def _path(raw_path: str) -> str:
    return urlsplit(raw_path).path


def _body_device_id(payload: dict[str, Any]) -> str:
    if set(payload) != {"deviceId"}:
        raise ValueError("request must contain exactly one deviceId field")
    device_id = payload["deviceId"]
    if not isinstance(device_id, str):
        raise ValueError("deviceId must be a bounded native device id")
    if not device_id or len(device_id) > 255 or "/" in device_id or "\x00" in device_id:
        raise ValueError("deviceId must be a bounded native device id")
    return device_id


def _canonical_control_entry(policy: ControlPolicy, entry: ControlPolicyEntry) -> ControlPolicyEntry:
    return ControlPolicyEntry(
        selected=None if entry.selected == policy.default_selected else entry.selected,
        heartbeat_sec=None if entry.heartbeat_sec in (None, policy.default_heartbeat_sec) else entry.heartbeat_sec,
        threshold=None if entry.threshold in (None, 0.0) else entry.threshold,
    )


def _is_json_content_type(value: str) -> bool:
    return value.split(";", 1)[0].strip().lower() == "application/json"


def _safe_message(message: str) -> str:
    lower = message.lower()
    if "token" in lower or "password" in lower or "authorization" in lower:
        return "Invalid secret field"
    return message
