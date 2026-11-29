import json
import os
import socket
import threading
import time
import warnings
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

from umec_agent.commands import CommandError, MAX_CODE_LENGTH, MAX_TARGET_ID_LENGTH, MAX_TEXT_LENGTH
from umec_agent.config import (
    AgentConfig,
    ControlPolicy,
    ControlPolicyEntry,
    LocalMqttConfig,
    ModulePolicy,
    PlatformMqttConfig,
    WebUiConfig,
)
from umec_agent.protocol import MessageIds
import umec_agent.service as service_module
from umec_agent.service import UmecAgentService


class FakePublishInfo:
    def __init__(self, rc=0):
        self.rc = rc


class FakeClient:
    def __init__(self, rc=0):
        self.rc = rc
        self.published = []
        self.subscriptions = []

    def publish(self, topic, payload=None, qos=0, retain=False):
        self.published.append((topic, payload, qos, retain))
        return FakePublishInfo(self.rc)

    def subscribe(self, topic, qos=0):
        self.subscriptions.append((topic, qos))
        return (0, 1)

    def connect_async(self, *args, **kwargs):
        self.connect_args = (args, kwargs)

    def loop_start(self):
        self.looping = True

    def loop_stop(self):
        self.looping = False

    def disconnect(self):
        self.disconnected = True


def config(**kwargs):
    return AgentConfig(
        local_mqtt=LocalMqttConfig(),
        platform=PlatformMqttConfig(
            host="iot.umec.space",
            tenant="tenant-a",
            device_id="wb-aw4otjo3-v3",
            tls=False,
        ),
        **kwargs,
    )


def service(**kwargs):
    svc = UmecAgentService(config(**kwargs))
    svc.local_client = FakeClient()
    svc.platform_client = FakeClient()
    svc.state.local_connected = True
    svc.state.local_status = "connected"
    svc.state.platform_connected = True
    svc.state.platform_status = "connected"
    return svc


def test_service_uses_supported_paho_callback_api():
    with warnings.catch_warnings():
        warnings.simplefilter("error", DeprecationWarning)
        UmecAgentService(config())


class FakePahoClient:
    created = []

    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs
        self.published = []
        self.subscriptions = []
        type(self).created.append(self)

    def publish(self, topic, payload=None, qos=0, retain=False):
        self.published.append((topic, payload, qos, retain))
        return FakePublishInfo()

    def subscribe(self, topic, qos=0):
        self.subscriptions.append((topic, qos))
        return (0, 1)

    def username_pw_set(self, username, password):
        self.auth = (username, password)

    def tls_set(self, **kwargs):
        self.tls = kwargs

    def tls_insecure_set(self, value):
        self.tls_insecure = value

    def ws_set_options(self, **kwargs):
        self.ws_options = kwargs

    def connect_async(self, *args, **kwargs):
        self.connect_args = (args, kwargs)

    def loop_start(self):
        self.looping = True

    def loop_stop(self):
        self.looping = False

    def disconnect(self):
        self.disconnected = True


class FakePahoV1:
    __version__ = "1.5.1"
    MQTT_ERR_SUCCESS = 0
    MQTT_ERR_NO_CONN = 4
    Client = FakePahoClient
    MQTTv311 = 4
    MQTTv5 = 5


class Paho151Client(FakePahoClient):
    """Compatibility double matching Paho 1.5.1's TLS call surface."""

    def tls_set(self, ca_certs=None, certfile=None, keyfile=None, cert_reqs=None,
                tls_version=None, ciphers=None):
        self.tls = {
            "ca_certs": ca_certs, "certfile": certfile, "keyfile": keyfile,
            "cert_reqs": cert_reqs, "tls_version": tls_version, "ciphers": ciphers,
        }

    def tls_set_context(self, context):
        self.tls_context = context


class Paho151(FakePahoV1):
    Client = Paho151Client


class FakeCallbackAPIVersion:
    VERSION2 = object()


class FakePahoV2(FakePahoV1):
    CallbackAPIVersion = FakeCallbackAPIVersion


def test_service_constructs_paho_v2_clients_without_deprecation_path(monkeypatch):
    FakePahoClient.created = []
    monkeypatch.setattr(service_module, "mqtt", FakePahoV2)

    UmecAgentService(config())

    assert len(FakePahoClient.created) == 2
    assert [client.kwargs["client_id"] for client in FakePahoClient.created] == [
        "umec-local-wb-aw4otjo3-v3",
        "wb-aw4otjo3-v3",
    ]
    assert FakePahoClient.created[0].kwargs["callback_api_version"] is FakeCallbackAPIVersion.VERSION2
    assert FakePahoClient.created[1].kwargs == {
        "callback_api_version": FakeCallbackAPIVersion.VERSION2,
        "client_id": "wb-aw4otjo3-v3",
        "protocol": 4,
        "transport": "tcp",
    }


def test_service_constructs_and_handles_callbacks_with_paho_v1_shape(monkeypatch):
    FakePahoClient.created = []
    monkeypatch.setattr(service_module, "mqtt", FakePahoV1)
    monotonic = [100.0]
    monkeypatch.setattr(time, "monotonic", lambda: monotonic[0])
    svc = UmecAgentService(config())

    assert len(FakePahoClient.created) == 2
    assert FakePahoClient.created[0].kwargs == {"client_id": "umec-local-wb-aw4otjo3-v3"}
    assert FakePahoClient.created[1].kwargs == {
        "client_id": "wb-aw4otjo3-v3", "protocol": 4, "transport": "tcp"
    }

    svc.local_client.on_connect(svc.local_client, None, {}, 0)
    assert svc.state.local_connected is True
    assert svc.local_client.subscriptions == [("/devices/+/controls/#", 0), ("/devices/+/meta/#", 0)]

    svc.platform_client.on_connect(svc.platform_client, None, {}, 0)
    assert svc.state.platform_connected is True
    assert svc.platform_client.subscriptions == [("tenant-a/wb-aw4otjo3-v3/p2d", 1)]
    assert svc.platform_client.published == []

    monotonic[0] += service_module.INITIAL_SNAPSHOT_SETTLE_SEC
    svc._publish_due_messages()
    assert [json.loads(item[1])["method"] for item in svc.platform_client.published] == ["inventory", "state"]

    svc.local_client.on_disconnect(svc.local_client, None, 1)
    svc.platform_client.on_disconnect(svc.platform_client, None, 1)
    assert svc.state.local_connected is False
    assert svc.state.platform_connected is False
    assert "platform MQTT disconnected rc=1" in svc.state.last_error


def test_paho_151_unprovisioned_default_tls_never_connects(monkeypatch):
    Paho151Client.created = []
    monkeypatch.setattr(service_module, "mqtt", Paho151)
    cfg = replace(config(), platform=replace(config().platform, tls=True))

    svc = UmecAgentService(cfg)
    svc._connect_clients()

    platform = Paho151Client.created[1]
    assert platform.tls["certfile"] is None
    assert platform.tls["keyfile"] is None
    assert not hasattr(platform, "connect_args")


def test_unprovisioned_missing_ca_file_does_not_block_homeui_startup(monkeypatch, tmp_path, caplog):
    Paho151Client.created = []
    monkeypatch.setattr(service_module, "mqtt", Paho151)
    missing_ca = tmp_path / "missing-ca.pem"
    cfg = replace(config(), platform=replace(config().platform, tls=True, ca_file=str(missing_ca)))

    with caplog.at_level("WARNING"):
        UmecAgentService(cfg)

    platform = Paho151Client.created[1]
    assert platform.tls["ca_certs"] is None
    assert (
        "platform MQTT CA file is unavailable; using system trust store while unprovisioned"
        in caplog.text
    )


