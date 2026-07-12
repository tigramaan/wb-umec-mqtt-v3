import json
from types import SimpleNamespace

from umec_agent.config import AgentConfig, LocalMqttConfig, PlatformMqttConfig
from umec_agent.service import UmecAgentService


class FakePublishInfo:
    def __init__(self, rc=0):
        self.rc = rc


class FakeClient:
    def __init__(self, rc=0):
        self.rc = rc
        self.published = []

    def publish(self, topic, payload=None, qos=0, retain=False):
        self.published.append((topic, payload, qos, retain))
        return FakePublishInfo(self.rc)


def config(**kwargs):
    return AgentConfig(
        local_mqtt=LocalMqttConfig(),
        platform=PlatformMqttConfig(
            host="iot.umec.space",
            tenant="tenant-a",
            device_id="wb-aw4otjo3-v3",
            tls=False,
        ),
        http_port=0,
        **kwargs,
    )


def service(**kwargs):
    svc = UmecAgentService(config(**kwargs))
    svc.local_client = FakeClient()
    svc.platform_client = FakeClient()
    return svc


def msg(payload):
    return SimpleNamespace(payload=json.dumps(payload).encode("utf-8"), topic="tenant-a/wb-aw4otjo3-v3/p2d")


def seed_relay(svc):
    svc.snapshot.update_topic("/devices/dev-a/controls/Relay/meta/readonly", "false")
    svc.snapshot.update_topic("/devices/dev-a/controls/Relay", "0")
    svc.snapshot.update_topic("/devices/dev-b/controls/Relay/meta/readonly", "false")
    svc.snapshot.update_topic("/devices/dev-b/controls/Relay", "0")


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


def test_pending_d2p_response_correlation_and_bounded_store():
    svc = service(max_pending_requests=2)
    svc._publish_d2p({"jsonrpc": "2.0", "id": 1, "method": "inventory", "params": {}}, kind="inventory")
    svc._publish_d2p({"jsonrpc": "2.0", "id": 2, "method": "state", "params": {}}, kind="state")
    svc._publish_d2p({"jsonrpc": "2.0", "id": 3, "method": "state", "params": {}}, kind="state")
    assert list(svc.state.pending_requests) == [2, 3]

    svc._on_platform_message(None, None, SimpleNamespace(payload=b'{"jsonrpc":"2.0","id":2,"result":{"accepted":1}}'))
    assert svc.state.last_platform_response == "matched:2"
    assert list(svc.state.pending_requests) == [3]

    svc._on_platform_message(None, None, SimpleNamespace(payload=b'{"jsonrpc":"2.0","id":99,"result":{"accepted":1}}'))
    assert svc.state.last_platform_response == "unmatched:99"
    assert "unmatched platform response" in svc.state.last_error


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
