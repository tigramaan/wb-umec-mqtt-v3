# WB UMEC MQTT v3 Agent

Installable WirenBoard agent for publishing controller and device telemetry to
the UMEC platform with the UMEC MQTT Connector Protocol v3.

The package installs one stock systemd service, `wb-umec-mqtt-v3-agent`, for a clean MQTT v3 agent. The
same process also serves a small authenticated HTTP WebUI for controller
management. The WebUI is a v3-only operational surface; it does not provide
UMEC MQTT v1 protocol, API, runtime, compatibility routes, topic mappings, or
fallback behavior.

## Protocol Behavior

- Publishes only `<tenant>/<deviceId>/d2p` and subscribes only to
  `<tenant>/<deviceId>/p2d`.
- Uses JSON-RPC 2.0 over MQTT QoS 1 with retain disabled.
- Uses verified TLS by default for the platform connection. `insecure_tls`
  exists only for controlled test environments.
- Sends PDF-shaped `inventory` with `protocol`, `protocols`, optional `ack`,
  integer UTC `timestamp`, primary `device`, `modules`, and `models`.
- `DeviceInfo` contains only `id` plus optional model/version fields. Native
  WB device IDs are module IDs. Controls are model schema and state entries,
  not child modules.
- Module-local control codes are derived from the WB control ID only.
  Normalized collisions inside one module are rejected before publishing.
- Read-only controls are sensors, writable non-pushbutton controls are
  parameters, and pushbutton/action controls are commands.
- State packets have no `ack`. Mode `1` is a snapshot; mode `0` is a true
  delta with unchanged values, unchanged root online, and unchanged modules
  omitted. Root `device.id` remains present in deltas. Root online follows
  local MQTT connectivity; child modules are not reported online while the root
  is offline. The state cursor advances only after MQTT publish admission, so a
  failed publish is retried with the same changes.
- Retained WB startup values are cached for inventory/context but are not fresh
  telemetry until a non-retained broker echo is observed.
- Active and cleared errors use stable transport codes such as
  `device_failure` and `sensor_disconnected`; localized WB strings are never
  used as error codes.
- P2D accepts only top-level PDF `commands` and `config` sections plus
  `modules[]`. `params.device` and global/direct command fallbacks are
  rejected.
- ACK success means only `{"accepted":1}` after the local MQTT publish request
  was accepted. Application is shown later by the WB echo and following state
  delta.
- Firmware/OTA config is unsupported by this agent and returns
  `-32010 Unsupported mode`.
- Stock WB pushbutton commands declare no argument support in `commandsSchema`.

## Runtime Topics

```text
<tenant>/<deviceId>/d2p
<tenant>/<deviceId>/p2d
```

## Configuration

Public config is addressed as `/etc/umec/wb-umec-mqtt-v3-agent.json`; secrets are
addressed as `/etc/umec/wb-umec-mqtt-v3-agent.secret.json` with mode `0600`. New writes
are stored as crash-consistent generations under `/etc/umec` and selected by a
single atomic current-generation pointer.

By default the agent includes physical devices and controller service devices
`system` and `network` even when general virtual-device inclusion is disabled.
It does not install or publish a virtual wb-rules UMEC control device.
`ignored_devices` is available for site-specific exclusions and has an empty
default.

Important non-secret settings:

```json
{
  "include_virtual_devices": false,
  "ignored_devices": [],
  "service_devices": ["system", "network"],
  "max_modules": 256,
  "max_controls_per_module": 512,
  "max_pending_requests": 128,
  "max_payload_bytes": 65536,
  "max_p2d_entries": 128
}
```

The WebUI bind is explicit in public config:

```json
{
  "web": {
    "enabled": true,
    "host": "0.0.0.0",
    "port": 8088
  }
}
```

The default `0.0.0.0:8088` LAN bind exists because the controller package is
required to include a WebUI. The config/status APIs require a dedicated WebUI
bearer token stored only in `/etc/umec/wb-umec-mqtt-v3-agent.secret.json`; static assets
and `/healthz` are public. The agent does not open firewall rules and does not
restart itself after a WebUI config save. A successful save returns
`restartRequired` so an operator can restart the existing
`wb-umec-mqtt-v3-agent` service
during an approved maintenance window.

When the WebUI is enabled, a non-empty bounded bearer token is mandatory.
Generated setup tokens are written only to the secret file and are not printed
to provisioning logs. A WebUI config save adopts a replacement bearer token for
HTTP authentication immediately, but active MQTT clients, subscriptions, topics,
command identity, and publish intervals keep using the already loaded runtime
config until the process is restarted and reloads the files.