def test_provisioned_identity_uses_system_trust_instead_of_provisioning_ca(monkeypatch, tmp_path, caplog):
    cert = tmp_path / "client.crt"
    key = tmp_path / "client.key"
    ca = tmp_path / "provisioning" / "active" / "ca-certificate.pem"
    cert.write_text("cert", encoding="utf-8")
    key.write_text("key", encoding="utf-8")
    ca.parent.mkdir(parents=True)
    ca.write_text("ca", encoding="utf-8")
    Paho151Client.created = []
    monkeypatch.setattr(service_module, "mqtt", Paho151)
    monkeypatch.setattr(service_module, "validate_mtls_file", lambda _path, _field: None)
    cfg = replace(config(), platform=replace(
        config().platform, tls=True, provisioned=True, ca_file=str(ca),
        client_cert_file=str(cert), client_key_file=str(key),
    ))

    with caplog.at_level("WARNING"):
        UmecAgentService(cfg)

    platform = Paho151Client.created[1]
    assert platform.tls["ca_certs"] is None
    assert platform.tls["certfile"] == str(cert)
    assert platform.tls["keyfile"] == str(key)
    assert "ignoring provisioning CA for server trust" in caplog.text


def test_paho_151_unencrypted_mtls_and_wss_options(monkeypatch, tmp_path):
    cert = tmp_path / "client.crt"
    key = tmp_path / "client.key"
    cert.write_text("cert", encoding="utf-8")
    key.write_text("key", encoding="utf-8")
    Paho151Client.created = []
    monkeypatch.setattr(service_module, "mqtt", Paho151)
    monkeypatch.setattr(service_module, "validate_mtls_file", lambda _path, _field: None)
    cfg = replace(config(), platform=replace(
        config().platform, tls=True, transport="websocket", websocket_path="/tenant/mqtt",
        protocol_version="5.0", client_cert_file=str(cert), client_key_file=str(key),
    ))

    UmecAgentService(cfg)

    platform = Paho151Client.created[1]
    assert platform.kwargs["transport"] == "websockets"
    assert platform.kwargs["protocol"] == 5
    assert platform.tls["certfile"] == str(cert)
    assert platform.tls["keyfile"] == str(key)
    assert platform.ws_options == {"path": "/tenant/mqtt"}


def test_paho_151_encrypted_mtls_uses_ssl_context(monkeypatch, tmp_path):
    class FakeContext:
        check_hostname = True
        verify_mode = service_module.ssl.CERT_REQUIRED

        def load_cert_chain(self, **kwargs):
            self.cert_chain = kwargs

    cert = tmp_path / "client.crt"
    key = tmp_path / "client.key"
    cert.write_text("cert", encoding="utf-8")
    key.write_text("key", encoding="utf-8")
    context = FakeContext()
    Paho151Client.created = []
    monkeypatch.setattr(service_module, "mqtt", Paho151)
    monkeypatch.setattr(service_module, "validate_mtls_file", lambda _path, _field: None)
    monkeypatch.setattr(service_module.ssl, "create_default_context", lambda **kwargs: context)
    cfg = replace(config(), platform=replace(
        config().platform, tls=True, client_cert_file=str(cert), client_key_file=str(key),
        client_key_password="key-password",
    ))

    UmecAgentService(cfg)

    platform = Paho151Client.created[1]
    assert platform.tls_context is context
    assert context.cert_chain == {
        "certfile": str(cert), "keyfile": str(key), "password": "key-password",
    }
    assert not hasattr(platform, "tls")


def test_encrypted_mtls_without_tls_set_context_fails_before_connect(monkeypatch, tmp_path):
    class NoContextClient(Paho151Client):
        tls_set_context = None

    class NoContextPaho(Paho151):
        Client = NoContextClient

    cert = tmp_path / "client.crt"
    key = tmp_path / "client.key"
    cert.write_text("cert", encoding="utf-8")
    key.write_text("key", encoding="utf-8")
    NoContextClient.created = []
    monkeypatch.setattr(service_module, "mqtt", NoContextPaho)
    monkeypatch.setattr(service_module, "validate_mtls_file", lambda _path, _field: None)
    cfg = replace(config(), platform=replace(
        config().platform, tls=True, client_cert_file=str(cert), client_key_file=str(key),
        client_key_password="key-password",
    ))

    try:
        UmecAgentService(cfg)
    except ValueError as exc:
        assert str(exc) == "platform.client_key_password requires Paho tls_set_context support"
    else:
        raise AssertionError("encrypted mTLS must fail closed without tls_set_context")

    assert not any(hasattr(client, "connect_args") for client in NoContextClient.created)


def test_main_logs_client_construction_error_once_and_returns_config_status(monkeypatch, caplog):
    monkeypatch.setattr(service_module, "load_config", lambda *_args: config())
    monkeypatch.setattr(
        service_module, "UmecAgentService",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(ValueError("invalid TLS profile")),
    )
    monkeypatch.setattr(service_module.argparse.ArgumentParser, "parse_args", lambda _self: SimpleNamespace(
        config=None, secret=None, log_level="INFO", stock_homeui=False,
    ))

    with caplog.at_level("ERROR"):
        status = service_module.main()

    assert status == service_module.CONFIG_ERROR_EXIT_STATUS
    assert [record.getMessage() for record in caplog.records] == [
        "configuration/client startup failed: invalid TLS profile"
    ]


def test_service_handles_callbacks_with_paho_v2_shape(monkeypatch):
    FakePahoClient.created = []
    monkeypatch.setattr(service_module, "mqtt", FakePahoV2)
    svc = UmecAgentService(config())

    svc.local_client.on_connect(svc.local_client, None, {}, SimpleNamespace(value=0), None)
    assert svc.state.local_connected is True

    svc.platform_client.on_connect(svc.platform_client, None, {}, SimpleNamespace(value=0), None)
    assert svc.state.platform_connected is True
    assert svc.platform_client.subscriptions == [("tenant-a/wb-aw4otjo3-v3/p2d", 1)]

    svc.local_client.on_disconnect(svc.local_client, None, {}, SimpleNamespace(value=0), None)
    svc.platform_client.on_disconnect(svc.platform_client, None, {}, SimpleNamespace(value=0), None)
    assert svc.state.local_connected is False
    assert svc.state.platform_connected is False


def test_encrypted_mtls_is_passed_to_paho_v2_via_ssl_context(monkeypatch, tmp_path):
    class FakeContext:
        def load_cert_chain(self, **kwargs):
            self.cert_chain = kwargs

    cert = tmp_path / "client.crt"
    key = tmp_path / "client.key"
    cert.write_text("cert", encoding="utf-8")
    key.write_text("key", encoding="utf-8")
    os.chmod(cert, 0o600)
    os.chmod(key, 0o600)
    FakePahoClient.created = []
    monkeypatch.setattr(service_module, "mqtt", FakePahoV2)
    monkeypatch.setattr(service_module, "validate_mtls_file", lambda _path, _field: None)
    context = FakeContext()
    monkeypatch.setattr(service_module.ssl, "create_default_context", lambda **kwargs: context)
    monkeypatch.setattr(FakePahoClient, "tls_set_context", lambda self, value: setattr(self, "tls_context", value), raising=False)
    cfg = replace(config(), platform=replace(
        config().platform, tls=True, transport="websocket", websocket_path="/tenant/mqtt",
        protocol_version="5.0", client_cert_file=str(cert), client_key_file=str(key),
        client_key_password="key-password", username=None, password=None,
    ))

    UmecAgentService(cfg)

    platform = FakePahoClient.created[1]
    assert platform.kwargs["transport"] == "websockets"
    assert platform.kwargs["protocol"] == 5
    assert platform.ws_options == {"path": "/tenant/mqtt"}
    assert platform.tls_context is context
    assert context.cert_chain["password"] == "key-password"
    assert not hasattr(platform, "auth")


