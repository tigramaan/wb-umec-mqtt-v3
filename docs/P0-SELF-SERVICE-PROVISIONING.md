# P0: Self-service provisioning

## Gap

Release 0.3.3 requires an authorized platform administrator to provision a
controller and securely deliver its connection profile. Activation by a
one-time code or QR and automatic platform credential issuance are not
implemented. HomeUI must not imply otherwise.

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

Acceptance must include one-time/replay behavior, cross-tenant denial,
per-device ACL isolation, root asset idempotency, audit/revocation, recovery and
secret-redaction tests. Until this P0 is delivered, provisioning remains the
authorized administrator-run flow documented by
`/opt/repos/iot/docs/wirenboard-wifi-publisher-runbook.md` and
`npm run materialize:device-identities`.
