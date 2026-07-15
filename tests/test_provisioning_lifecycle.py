from types import SimpleNamespace

from umec_agent.provisioning import ProvisioningCoordinator
from umec_agent.provisioning_client import DeviceAuthorization, ProvisioningHttpError
from umec_agent.provisioning_contracts import Discovery, ExchangeIdentity, OidcMetadata
from umec_agent.provisioning_store import ProvisioningStore


class Client:
    def __init__(self): self.polls = 0; self.exchanges = []
    def discover(self, origin):
        return Discovery(origin, origin+"/realm", origin+"/activate", origin+"/api/v1/device-provisioning", "iot.example", 8883), OidcMetadata(origin+"/device", origin+"/token")
    def authorize(self, _metadata): return DeviceAuthorization("device-secret", "ABCD", "https://iot.example/activate?user_code=ABCD", 60, 1)
    def poll(self, _metadata, _code):
        self.polls += 1
        if self.polls == 1: raise ProvisioningHttpError("slow_down")
        return "memory-token"
    def exchange(self, _discovery, token, csr, key):
        self.exchanges.append((token, csr, key))
        if len(self.exchanges) == 1: raise ProvisioningHttpError("network", ambiguous=True)
        return ExchangeIdentity("dev","iot.example",8883,"client","tenant","tenant/dev/d2p","tenant/dev/p2d",
            "-----BEGIN CERTIFICATE-----\nQQ==\n-----END CERTIFICATE-----\n", "-----BEGIN CERTIFICATE-----\nQg==\n-----END CERTIFICATE-----\n","1",60,"2030-01-01T00:00:00Z")


def test_slow_down_and_ambiguous_exchange_reuse_csr_and_idempotency(tmp_path):
    client, sleeps = Client(), []
    coordinator = ProvisioningCoordinator(ProvisioningStore(tmp_path), client, clock=lambda: 0, sleeper=sleeps.append)
    coordinator._run("https://iot.example")
    assert sleeps == [1, 6, 1]
    assert len(client.exchanges) == 2
    assert client.exchanges[0][1:] == client.exchanges[1][1:]
    assert coordinator.public_status()["state"] == "mqtt_connecting"
    assert not (tmp_path / "pending.json").exists()
    assert "memory-token" not in "".join(p.read_text(errors="ignore") for p in tmp_path.rglob("*") if p.is_file())


def test_denied_is_terminal_and_clears_pending(tmp_path):
    client = Client()
    client.poll = lambda *_: (_ for _ in ()).throw(ProvisioningHttpError("access_denied"))
    coordinator = ProvisioningCoordinator(ProvisioningStore(tmp_path), client, clock=lambda: 0, sleeper=lambda _: None)
    coordinator._run("https://iot.example")
    assert coordinator.public_status()["errorCode"] == "access_denied"
    assert not (tmp_path / "pending.json").exists()