def test_unprovisioned_profile_update_rebuilds_client_without_connecting(monkeypatch):
    FakePahoClient.created = []
    monkeypatch.setattr(service_module, "mqtt", FakePahoV2)
    svc = UmecAgentService(config())
    old = svc.platform_client
    svc._running = True
    updated = replace(config(), platform=replace(
        config().platform, host="ws.example", port=443, tls=True,
        transport="websocket", protocol_version="5.0", websocket_path="/mqtt",
    ))

    svc.state.pending_requests[10] = "state"

    svc._config_updated(updated)

    assert svc.state.pending_requests == {}
    assert svc.state.initial_inventory_acked is False
    assert old.disconnected is True
    assert not hasattr(old, "looping")
    assert svc.platform_client is not old
    assert svc.platform_client.kwargs["transport"] == "websockets"
    assert not hasattr(svc.platform_client, "connect_args")
    assert not hasattr(svc.platform_client, "looping")
    assert svc.state.platform_connected is False


def msg(payload):
    return SimpleNamespace(payload=json.dumps(payload).encode("utf-8"), topic="tenant-a/wb-aw4otjo3-v3/p2d")


def seed_relay(svc):
    svc.snapshot.update_topic("/devices/dev-a/meta/driver", "modbus")
    svc.snapshot.update_topic("/devices/dev-a/controls/Relay/meta/readonly", "false")
    svc.snapshot.update_topic("/devices/dev-a/controls/Relay", "0")
    svc.snapshot.update_topic("/devices/dev-b/meta/driver", "modbus")
    svc.snapshot.update_topic("/devices/dev-b/controls/Relay/meta/readonly", "false")
    svc.snapshot.update_topic("/devices/dev-b/controls/Relay", "0")


def platform_payloads(svc):
    return [json.loads(item[1]) for item in svc.platform_client.published]


def platform_methods(svc):
    return [item["method"] for item in platform_payloads(svc)]


def wb_fixture(name):
    path = Path(__file__).parent / "fixtures" / "wb_mqtt" / name
    return json.loads(path.read_text(encoding="utf-8"))


def apply_wb_fixture(svc, name):
    for item in wb_fixture(name):
        svc._on_local_message(
            None,
            None,
            SimpleNamespace(
                topic=item["topic"],
                payload=item["payload"].encode("utf-8"),
                retain=item["retain"],
            ),
        )


def test_module_target_isolation_and_ack_after_local_publish_acceptance():
    svc = service()
    seed_relay(svc)

    svc._on_platform_message(
        None,
        None,
        msg(
            {
                "jsonrpc": "2.0",
                "method": "commands",
                "id": 42,
                "params": {"timestamp": 1, "modules": [{"id": "dev-b", "parameters": [{"code": "relay", "str": "1"}]}]},
            }
        ),
    )

    assert svc.local_client.published == [("/devices/dev-b/controls/Relay/on", "1", 1, False)]
    ack = json.loads(svc.platform_client.published[-1][1])
    assert ack == {"jsonrpc": "2.0", "id": 42, "result": {"accepted": 1}}
    assert svc.state.last_command_ts > 0


def test_unselected_writable_control_is_denied_by_command_map():
    svc = service(
        control_policy=ControlPolicy(devices={"dev-b": {"Relay": ControlPolicyEntry(selected=False)}})
    )
    seed_relay(svc)

    svc._on_platform_message(
        None,
        None,
        msg(
            {
                "jsonrpc": "2.0",
                "method": "commands",
                "id": 142,
                "params": {"timestamp": 1, "modules": [{"id": "dev-b", "parameters": [{"code": "relay", "str": "1"}]}]},
            }
        ),
    )

    assert svc.local_client.published == []
    assert json.loads(svc.platform_client.published[-1][1]) == {
        "jsonrpc": "2.0",
        "id": 142,
        "error": {"code": -32602, "message": "unsupported command target: dev-b/relay"},
    }


def test_local_publish_failure_returns_error_ack_and_no_success():
    svc = service()
    seed_relay(svc)
    svc.local_client = FakeClient(rc=4)

    svc._on_platform_message(
        None,
        None,
        msg(
            {
                "jsonrpc": "2.0",
                "method": "commands",
                "id": 43,
                "params": {"timestamp": 1, "modules": [{"id": "dev-a", "parameters": [{"code": "relay", "str": "1"}]}]},
            }
        ),
    )

    ack = json.loads(svc.platform_client.published[-1][1])
    assert ack["id"] == 43
    assert ack["error"]["code"] == -32050
    assert "accepted" not in ack


def test_parse_time_firmware_error_is_correlated_and_has_no_local_write():
    svc = service()
    svc._on_platform_message(
        None,
        None,
        msg(
            {
                "jsonrpc": "2.0",
                "method": "config",
                "id": 61,
                "params": {
                    "timestamp": 1,
                    "firmware": {"url": "https://fw.example/root.bin", "hash": "sha256:abc"},
                },
            }
        ),
    )

    assert svc.local_client.published == []
    assert [json.loads(item[1]) for item in svc.platform_client.published] == [
        {"jsonrpc": "2.0", "id": 61, "error": {"code": -32010, "message": "Unsupported mode"}}
    ]


def test_module_firmware_error_is_correlated_and_has_no_success_or_local_write():
    svc = service()
    svc._on_platform_message(
        None,
        None,
        msg(
            {
                "jsonrpc": "2.0",
                "method": "config",
                "id": 62,
                "params": {
                    "timestamp": 1,
                    "modules": [{"id": "dev-a", "firmware": {"url": "https://fw.example/module.bin"}}],
                },
            }
        ),
    )

    assert svc.local_client.published == []
    assert [json.loads(item[1]) for item in svc.platform_client.published] == [
        {"jsonrpc": "2.0", "id": 62, "error": {"code": -32010, "message": "Unsupported mode"}}
    ]


def test_unsupported_command_args_are_target_error_not_parse_error_and_no_local_write():
    svc = service()
    seed_relay(svc)
    svc.snapshot.update_topic("/devices/dev-a/controls/Reboot/meta/type", "pushbutton")
    svc.snapshot.update_topic("/devices/dev-a/controls/Reboot/meta/readonly", "false")

    svc._on_platform_message(
        None,
        None,
        msg(
            {
                "jsonrpc": "2.0",
                "method": "commands",
                "id": 63,
                "params": {
                    "timestamp": 1,
                    "modules": [
                        {
                            "id": "dev-a",
                            "commands": [
                                {
                                    "code": "reboot",
                                    "args": [{"code": "a", "str": "1"}, {"code": "b", "str": "2"}],
                                }
                            ],
                        }
                    ],
                },
            }
        ),
    )

    assert svc.local_client.published == []
    ack = json.loads(svc.platform_client.published[-1][1])
    assert ack == {
        "jsonrpc": "2.0",
        "id": 63,
        "error": {"code": -32602, "message": "unsupported command args: dev-a/reboot"},
    }


def test_root_target_error_is_correlated_and_has_no_local_write():
    svc = service()
    seed_relay(svc)

    svc._on_platform_message(
        None,
        None,
        msg(
            {
                "jsonrpc": "2.0",
                "method": "commands",
                "id": 64,
                "params": {"timestamp": 1, "parameters": [{"code": "relay", "str": "1"}]},
            }
        ),
    )

    assert svc.local_client.published == []
    assert json.loads(svc.platform_client.published[-1][1]) == {
        "jsonrpc": "2.0",
        "id": 64,
        "error": {"code": -32602, "message": "unsupported root target: relay"},
    }


def test_oversized_parameter_value_under_payload_limit_is_rejected_before_local_publish():
    svc = service()
    seed_relay(svc)

    svc._on_platform_message(
        None,
        None,
        msg(
            {
                "jsonrpc": "2.0",
                "method": "commands",
                "id": 65,
                "params": {
                    "timestamp": 1,
                    "modules": [
                        {
                            "id": "dev-a",
                            "parameters": [{"code": "relay", "str": "x" * (MAX_TEXT_LENGTH + 1)}],
                        }
                    ],
                },
            }
        ),
    )

    assert svc.local_client.published == []
    assert json.loads(svc.platform_client.published[-1][1]) == {
        "jsonrpc": "2.0",
        "id": 65,
        "error": {"code": -32602, "message": "Invalid params"},
    }


