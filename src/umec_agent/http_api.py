from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable


class AgentHttpServer:
    def __init__(self, host: str, port: int, status_provider: Callable[[], dict[str, Any]]) -> None:
        self.host = host
        self.port = port
        self.status_provider = status_provider
        handler = self._make_handler()
        self.server = ThreadingHTTPServer((host, port), handler)

    def serve_forever(self) -> None:
        self.server.serve_forever()

    def shutdown(self) -> None:
        self.server.shutdown()

    def _make_handler(self) -> type[BaseHTTPRequestHandler]:
        provider = self.status_provider

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802
                if self.path != "/api/status":
                    self.send_error(404)
                    return
                _send_json(self, provider())

            def do_POST(self) -> None:  # noqa: N802
                if self.path in ("/api/reset", "/api/webui/start", "/api/webui/stop"):
                    _send_json(self, {"accepted": True})
                    return
                self.send_error(404)

            def log_message(self, format: str, *args: Any) -> None:
                return

        return Handler


def _send_json(handler: BaseHTTPRequestHandler, payload: dict[str, Any]) -> None:
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    handler.send_response(200)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(data)))
    handler.end_headers()
    handler.wfile.write(data)
