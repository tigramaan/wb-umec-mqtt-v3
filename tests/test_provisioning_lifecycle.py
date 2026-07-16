import threading

from umec_agent.provisioning import ProvisioningCoordinator
from umec_agent.provisioning_client import BrowserSession, DeviceAuthorization, ProvisioningHttpError
from umec_agent.provisioning_contracts import Discovery, ExchangeIdentity, OidcMetadata
from umec_agent.provisioning_store import ProvisioningStore


class Client:
    def __init__(self):
        self.polls = 0
        self.exchanges = []

    def discover(self, origin):
        return (
            Discovery(
                origin,
                origin + "/realm",
                origin + "/activate",
                origin + "/api/v1/device-provisioning",
                "iot.example",
                8883,
            ),
            OidcMetadata(origin + "/device", origin + "/token"),
        )

    def authorize(self, _metadata):
        return DeviceAuthorization(
            "device-secret",
            "ABCD-EFGH",
            "https://iot.example/activate?user_code=ABCD-EFGH",
            60,
            1,
        )

    def poll(self, _metadata, _code):
        self.polls += 1
        if self.polls == 1:
            raise ProvisioningHttpError("slow_down")
        return "memory-token"

    def create_browser_session(self, _discovery, user_code):
        assert user_code == "ABCD-EFGH"
        return BrowserSession("12345678-1234-4123-8123-123456789abc", "a" * 43)

    def exchange(self, _discovery, token, csr, key, browser_session_id=None):
        self.exchanges.append((token, csr, key, browser_session_id))
        if len(self.exchanges) == 1:
            raise ProvisioningHttpError("network", ambiguous=True)
        return ExchangeIdentity(
            "dev",
            "iot.example",
            8883,
            "client",
            "tenant",
            "tenant/dev/d2p",
            "tenant/dev/p2d",
            "-----BEGIN CERTIFICATE-----\nQQ==\n-----END CERTIFICATE-----\n",
            "-----BEGIN CERTIFICATE-----\nQg==\n-----END CERTIFICATE-----\n",
            "1",
            60,
            "2030-01-01T00:00:00Z",
        )


def run_current(coordinator, origin):
    coordinator._operation_id = 1
    coordinator._run(origin, 1)


def test_slow_down_and_ambiguous_exchange_reuse_csr_and_idempotency(tmp_path):
    client, sleeps = Client(), []
    coordinator = ProvisioningCoordinator(
        ProvisioningStore(tmp_path),
        client,
        clock=lambda: 0,
        sleeper=sleeps.append,
    )
    run_current(coordinator, "https://iot.example")
    assert sleeps == [1, 6, 1]
    assert len(client.exchanges) == 2
    assert client.exchanges[0][1:] == client.exchanges[1][1:]
    assert client.exchanges[0][3] == "12345678-1234-4123-8123-123456789abc"
    assert coordinator.public_status()["state"] == "mqtt_connecting"
    assert not (tmp_path / "pending.json").exists()
    assert "memory-token" not in "".join(
        p.read_text(errors="ignore") for p in tmp_path.rglob("*") if p.is_file()
    )


def test_denied_is_terminal_and_clears_pending(tmp_path):
    client = Client()
    client.poll = lambda *_: (_ for _ in ()).throw(ProvisioningHttpError("access_denied"))
    coordinator = ProvisioningCoordinator(
        ProvisioningStore(tmp_path),
        client,
        clock=lambda: 0,
        sleeper=lambda _: None,
    )
    run_current(coordinator, "https://iot.example")
    assert coordinator.public_status()["errorCode"] == "access_denied"
    assert not (tmp_path / "pending.json").exists()


def test_reset_cancels_in_progress_device_flow(tmp_path):
    client = Client()
    entered_poll_wait = threading.Event()
    release_poll_wait = threading.Event()

    def sleeper(_interval):
        entered_poll_wait.set()
        release_poll_wait.wait(2)
        raise ProvisioningHttpError("authorization_pending")

    coordinator = ProvisioningCoordinator(
        ProvisioningStore(tmp_path),
        client,
        clock=lambda: 0,
        sleeper=sleeper,
    )
    status = coordinator.start("https://iot.example")
    assert status["state"] == "discovering"
    assert entered_poll_wait.wait(2)
    status = coordinator.public_status()
    assert status["state"] == "awaiting_user"
    assert status["activationUrl"] == "https://iot.example/activate?user_code=ABCD-EFGH#activation_handle=" + "a" * 43
    assert coordinator.reset()["state"] == "unconfigured"
    release_poll_wait.set()
    assert coordinator.public_status()["state"] == "unconfigured"
    assert not (tmp_path / "pending.json").exists()


def test_inventory_ack_marks_only_mqtt_connecting_flow_connected(tmp_path):
    coordinator = ProvisioningCoordinator(ProvisioningStore(tmp_path), Client())
    coordinator.status.state = "mqtt_connecting"
    coordinator.mark_connected()
    assert coordinator.public_status()["state"] == "connected"

    coordinator.status.state = "awaiting_user"
    coordinator.mark_connected()
    assert coordinator.public_status()["state"] == "awaiting_user"
