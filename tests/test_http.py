import json
import os
import socket
from pathlib import Path

from umec_agent.config import AgentConfig, LocalMqttConfig, PlatformMqttConfig, WebUiConfig
from umec_agent.config_pair_store import load_config_pair
from umec_agent.http import EXTENSION_CONTRACT_VERSION, EXTENSION_ID, UmecHomeUiSocketServer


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


def start_server(tmp_path, provisioning=None, platform_connected=False):
    socket_path = Path("/run/user") / str(os.getuid()) / f"wb-umec-mqtt-v3-test-{os.getpid()}-{tmp_path.name}" / "homeui.sock"
    holder = {}

    def controls_provider(device_id):
        if device_id != "wb-msw-v4_137":
            raise ValueError("unknown device")
        policy = holder["server"].config.control_policy
        controls = [
            {"id": "Temperature", "stableId": "Temperature", "code": "temperature", "name": "Temperature", "type": "temperature", "valueType": "number", "kind": "sensor", "hasValue": True, "errors": []},
            {"id": "Motion", "stableId": "Motion", "code": "motion", "name": "Motion", "type": "switch", "valueType": "bool", "kind": "sensor", "hasValue": True, "errors": ["sensor_stale"]},
            {"id": "Buzzer", "stableId": "Buzzer", "code": "buzzer", "name": "Buzzer", "type": "pushbutton", "valueType": "string", "kind": "command", "hasValue": False, "errors": []},
        ]
        for control in controls:
            control["selected"] = policy.selected(device_id, control["id"])
            if control["kind"] != "command":
                control["heartbeatSec"] = policy.heartbeat_sec(device_id, control["id"])
                if control["valueType"] == "number":
                    control["threshold"] = policy.threshold(device_id, control["id"])
        return {"device": {"id": device_id, "stableId": device_id, "name": "WB-MSWv4 #137", "model": "wb_mswv4", "online": True, "errors": []}, "controls": controls}

    server = UmecHomeUiSocketServer(
        config=config(socket_path),
        config_path=tmp_path / "config.json",
        secret_path=tmp_path / "secret.json",
        status_provider=lambda: {
            "localMqttConnected": True,
            "platformMqttConnected": platform_connected,
            "localMqttStatus": "connected",
            "platformMqttStatus": "connected" if platform_connected else "disconnected",
            "rootOnline": True,
            "ackMode": 1,
            "d2pAckMode": 0,
            "pendingRequestCount": 0,
            "lastError": "redacted",
        },
        modules_provider=lambda: [{"stableId": "wb-msw-v4_137", "published": True, "type": "physical"}],
        controls_provider=controls_provider,
        provisioning=provisioning,
        trusted_peer_uid=os.getuid(),
    )
    holder["server"] = server
    server.start()
    return server


class FakeProvisioning:
    def __init__(self):
        self.calls = []

    def public_status(self):
        return {"state": "unconfigured"}

    def start(self, origin):
        self.calls.append(("start", origin))
        return {"state": "authorizing"}

    def reset(self):
        self.calls.append(("reset", None))
        return {"state": "unconfigured"}


def test_provisioning_old_and_flat_aliases_have_the_same_contract(tmp_path):
    provisioning = FakeProvisioning()
    server = start_server(tmp_path, provisioning)
    try:
        for path in ("/provisioning/status", "/provisioning-status"):
            assert request(server, path) == (200, {"state": "unconfigured"})
        for path in ("/provisioning/start", "/provisioning-start", "/provisioning/retry", "/provisioning-retry"):
            status, payload = request(server, path, method="POST", body={"origin": "https://iot.example"})
            assert status == 202
            assert payload == {"state": "authorizing"}
        for path in ("/provisioning/reset", "/provisioning-reset"):
            assert request(server, path, method="POST", body={})[0] == 202
        assert len(provisioning.calls) == 6
    finally:
        server.stop()


def request(
    server,
    path,
    *,
    method="GET",
    role="admin",
    body=None,
    raw_body=None,
    extension_id=EXTENSION_ID,
    contract_version=EXTENSION_CONTRACT_VERSION,
    role_fallback=None,
    content_type="application/json",
):
    payload = raw_body
    if payload is None:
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
    if contract_version is not None:
        headers.append(f"X-Homeui-Extension-Contract: {contract_version}")
    if role_fallback is not None:
        headers.append(f"X-Homeui-User-Role-Fallback: {role_fallback}")
    if (body is not None or raw_body is not None) and content_type is not None:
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




