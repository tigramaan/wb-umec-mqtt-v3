# TASK-070: MQTT transport profile contract

## Compatibility and scope

An existing platform section with no new fields remains MQTT 3.1.1 over TLS
TCP on port 8883. Local WirenBoard MQTT behavior is unchanged. This feature adds
no broker, MQTT-SN, QUIC, retry fallback, agent loop, or production deployment.
The runtime compatibility floor is the stock WirenBoard 8
`python3-paho-mqtt` 1.5.1 package (Debian dependency `>= 1.5.1-1`).

## Endpoint matrix

| Profile | `transport` | `tls` | Paho transport | Default path | Production UI |
|---|---|---:|---|---|---|
| Secure MQTT TCP | `tcp` | `true` | `tcp` | n/a | yes, default |
| Secure MQTT WebSocket | `websocket` | `true` | `websockets` | `/mqtt` | yes |
| Trusted LAN/dev TCP | `tcp` | `false` | `tcp` | n/a | no |
| Trusted LAN/dev WebSocket | `websocket` | `false` | `websockets` | `/mqtt` | no |

Both transports support the explicitly selected MQTT wire version `3.1.1` or
`5.0`. Paho receives the selection at client construction. WebSocket options
are set before connect. No failed mode is retried using another transport,
protocol, TLS setting, path, or authentication method.

## Configuration and validation

- `platform.transport`: `tcp` or `websocket`; default `tcp`.
- `platform.websocket_path`: absolute path up to 255 characters, with no query,
  fragment, NUL, backslash, or `..` segment; default `/mqtt`. It is retained but
  ignored by TCP transport.
- `platform.protocol_version`: `3.1.1` or `5.0`; default `3.1.1`.
- `platform.client_cert_file` and `platform.client_key_file`: public local file
  references, required as a pair and only with TLS.
- `platform.client_key_password`: optional secret-store value, valid only with
  the certificate/key pair.
- Immediately before TLS construction, both files must exist as regular,
  non-symlink files, be owned by UID 0, and have no group/other permission bits.

Username/password remains optional, including for mTLS. Certificate contents,
key contents, key passwords, credentials, and certificate/key paths are absent
from HomeUI and status responses. Runtime error redaction includes the key
password. HomeUI cannot write any credential or mTLS material.

For ordinary TLS and unencrypted mTLS, the agent calls Paho `tls_set` without
the `keyfile_password` keyword, which is absent in Paho 1.5.1. For encrypted
mTLS it loads the certificate chain and password into a compatible Python
`SSLContext` and passes that context through Paho `tls_set_context`. If a future
or nonstandard Paho client lacks that context API, construction fails before
any MQTT connect or loop starts with the precise error
`platform.client_key_password requires Paho tls_set_context support`. There is
no unencrypted-key, transport, protocol, or certificate-validation downgrade.

## Migration and reload

Loading a pre-TASK-070 config supplies `tcp`, `/mqtt`, and `3.1.1`; serialized
config writes make those defaults explicit. A connection-affecting platform
change constructs and configures a new platform client, marks platform state
disconnected, stops/disconnects the old client, and starts the new client when
the service is running. The local WB client is neither rebuilt nor reconfigured.

Version 0.3.1 is the compatibility migration for 0.3.0. It changes no stored
configuration. Configuration/client-construction failures exit with status 78;
the packaged systemd unit treats that status as non-restartable, leaving a
clear single journal error for operator correction and a normal manual start.

## Verification

Automated coverage checks defaults/migration, invalid choices and paths, mTLS
pair/TLS/private-file rules, redaction and HomeUI role boundaries, Paho
transport/protocol/WebSocket/TLS arguments, and live-client replacement. The
release gate is the full pytest suite, Python 3.9 syntax/package smoke tests,
JavaScript syntax check, reproducible Debian build, package metadata/content
inspection, and SHA-256 recording. No install, service restart, or controller
operation is part of verification.
The TLS gate includes an explicit Paho-1.5.1 double whose `tls_set` signature
rejects `keyfile_password`, covering default TLS startup, unencrypted and
encrypted mTLS, WebSockets, MQTT 5, and the missing-context preflight error.