def test_oversized_target_and_code_are_rejected_before_local_publish():
    for request_id, module_id, code in [
        (66, "d" * (MAX_TARGET_ID_LENGTH + 1), "relay"),
        (67, "dev-a", "r" * (MAX_CODE_LENGTH + 1)),
    ]:
        svc = service()
        seed_relay(svc)

        svc._on_platform_message(
            None,
            None,
            msg(
                {
                    "jsonrpc": "2.0",
                    "method": "commands",
                    "id": request_id,
                    "params": {
                        "timestamp": 1,
                        "modules": [{"id": module_id, "parameters": [{"code": code, "str": "1"}]}],
                    },
                }
            ),
        )

        assert svc.local_client.published == []
        assert json.loads(svc.platform_client.published[-1][1]) == {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {"code": -32602, "message": "Invalid params"},
        }


def test_ack_disabled_processes_without_response_and_ack_config_state_changes():
    svc = service()
    seed_relay(svc)
    svc.state.ack_enabled = 0

    svc._on_platform_message(
        None,
        None,
        msg(
            {
                "jsonrpc": "2.0",
                "method": "commands",
                "params": {"timestamp": 1, "modules": [{"id": "dev-a", "parameters": [{"code": "relay", "str": "1"}]}]},
            }
        ),
    )
    assert svc.local_client.published
    assert svc.platform_client.published == []

    svc.state.ack_enabled = 1
    svc._on_platform_message(
        None,
        None,
        msg({"jsonrpc": "2.0", "method": "config", "id": 5, "params": {"timestamp": 1, "ack": {"enabled": 0}}}),
    )
    assert svc.state.ack_enabled == 0
    assert json.loads(svc.platform_client.published[-1][1])["id"] == 5


def test_manual_profile_does_not_create_d2p_pending_requests():
    svc = service()
    seed_relay(svc)

    svc._publish_inventory()
    svc._publish_state(mode=1)

    payloads = platform_payloads(svc)
    assert [payload["method"] for payload in payloads] == ["inventory", "state"]
    assert "id" not in payloads[0]
    assert "id" not in payloads[1]
    assert payloads[0]["params"]["ack"] == {"enabled": 0}
    assert svc.state.pending_requests == {}
    assert svc.runtime_status()["d2pAckMode"] == 0


def test_provisioned_profile_tracks_d2p_pending_until_response():
    svc = service()
    svc.config = replace(svc.config, platform=replace(svc.config.platform, provisioned=True))
    seed_relay(svc)

    svc._publish_inventory()

    payload = platform_payloads(svc)[0]
    assert payload["method"] == "inventory"
    assert isinstance(payload["id"], int)
    assert payload["params"]["ack"] == {"enabled": 1}
    assert [pending.kind for pending in svc.state.pending_requests.values()] == ["inventory"]
    assert svc.runtime_status()["d2pAckMode"] == 1


def test_initial_inventory_retries_until_ack_with_bounded_attempts(monkeypatch):
    clock = [100.0]
    monkeypatch.setattr(service_module.time, "time", lambda: clock[0])
    svc = service(inventory_interval_sec=300, state_interval_sec=300)
    svc.config = replace(svc.config, platform=replace(svc.config.platform, provisioned=True))
    svc.state.inventory_dirty = False
    svc.snapshot.mark_inventory_clean()
    svc.state.last_inventory_ts = clock[0] - service_module.INITIAL_INVENTORY_RETRY_SEC

    for attempt in range(service_module.MAX_INITIAL_INVENTORY_ATTEMPTS):
        svc._publish_due_messages()
        assert svc.state.initial_inventory_attempts == attempt + 1
        clock[0] += service_module.INITIAL_INVENTORY_RETRY_SEC

    published = len(svc.platform_client.published)
    svc._publish_due_messages()
    assert len(svc.platform_client.published) == published

    inventory_id = next(
        payload["id"]
        for payload in reversed(platform_payloads(svc))
        if payload["method"] == "inventory"
    )
    svc._on_platform_message(
        None,
        None,
        SimpleNamespace(payload=json.dumps({"jsonrpc": "2.0", "id": inventory_id, "result": {"accepted": 1}}).encode()),
    )
    assert svc.state.initial_inventory_acked is True


def test_pending_d2p_response_correlation_and_bounded_store():
    svc = service(max_pending_requests=2)
    svc._publish_d2p({"jsonrpc": "2.0", "id": 1, "method": "inventory", "params": {}}, kind="inventory")
    svc._publish_d2p({"jsonrpc": "2.0", "id": 2, "method": "state", "params": {}}, kind="state")
    svc._publish_d2p({"jsonrpc": "2.0", "id": 3, "method": "state", "params": {}}, kind="state")
    assert list(svc.state.pending_requests) == [2, 3]
    assert svc.runtime_status()["lastD2pLocalPublish"] == "local_accepted:state"
    assert svc.runtime_status()["lastPlatformAcceptance"] is None
    published_count = len(svc.platform_client.published)

    svc._on_platform_message(None, None, SimpleNamespace(payload=b'{"jsonrpc":"2.0","id":2,"result":{"accepted":1}}'))
    assert svc.state.last_platform_response == "matched:2"
    assert svc.runtime_status()["lastPlatformAcceptance"] == "accepted:state"
    assert list(svc.state.pending_requests) == [3]
    assert len(svc.platform_client.published) == published_count

    svc._on_platform_message(None, None, SimpleNamespace(payload=b'{"jsonrpc":"2.0","id":99,"result":{"accepted":1}}'))
    assert svc.state.last_platform_response == "unmatched:99"
    assert "unmatched platform response" in svc.state.last_error
    assert len(svc.platform_client.published) == published_count


def test_platform_rejection_and_timeout_are_not_platform_acceptance(monkeypatch):
    clock = [100.0]
    monkeypatch.setattr(service_module.time, "time", lambda: clock[0])
    svc = service(platform_response_timeout_sec=5)
    svc._publish_d2p({"jsonrpc": "2.0", "id": 1, "method": "inventory", "params": {}}, kind="inventory")
    svc._on_platform_message(None, None, SimpleNamespace(payload=b'{"jsonrpc":"2.0","id":1,"error":{"code":-1}}'))
    assert svc.runtime_status()["lastPlatformAcceptance"] == "rejected:inventory"
    assert svc.state.initial_inventory_acked is False

    svc._publish_d2p({"jsonrpc": "2.0", "id": 2, "method": "state", "params": {}}, kind="state")
    clock[0] = 105.0
    status = svc.runtime_status()
    assert status["pendingRequestCount"] == 0
    assert status["lastPlatformAcceptance"] == "timeout:state"
    assert "password" not in json.dumps(status).lower()
    assert "token" not in json.dumps(status).lower()

def test_delayed_platform_connect_sends_initial_inventory_and_state_without_interval_wait():
    svc = service(inventory_interval_sec=300, state_interval_sec=30)
    svc.state.platform_connected = False
    svc.state.platform_status = "connecting"

    svc._publish_due_messages()
    assert svc.platform_client.published == []
    assert svc.state.last_inventory_ts == 0
    assert svc.state.last_state_ts == 0

    svc._on_platform_connect(svc.platform_client, None, {}, 0, None)

    assert [json.loads(item[1])["method"] for item in svc.platform_client.published] == ["inventory", "state"]
    assert svc.state.last_inventory_ts > 0
    assert svc.state.last_state_ts > 0
    assert svc.state.inventory_dirty is False
    assert svc.state.state_dirty is False