def test_provisioning_status_derives_connected_existing_profile(tmp_path):
    provisioning = FakeProvisioning()
    server = start_server(tmp_path, provisioning, platform_connected=True)
    try:
        status, payload = request(server, "/provisioning-status")
        assert status == 200
        assert payload["state"] == "connected_manual_or_imported"
        assert payload["userCode"] is None
    finally:
        server.stop()


def test_reset_local_identity_removes_platform_credentials_and_profile(tmp_path):
    provisioning = FakeProvisioning()
    updated = []
    server = start_server(tmp_path, provisioning, platform_connected=True)
    server.config_updated = updated.append
    try:
        status, payload = request(server, "/provisioning-reset", method="POST", body={})
        assert status == 202
        assert payload["state"] == "unconfigured"
        assert provisioning.calls == [("reset", None)]
        assert updated
        status, payload = request(server, "/config")
        assert status == 200
        assert payload["platform"]["username_configured"] is False
        assert payload["platform"]["password_configured"] is False
        assert payload["platform"]["mtls_configured"] is False
        status, payload = request(server, "/provisioning-status")
        assert status == 200
        assert payload["state"] == "unconfigured"
        public_payload, secret_payload = load_config_pair(tmp_path / "config.json", tmp_path / "secret.json")
        assert public_payload["platform"]["provisioned"] is False
        assert public_payload["platform"]["assigned_d2p_topic"] is None
        assert public_payload["platform"]["assigned_p2d_topic"] is None
        assert public_payload["platform"]["ca_file"] is None
        assert secret_payload["platform"]["username"] is None
        assert secret_payload["platform"]["password"] is None
    finally:
        server.stop()


def test_socket_api_requires_homeui_context_and_redacts(tmp_path):
    server = start_server(tmp_path)
    try:
        server.trusted_peer_uid = os.getuid() + 1
        status, payload = request(server, "/status", role="admin")
        assert status == 401
        assert payload["error"]["code"] == "untrusted_homeui_peer"
        server.trusted_peer_uid = os.getuid()

        status, payload = request(server, "/status", role=None)
        assert status == 401
        assert payload["error"]["code"] == "missing_homeui_context"

        status, payload = request(server, "/status", role=None, role_fallback="admin")
        assert status == 401
        assert payload["error"]["code"] == "missing_homeui_context"

        status, payload = request(server, "/status", role="administrator")
        assert status == 401
        assert payload["error"]["code"] == "missing_homeui_context"

        status, payload = request(server, "/status", contract_version=None)
        assert status == 401
        assert payload["error"]["code"] == "unsupported_homeui_contract"

        status, payload = request(server, "/status", contract_version="2")
        assert status == 401
        assert payload["error"]["code"] == "unsupported_homeui_contract"

        status, payload = request(server, "/status", extension_id="other", role_fallback="admin")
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
            "transport", "websocket_path", "protocol_version", "mtls_configured",
        }
        assert payload["platform"]["password_configured"] is True
        assert payload["web"]["access"] == "Through WirenBoard WebUI"
        assert "local_mqtt" not in text
        assert "ca_file" not in text
        assert "insecure_tls" not in text
        assert "client_cert_file" not in text
        assert "client_key_file" not in text
        assert "limits" not in text
        assert "homeui.sock" not in text.lower()
        assert "token" not in text.lower()

        status, payload = request(server, "/status", role="user")
        assert status == 200
        assert payload["config"] == request(server, "/config", role="user")[1]

        status, payload = request(server, "/context", role="operator")
        assert status == 200
        assert payload == {"role": "operator", "can_mutate": False}
        assert "secret" not in json.dumps(payload).lower()

        status, payload = request(server, "/context", role="admin")
        assert status == 200
        assert payload == {"role": "admin", "can_mutate": True}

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

        status, payload = request(
            server, "/config", method="PUT",
            body={"credentials": {"platform": {"password": "browser-secret"}}},
        )
        assert status == 400
        assert payload["error"]["code"] == "invalid_request"
        assert "browser-secret" not in json.dumps(payload)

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
            f"X-Homeui-Extension-Contract: {EXTENSION_CONTRACT_VERSION}",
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


