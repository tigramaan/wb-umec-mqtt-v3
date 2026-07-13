from __future__ import annotations

import json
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

from .config import AgentConfig, ModulePolicy, redacted_config
from .config_store import apply_config_update


EXTENSION_ID = "umec-mqtt-v3"
DEFAULT_SOCKET_PATH = Path("/run/wb-umec-mqtt-v3-agent/homeui.sock")
MAX_BODY_BYTES = 65536
MAX_REQUEST_THREADS = 8
REQUEST_BACKLOG = 16
CONNECTION_TIMEOUT_SEC = 2.0
ROLES = {"user", "operator", "admin"}


class UmecHomeUiSocketServer:
    def __init__(
        self,
        *,
        config: AgentConfig,
        config_path: Path,
        secret_path: Path,
        status_provider: Callable[[], dict[str, Any]],
        modules_provider: Callable[[], list[dict[str, Any]]] | None = None,
        config_updated: Callable[[AgentConfig], None] | None = None,
    ) -> None:
        self.config = config
        self.config_path = config_path
        self.secret_path = secret_path
        self.status_provider = status_provider
        self.modules_provider = modules_provider or (lambda: [])
        self.config_updated = config_updated
        self._lock = threading.RLock()
        self._httpd: BoundedUnixHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def socket_path(self) -> Path:
        with self._lock:
            return Path(self.config.web.socket_path)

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
                if path == "/status":
                    self._send_json(HTTPStatus.OK, outer.extension_status(), no_store=True)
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
                self._send_error(HTTPStatus.METHOD_NOT_ALLOWED, "method_not_allowed", "Method not allowed")

            def do_DELETE(self) -> None:  # noqa: N802
                self._send_error(HTTPStatus.METHOD_NOT_ALLOWED, "method_not_allowed", "Method not allowed")

            def _verified_role(self) -> str | None:
                if self.headers.get("X-Homeui-Extension-Id") != EXTENSION_ID:
                    self._send_error(HTTPStatus.UNAUTHORIZED, "missing_homeui_context", "HomeUI context is required")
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
        runtime["config"] = {
            "platform": {
                "host": config.platform.host,
                "port": config.platform.port,
                "tenant": config.platform.tenant,
                "deviceId": config.platform.device_id,
                "tls": config.platform.tls,
                "usernameConfigured": bool(config.platform.username),
                "passwordConfigured": bool(config.platform.password),
            },
            "localMqtt": {
                "host": config.local_mqtt.host,
                "port": config.local_mqtt.port,
                "usernameConfigured": bool(config.local_mqtt.username),
                "passwordConfigured": bool(config.local_mqtt.password),
            },
            "access": "Through WirenBoard WebUI",
        }
        return runtime

    def update_config(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            sanitized = _strip_transport_settings(payload)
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
    redacted = redacted_config(config)
    redacted.pop("limits", None)
    redacted["web"] = {"access": "Through WirenBoard WebUI"}
    return redacted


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


def _strip_transport_settings(payload: dict[str, Any]) -> dict[str, Any]:
    sanitized = json.loads(json.dumps(payload))
    config = sanitized.get("config")
    if isinstance(config, dict) and isinstance(config.get("web"), dict):
        allowed = {"enabled", "socket_path"}
        web = {key: value for key, value in config["web"].items() if key in allowed}
        if web:
            config["web"] = web
        else:
            config.pop("web", None)
    credentials = sanitized.get("credentials")
    if isinstance(credentials, dict):
        credentials.pop("web", None)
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


def _is_json_content_type(value: str) -> bool:
    return value.split(";", 1)[0].strip().lower() == "application/json"


def _safe_message(message: str) -> str:
    lower = message.lower()
    if "token" in lower or "password" in lower or "authorization" in lower:
        return "Invalid secret field"
    return message
