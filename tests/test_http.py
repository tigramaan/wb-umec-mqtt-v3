import json
import os
import socket
from pathlib import Path

from umec_agent.config import AgentConfig, LocalMqttConfig, PlatformMqttConfig, WebUiConfig
from umec_agent.config_pair_store import load_config_pair
from umec_agent.http import EXTENSION_ID, UmecHomeUiSocketServer


def config(socket_path):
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
        web=WebUiConfig(enabled=True, socket_path=str(socket_path)),
    )


def start_server(tmp_path):
    socket_path = Path("/run/user") / str(os.getuid()) / f"wb-umec-mqtt-v3-test-{os.getpid()}-{tmp_path.name}" / "homeui.sock"
    server = UmecHomeUiSocketServer(
        config=config(socket_path),
        config_path=tmp_path / "config.json",
        secret_path=tmp_path / "secret.json",
        status_provider=lambda: {
            "localMqttConnected": True,
            "platformMqttConnected": False,
            "localMqttStatus": "connected",
            "platformMqttStatus": "disconnected",
            "rootOnline": True,
            "ackMode": 1,
            "pendingRequestCount": 0,
            "lastError": "redacted",
        },
        modules_provider=lambda: [{"stableId": "wb-msw-v4_137", "published": True, "type": "physical"}],
    )
    server.start()
    return server


def request(server, path, *, method="GET", role="admin", body=None, extension_id=EXTENSION_ID, content_type="application/json"):
    payload = json.dumps(body).encode("utf-8") if body is not None else b""
    headers = [
        f"{method} {path} HTTP/1.1",
        "Host: extension.local",
        f"Content-Length: {len(payload)}",
    ]
    if role is not None:
        headers.append(f"X-Homeui-User-Role: {role}")
    if extension_id is not None:
        headers.append(f"X-Homeui-Extension-Id: {extension_id}")
    if body is not None and content_type is not None:
        headers.append(f"Content-Type: {content_type}")
    raw = ("\r\n".join(headers) + "\r\n\r\n").encode("ascii") + payload
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock.settimeout(3)
    sock.connect(str(server.socket_path))
    sock.sendall(raw)
    data = b""
    while True:
        chunk = sock.recv(65536)
        if not chunk:
            break
        data += chunk
    sock.close()
    header_blob, body_blob = data.split(b"\r\n\r\n", 1)
    status = int(header_blob.split(b" ", 2)[1])
    return status, json.loads(body_blob.decode("utf-8"))


def test_socket_api_requires_homeui_context_and_redacts(tmp_path):
    server = start_server(tmp_path)
    try:
        status, payload = request(server, "/status", role=None)
        assert status == 401
        assert payload["error"]["code"] == "missing_homeui_context"

        status, payload = request(server, "/status", extension_id="other")
        assert status == 401

        status, payload = request(server, "/config", role="operator")
        assert status == 200
        text = json.dumps(payload)
        assert "platform-secret" not in text
        assert "local-secret" not in text
        assert set(payload) == {"platform", "web"}
        assert set(payload["platform"]) == {
            "host", "port", "tenant", "device_id", "tls",
            "username_configured", "password_configured",
        }
        assert payload["platform"]["password_configured"] is True
        assert payload["web"]["access"] == "Through WirenBoard WebUI"
        assert "local_mqtt" not in text
        assert "ca_file" not in text
        assert "insecure_tls" not in text
        assert "limits" not in text
        assert "socket" not in text.lower()
        assert "token" not in text.lower()

        status, payload = request(server, "/status", role="user")
        assert status == 200
        assert payload["config"] == request(server, "/config", role="user")[1]

        status, payload = request(server, "/modules", role="user")
        assert status == 200
        assert payload["modules"][0]["stableId"] == "wb-msw-v4_137"
    finally:
        server.stop()


def test_admin_only_config_and_module_updates(tmp_path):
    server = start_server(tmp_path)
    try:
        status, _payload = request(server, "/config", method="PUT", role="operator", body={"config": {}})
        assert status == 403

        status, payload = request(
            server,
            "/config",
            method="PUT",
            body={
                "config": {
                    "platform": {
                        "host": "iot2.umec.space",
                        "ca_file": "/internal/ca.pem",
                        "insecure_tls": True,
                    },
                    "local_mqtt": {"host": "broker.invalid", "port": 2883},
                    "web": {"enabled": False, "socket_path": "/run/other.sock"},
                    "max_payload_bytes": 1,
                },
                "credentials": {
                    "platform": {"password": ""},
                    "local_mqtt": {"username": "changed", "password": "changed"},
                    "web": {"token": "ignored"},
                },
            },
        )
        assert status == 200
        assert payload["config"]["platform"]["host"] == "iot2.umec.space"
        public_payload, secret_payload = load_config_pair(tmp_path / "config.json", tmp_path / "secret.json")
        assert public_payload["web"] == {"enabled": True, "socket_path": str(server.socket_path)}
        assert public_payload["local_mqtt"] == {"host": "127.0.0.1", "port": 1883}
        assert public_payload["max_payload_bytes"] == 65536
        assert public_payload["platform"]["ca_file"] is None
        assert public_payload["platform"]["insecure_tls"] is False
        assert "web" not in secret_payload
        assert secret_payload["platform"]["password"] == "platform-secret"
        assert secret_payload["local_mqtt"] == {"username": "local-user", "password": "local-secret"}

        status, payload = request(server, "/modules", method="PUT", body={"overrides": {"system": True}})
        assert status == 200
        public_payload, _secret_payload = load_config_pair(tmp_path / "config.json", tmp_path / "secret.json")
        assert public_payload["module_policy"]["overrides"]["system"] is True
    finally:
        server.stop()


def test_config_update_rejects_invalid_content_length_without_secret_leak(tmp_path):
    server = start_server(tmp_path)
    try:
        headers = [
            "PUT /config HTTP/1.1",
            "Host: extension.local",
            "X-Homeui-User-Role: admin",
            f"X-Homeui-Extension-Id: {EXTENSION_ID}",
            "Content-Type: application/json",
            "Content-Length: not-a-number",
        ]
        raw = ("\r\n".join(headers) + "\r\n\r\n{}").encode("ascii")
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(3)
        sock.connect(str(server.socket_path))
        sock.sendall(raw)
        data = b""
        while True:
            chunk = sock.recv(65536)
            if not chunk:
                break
            data += chunk
        sock.close()
        header_blob, body_blob = data.split(b"\r\n\r\n", 1)
        assert int(header_blob.split(b" ", 2)[1]) == 400
        payload = json.loads(body_blob.decode("utf-8"))
        assert payload["error"]["code"] == "invalid_request"
        assert "secret" not in json.dumps(payload).lower()
        assert "password" not in json.dumps(payload).lower()
    finally:
        server.stop()
