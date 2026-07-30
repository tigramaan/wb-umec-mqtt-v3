import pytest

from umec_agent.provisioning_client import ProvisioningClient, ProvisioningHttpError
from umec_agent.provisioning_contracts import Discovery


HARDWARE_IDENTITY = {
    "schema": "umec.hardware-identity",
    "version": 1,
    "product": "wirenboard",
    "model": "wb8",
    "hardwareId": "AW4OTJO3",
}


class Client(ProvisioningClient):
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def _json(self, method, url, body=None, headers=None, *, ambiguous=False):
        self.calls.append((method, url, body, headers, ambiguous))
        return self.responses.pop(0)


def test_browser_session_requires_independent_read_write_capabilities_and_exact_ttl():
    response = {
        "sessionId": "12345678-1234-4123-8123-123456789abc",
        "handle": "a" * 43,
        "writeToken": "b" * 43,
        "expiresAt": "2026-07-18T12:05:00.000Z",
        "expiresIn": 300,
    }
    client = Client([response])
    session = client.create_browser_session(discovery(), "ABCD-EFGH")
    assert session.session_id == response["sessionId"]
    assert session.handle == response["handle"]
    assert session.write_token == response["writeToken"]
    assert session.expires_in == 300
    assert client.calls[0][2] == {"userCode": "ABCD-EFGH"}

    legacy = Client([{"sessionId": response["sessionId"], "handle": "a" * 43, "expiresAt": response["expiresAt"]}])
    with pytest.raises(ProvisioningHttpError, match="invalid_browser_session"):
        legacy.create_browser_session(discovery(), "ABCD-EFGH")


def test_exchange_sends_paired_browser_proof_and_rejects_partial_pair():
    client = Client([exchange_response()])
    client.exchange(discovery(), "access-token", "csr", "request-key",
                    "12345678-1234-4123-8123-123456789abc", "b" * 43,
                    hardware_identity=HARDWARE_IDENTITY)
    body = client.calls[0][2]
    assert body == {
        "csr": "csr",
        "hardwareIdentity": HARDWARE_IDENTITY,
        "browserSessionId": "12345678-1234-4123-8123-123456789abc",
        "browserSessionProof": "b" * 43,
    }
    assert client.calls[0][4] is True
    with pytest.raises(ProvisioningHttpError, match="invalid_browser_session"):
        client.exchange(
            discovery(),
            "access-token",
            "csr",
            "request-key",
            "session-only",
            hardware_identity=HARDWARE_IDENTITY,
        )


def test_exchange_sends_only_valid_server_assigned_reenrollment_device_id():
    client = Client([exchange_response()])

    client.exchange(
        discovery(),
        "access-token",
        "csr",
        "request-key",
        "12345678-1234-4123-8123-123456789abc",
        "b" * 43,
        hardware_identity=HARDWARE_IDENTITY,
        device_id="dev-0123456789abcdef",
    )

    assert client.calls[0][2]["deviceId"] == "dev-0123456789abcdef"
    with pytest.raises(ProvisioningHttpError, match="invalid_reenrollment_device_id"):
        client.exchange(
            discovery(),
            "access-token",
            "csr",
            "request-key",
            hardware_identity=HARDWARE_IDENTITY,
            device_id="bad/device",
        )


def test_exchange_sends_required_canonical_wirenboard_hardware_identity():
    client = Client([exchange_response()])
    client.exchange(
        discovery(),
        "access-token",
        "csr",
        "request-key",
        "12345678-1234-4123-8123-123456789abc",
        "b" * 43,
        hardware_identity=HARDWARE_IDENTITY,
    )

    assert client.calls[0][2]["hardwareIdentity"] == HARDWARE_IDENTITY


def discovery():
    return Discovery("https://iot.example", "https://iot.example/auth/realms/master",
                     "https://iot.example/activate", "https://iot.example/api/v1/device-provisioning",
                     "iot.example", 8885)


def exchange_response():
    return {
        "schema": "umec.device-provisioning.exchange.v1", "status": "pending_inventory",
        "deviceId": "dev-1", "credentialGeneration": 2,
        "mqtt": {
            "profileId": "mqtts-mtls", "host": "iot.example", "port": 8885,
            "transport": "mqtts", "auth": "mtls", "clientId": "dev-1",
            "tenantId": "tenant-a", "deviceId": "dev-1", "principal": "tenant-a__dev-1",
            "d2pTopic": "tenant-a/dev-1/d2p", "p2dTopic": "tenant-a/dev-1/p2d",
        },
        "certificate": {
            "certificatePem": "-----BEGIN CERTIFICATE-----\nQQ==\n-----END CERTIFICATE-----\n",
            "caCertificatePem": "-----BEGIN CERTIFICATE-----\nQg==\n-----END CERTIFICATE-----\n",
            "serial": "01", "expiresInSeconds": 3600, "expiresAt": "2030-01-01T00:00:00Z",
        },
        "password": {"username": "tenant-a__dev-1", "password": "generated-secret"},
    }
