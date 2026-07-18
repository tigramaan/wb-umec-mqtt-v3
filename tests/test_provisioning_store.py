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


def test_inventory_acceptance_marker_is_generation_scoped_and_private(tmp_path):
    store = ProvisioningStore(tmp_path)
    key, _csr = store.prepare_key_and_csr()
    store.install(identity(), key, "https://iot.example")

    assert store.inventory_accepted() is False
    store.mark_inventory_accepted()
    assert store.inventory_accepted() is True
    assert stat.S_IMODE(store.inventory_accepted_path.stat().st_mode) == 0o600

    marker = json.loads(store.inventory_accepted_path.read_text(encoding="utf-8"))
    marker["credentialGeneration"] = 2
    store.inventory_accepted_path.write_text(json.dumps(marker), encoding="utf-8")
    assert store.inventory_accepted() is False
    assert not store.inventory_accepted_path.exists()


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


def test_revoked_identity_preserves_only_server_assigned_reenrollment_handle(tmp_path):
    store = ProvisioningStore(tmp_path)
    key, _csr = store.prepare_key_and_csr()
    store.install(identity(), key, "https://iot.example")

    assert store.reenrollment_device_id() is None
    assert store.preserve_active_device_id() == "dev"
    store.reset_local()

    assert not store.active.exists()
    assert store.reenrollment_device_id() == "dev"
    raw = json.loads(store.reenrollment_path.read_text(encoding="utf-8"))
    assert raw == {"schema": "umec.device-reenrollment.v1", "deviceId": "dev"}
    assert stat.S_IMODE(store.reenrollment_path.stat().st_mode) == 0o600


def test_corrupt_reenrollment_handle_fails_closed_and_is_removed(tmp_path):
    store = ProvisioningStore(tmp_path)
    tmp_path.mkdir(exist_ok=True)
    store.reenrollment_path.write_text(
        '{"schema":"umec.device-reenrollment.v1","deviceId":"bad/device"}',
        encoding="utf-8",
    )

    assert store.reenrollment_device_id() is None
    assert not store.reenrollment_path.exists()


def test_upgrade_imports_only_strict_server_assigned_unconfigured_device_id(tmp_path):
    store = ProvisioningStore(tmp_path)

    assert store.import_unconfigured_device_id("wb-controller") is False
    assert store.import_unconfigured_device_id("dev-0123456789abcdef0123456789abcdef") is True
    assert store.reenrollment_device_id() == "dev-0123456789abcdef0123456789abcdef"
    assert store.import_unconfigured_device_id("dev-fedcba9876543210fedcba9876543210") is False
    assert store.reenrollment_device_id() == "dev-0123456789abcdef0123456789abcdef"