def test_raw_wb_startup_inventory_refresh_emits_full_retained_snapshot():
    svc = service(inventory_interval_sec=300, state_interval_sec=300)
    svc._publish_state(mode=1)
    svc.platform_client.published.clear()

    apply_wb_fixture(svc, "physical_startup.json")
    before = int(time.time())
    svc._publish_due_messages()
    after = int(time.time())

    inventory, state = platform_payloads(svc)
    assert [inventory["method"], state["method"]] == ["inventory", "state"]
    assert before <= inventory["params"]["timestamp"] <= after
    assert before <= state["params"]["timestamp"] <= after
    assert state["params"]["mode"] == 1
    assert "ack" not in state["params"]
    inventory_modules = {module["id"]: module for module in inventory["params"]["modules"]}
    assert inventory_modules["WB-MSWv4"]["displayName"] == "WB-MSW v.4 137"
    assert inventory_modules["wb-modbus-0-0"]["displayName"] == "CHINT DDSU666"
    state_modules = {module["id"]: module for module in state["params"]["modules"]}
    assert state_modules["WB-MSWv4"]["sensors"] == [{"code": "temperature", "number": 23.7}]
    assert state_modules["wb-modbus-0-0"]["sensors"] == [{"code": "voltage", "number": 231.5}]
    assert all(module["online"] == 1 for module in state_modules.values())


def test_raw_wb_error_transitions_emit_delta_without_inventory_churn():
    svc = service(inventory_interval_sec=300, state_interval_sec=300)
    apply_wb_fixture(svc, "physical_startup.json")
    svc._publish_due_messages()
    svc.platform_client.published.clear()

    apply_wb_fixture(svc, "physical_errors.json")
    svc._publish_due_messages()

    (state,) = platform_payloads(svc)
    assert state["method"] == "state"
    assert state["params"]["mode"] == 0
    modules = {module["id"]: module for module in state["params"]["modules"]}
    msw = modules["WB-MSWv4"]
    assert msw["online"] == 0
    assert msw["errors"] == [{"code": "device_failure", "state": 1}]
    assert msw["sensors"] == [
        {
            "code": "temperature",
            "errors": [
                {"code": "sensor_disconnected", "state": 1},
                {"code": "sensor_stale", "state": 1},
            ],
        }
    ]
    meter = modules["wb-modbus-0-0"]
    assert "online" not in meter
    assert meter["errors"] == [{"code": "device_stale", "state": 1}]
    assert meter["sensors"] == [{"code": "voltage", "errors": [{"code": "sensor_stale", "state": 1}]}]


def test_retained_error_only_startup_publishes_exact_authoritative_wire_state(monkeypatch, caplog):
    svc = service(inventory_interval_sec=300, state_interval_sec=300)
    svc.ids = MessageIds(900)
    monkeypatch.setattr(time, "time", lambda: 400.0)
    apply_wb_fixture(svc, "physical_offline_retained.json")

    with caplog.at_level("INFO", logger="wb-umec-mqtt-v3-agent"):
        svc._publish_due_messages()

    assert platform_methods(svc) == ["inventory", "state"]
    expected = {
        "jsonrpc": "2.0",
        "method": "state",
        "params": {
            "mode": 1,
            "timestamp": 400,
            "device": {"id": "wb-aw4otjo3-v3", "online": 1},
            "modules": [
                {
                    "id": "WB-MSWv4",
                    "online": 0,
                    "sensors": [
                        {
                            "code": "temperature",
                            "errors": [{"code": "sensor_disconnected", "state": 1}],
                        }
                    ],
                    "errors": [{"code": "device_failure", "state": 1}],
                },
                {
                    "id": "wb-modbus-0-0",
                    "online": 0,
                    "errors": [{"code": "device_failure", "state": 1}],
                },
            ],
        },
    }
    raw_state = svc.platform_client.published[1][1]
    assert raw_state == json.dumps(expected, ensure_ascii=False, separators=(",", ":"))
    assert "d2p state published mode=1 module_count=2" in caplog.text
    assert '["WB-MSWv4","wb-modbus-0-0"]' in caplog.text
    assert "sensor_disconnected" not in caplog.text
    assert svc.runtime_status()["lastStateModuleIds"] == ["WB-MSWv4", "wb-modbus-0-0"]


def test_startup_retained_collection_publishes_one_full_snapshot_before_real_delta(monkeypatch, caplog):
    clock = [500.0]
    monkeypatch.setattr(time, "time", lambda: clock[0])
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    svc = UmecAgentService(config(inventory_interval_sec=300, state_interval_sec=1))
    svc.local_client = FakeClient()
    svc.platform_client = FakeClient()

    svc._on_local_connect(svc.local_client, None, {}, 0, None)
    svc._on_platform_connect(svc.platform_client, None, {}, 0, None)
    assert svc.platform_client.published == []

    for topic, payload in (
        ("/devices/wb-adc/controls/A1", b"12.5"),
        ("/devices/wb-gpio/controls/V_in", b"24.1"),
    ):
        svc._on_local_message(None, None, SimpleNamespace(topic=topic, payload=payload, retain=True))
    apply_wb_fixture(svc, "physical_offline_retained.json")

    clock[0] += service_module.INITIAL_SNAPSHOT_SETTLE_SEC - 0.1
    svc._publish_due_messages()
    assert svc.platform_client.published == []

    clock[0] += 0.1
    with caplog.at_level("INFO", logger="wb-umec-mqtt-v3-agent"):
        svc._publish_due_messages()

    assert platform_methods(svc) == ["inventory", "state"]
    snapshot = platform_payloads(svc)[1]
    assert snapshot["params"]["mode"] == 1
    assert [module["id"] for module in snapshot["params"]["modules"]] == [
        "WB-MSWv4",
        "wb-adc",
        "wb-gpio",
        "wb-modbus-0-0",
    ]
    assert {module["id"]: module["online"] for module in snapshot["params"]["modules"]} == {
        "WB-MSWv4": 0,
        "wb-adc": 1,
        "wb-gpio": 1,
        "wb-modbus-0-0": 0,
    }
    assert svc.runtime_status()["lastStateMode"] == 1
    assert svc.runtime_status()["lastStateModuleCount"] == 4

    svc.platform_client.published.clear()
    clock[0] += 1.0
    svc._publish_due_messages()
    svc._on_local_message(
        None,
        None,
        SimpleNamespace(topic="/devices/wb-adc/controls/A1", payload=b"12.5", retain=False),
    )
    svc._publish_due_messages()
    assert svc.platform_client.published == []
    assert caplog.messages == [
        'd2p state published mode=1 module_count=4 module_ids=["WB-MSWv4","wb-adc","wb-gpio","wb-modbus-0-0"]'
    ]

    svc._on_local_message(
        None,
        None,
        SimpleNamespace(topic="/devices/wb-adc/controls/A1", payload=b"12.6", retain=False),
    )
    svc._publish_due_messages()
    delta = platform_payloads(svc)[0]
    assert delta["params"]["mode"] == 0
    assert [module["id"] for module in delta["params"]["modules"]] == ["wb-adc"]


def test_state_diagnostics_are_off_by_default(monkeypatch, caplog):
    monkeypatch.delenv(service_module.STATE_DIAGNOSTICS_ENV, raising=False)
    svc = service()
    seed_relay(svc)

    with caplog.at_level("INFO", logger="wb-umec-mqtt-v3-agent"):
        svc._publish_state(mode=1)

    assert not any(message.startswith("state diagnostic ") for message in caplog.messages)


