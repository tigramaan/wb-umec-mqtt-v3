import pytest

from umec_agent.provisioning_contracts import (
    ContractError,
    normalize_hardware_identity,
    normalize_origin,
    parse_discovery,
    parse_exchange,
    parse_oidc,
)


def discovery(origin="https://iot.example"):
    return {"schema":"umec.iot.discovery.v1","issuer":origin+"/auth/realms/main",
            "oauthClientId":"umec-mqtt-v3-device","scope":"umec-device-provisioning",
            "activationUrl":origin+"/activate","provisioningApi":origin+"/api/v1/device-provisioning",
            "mqtt":{"transport":"mqtts","host":"iot.example","port":8885}}


@pytest.mark.parametrize("value", ["http://iot.example", "https://u:p@iot.example", "https://iot.example/x",
                                    "https://iot.example?q=1", "https://iot.example/#x"])
def test_origin_rejects_non_origin_input(value):
    with pytest.raises(ContractError): normalize_origin(value)


def test_default_https_port_is_normalized_and_contracts_are_same_origin():
    doc = discovery("https://iot.example:443")
    parsed = parse_discovery("https://iot.example", doc)
    oidc = parse_oidc(parsed, {"issuer": doc["issuer"], "device_authorization_endpoint":
        "https://iot.example/auth/realms/main/protocol/openid-connect/auth/device",
        "token_endpoint":"https://iot.example/auth/realms/main/protocol/openid-connect/token"})
    assert parsed.exchange_url.endswith("/api/v1/device-provisioning/exchange")
    assert oidc.token_endpoint.startswith("https://iot.example/")


def test_hardware_identity_is_closed_normalized_and_preserves_physical_id_case():
    assert normalize_hardware_identity({
        "schema": "umec.hardware-identity",
        "version": 1,
        "product": "WirenBoard",
        "model": "WB8",
        "hardwareId": "AW4OTJO3",
    }) == {
        "schema": "umec.hardware-identity",
        "version": 1,
        "product": "wirenboard",
        "model": "wb8",
        "hardwareId": "AW4OTJO3",
    }


@pytest.mark.parametrize("change", [
    {"extra": True},
    {"hardwareId": "bad/id"},
    {"hardwareId": ""},
    {"model": "bad model"},
    {"version": 2},
])
def test_hardware_identity_rejects_invalid_or_open_shape(change):
    value = {
        "schema": "umec.hardware-identity",
        "version": 1,
        "product": "wirenboard",
        "model": "wb8",
        "hardwareId": "AW4OTJO3",
    }
    value.update(change)
    with pytest.raises(ContractError, match="Hardware identity"):
        normalize_hardware_identity(value)


def test_discovery_rejects_cross_origin_and_wrong_exact_api():
    for field, value in [("issuer", "https://evil.example/auth"),
                         ("provisioningApi", "https://iot.example/api/v1/device-provisioning/other")]:
        doc = discovery(); doc[field] = value
        with pytest.raises(ContractError): parse_discovery("https://iot.example", doc)


def test_exchange_requires_exact_topics_and_assigned_identity():
    d = parse_discovery("https://iot.example", discovery())
    raw = {"schema":"umec.device-provisioning.exchange.v1","status":"pending_inventory","deviceId":"dev-1",
           "credentialGeneration":2,
           "mqtt":{"profileId":"mqtts-mtls","host":"iot.example","port":8885,"transport":"mqtts","auth":"mtls",
                   "clientId":"dev-1","tenantId":"tenant-a","deviceId":"dev-1","principal":"tenant-a__dev-1",
                   "d2pTopic":"tenant-a/dev-1/d2p","p2dTopic":"tenant-a/dev-1/p2d"},
           "certificate":{"certificatePem":"-----BEGIN CERTIFICATE-----\nQQ==\n-----END CERTIFICATE-----\n",
                          "caCertificatePem":"-----BEGIN CERTIFICATE-----\nQg==\n-----END CERTIFICATE-----\n",
                          "serial":"01","expiresInSeconds":3600,"expiresAt":"2030-01-01T00:00:00Z"},
           "password":{"username":"tenant-a__dev-1","password":"generated-secret"}}
    identity = parse_exchange(raw, d)
    assert identity.device_id == "dev-1"
    assert identity.credential_generation == 2
    assert identity.principal == "tenant-a__dev-1"
    assert identity.username == "tenant-a__dev-1"
    assert identity.password == "generated-secret"
    raw["mqtt"]["d2pTopic"] = "tenant-a/+/d2p"
    with pytest.raises(ContractError): parse_exchange(raw, d)


def test_exchange_rejects_password_profile_for_current_agent():
    d = parse_discovery("https://iot.example", discovery())
    raw = {"schema":"umec.device-provisioning.exchange.v1","status":"pending_inventory","deviceId":"dev-1",
           "mqtt":{"profileId":"mqtts-password","host":"iot.example","port":8883,"transport":"mqtts","auth":"username-password",
                   "clientId":"dev-1","tenantId":"tenant-a","deviceId":"dev-1","principal":"tenant-a__dev-1",
                   "d2pTopic":"tenant-a/dev-1/d2p","p2dTopic":"tenant-a/dev-1/p2d"},
           "certificate":{"certificatePem":"-----BEGIN CERTIFICATE-----\nQQ==\n-----END CERTIFICATE-----\n",
                          "caCertificatePem":"-----BEGIN CERTIFICATE-----\nQg==\n-----END CERTIFICATE-----\n",
                          "serial":"01","expiresInSeconds":3600,"expiresAt":"2030-01-01T00:00:00Z"},
           "password":{"username":"tenant-a__dev-1","password":"generated-secret"}}
    with pytest.raises(ContractError):
        parse_exchange(raw, d)


def test_exchange_rejects_missing_or_mismatched_mtls_password():
    d = parse_discovery("https://iot.example", discovery())
    raw = {"schema":"umec.device-provisioning.exchange.v1","status":"pending_inventory","deviceId":"dev-1",
           "mqtt":{"profileId":"mqtts-mtls","host":"iot.example","port":8885,"transport":"mqtts","auth":"mtls",
                   "clientId":"dev-1","tenantId":"tenant-a","deviceId":"dev-1","principal":"tenant-a__dev-1",
                   "d2pTopic":"tenant-a/dev-1/d2p","p2dTopic":"tenant-a/dev-1/p2d"},
           "certificate":{"certificatePem":"-----BEGIN CERTIFICATE-----\nQQ==\n-----END CERTIFICATE-----\n",
                          "caCertificatePem":"-----BEGIN CERTIFICATE-----\nQg==\n-----END CERTIFICATE-----\n",
                          "serial":"01","expiresInSeconds":3600,"expiresAt":"2030-01-01T00:00:00Z"}}
    with pytest.raises(ContractError):
        parse_exchange(raw, d)
    raw["password"] = {"username":"other-principal","password":"generated-secret"}
    with pytest.raises(ContractError):
        parse_exchange(raw, d)