def test_controls_api_is_readable_by_all_roles_and_writable_only_by_admin(tmp_path):
    server = start_server(tmp_path)
    try:
        assert request(
            server,
            "/controls/query",
            method="POST",
            role=None,
            body={"deviceId": "wb-msw-v4_137"},
        )[0] == 401
        for role in ("user", "operator", "admin"):
            status, payload = request(
                server,
                "/controls/query",
                method="POST",
                role=role,
                body={"deviceId": "wb-msw-v4_137"},
            )
            assert status == 200
            assert payload["device"]["stableId"] == "wb-msw-v4_137"
            assert [item["stableId"] for item in payload["controls"]] == ["Temperature", "Motion", "Buzzer"]
            assert "password" not in json.dumps(payload).lower()
            assert "token" not in json.dumps(payload).lower()
            assert "socket" not in json.dumps(payload).lower()

        update = {
            "deviceId": "wb-msw-v4_137",
            "controls": [
                {"id": "Temperature", "selected": True, "heartbeatSec": 120, "threshold": 0.5},
                {"id": "Motion", "selected": False, "heartbeatSec": 60},
                {"id": "Buzzer", "selected": False},
            ],
        }
        for role in ("user", "operator"):
            assert request(server, "/controls", method="PUT", role=role, body=update)[0] == 403

        status, payload = request(server, "/controls", method="PUT", body=update)
        assert status == 200
        assert {item["id"]: item["selected"] for item in payload["controls"]} == {
            "Temperature": True,
            "Motion": False,
            "Buzzer": False,
        }
        public, secret = load_config_pair(tmp_path / "config.json", tmp_path / "secret.json")
        entries = public["control_policy"]["devices"]["wb-msw-v4_137"]
        assert entries == {
            "Buzzer": {"selected": False},
            "Motion": {"selected": False},
            "Temperature": {"heartbeat_sec": 120, "threshold": 0.5},
        }
        assert secret["platform"]["password"] == "platform-secret"
        assert secret["local_mqtt"]["password"] == "local-secret"
    finally:
        server.stop()


def test_controls_api_rejects_unknown_malformed_and_type_incompatible_mutations_before_write(tmp_path):
    server = start_server(tmp_path)
    try:
        invalid_updates = [
            {"deviceId": "missing", "controls": [{"id": "Temperature", "selected": True, "heartbeatSec": 60, "threshold": 0}]},
            {"deviceId": "wb-msw-v4_137", "controls": [{"id": "Unknown", "selected": True, "heartbeatSec": 60}]},
            {"deviceId": "wb-msw-v4_137", "controls": [{"id": "Motion", "selected": True, "heartbeatSec": 60, "threshold": 0}]},
            {"deviceId": "wb-msw-v4_137", "controls": [{"id": "Buzzer", "selected": True, "heartbeatSec": 60}]},
            {"deviceId": "wb-msw-v4_137", "controls": [{"id": "Temperature", "selected": True, "heartbeatSec": 0, "threshold": 0}]},
            {"deviceId": "wb-msw-v4_137", "controls": [{"id": "Temperature", "selected": True, "heartbeatSec": 60, "threshold": float("inf")}]},
            {"deviceId": "wb-msw-v4_137", "controls": [{"id": "Motion", "selected": True, "heartbeatSec": 60}, {"id": "Motion", "selected": False, "heartbeatSec": 60}]},
            {"deviceId": "wb-msw-v4_137", "controls": []},
        ]
        for update in invalid_updates:
            status, payload = request(server, "/controls", method="PUT", body=update)
            assert status == 400
            assert payload["error"]["code"] == "invalid_request"
            assert "password" not in json.dumps(payload).lower()
        assert not (tmp_path / ".config.json.current").exists()

        invalid_queries = [
            {},
            {"deviceId": ""},
            {"deviceId": "missing"},
            {"deviceId": 1},
            {"deviceId": "wb-msw-v4_137", "extra": True},
            {"deviceId": "a" * 256},
            {"deviceId": "bad/id"},
        ]
        for query in invalid_queries:
            status, payload = request(server, "/controls/query", method="POST", role="user", body=query)
            assert status == 400
            assert payload["error"]["code"] == "invalid_request"
            assert "password" not in json.dumps(payload).lower()
            assert "token" not in json.dumps(payload).lower()

        for raw_body in (b"", b"{"):
            status, payload = request(
                server,
                "/controls/query",
                method="POST",
                role="user",
                raw_body=raw_body,
            )
            assert status == 400
            assert payload["error"]["code"] == "invalid_json"

        assert request(server, "/controls/query", method="POST", role="user")[0] == 415
        assert request(
            server,
            "/controls/query",
            method="POST",
            role="user",
            body={"deviceId": "wb-msw-v4_137"},
            content_type="text/plain",
        )[0] == 415
        assert request(server, "/controls?deviceId=wb-msw-v4_137", role="user")[0] == 404
    finally:
        server.stop()
