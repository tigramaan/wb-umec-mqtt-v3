# WB UMEC MQTT v3 Agent

Installable WirenBoard agent for publishing controller and device telemetry to
the UMEC platform with the UMEC MQTT Connector Protocol v3.

The package preserves the local UMEC Agent v1 control surface in WirenBoard
Web UI (`umec_agent` virtual device, `umec-agent.service`, and
`http://127.0.0.1:8088/api/status`) while replacing only the cloud protocol.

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
  delta with unchanged values omitted. Root and module online fields are kept
  as heartbeats.
- Retained WB startup values are cached for inventory/context but are not fresh
  telemetry until a non-retained broker echo is observed.
- Active and cleared errors use stable transport codes such as
  `device_failure` and `sensor_disconnected`; localized WB strings are never
  used as error codes.
- P2D accepts only top-level PDF `commands` and `config` sections plus
  `modules[]`. Legacy `params.device` and global/direct command fallbacks are
  rejected.
- ACK success means only `{"accepted":1}` after the local MQTT publish request
  was accepted. Application is shown later by the WB echo and following state
  delta.
- Firmware/OTA config is unsupported by this agent and returns
  `-32010 Unsupported mode`.

## Runtime Topics

```text
<tenant>/<deviceId>/d2p
<tenant>/<deviceId>/p2d
```

## Configuration

Public config lives in `/etc/umec/umec-agent.json`; secrets live in
`/etc/umec/umec-agent.secret.json` with mode `0600`.

By default the agent excludes `umec_agent`, includes physical devices, and also
includes controller service devices `system`, `network`, and `wbrules` even
when general virtual-device inclusion is disabled.

Important non-secret settings:

```json
{
  "include_virtual_devices": false,
  "ignored_devices": ["umec_agent"],
  "service_devices": ["system", "network", "wbrules"],
  "max_modules": 256,
  "max_controls_per_module": 512,
  "max_pending_requests": 128
}
```

## Live Installation Gate

Do not install, restart services, change MQTT/Wi-Fi credentials, or send
production platform traffic from development verification. Build and test
locally first. Install on a real WirenBoard only during an approved live
deployment window with the correct tenant credentials.

## Build And Test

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

The build script writes `dist/wb-umec-mqtt-v3-agent_0.1.0_all.deb`. The package
builder synchronizes the Debian version from `pyproject.toml`, uses a
deterministic `SOURCE_DATE_EPOCH`, omits cache/pyc files, and normalizes file
modes.

## Local Status API

The local status API remains:

```bash
curl http://127.0.0.1:8088/api/status
```

It reports the v1-compatible status fields plus non-secret v3 diagnostics such
as pending request count, inventory/state dirtiness, last platform response,
ACK state, and last error time.