def test_state_diagnostics_trace_wire_drop_without_values_or_connection_data(monkeypatch, caplog):
    monkeypatch.setenv(service_module.STATE_DIAGNOSTICS_ENV, "1")
    svc = service(inventory_interval_sec=300, state_interval_sec=300)
    for topic, payload in (
        ("/devices/wb-adc/controls/A1", b"12.5"),
        ("/devices/wb-gpio/controls/V_in", b"24.1"),
    ):
        svc._on_local_message(None, None, SimpleNamespace(topic=topic, payload=payload, retain=True))
    apply_wb_fixture(svc, "physical_offline_retained.json")
    svc._publish_due_messages()
    svc.platform_client.published.clear()
    caplog.clear()

    svc._on_local_message(
        None,
        None,
        SimpleNamespace(topic="/devices/wb-adc/controls/A1", payload=b"12.6", retain=False),
    )
    with caplog.at_level("INFO", logger="wb-umec-mqtt-v3-agent"):
        svc._publish_due_messages()

    diagnostic_message = next(message for message in caplog.messages if message.startswith("state diagnostic "))
    diagnostic = json.loads(diagnostic_message.removeprefix("state diagnostic "))
    assert diagnostic == {
        "scheduling_reasons": ["state_dirty"],
        "state_mode": 0,
        "discovered_module_count": 4,
        "discovered_module_ids": ["WB-MSWv4", "wb-adc", "wb-gpio", "wb-modbus-0-0"],
        "published_module_count": 4,
        "published_module_ids": ["WB-MSWv4", "wb-adc", "wb-gpio", "wb-modbus-0-0"],
        "serialized_module_count": 1,
        "serialized_module_ids": ["wb-adc"],
        "module_online_count": 2,
        "module_error_count": 2,
        "delta_tracker_decision": "emit_changed_only",
        "cursor_decision": "commit_after_publish",
    }
    assert all(
        forbidden not in diagnostic_message
        for forbidden in (
            "12.6",
            "24.1",
            "sensor_disconnected",
            "/devices/",
            "tenant-a",
            "iot.umec.space",
            "wb-aw4otjo3-v3",
            "password",
            "token",
        )
    )


def test_local_change_during_snapshot_publish_remains_pending_as_delta(monkeypatch):
    svc = service(inventory_interval_sec=300, state_interval_sec=300)
    svc._on_local_message(
        None,
        None,
        SimpleNamespace(topic="/devices/wb-adc/controls/A1", payload=b"12.5", retain=True),
    )
    apply_wb_fixture(svc, "physical_offline_retained.json")
    publish_d2p = svc._publish_d2p
    injected = False

    def publish_with_concurrent_change(message, *, kind):
        nonlocal injected
        if kind == "state" and not injected:
            injected = True
            svc._on_local_message(
                None,
                None,
                SimpleNamespace(topic="/devices/wb-adc/controls/A1", payload=b"12.6", retain=False),
            )
        return publish_d2p(message, kind=kind)

    monkeypatch.setattr(svc, "_publish_d2p", publish_with_concurrent_change)
    svc._publish_due_messages()

    snapshot = platform_payloads(svc)[1]
    assert snapshot["params"]["mode"] == 1
    assert svc.state.full_state_dirty is False
    assert svc.state.state_dirty is True

    svc.platform_client.published.clear()
    svc._publish_due_messages()
    (delta,) = platform_payloads(svc)
    assert delta["params"]["mode"] == 0
    assert delta["params"]["modules"] == [
        {"id": "wb-adc", "sensors": [{"code": "a1", "number": 12.6}]}
    ]
    assert svc.state.state_dirty is False


def test_error_only_module_delta_and_reconnect_snapshot_bypass_suppression():
    svc = service(inventory_interval_sec=300, state_interval_sec=300)
    apply_wb_fixture(svc, "physical_offline_retained.json")
    svc._publish_due_messages()
    svc.platform_client.published.clear()

    svc._on_local_message(
        None,
        None,
        SimpleNamespace(topic="/devices/wb-modbus-0-0/meta/error", payload=b"", retain=True),
    )
    svc._publish_due_messages()
    delta = platform_payloads(svc)[-1]
    assert delta["params"]["mode"] == 0
    assert delta["params"]["modules"] == [
        {
            "id": "wb-modbus-0-0",
            "online": 1,
            "errors": [{"code": "device_failure", "state": 0}],
        }
    ]

    svc.platform_client.published.clear()
    svc._on_platform_disconnect(svc.platform_client, None, {}, 1, None)
    svc._on_platform_connect(svc.platform_client, None, {}, 0, None)
    state = platform_payloads(svc)[-1]
    assert state["params"]["mode"] == 1
    assert {module["id"]: module["online"] for module in state["params"]["modules"]} == {
        "WB-MSWv4": 0,
        "wb-modbus-0-0": 1,
    }


def test_periodic_inventory_refresh_forces_full_state_with_unchanged_values():
    svc = service(inventory_interval_sec=300, state_interval_sec=300)
    apply_wb_fixture(svc, "physical_startup.json")
    svc._publish_due_messages()
    svc.platform_client.published.clear()
    svc.state.last_inventory_ts = 0

    svc._publish_due_messages()

    assert platform_methods(svc) == ["inventory", "state"]
    state = platform_payloads(svc)[1]
    assert state["params"]["mode"] == 1
    assert {module["id"] for module in state["params"]["modules"]} == {"WB-MSWv4", "wb-modbus-0-0"}
    assert all(module.get("sensors") for module in state["params"]["modules"])


def test_module_policy_change_forces_full_state_even_when_values_are_unchanged():
    svc = service(inventory_interval_sec=300, state_interval_sec=300)
    apply_wb_fixture(svc, "physical_startup.json")
    svc._publish_due_messages()
    svc.platform_client.published.clear()

    updated = replace(
        svc.config,
        module_policy=ModulePolicy(overrides={"WB-MSWv4": False}),
    )
    svc._config_updated(updated)
    svc._publish_due_messages()

    inventory, state = platform_payloads(svc)
    assert [module["id"] for module in inventory["params"]["modules"]] == ["wb-modbus-0-0"]
    assert state["params"]["mode"] == 1
    assert state["params"]["modules"] == [
        {
            "id": "wb-modbus-0-0",
            "online": 1,
            "sensors": [{"code": "voltage", "number": 231.5}],
            "errors": [],
        }
    ]


def test_control_policy_change_resets_trackers_and_forces_selected_only_inventory_and_full_state():
    svc = service(inventory_interval_sec=300, state_interval_sec=300)
    seed_relay(svc)
    svc._publish_due_messages()
    assert svc.tracker.sent_values
    svc.platform_client.published.clear()

    updated = replace(
        svc.config,
        control_policy=ControlPolicy(devices={"dev-a": {"Relay": ControlPolicyEntry(selected=False)}}),
    )
    svc._config_updated(updated)
    assert svc.tracker.sent_values == {}
    svc._publish_due_messages()

    inventory, state = platform_payloads(svc)
    dev_a_code = next(item["modelCode"] for item in inventory["params"]["modules"] if item["id"] == "dev-a")
    models = {item["modelCode"]: item["definition"] for item in inventory["params"]["models"]}
    assert models[dev_a_code]["parametersSchema"] == {}
    assert state["params"]["mode"] == 1
    modules = {item["id"]: item for item in state["params"]["modules"]}
    assert "parameters" not in modules["dev-a"]
    assert modules["dev-b"]["parameters"] == [{"code": "relay", "str": "0"}]


def test_control_heartbeat_is_scheduled_before_general_state_interval():
    svc = service(inventory_interval_sec=300, state_interval_sec=300)
    seed_relay(svc)
    svc._publish_due_messages()
    svc.platform_client.published.clear()
    now = time.time()
    svc.state.last_inventory_ts = now
    svc.state.last_state_attempt_ts = now
    svc.state.state_dirty = False
    svc.state.full_state_dirty = False
    svc.tracker.sent_at = {key: now - 61 for key in svc.tracker.sent_at}

    svc._publish_due_messages()

    assert platform_methods(svc) == ["state"]
    state = platform_payloads(svc)[0]
    assert state["params"]["mode"] == 0
    assert {module["id"] for module in state["params"]["modules"]} == {"dev-a", "dev-b"}
    assert all(module["parameters"] == [{"code": "relay", "str": "0"}] for module in state["params"]["modules"])


def test_no_conn_platform_publish_is_transient_and_does_not_advance_cursors():
    svc = service()
    seed_relay(svc)
    svc.platform_client = FakeClient(rc=4)
    before_tracker = svc.tracker.clone()

    assert svc._publish_state(mode=1) is False

    assert svc.state.platform_connected is False
    assert svc.state.platform_status == "connecting"
    assert "MQTT not connected rc=4" in svc.state.last_error
    assert svc.state.last_state_ts == 0
    assert svc.tracker == before_tracker


