import json
import threading

from umec_agent.provisioning import ProvisioningCoordinator
from umec_agent.provisioning_client import BrowserSession, DeviceAuthorization, ProvisioningHttpError
from umec_agent.provisioning_contracts import Discovery, ExchangeIdentity, OidcMetadata
from umec_agent.provisioning_store import ProvisioningStore


HARDWARE_IDENTITY = {
    "schema": "umec.hardware-identity",
    "version": 1,
    "product": "wirenboard",
    "model": "wb8",
    "hardwareId": "AW4OTJO3",
}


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
        return BrowserSession("12345678-1234-4123-8123-123456789abc", "a" * 43, "b" * 43, 300)

    def exchange(self, _discovery, token, csr, key, browser_session_id=None, browser_session_proof=None,
                 *, hardware_identity, device_id=None):
        self.exchanges.append(
            (token, csr, key, browser_session_id, browser_session_proof, device_id, hardware_identity)
        )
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
        hardware_identity_provider=lambda: HARDWARE_IDENTITY,
    )
    run_current(coordinator, "https://iot.example")
    assert sleeps == [1, 6, 1]
    assert len(client.exchanges) == 2
    assert client.exchanges[0][1:] == client.exchanges[1][1:]
    assert client.exchanges[0][3] == "12345678-1234-4123-8123-123456789abc"
    assert client.exchanges[0][4] == "b" * 43
    assert client.exchanges[0][5] is None
    assert client.exchanges[0][6] == HARDWARE_IDENTITY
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
        hardware_identity_provider=lambda: HARDWARE_IDENTITY,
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
        hardware_identity_provider=lambda: HARDWARE_IDENTITY,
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


def test_reset_serializes_with_identity_install_and_wins_final_state(tmp_path):
    install_entered = threading.Event()
    release_install = threading.Event()
    reset_finished = threading.Event()

    class BlockingStore(ProvisioningStore):
        def install(self, identity, key_pem, platform_origin):
            install_entered.set()
            assert release_install.wait(2)
            super().install(identity, key_pem, platform_origin)

    store = BlockingStore(tmp_path)
    coordinator = ProvisioningCoordinator(
        store,
        Client(),
        clock=lambda: 0,
        sleeper=lambda _: None,
        hardware_identity_provider=lambda: HARDWARE_IDENTITY,
    )
    coordinator.start("https://iot.example")
    assert install_entered.wait(2)

    def reset():
        coordinator.reset()
        reset_finished.set()

    reset_thread = threading.Thread(target=reset)
    reset_thread.start()
    assert not reset_finished.wait(0.1)
    release_install.set()
    reset_thread.join(2)

    assert reset_finished.is_set()
    assert coordinator.public_status()["state"] == "unconfigured"
    assert not store.active.exists()


def test_restart_discards_valid_pending_grant(tmp_path):
    pending_path = tmp_path / "pending.json"
    pending_path.write_text(
        json.dumps(
            {
                "origin": "https://iot.example",
                "device_code": "device-secret",
                "expires_at": 60,
                "interval": 5,
                "browser_session_id": "12345678-1234-4123-8123-123456789abc",
            }
        ),
        encoding="utf-8",
    )

    ProvisioningCoordinator(
        ProvisioningStore(tmp_path),
        Client(),
        clock=lambda: 10,
        hardware_identity_provider=lambda: HARDWARE_IDENTITY,
    )

    assert not pending_path.exists()


def test_inventory_ack_marks_only_mqtt_connecting_flow_connected(tmp_path):
    store = ProvisioningStore(tmp_path)
    key, _csr = store.prepare_key_and_csr()
    identity = ExchangeIdentity(
        "dev", "iot.example", 8883, "client", "tenant", "tenant/dev/d2p", "tenant/dev/p2d",
        "-----BEGIN CERTIFICATE-----\nQQ==\n-----END CERTIFICATE-----\n",
        "-----BEGIN CERTIFICATE-----\nQg==\n-----END CERTIFICATE-----\n",
        "1", 60, "2030-01-01T00:00:00Z",
    )
    store.install(identity, key, "https://iot.example")
    coordinator = ProvisioningCoordinator(
        store,
        Client(),
        hardware_identity_provider=lambda: HARDWARE_IDENTITY,
    )
    assert coordinator.public_status()["state"] == "mqtt_connecting"
    coordinator.status.state = "mqtt_connecting"
    coordinator.mark_connected()
    assert coordinator.public_status()["state"] == "connected"
    assert store.inventory_accepted() is True

    restarted = ProvisioningCoordinator(
        store,
        Client(),
        hardware_identity_provider=lambda: HARDWARE_IDENTITY,
    )
    assert restarted.public_status()["state"] == "connected"

    coordinator.status.state = "awaiting_user"
    coordinator.mark_connected()
    assert coordinator.public_status()["state"] == "awaiting_user"


def test_revoked_controller_reuses_stable_device_id_on_next_exchange(tmp_path):
    client = Client()
    store = ProvisioningStore(tmp_path)
    store._atomic_json(
        store.reenrollment_path,
        {"schema": "umec.device-reenrollment.v1", "deviceId": "dev-stable-1"},
        0o600,
    )
    coordinator = ProvisioningCoordinator(
        store,
        client,
        clock=lambda: 0,
        sleeper=lambda _: None,
        hardware_identity_provider=lambda: HARDWARE_IDENTITY,
    )

    run_current(coordinator, "https://iot.example")

    assert len(client.exchanges) == 2
    assert client.exchanges[0][5] == "dev-stable-1"
    assert client.exchanges[1][5] == "dev-stable-1"
