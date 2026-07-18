import json
import stat

from cryptography import x509

from umec_agent.provisioning_contracts import ExchangeIdentity
from umec_agent.provisioning_store import PendingDecommission, PendingGrant, ProvisioningStore


def identity():
    return ExchangeIdentity("dev","iot.example",8883,"client","tenant","tenant/dev/d2p","tenant/dev/p2d",
        "-----BEGIN CERTIFICATE-----\nQQ==\n-----END CERTIFICATE-----\n",
        "-----BEGIN CERTIFICATE-----\nQg==\n-----END CERTIFICATE-----\n","1",60,"2030-01-01T00:00:00Z")


def test_pending_is_minimal_private_and_expiry_deletes_it(tmp_path):
    store = ProvisioningStore(tmp_path)
    store.save_pending(PendingGrant("https://iot.example", "secret-device-code", 20, 5))
    raw = json.loads(store.pending_path.read_text())
    assert set(raw) == {"origin", "device_code", "expires_at", "interval"}
    assert stat.S_IMODE(store.pending_path.stat().st_mode) == 0o600
    assert store.load_pending(21) is None and not store.pending_path.exists()


def test_p256_key_csr_and_atomic_identity_modes(tmp_path):
    store = ProvisioningStore(tmp_path)
    key, csr = store.prepare_key_and_csr()
    parsed = x509.load_pem_x509_csr(csr.encode())
    assert parsed.is_signature_valid and b"PRIVATE KEY" in key
    store.install(identity(), key, "https://iot.example")
    assert all(stat.S_IMODE(p.stat().st_mode) == 0o600 for p in store.active.iterdir())
    assert "PRIVATE KEY" not in (store.active / "connection.json").read_text()


def test_failed_candidate_does_not_replace_active(tmp_path, monkeypatch):
    store = ProvisioningStore(tmp_path); store.install(identity(), b"old-key", "https://iot.example")
    old = (store.active / "private-key.pem").read_bytes()
    original = store._write_file
    monkeypatch.setattr(store, "_write_file", lambda path, data, mode: (_ for _ in ()).throw(OSError("disk")) if path.name == "certificate.pem" else original(path, data, mode))
    try: store.install(identity(), b"new-key", "https://iot.example")
    except OSError: pass
    assert (store.active / "private-key.pem").read_bytes() == old


def test_decommission_journal_is_private_durable_and_strict(tmp_path):
    store = ProvisioningStore(tmp_path)
    pending = PendingDecommission(
        idempotency_key="request-1234567890",
        platform_origin="https://iot.example",
        expected_generation=2,
        state="requested",
    )
    store.save_decommission(pending)

    assert store.load_decommission() == pending
    assert stat.S_IMODE(store.decommission_path.stat().st_mode) == 0o600
    store.decommission_path.write_text("{}", encoding="utf-8")
    try:
        store.load_decommission()
    except ValueError as exc:
        assert str(exc) == "decommission_journal_invalid"
    else:
        raise AssertionError("corrupt journal must fail closed")