def test_duplicate_successful_platform_connect_does_not_resync_or_reset_cursors():
    svc = service(inventory_interval_sec=300, state_interval_sec=30)
    seed_relay(svc)
    svc.state.platform_connected = False
    svc.state.platform_status = "connecting"

    svc._on_platform_connect(svc.platform_client, None, {}, 0, None)
    assert platform_methods(svc) == ["inventory", "state"]
    assert platform_payloads(svc)[1]["params"]["mode"] == 1
    assert svc.platform_client.subscriptions == [("tenant-a/wb-aw4otjo3-v3/p2d", 1)]
    before_tracker = svc.tracker.clone()

    svc._on_platform_connect(svc.platform_client, None, {}, 0, None)
    svc._publish_due_messages()

    assert len(svc.platform_client.published) == 2
    assert platform_methods(svc) == ["inventory", "state"]
    assert svc.tracker == before_tracker
    assert svc.state.inventory_dirty is False
    assert svc.state.state_dirty is False


def test_provisioned_identity_auth_rejection_resets_local_identity():
    svc = service(inventory_interval_sec=300, state_interval_sec=30)
    svc.config = replace(svc.config, platform=replace(svc.config.platform, provisioned=True))
    cleanup_threads = []
    resets = []
    svc.device_lifecycle.discard_revoked_identity = lambda: resets.append("discard") or {"state": "unconfigured"}
    svc._start_provisioned_identity_cleanup_thread = lambda rc: cleanup_threads.append(rc) or svc._run_provisioned_identity_cleanup(rc)

    svc._on_platform_connect(svc.platform_client, None, {}, 5, None)

    assert cleanup_threads == [5]
    assert resets == ["discard"]
    assert svc.state.platform_connected is False
    assert svc.state.platform_status == "disconnected"
    assert svc.state.local_identity_cleanup_scheduled is False
    assert "provisioned platform identity rejected rc=5" in svc.state.last_error


def test_unprovisioned_auth_rejection_keeps_local_identity():
    svc = service(inventory_interval_sec=300, state_interval_sec=30)
    cleanup_threads = []
    svc._start_provisioned_identity_cleanup_thread = lambda rc: cleanup_threads.append(rc)

    svc._on_platform_connect(svc.platform_client, None, {}, 5, None)

    assert cleanup_threads == []
    assert "platform MQTT connect failed rc=5" in svc.state.last_error


def test_unconfigured_service_never_starts_platform_reconnect_loop():
    svc = service()
    svc.state.platform_connected = False
    svc.state.platform_status = "disconnected"

    svc._connect_clients()

    assert hasattr(svc.local_client, "connect_args")
    assert not hasattr(svc.platform_client, "connect_args")
    assert svc.state.platform_status == "disconnected"


def test_identity_cleanup_replaces_client_without_reconnecting_unconfigured_profile():
    svc = service()
    svc._running = True
    svc.config = replace(
        svc.config,
        platform=replace(
            svc.config.platform,
            provisioned=True,
            username="assigned-principal",
            password="assigned-secret",
            assigned_d2p_topic="tenant-a/device/d2p",
            assigned_p2d_topic="tenant-a/device/p2d",
        ),
    )
    svc._platform_loop_started = True
    svc.platform_client.looping = True
    old_client = svc.platform_client
    created = FakeClient()
    svc._create_platform_client = lambda _config: created
    svc._configure_platform_client = lambda _client, _config=None: None
    unconfigured = replace(
        svc.config,
        platform=replace(
            svc.config.platform,
            provisioned=False,
            username=None,
            password=None,
            client_cert_file=None,
            client_key_file=None,
            assigned_d2p_topic=None,
            assigned_p2d_topic=None,
        ),
    )

    svc._config_updated(unconfigured)

    assert old_client.disconnected is True
    assert old_client.looping is False
    assert not hasattr(created, "looping")
    assert not hasattr(created, "connect_args")
    assert svc.state.platform_status == "disconnected"


def test_failed_connack_then_success_resyncs_once_without_cursor_regression():
    svc = service(inventory_interval_sec=300, state_interval_sec=30)
    seed_relay(svc)
    svc.state.platform_connected = False
    svc.state.platform_status = "connecting"
    before_tracker = svc.tracker.clone()

    svc._on_platform_connect(svc.platform_client, None, {}, 5, None)

    assert svc.platform_client.published == []
    assert svc.platform_client.subscriptions == []
    assert svc.state.platform_connected is False
    assert svc.state.platform_status == "disconnected"
    assert "platform MQTT connect failed rc=5" in svc.state.last_error
    assert svc.tracker == before_tracker

    svc._on_platform_connect(svc.platform_client, None, {}, 0, None)

    assert platform_methods(svc) == ["inventory", "state"]
    assert platform_payloads(svc)[1]["params"]["mode"] == 1
    assert svc.platform_client.subscriptions == [("tenant-a/wb-aw4otjo3-v3/p2d", 1)]


def test_transient_no_conn_then_success_resyncs_once_without_cursor_regression():
    svc = service(inventory_interval_sec=300, state_interval_sec=30)
    seed_relay(svc)
    before_tracker = svc.tracker.clone()
    svc.platform_client = FakeClient(rc=4)

    assert svc._publish_state(mode=1) is False

    assert len(svc.platform_client.published) == 1
    assert svc.state.platform_connected is False
    assert svc.state.platform_status == "connecting"
    assert "MQTT not connected rc=4" in svc.state.last_error
    assert svc.state.last_state_ts == 0
    assert svc.tracker == before_tracker

    svc.platform_client = FakeClient()
    svc._on_platform_connect(svc.platform_client, None, {}, 0, None)

    assert platform_methods(svc) == ["inventory", "state"]
    assert platform_payloads(svc)[1]["params"]["mode"] == 1
    assert svc.platform_client.subscriptions == [("tenant-a/wb-aw4otjo3-v3/p2d", 1)]


def test_true_platform_disconnect_reconnect_resyncs_once_per_edge():
    svc = service(inventory_interval_sec=300, state_interval_sec=30)
    seed_relay(svc)
    svc.state.platform_connected = False
    svc.state.platform_status = "connecting"

    svc._on_platform_connect(svc.platform_client, None, {}, 0, None)
    assert platform_methods(svc) == ["inventory", "state"]
    assert platform_payloads(svc)[1]["params"]["mode"] == 1
    before_disconnect_tracker = svc.tracker.clone()

    svc._on_platform_disconnect(svc.platform_client, None, {}, 1, None)
    assert svc.state.platform_connected is False
    assert svc.state.platform_status == "disconnected"
    assert "platform MQTT disconnected rc=1" in svc.state.last_error
    assert svc.tracker == before_disconnect_tracker

    svc._on_platform_connect(svc.platform_client, None, {}, 0, None)
    assert platform_methods(svc) == ["inventory", "state", "inventory", "state"]
    assert [item["params"]["mode"] for item in platform_payloads(svc) if item["method"] == "state"] == [1, 1]
    assert len(svc.platform_client.subscriptions) == 2


def test_local_not_ready_and_platform_not_ready_are_reported_separately():
    svc = service()
    seed_relay(svc)
    svc.state.local_connected = False
    svc.state.local_status = "disconnected"
    svc._publish_state(mode=1)
    state = json.loads(svc.platform_client.published[-1][1])
    assert state["params"]["device"]["online"] == 0
    assert svc.runtime_status()["localMqttStatus"] == "disconnected"
    assert svc.runtime_status()["platformMqttStatus"] == "connected"

    svc.platform_client.published.clear()
    svc.state.local_connected = True
    svc.state.local_status = "connected"
    svc.state.platform_connected = False
    svc.state.platform_status = "connecting"
    svc.state.state_dirty = True
    svc._publish_due_messages()
    assert svc.platform_client.published == []
    assert svc.state.state_dirty is True
    assert svc.runtime_status()["localMqttStatus"] == "connected"
    assert svc.runtime_status()["platformMqttStatus"] == "connecting"