Config saves validate the complete public+secret result before writing. The
store writes the public and secret JSON for a new generation as private random
temp files below `/etc/umec/.wb-umec-mqtt-v3-agent.json.generations/`, loops until every
byte is written, applies exact modes (`0644` public, `0600` secret), flushes and
`fsync`s both files, atomically places them at safe generation names, and
`fsync`s the generation directory. Only after both files are durable does it
write and `fsync` a small `/etc/umec/.wb-umec-mqtt-v3-agent.json.current` manifest and
atomically replace that pointer, followed by an `/etc/umec` directory `fsync`.
The pointer replacement is the only commit point: a failure before it leaves the
previous active public+secret pair readable; a failure after it exposes the new
complete pair. Readers always load both files from the same validated pointer
generation. If no pointer exists, the old direct two-file layout is accepted
only as one-time storage migration input. Once a pointer exists, corrupt or
unsafe pointers and missing generation files fail closed and never fall back to
direct files. Old inactive generations are pruned before writes with a bounded
retention policy; cleanup and commit errors are reported.

The HTTP server uses a bounded request pool of 8 daemon request threads, a
backlog of 16, and a 2 second per-connection/read timeout. `start()` and
`stop()` are idempotent; `stop()` is bounded by its caller-supplied timeout.

HTTP endpoints:

```text
GET /
GET /healthz
GET /api/v3/status
GET /api/v3/config
PUT /api/v3/config
```

There are no `/api/v1`, `/v1`, legacy alias, redirect, or compatibility
handlers.

## Live Installation Gate

Do not install, restart services, change MQTT/Wi-Fi credentials, or send
production platform traffic from development verification. Build and test
locally first. Install on a real WirenBoard only during an approved live
deployment window with the correct tenant credentials.

## Clean Install And Migration

On controllers that previously had the old UMEC Agent package, remove that
package and unit before installing this one:

```bash
systemctl stop umec-agent 2>/dev/null || true
apt-get purge umec-agent
dpkg -i wb-umec-mqtt-v3-agent_0.1.1_all.deb
```

Configure v3 either through the WebUI on port `8088` or with the setup command:

```bash
wb-umec-mqtt-v3-agent-setup \
  --host iot.umec.space \
  --tenant tenant-a \
  --device-id wb-controller-v3 \
  --username mqtt-user \
  --password-stdin \
  --generate-web-token
systemctl enable --now wb-umec-mqtt-v3-agent
```

The setup command writes the MQTT password only to the secret generation and
does not print generated WebUI tokens. Package upgrades remove stale Python
bytecode only from `/usr/lib/python3/dist-packages/umec_agent/__pycache__`;
manual cache cleanup is not required on a clean controller.

Clean-device verification:

```bash
systemctl is-active wb-umec-mqtt-v3-agent
curl -fsS http://127.0.0.1:8088/healthz
journalctl -u wb-umec-mqtt-v3-agent --since "10 min ago" --no-pager
```

Expected runtime state is local WirenBoard MQTT connected, platform MQTT
connected over TLS, inventory/state published to `<tenant>/<deviceId>/d2p`, and
platform ACK responses on `<tenant>/<deviceId>/p2d` classified as responses,
not new requests. On the OpenRemote side, verify the provisioned PLC root has
one direct `ThingAsset` child per inventory module and no module-prefixed flat
attributes remain on the root.

Rollback:

```bash
systemctl stop wb-umec-mqtt-v3-agent
apt-get install ./wb-umec-mqtt-v3-agent_<previous-version>_all.deb
systemctl start wb-umec-mqtt-v3-agent
```

Do not roll back by restoring legacy/v1 services. For diagnostics, inspect only
service status, sanitized journals, MQTT connection state, message
direction/method counters, and OpenRemote REST asset IDs/types/parents.

## Build And Test

The Debian package depends on `python3-paho-mqtt (>= 1.5.1-1)`, matching the
stock Paho package on WirenBoard Debian 11. The runtime keeps explicit callback
compatibility for both the Paho 1.x callback shape and Paho 2.x
`CallbackAPIVersion.VERSION2`.

Run unit tests:

```bash
python -m pytest
```

Compile sources:

```bash
python -m compileall -q src tests tools
```

Build a Debian artifact:

```bash
python tools/build_deb.py
```

The build script writes `dist/wb-umec-mqtt-v3-agent_0.1.1_all.deb`. The package
builder synchronizes the Debian version from `pyproject.toml`, uses a
deterministic `SOURCE_DATE_EPOCH`, omits cache/pyc files, and normalizes file
modes.
