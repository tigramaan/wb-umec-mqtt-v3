# P0: Self-service provisioning

## Status

Delivered by the server-authoritative Device Authorization flow and controller
release 0.6. The controller accepts only the platform HTTPS origin, opens a
short-lived user-code flow, receives a per-device MQTT profile directly from
the platform, and never exposes MQTT credentials to browser code.

## Required outcome

Implement one auditable activation flow that:

1. reads and verifies the physical WirenBoard hardware identity (hostname and/or
   serial) without treating the platform logical ID as controller-chosen;
2. accepts a short-lived, one-time activation code or QR and prevents replay;
3. binds the verified controller to exactly one authorized tenant;
4. issues a unique per-device MQTT principal and secret with concrete ACLs only
   for that tenant and logical device's D2P/P2D topics;
5. creates or confirms the OpenRemote root Hub asset and binds the
   platform-issued v3 logical device ID;
6. records activation, binding, credential issuance, rotation, revocation and
   actor identity in the audit trail, with an operator-visible revoke path; and
7. never returns, renders, stores or logs MQTT secrets in browser code, HomeUI
   payloads, screenshots or client-side storage.

Acceptance includes one-time/replay behavior, cross-tenant denial,
per-device ACL isolation, root asset idempotency, audit/revocation, recovery and
secret-redaction tests. Durable controller disconnect and package removal use
the same certificate-authenticated server revocation saga; see
`DEVICE-FLOW-SPEC.md`.
