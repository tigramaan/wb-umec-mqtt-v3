from __future__ import annotations

import hmac
import json
import mimetypes
import socket
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import unquote, urlsplit

from .config import AgentConfig, redacted_config
from .config_store import apply_config_update


DEFAULT_WEB_ROOT = Path("/usr/share/wb-umec-mqtt-v3-agent/web")
MAX_BODY_BYTES = 16384
MAX_REQUEST_THREADS = 8
REQUEST_BACKLOG = 16
CONNECTION_TIMEOUT_SEC = 2.0


class UmecHttpServer:
    def __init__(
        self,
        *,
        config: AgentConfig,
        config_path: Path,
        secret_path: Path,
        status_provider: Callable[[], dict[str, Any]],
        config_updated: Callable[[AgentConfig], None] | None = None,
        web_root: Path = DEFAULT_WEB_ROOT,
    ) -> None:
        self.config = config
        self.config_path = config_path
        self.secret_path = secret_path
        self.status_provider = status_provider
        self.config_updated = config_updated
        self.web_root = web_root
        self._lock = threading.RLock()
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def server_address(self) -> tuple[str, int] | None:
        if self._httpd is None:
            return None
        host, port = self._httpd.server_address[:2]
        return str(host), int(port)

    def start(self) -> None:
        with self._lock:
            if self._httpd is not None:
                return
            if not self.config.web.enabled:
                return
            handler = self._handler_class()
            self._httpd = BoundedThreadingHTTPServer((self.config.web.host, self.config.web.port), handler)
            self._httpd.timeout = 0.5
            self._thread = threading.Thread(target=self._httpd.serve_forever, name="wb-umec-mqtt-v3-http", daemon=True)
            self._thread.start()

    def stop(self, timeout: float = 3.0) -> None:
        with self._lock:
            httpd = self._httpd
            thread = self._thread
            self._httpd = None
            self._thread = None
        if httpd is not None:
            httpd.shutdown()
            httpd.server_close()
        if thread is not None:
            thread.join(timeout)

    def _handler_class(self) -> type[BaseHTTPRequestHandler]:
        outer = self

        class Handler(BaseHTTPRequestHandler):
            server_version = "wb-umec-mqtt-v3-agent-http/3"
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
                if path == "/api/v3/status":
                    if not self._require_auth():
                        return
                    self._send_json(HTTPStatus.OK, outer.status_provider(), no_store=True)
                    return
                if path == "/api/v3/config":
                    if not self._require_auth():
                        return
                    with outer._lock:
                        payload = redacted_config(outer.config)
                    self._send_json(HTTPStatus.OK, payload, no_store=True)
                    return
                self._serve_static(path)

            def do_PUT(self) -> None:  # noqa: N802
                path = _path(self.path)
                if path != "/api/v3/config":
                    self._send_error(HTTPStatus.NOT_FOUND, "not_found", "Not found")
                    return
                if not self._require_auth():
                    return
                if not _is_json_content_type(self.headers.get("Content-Type", "")):
                    self._send_error(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "unsupported_media_type", "Content-Type must be application/json")
                    return
                try:
                    body = self._read_body()
                    payload = json.loads(body.decode("utf-8"))
                    if not isinstance(payload, dict):
                        raise ValueError("request must be an object")
                    with outer._lock:
                        result = apply_config_update(
                            current=outer.config,
                            payload=payload,
                            config_path=outer.config_path,
                            secret_path=outer.secret_path,
                        )
                        outer.config = result.config
                        if outer.config_updated is not None:
                            outer.config_updated(result.config)
                    self._send_json(
                        HTTPStatus.OK,
                        {"restartRequired": result.restart_required, "config": redacted_config(result.config)},
                        no_store=True,
                    )
                except json.JSONDecodeError:
                    self._send_error(HTTPStatus.BAD_REQUEST, "invalid_json", "Invalid JSON")
                except UnicodeDecodeError:
                    self._send_error(HTTPStatus.BAD_REQUEST, "invalid_utf8", "Request body must be UTF-8")
                except TimeoutError:
                    self._send_error(HTTPStatus.REQUEST_TIMEOUT, "request_timeout", "Request timed out")
                except socket.timeout:
                    self._send_error(HTTPStatus.REQUEST_TIMEOUT, "request_timeout", "Request timed out")
                except ValueError as exc:
                    self._send_error(HTTPStatus.BAD_REQUEST, "invalid_request", _safe_message(str(exc)))
                except Exception:
                    self._send_error(HTTPStatus.INTERNAL_SERVER_ERROR, "internal_error", "Internal server error")

            def do_POST(self) -> None:  # noqa: N802
                self._send_error(HTTPStatus.METHOD_NOT_ALLOWED, "method_not_allowed", "Method not allowed")

            def do_DELETE(self) -> None:  # noqa: N802
                self._send_error(HTTPStatus.METHOD_NOT_ALLOWED, "method_not_allowed", "Method not allowed")

            def _read_body(self) -> bytes:
                length_header = self.headers.get("Content-Length")
                if length_header is None:
                    raise ValueError("Content-Length is required")
                try:
                    length = int(length_header)
                except ValueError as exc:
                    raise ValueError("Content-Length must be an integer") from exc
                if length < 0 or length > MAX_BODY_BYTES:
                    raise ValueError("request body exceeds limit")
                body = self.rfile.read(length)
                if len(body) != length:
                    raise TimeoutError("request body was not completed")
                return body

            def _require_auth(self) -> bool:
                with outer._lock:
                    token = outer.config.web.token
                if not token:
                    self._send_error(HTTPStatus.SERVICE_UNAVAILABLE, "auth_not_configured", "WebUI token is not configured")
                    return False
                header = self.headers.get("Authorization", "")
                prefix = "Bearer "
                supplied = header[len(prefix) :] if header.startswith(prefix) else ""
                if not supplied or not hmac.compare_digest(supplied, token):
                    self._send_error(HTTPStatus.UNAUTHORIZED, "unauthorized", "Unauthorized")
                    return False
                return True

            def _serve_static(self, path: str) -> None:
                if path == "/":
                    rel = "index.html"
                elif path.startswith("/assets/"):
                    rel = path.lstrip("/")
                else:
                    self._send_error(HTTPStatus.NOT_FOUND, "not_found", "Not found")
                    return
                try:
                    candidate = (outer.web_root / unquote(rel)).resolve()
                    root = outer.web_root.resolve()
                    candidate.relative_to(root)
                except ValueError:
                    self._send_error(HTTPStatus.NOT_FOUND, "not_found", "Not found")
                    return
                if not candidate.is_file():
                    self._send_error(HTTPStatus.NOT_FOUND, "not_found", "Not found")
                    return
                content_type = mimetypes.guess_type(str(candidate))[0] or "application/octet-stream"
                data = candidate.read_bytes()
                self.send_response(HTTPStatus.OK)
                self._send_common_headers(content_type=content_type)
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _send_json(self, status: HTTPStatus, payload: dict[str, Any], *, no_store: bool = False) -> None:
                data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                try:
                    self.send_response(status)
                    self._send_common_headers(content_type="application/json; charset=utf-8")
                    if no_store:
                        self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                except (BrokenPipeError, ConnectionError, OSError):
                    return

            def _send_error(self, status: HTTPStatus, code: str, message: str) -> None:
                self._send_json(status, {"error": {"code": code, "message": message}}, no_store=True)

            def _send_common_headers(self, *, content_type: str) -> None:
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Security-Policy", "default-src 'self'; connect-src 'self'; img-src 'self'; style-src 'self'; script-src 'self'; base-uri 'none'; form-action 'none'")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("X-Frame-Options", "DENY")
                self.send_header("Referrer-Policy", "no-referrer")

        return Handler


class BoundedThreadingHTTPServer(ThreadingHTTPServer):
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