def test_non_success_platform_publish_rc_remains_explicit_error():
    svc = service()
    svc.platform_client = FakeClient(rc=5)

    try:
        svc._publish_inventory()
    except CommandError as exc:
        assert exc.code == -32050
        assert "d2p inventory publish failed rc=5" == exc.message
    else:
        raise AssertionError("publish failure did not raise")


def test_webui_health_and_status_remain_available_while_platform_connecting(tmp_path):
    socket_path = _socket_path(tmp_path)
    svc = UmecAgentService(
        config(web=WebUiConfig(enabled=True, socket_path=str(socket_path))),
        config_path=tmp_path / "config.json",
        secret_path=tmp_path / "secret.json",
    )
    svc.local_client = FakeClient()
    svc.platform_client = FakeClient()
    svc._connect_clients()
    svc.http_server.start()
    svc.http_server.trusted_peer_uid = os.getuid()
    try:
        status, payload = _http_json(svc.http_server, "/healthz", role=None)
        assert status == 200
        assert payload["protocol"] == "v3"

        status, payload = _http_json(svc.http_server, "/status")
        assert status == 200
        assert payload["platformMqttConnected"] is False
        assert payload["platformMqttStatus"] == "disconnected"
        assert "token" not in json.dumps(payload).lower()
    finally:
        svc.http_server.stop()


def test_service_starts_and_stops_http_thread_with_existing_lifecycle(tmp_path):
    socket_path = _socket_path(tmp_path)
    svc = UmecAgentService(
        config(web=WebUiConfig(enabled=True, socket_path=str(socket_path))),
        config_path=tmp_path / "config.json",
        secret_path=tmp_path / "secret.json",
    )
    svc.local_client = FakeClient()
    svc.platform_client = FakeClient()

    thread = threading.Thread(target=svc.run, name="agent-test")
    thread.start()
    try:
        deadline = time.time() + 3
        while not socket_path.exists() and time.time() < deadline:
            time.sleep(0.01)
        assert socket_path.exists()
    finally:
        svc.stop()
        thread.join(5)

    assert not thread.is_alive()
    assert not any(item.name == "wb-umec-mqtt-v3-homeui" and item.is_alive() for item in threading.enumerate())


def test_local_echo_produces_state_delta_application_evidence():
    svc = service()
    seed_relay(svc)
    svc._publish_state(mode=1)
    svc.platform_client.published.clear()

    svc._on_local_message(None, None, SimpleNamespace(topic="/devices/dev-a/controls/Relay", payload=b"1", retain=False))
    svc._publish_due_messages()

    state = json.loads(svc.platform_client.published[-1][1])
    module = next(module for module in state["params"]["modules"] if module["id"] == "dev-a")
    assert module["parameters"] == [{"code": "relay", "str": "1"}]


def test_local_connectivity_marks_root_state_dirty_and_controls_child_online():
    svc = service()
    seed_relay(svc)

    svc._on_local_disconnect(None, None, {}, 0, None)
    assert svc.state.state_dirty is True
    svc._publish_state(mode=1)
    offline = json.loads(svc.platform_client.published[-1][1])
    assert offline["params"]["device"]["online"] == 0
    assert all(module["online"] == 0 for module in offline["params"]["modules"])

    svc.platform_client.published.clear()
    svc._on_local_connect(svc.local_client, None, {}, 0, None)
    svc._publish_state(mode=1)
    online = json.loads(svc.platform_client.published[-1][1])
    assert online["params"]["device"]["online"] == 1
    assert any(module["online"] == 1 for module in online["params"]["modules"])


def test_failed_state_publish_does_not_commit_tracker_and_retry_contains_delta():
    svc = service()
    seed_relay(svc)
    svc._publish_state(mode=1)
    svc.platform_client = FakeClient(rc=5)
    svc._on_local_message(None, None, SimpleNamespace(topic="/devices/dev-a/controls/Relay", payload=b"1", retain=False))

    try:
        svc._publish_state(mode=0)
    except Exception:
        pass
    else:
        raise AssertionError("publish failure did not raise")

    svc.platform_client = FakeClient()
    svc._publish_state(mode=0)
    state = json.loads(svc.platform_client.published[-1][1])
    module = next(module for module in state["params"]["modules"] if module["id"] == "dev-a")
    assert module["parameters"] == [{"code": "relay", "str": "1"}]


def _http_json(server, path, *, method="GET", role="admin", body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else b""
    headers = [
        f"{method} {path} HTTP/1.1",
        "Host: extension.local",
        "X-Homeui-Extension-Id: umec-mqtt-v3",
        "X-Homeui-Extension-Contract: 1",
        f"Content-Length: {len(data)}",
    ]
    if role is not None:
        headers.append(f"X-Homeui-User-Role: {role}")
    if body is not None:
        headers.append("Content-Type: application/json")
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock.settimeout(3)
    sock.connect(str(server.socket_path))
    sock.sendall(("\r\n".join(headers) + "\r\n\r\n").encode("ascii") + data)
    raw = b""
    while True:
        chunk = sock.recv(65536)
        if not chunk:
            break
        raw += chunk
    sock.close()
    head, payload = raw.split(b"\r\n\r\n", 1)
    return int(head.split(b" ", 2)[1]), json.loads(payload.decode("utf-8"))


def test_homeui_save_updates_platform_and_ignores_internal_settings(tmp_path):
    socket_path = _socket_path(tmp_path)
    active = config(
        web=WebUiConfig(enabled=True, socket_path=str(socket_path)),
        inventory_interval_sec=300,
        state_interval_sec=30,
    )
    svc = UmecAgentService(
        active,
        config_path=tmp_path / "config.json",
        secret_path=tmp_path / "secret.json",
    )
    svc.local_client = FakeClient()
    svc.platform_client = FakeClient()
    svc.http_server.start()
    svc.http_server.trusted_peer_uid = os.getuid()
    try:
        status, payload = _http_json(
            svc.http_server,
            "/config",
            method="PUT",
            body={
                "config": {
                    "platform": {
                        "host": "new.iot.umec.space",
                        "tenant": "tenant-b",
                        "device_id": "wb-new",
                    },
                    "inventory_interval_sec": 60,
                    "state_interval_sec": 10,
                },
            },
        )
        assert status == 200
        assert payload["restartRequired"] is True
        assert payload["config"]["platform"]["tenant"] == "tenant-b"

        assert _http_json(svc.http_server, "/config", role="operator")[0] == 200

        assert svc.config.platform.tenant == "tenant-b"
        assert svc.config.platform.device_id == "wb-new"
        assert svc.config.inventory_interval_sec == 300
        assert svc.config.state_interval_sec == 30
        svc.state.local_connected = True
        svc.state.local_status = "connected"
        svc.state.platform_connected = False
        svc.state.platform_status = "connecting"
        assert svc.platform_client is not svc.local_client
        assert svc.platform_client._client_id == b"wb-new"

        from umec_agent.config import load_config

        reloaded = load_config(tmp_path / "config.json", tmp_path / "secret.json")
        assert reloaded.platform.tenant == "tenant-b"
        assert reloaded.platform.device_id == "wb-new"
        assert reloaded.inventory_interval_sec == 300
        assert reloaded.state_interval_sec == 30
        _public, secret = __import__("umec_agent.config_pair_store", fromlist=["load_config_pair"]).load_config_pair(
            tmp_path / "config.json", tmp_path / "secret.json"
        )
        assert "web" not in secret
    finally:
        svc.http_server.stop()


def _socket_path(tmp_path):
    return Path("/run/user") / str(os.getuid()) / f"wb-umec-service-test-{os.getpid()}-{tmp_path.name}" / "homeui.sock"
