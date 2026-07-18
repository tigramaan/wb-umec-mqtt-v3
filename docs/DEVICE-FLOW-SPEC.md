# Controller Device Authorization provisioning

Version 0.5 implements the controller side of `umec.iot.discovery.v1` and
`umec.device-provisioning.exchange.v1`. The only onboarding input is an HTTPS
platform origin. Discovery, OIDC metadata, MQTT endpoint, OAuth client and scope,
exchange response, certificate lifetime and exact MQTT topics are guarded before
use. TLS verification has no bypass in this path.

The durable states are `unconfigured`, `discovering`, `awaiting_user`,
`authorized`, `exchanging`, `mqtt_connecting`, `inventory_pending`, and
`connected`. Pending storage contains only origin, device code, expiry and poll
interval. OAuth tokens are memory-only. A P-256 key and PKCS#10 CSR are generated
locally; identity installation uses fsync and atomic directory replacement.

HomeUI provisioning endpoints are Unix-socket-only. GET status is available to
authenticated HomeUI roles. Start, retry and local reset require admin. Reset is
explicitly local deletion and does not claim server revocation. Manual MQTT
configuration remains an upgrade-compatible administrator diagnostic path.

Stable error codes include `invalid_platform_url`, `invalid_discovery`,
`cross_origin_discovery`, `invalid_oidc`, `tls_or_service_unavailable`,
`authorization_pending`, `slow_down`, `access_denied`, `expired_token`,
`not_authorized`, `invalid_exchange`, `cross_origin_exchange`, and
`provisioning_failed`.

## Traceability

| Requirement | Implementation | Verification |
| --- | --- | --- |
| HTTPS/same-platform discovery and OIDC | `provisioning_contracts.py` | `test_provisioning_contracts.py` |
| Device grant and one-time exchange | `provisioning_client.py`, `provisioning.py` | local mock tests; no production calls |
| P-256 CSR, minimal pending state, atomic identity | `provisioning_store.py` | `test_provisioning_store.py` |
| Exact topics and inventory-first gate | `config.py`, `service.py` | service/config regression suite |
| Admin-only native HomeUI API | `http.py`, HomeUI extension contract v1 | HTTP and static tests |
| Unprivileged account and purge semantics | Debian control scripts/unit | package tests and package inspection |
| Broker-auth rejected identity cleanup | `service.py`, `http.py` reset path | `test_service.py` auth rejection reset tests |

## Automatic cleanup

If a provisioned controller is rejected by the platform MQTT broker with an
authorization failure, the agent treats the local identity as revoked. It
schedules reset through the same HomeUI/provisioning reset path used by an
Administrator disconnect action, removes the local certificate/topic/profile
state, and returns the device to onboarding. Transient network failures do not
reset identity.

## Operator runbook

Install the deployment CA in the controller system trust store if required.
Open Integrations → UMEC IoT, enter the HTTPS platform address, open the shown
activation page and approve the matching code. The controller immediately
exchanges the short-lived grant, installs its local identity, connects with mTLS,
and sends inventory before state. On denial or expiry, generate a new code. A
local reset deletes local identity only; server revocation remains a separate
platform administrator operation.
