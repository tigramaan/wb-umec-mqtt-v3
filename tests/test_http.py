import json
import socket
import threading
import time
import urllib.error
import urllib.request

from umec_agent.config import AgentConfig, LocalMqttConfig, PlatformMqttConfig, WebUiConfig
from umec_agent.config_pair_store import load_config_pair
from umec_agent.http import UmecHttpServer


def unused_port():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def config(port):
    return AgentConfig(
        local_mqtt=LocalMqttConfig(username="local-user", password="local-secret"),
        platform=PlatformMqttConfig(
            host="iot.umec.space",
            tenant="tenant-a",
            device_id="wb-aw4otjo3-v3",
            username="platform-user",
            password="platform-secret",
            tls=False,
        ),
        web=WebUiConfig(enabled=True, host="127.0.0.1", port=port, token="web-secret"),
    )


def start_server(tmp_path):
    server = UmecHttpServer(
        config=config(unused_port()),
        config_path=tmp_path / "config.json",
        secret_path=tmp_path / "secret.json",
        status_provider=lambda: {
            "localMqttConnected": True,
            "platformMqttConnected": False,
            "rootOnline": True,
            "ackMode": 1,
            "lastInventoryTs": None,
            "lastStateTs": None,
            "lastPlatformResponse": None,
            "lastCommandTs": None,
            "pendingRequestCount": 0,
            "lastError": "redacted",
        },
        web_root=__import__("pathlib").Path("packaging/root/usr/share/wb-umec-mqtt-v3-agent/web").resolve(),
    )
    server.start()
    return server


def request(server, path, *, method="GET", token="web-secret", body=None, content_type="application/json"):
    host, port = server.server_address
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(f"http://{host}:{port}{path}", method=method, data=data)
    if token is not None:
        req.add_header("Authorization", f"Bearer {token}")
    if body is not None and content_type is not None:
        req.add_header("Content-Type", content_type)
    try:
        with urllib.request.urlopen(req, timeout=3) as response:
            payload = response.read()
            return response.status, dict(response.headers), payload
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read()


def json_request(*args, **kwargs):
    status, headers, body = request(*args, **kwargs)
    return status, headers, json.loads(body.decode("utf-8"))


def test_http_endpoints_auth_redaction_and_legacy_404(tmp_path):
    server = start_server(tmp_path)
    try:
        status, headers, body = request(server, "/")
        assert status == 200
        assert b"Controller management" in body
        assert "Content-Security-Policy" in headers

        status, _headers, health = json_request(server, "/healthz", token=None)
        assert status == 200
        assert health == {"ok": True, "service": "wb-umec-mqtt-v3-agent", "protocol": "v3"}

        for path in ("/api/v1/status", "/v1/config", "/api/v3/status"):
            status, _headers, payload = json_request(server, path, token=None)
            assert status in (401, 404)
            if path != "/api/v3/status":
                assert status == 404

        status, _headers, payload = json_request(server, "/api/v3/config")
        assert status == 200
        text = json.dumps(payload)
        assert "platform-secret" not in text
        assert "local-secret" not in text
        assert "web-secret" not in text
        assert payload["platform"]["password_configured"] is True
        assert payload["web"]["token_configured"] is True

        status, _headers, payload = json_request(server, "/api/v3/status")
        assert status == 200
        assert payload["pendingRequestCount"] == 0
    finally:
        server.stop()


def test_http_put_guards_and_config_write(tmp_path):
    server = start_server(tmp_path)
    try:
        status, _headers, payload = json_request(server, "/api/v3/config", method="PUT", token="bad", body={})
        assert status == 401
        assert "web-secret" not in json.dumps(payload)

        status, _headers, payload = json_request(
            server,
            "/api/v3/config",
            method="PUT",
            body={"config": {"platform": {"host": "iot2.umec.space", "unknown": True}}},
        )
        assert status == 400
        assert payload["error"]["code"] == "invalid_request"

        status, _headers, payload = json_request(
            server,
            "/api/v3/config",
            method="PUT",
            body={"config": {"platform": {"host": "iot2.umec.space"}}, "credentials": {"platform": {"password": ""}}},
        )
        assert status == 200
        assert payload["restartRequired"] is True
        assert payload["config"]["platform"]["host"] == "iot2.umec.space"
        _public_payload, secret_payload = load_config_pair(tmp_path / "config.json", tmp_path / "secret.json")
        assert secret_payload["platform"]["password"] == "platform-secret"

        status, _headers, payload = json_request(
            server,
            "/api/v3/config",
            method="PUT",
            body={"credentials": {"platform": {"remove_password": True}}},
        )
        assert status == 200
        _public_payload, secret_payload = load_config_pair(tmp_path / "config.json", tmp_path / "secret.json")
        assert secret_payload["platform"]["password"] is None

        status, _headers, payload = json_request(server, "/api/v3/config", method="POST", body={})
        assert status == 405
    finally:
        server.stop()


def test_http_content_type_body_size_and_thread_cleanup(tmp_path):
    server = start_server(tmp_path)
    try:
        status, _headers, payload = json_request(
            server,
            "/api/v3/config",
            method="PUT",
            body={"config": {}},
            content_type="text/plain",
        )
        assert status == 415

        host, port = server.server_address
        req = urllib.request.Request(f"http://{host}:{port}/api/v3/config", method="PUT", data=b"{" + b"x" * 20000 + b"}")
        req.add_header("Authorization", "Bearer web-secret")
        req.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(req, timeout=3) as response:
            assert response.status == 400
    except urllib.error.HTTPError as exc:
        assert exc.code == 400
    finally:
        server.stop()

    assert not any(thread.name == "umec-http" and thread.is_alive() for thread in threading.enumerate())


def test_http_malformed_utf8_and_partial_body_stop_is_bounded(tmp_path):
    server = start_server(tmp_path)
    try:
        host, port = server.server_address
        req = urllib.request.Request(f"http://{host}:{port}/api/v3/config", method="PUT", data=b"\xff")
        req.add_header("Authorization", "Bearer web-secret")
        req.add_header("Content-Type", "application/json")
        try:
            urllib.request.urlopen(req, timeout=3)
        except urllib.error.HTTPError as exc:
            assert exc.code == 400
            payload = json.loads(exc.read().decode("utf-8"))
            assert payload["error"]["code"] == "invalid_utf8"

        sock = socket.create_connection((host, port), timeout=1)
        sock.sendall(
            b"PUT /api/v3/config HTTP/1.1\r\n"
            b"Host: localhost\r\n"
            b"Authorization: Bearer web-secret\r\n"
            b"Content-Type: application/json\r\n"
            b"Content-Length: 100\r\n\r\n"
            b"{"
        )
        start = time.time()
        server.stop(timeout=1.0)
        elapsed = time.time() - start
        sock.close()
        assert elapsed < 1.5
        server.stop(timeout=1.0)
    finally:
        server.stop()
