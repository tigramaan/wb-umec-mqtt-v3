import base64
import json
from datetime import datetime, timedelta, timezone

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from umec_agent.provisioning_contracts import ExchangeIdentity
from umec_agent.provisioning_store import PendingDecommission, ProvisioningStore
from umec_agent.self_revocation import (
    SelfRevocationAcceptance,
    SelfRevocationClient,
    SelfRevocationCoordinator,
    SelfRevocationError,
    canonical_self_revocation,
)


class Response:
    def __init__(self, body, status=202):
        self.status = status
        self.body = json.dumps(body).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self, _limit):
        return self.body


class Opener:
    def __init__(self, response):
        self.response = response
        self.requests = []

    def open(self, request, timeout):
        self.requests.append((request, timeout))
        return self.response


class Remote:
    def __init__(self, error=None):
        self.error = error
        self.calls = []

    def revoke(self, pending, **paths):
        self.calls.append((pending, paths))
        if self.error:
            raise self.error
        return SelfRevocationAcceptance(pending.idempotency_key, "revoking")


def material():
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, "tenant-a__dev-12345678"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "UMEC MQTT v3 device identity"),
    ])
    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(days=30))
        .add_extension(
            x509.SubjectAlternativeName([
                x509.UniformResourceIdentifier("urn:umec:mqtt-device:tenant-a__dev-12345678")
            ]),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )
    key_pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    return key, key_pem, cert.public_bytes(serialization.Encoding.PEM)


def identity(certificate_pem):
    return ExchangeIdentity(
        "dev-12345678",
        "iot.example",
        8885,
        "tenant-a__dev-12345678",
        "tenant-a",
        "tenant-a/dev-12345678/d2p",
        "tenant-a/dev-12345678/p2d",
        certificate_pem.decode(),
        certificate_pem.decode(),
        "1234567890abcdef",
        3600,
        "2030-01-01T00:00:00Z",
        credential_generation=3,
        principal="tenant-a__dev-12345678",
        username="tenant-a__dev-12345678",
        password="generated-secret",
    )


def installed_store(tmp_path):
    _key, key_pem, certificate_pem = material()
    store = ProvisioningStore(tmp_path)
    store.install(identity(certificate_pem), key_pem, "https://iot.example")
    return store


def decode(value):
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def test_client_signs_exact_canonical_request_without_sending_private_key(tmp_path):
    key, key_pem, certificate_pem = material()
    cert_path, key_path = tmp_path / "cert.pem", tmp_path / "key.pem"
    cert_path.write_bytes(certificate_pem)
    key_path.write_bytes(key_pem)
    pending = PendingDecommission(
        "request-1234567890",
        "https://iot.example",
        3,
        "requested",
    )
    opener = Opener(Response({"operationId": pending.idempotency_key, "state": "revoking"}))

    accepted = SelfRevocationClient(opener=opener).revoke(
        pending,
        certificate_path=cert_path,
        private_key_path=key_path,
    )

    request, timeout = opener.requests[0]
    assert accepted == SelfRevocationAcceptance(pending.idempotency_key, "revoking")
    assert request.full_url == "https://iot.example/api/v1/device-provisioning/self-revocations"
    assert timeout == 15.0
    assert json.loads(request.data) == {"expectedGeneration": 3, "reason": "operator_disconnect"}
    signature = decode(request.get_header("X-umec-device-signature"))
    key.public_key().verify(signature, canonical_self_revocation(pending).encode(), ec.ECDSA(hashes.SHA256()))
    assert b"PRIVATE KEY" not in request.data


def test_network_failure_keeps_identity_and_restart_resumes_same_request(tmp_path):
    store = installed_store(tmp_path)
    remote = Remote(SelfRevocationError("self_revocation_unavailable", retryable=True))
    coordinator = SelfRevocationCoordinator(store, remote)
    cleaned = []

    with pytest.raises(SelfRevocationError, match="self_revocation_unavailable"):
        coordinator.disconnect(lambda: cleaned.append(True) or {"state": "unconfigured"})

    pending = store.load_decommission()
    assert pending.state == "requested"
    assert store.active.exists()
    assert cleaned == []

    resumed = Remote()
    result = SelfRevocationCoordinator(store, resumed).disconnect(
        lambda: _assert_accepted_then_cleanup(store)
    )
    assert result == {"state": "unconfigured"}
    assert resumed.calls[0][0].idempotency_key == pending.idempotency_key
    assert not store.active.exists()
    assert store.load_decommission() is None


def test_accepted_journal_finishes_local_cleanup_without_second_remote_call(tmp_path):
    store = installed_store(tmp_path)
    store.save_decommission(PendingDecommission(
        "request-1234567890",
        "https://iot.example",
        3,
        "accepted",
        "request-1234567890",
    ))
    remote = Remote()

    SelfRevocationCoordinator(store, remote).disconnect(lambda: _assert_accepted_then_cleanup(store))

    assert remote.calls == []
    assert not store.active.exists()
    assert store.load_decommission() is None


def test_broker_rejection_discards_only_local_identity(tmp_path):
    store = installed_store(tmp_path)
    remote = Remote()
    coordinator = SelfRevocationCoordinator(store, remote)

    coordinator.discard_revoked_identity(lambda: _cleanup(store))

    assert remote.calls == []
    assert not store.active.exists()


def _assert_accepted_then_cleanup(store):
    assert store.load_decommission().state == "accepted"
    assert store.active.exists()
    return _cleanup(store)


def _cleanup(store):
    store.reset_local()
    return {"state": "unconfigured"}
