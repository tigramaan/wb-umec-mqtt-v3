import json
from dataclasses import asdict

from umec_agent.config import AgentConfig, LocalMqttConfig, PlatformMqttConfig
from umec_agent.config_pair_store import load_config_pair
from umec_agent.device_lifecycle import DeviceLifecycle
from umec_agent.provisioning_contracts import ExchangeIdentity
from umec_agent.provisioning_store import ProvisioningStore


UNCONFIGURED_STATUS = {
    "state": "unconfigured",
    "errorCode": None,
    "userCode": None,
    "verificationUriComplete": None,
    "activationUrl": None,
    "expiresAt": None,
}


class ProvisioningFlow:
    def __init__(self):
        self.calls = []
        self.status = dict(UNCONFIGURED_STATUS)

    def public_status(self):
        return dict(self.status)

    def start(self, origin):
        self.calls.append(("start", origin))
        return {"state": "discovering"}

    def reset(self):
        self.calls.append(("reset", None))
        self.status = dict(UNCONFIGURED_STATUS)
        return dict(self.status)

    def mark_connected(self):
        self.calls.append(("mark_connected", None))


class SelfRevocation:
    def __init__(self):
        self.calls = []

    def disconnect(self, cleanup):
        self.calls.append("disconnect")
        return cleanup()

    def discard_revoked_identity(self, cleanup):
        self.calls.append("discard")
        return cleanup()


def config(*, provisioned=False, root=None):
    cert = str(root / "active" / "certificate.pem") if root else None
    key = str(root / "active" / "private-key.pem") if root else None
    return AgentConfig(
        local_mqtt=LocalMqttConfig(),
        platform=PlatformMqttConfig(
            host="old.iot.example",
            tenant="old-tenant",
            device_id="old-device",
            username="platform-user",
            password="platform-secret",
            tls=provisioned,
            ca_file="/old/ca.pem" if provisioned else None,
            client_cert_file=cert,
            client_key_file=key,
            client_key_password="key-secret" if provisioned else None,
            assigned_d2p_topic="old/device/d2p" if provisioned else None,
            assigned_p2d_topic="old/device/p2d" if provisioned else None,
            provisioned=provisioned,
        ),
    )


def identity():
    return ExchangeIdentity(
        "new-device",
        "iot.example",
        8883,
        "new-client",
        "new-tenant",
        "new-tenant/new-device/d2p",
        "new-tenant/new-device/p2d",
        "-----BEGIN CERTIFICATE-----\nQQ==\n-----END CERTIFICATE-----\n",
        "-----BEGIN CERTIFICATE-----\nQg==\n-----END CERTIFICATE-----\n",
        "serial-1",
        3600,
        "2030-01-01T00:00:00Z",
        principal="new-tenant__new-device",
        username="new-tenant__new-device",
        password="generated-secret",
    )


def lifecycle(tmp_path, flow, current, *, updated=None, stopped=None, connected=False, self_revocation=None):
    use_case = DeviceLifecycle(
        provisioning=flow,
        store=ProvisioningStore(tmp_path / "provisioning"),
        self_revocation=self_revocation or SelfRevocation(),
        config_provider=lambda: current[0],
        config_path=tmp_path / "config.json",
        secret_path=tmp_path / "secret.json",
        status_provider=lambda: {"platformMqttConnected": connected},
        config_updated=(updated or (lambda value: current.__setitem__(0, value))),
        restart_requested=(stopped or (lambda: None)),
    )
    return use_case


def test_start_delegates_and_preserves_response(tmp_path):
    flow = ProvisioningFlow()
    use_case = lifecycle(tmp_path, flow, [config()])

    assert use_case.start("https://iot.example") == {"state": "discovering"}
    assert flow.calls == [("start", "https://iot.example")]


def test_installed_identity_persists_profile_and_requests_restart(tmp_path):
    flow = ProvisioningFlow()
    current = [config()]
    stopped = []
    use_case = lifecycle(tmp_path, flow, current, stopped=lambda: stopped.append(True))
    active = use_case.store.active
    active.mkdir(parents=True)
    (active / "connection.json").write_text(json.dumps(asdict(identity())), encoding="utf-8")
    (active / "certificate.pem").write_text(identity().certificate_pem, encoding="ascii")
    (active / "private-key.pem").write_text("private-key", encoding="ascii")

    use_case.activate_installed_identity()

    public, secret = load_config_pair(tmp_path / "config.json", tmp_path / "secret.json")
    assert public["platform"] == {
        "host": "iot.example",
        "port": 8883,
        "tenant": "new-tenant",
        "device_id": "new-device",
        "tls": True,
        "ca_file": None,
        "insecure_tls": False,
        "transport": "tcp",
        "websocket_path": "/mqtt",
        "protocol_version": "3.1.1",
        "client_cert_file": str(active / "certificate.pem"),
        "client_key_file": str(active / "private-key.pem"),
        "assigned_d2p_topic": "new-tenant/new-device/d2p",
        "assigned_p2d_topic": "new-tenant/new-device/p2d",
        "provisioned": True,
    }
    assert secret["platform"]["username"] == "new-tenant__new-device"
    assert secret["platform"]["password"] == "generated-secret"
    assert stopped == [True]


def test_reset_cleans_profile_credentials_and_notifies_runtime(tmp_path):
    flow = ProvisioningFlow()
    current = [config(provisioned=True, root=tmp_path / "provisioning")]
    updated = []

    def on_updated(value):
        current[0] = value
        updated.append(value)

    use_case = lifecycle(tmp_path, flow, current, updated=on_updated)

    assert use_case.reset() == UNCONFIGURED_STATUS
    assert use_case.self_revocation.calls == ["disconnect"]
    assert flow.calls == [("reset", None)]
    assert len(updated) == 1
    assert updated[0].platform.provisioned is False
    assert updated[0].platform.assigned_d2p_topic is None
    assert updated[0].platform.assigned_p2d_topic is None
    assert updated[0].platform.ca_file is None
    assert updated[0].platform.client_cert_file is None
    assert updated[0].platform.client_key_file is None
    assert updated[0].platform.username is None
    assert updated[0].platform.password is None
    assert updated[0].platform.client_key_password is None

    public, secret = load_config_pair(tmp_path / "config.json", tmp_path / "secret.json")
    assert public["platform"]["provisioned"] is False
    assert secret["platform"]["username"] is None
    assert secret["platform"]["password"] is None


def test_reset_preserves_server_device_id_for_owner_scoped_reenrollment(tmp_path):
    flow = ProvisioningFlow()
    root = tmp_path / "provisioning"
    current = [config(provisioned=True, root=root)]
    active = root / "active"
    active.mkdir(parents=True)
    (active / "connection.json").write_text(
        json.dumps({"device_id": "dev-stable-1"}),
        encoding="utf-8",
    )
    use_case = lifecycle(tmp_path, flow, current)

    use_case.reset()

    assert use_case.store.reenrollment_device_id() == "dev-stable-1"


def test_status_derives_connected_manual_profile(tmp_path):
    use_case = lifecycle(tmp_path, ProvisioningFlow(), [config()], connected=True)

    assert use_case.public_status() == {
        "state": "connected_manual_or_imported",
        "errorCode": None,
        "userCode": None,
        "verificationUriComplete": None,
        "activationUrl": None,
        "expiresAt": None,
    }
