# Controller Device Authorization provisioning

Version 0.6 implements the controller side of `umec.iot.discovery.v1` and
`umec.device-provisioning.exchange.v1`. The only onboarding input is an HTTPS
platform origin. Discovery, OIDC metadata, MQTT endpoint, OAuth client and scope,
exchange response, certificate lifetime and exact MQTT topics are guarded before
use. TLS verification has no bypass in this path.

The durable states are `unconfigured`, `discovering`, `awaiting_user`,
`authorized`, `exchanging`, `mqtt_connecting`, `inventory_pending`, and
`connected`. Pending storage contains only origin, device code, expiry and poll
interval. OAuth tokens are memory-only. A P-256 key and PKCS#10 CSR are generated
locally; identity installation uses fsync and atomic directory replacement. The
installed profile records the verified platform origin and credential generation
required by certificate-authenticated revocation.

Before discovery the controller reads one physical identity from the Wiren Board
release, serial and hostname files. The exchange sends the closed
`umec.hardware-identity` v1 object with product `wirenboard`, a normalized model
token and a vendor serial. A controller-specific hostname is the only fallback
when no serial is available; generic or malformed values fail closed. The raw
hardware ID is provisioning-only and is never used as the platform logical ID or
written to logs.

HomeUI provisioning endpoints are Unix-socket-only. GET status is available to
authenticated HomeUI roles. Start, retry and disconnect require Administrator.
Disconnect writes a private `requested` journal, signs the exact request with the
active P-256 device key, waits for durable server acceptance, writes `accepted`,
and only then removes local config and identity files. The private key never
leaves the controller.

Stable error codes include `invalid_platform_url`, `invalid_discovery`,
`cross_origin_discovery`, `invalid_oidc`, `tls_or_service_unavailable`,
`authorization_pending`, `slow_down`, `access_denied`, `expired_token`,
`not_authorized`, `invalid_exchange`, `cross_origin_exchange`,
`hardware_identity_unavailable`, `invalid_hardware_identity`,
`provisioning_failed`, `self_revocation_unavailable`, `self_revocation_denied`,
`invalid_self_revocation_response`, and `local_identity_contract_invalid`.

## Traceability

| Requirement | Implementation | Verification |
| --- | --- | --- |
| HTTPS/same-platform discovery and OIDC | `provisioning_contracts.py` | `test_provisioning_contracts.py` |
| Canonical physical Wiren Board identity in mTLS exchange | `controller_identity.py`, `provisioning_client.py` | `test_controller_identity.py`, `test_provisioning_client.py`, `test_provisioning_lifecycle.py` |
| Device grant and one-time exchange | `provisioning_client.py`, `provisioning.py` | local mock tests; no production calls |
| P-256 CSR, minimal pending state, atomic identity | `provisioning_store.py` | `test_provisioning_store.py` |
| Exact topics and inventory-first gate | `config.py`, `service.py` | service/config regression suite |
| Admin-only native HomeUI API | `http.py`, HomeUI extension contract v1 | HTTP and static tests |
| Durable self-revocation | `self_revocation.py`, `provisioning_store.py` | signature, restart, partial-failure and idempotency tests |
| Unprivileged account and fail-closed purge semantics | Debian control scripts/unit | package tests and package inspection |
| Broker-auth rejected identity cleanup | `service.py` local discard path | `test_service.py` auth rejection tests |

## Automatic cleanup

If a provisioned controller is rejected by the platform MQTT broker with an
authorization failure, the agent treats the server-side identity as already
revoked. It uses a separate local discard path, removes the local
certificate/topic/profile state, and returns the device to onboarding without
submitting a second revoke request. Transient network failures do not reset the
identity.

An Administrator disconnect and normal package removal are fail-closed: local
credentials remain installed until the server durably accepts revocation. A crash
in any step resumes from `decommission.json`. Forced local purge requires the
explicit `WB_UMEC_FORCE_LOCAL_PURGE=1` break-glass flag and cannot claim remote
cleanup when the platform is unreachable.

## Operator runbook

Install the deployment CA in the controller system trust store if required.
Open Integrations -> UMEC MQTT v3, enter the HTTPS platform address, open the
shown activation page and approve the matching code. The controller immediately
exchanges the short-lived grant, installs its local identity, connects with mTLS,
and sends inventory before state. On denial or expiry, generate a new code.
Disconnect from the same page; after server acceptance the controller returns to
the activation screen and a new activation is required.
