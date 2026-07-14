# WB UMEC MQTT v3 Agent

Installable WirenBoard agent for publishing controller and device telemetry to
the UMEC platform with the UMEC MQTT Connector Protocol v3.

The package installs one stock systemd service, `wb-umec-mqtt-v3-agent`, and a
trusted WirenBoard HomeUI extension. Operators open it through the existing
HomeUI session at `integrations/umec-mqtt-v3`; the agent does not expose a
standalone browser UI, separate-token UI, fallback public port, or compatibility
routes.

## Protocol Behavior

- Publishes only `<tenant>/<deviceId>/d2p` and subscribes only to
  `<tenant>/<deviceId>/p2d`.
- Uses JSON-RPC 2.0 over MQTT QoS 1 with retain disabled.
- Uses verified TLS by default for the platform connection. `insecure_tls`
  exists only for controlled test environments.
- Supports explicit MQTT 3.1.1 (default) or 5.0 over verified TLS TCP (`mqtts`)
  or TLS WebSocket (`wss`, default path `/mqtt`). There is no connection-mode
  fallback or silent protocol downgrade.
- Supports mTLS on both secure transports using paired root-owned `0600` client
  certificate/key files. An encrypted key password belongs only in the secret
  config; username/password authentication is optional when mTLS is configured.
- Sends PDF-shaped `inventory` with `protocol`, `protocols`, optional `ack`,
  integer UTC `timestamp`, primary `device`, `modules`, and `models`.
- `DeviceInfo` contains `id`, optional model/version fields, and module
  `displayName` derived from validated WB discovery metadata. Native WB device
  IDs are module IDs. Controls are model schema and state entries, not child
  modules.
- Module-local control codes are derived from the WB control ID only.
  Normalized collisions inside one module are rejected before publishing.
- Read-only controls are sensors, writable non-pushbutton controls are
  parameters, and pushbutton/action controls are commands.
- A published module's model schema contains only its selected controls and is
  authoritative for that module. Every selected value schema carries its
  stable native WB `sourceId` plus `publishPolicy.heartbeatSec`; numeric schemas
  also carry the configured absolute `threshold`. Selected commands carry the
  native `sourceId` but no value publication policy. A published module remains
  in inventory and full state when no controls are selected.
- Initial/full state sends every selected control that has a value. Later
  numeric values send at the configured absolute threshold, with threshold zero
  meaning any difference. Boolean, text, and base64 values use exact change.
  Error/online changes and per-control heartbeat expiry also schedule state.
  Heartbeat resends the retained current value without adding a measurement
  timestamp. Publication cursors advance only after MQTT admits the state.
- State packets have no `ack`. Mode `1` is a snapshot; mode `0` is a true
  delta with unchanged values, unchanged root online, and unchanged modules
  omitted. Root `device.id` remains present in deltas. Root online follows
  local MQTT connectivity; child modules are not reported online while the root
  is offline. The state cursor advances only after MQTT publish admission, so a
  failed publish is retried with the same changes. Agent/platform start, every
  successful inventory refresh, and module-policy changes force a mode `1`
  current snapshot so the platform cannot retain values omitted by a delta.
- Snapshot state includes every published module even when its only retained WB
  facts are device/control errors and it has no scalar reading. Canonical WB
  hardware IDs such as `WB-MSWv4` and `wb-modbus-0-0` remain discoverable from
  error-only retained topics, including after an error clears.
- Retained WB control topics are the broker's current last-known values and are
  included in full snapshots. They are not presented as a new measurement:
  active WB error metadata is emitted with the preserved value, and unchanged
  retained values remain suppressed from later deltas.
- Active and cleared errors use stable transport codes such as
  `device_failure` and `sensor_disconnected`; localized WB strings are never
  used as error codes.
- WB `/devices/+/meta/error` and `/devices/+/controls/+/meta/error` follow the
  official Wiren Board MQTT Conventions. Flag `r` means a failed read/device
  error while the control topic keeps the last known good value; the agent maps
  module-level `r` to `online=0` plus `device_failure`, and control-level `r` to
  `sensor_disconnected`. Flag `p` maps to explicit `device_stale` or
  `sensor_stale`; `w` maps to a stable write-failure error without falsely
  changing read availability. Both aggregate JSON `/meta` payloads and legacy
  metadata subtopics are accepted.
- Each admitted state publish records only its mode, module count, and module
  IDs in the journal and authenticated HomeUI status. Sensor values, error
  details, credentials, and MQTT payloads are not logged.
- A wire-boundary state diagnostic is off by default and can be enabled only
  with `WB_UMEC_STATE_DIAGNOSTICS=1`. Its single structured journal record
  contains scheduling reasons, state mode, discovered/published/serialized
  module IDs and counts, module online/error counts, and the delta tracker and
  cursor decisions. It never contains control values, MQTT payloads or topics,
  connection settings, credentials, tokens, or passwords.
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

By default the agent publishes only devices classified as physical from WB
metadata. Physical means controller built-in I/O (`wb-gpio`, `wb-adc`) or real
serial/Modbus hardware identified by WB driver/type/name/id facts, such as
`WB-MSWv4 #137`. Known service domains (`system`, `network`, `alarms`,
`buzzer`, `hwmon`, `knx`, `metrics`, `power_status`, `wbrules`,
`codex_exec`, `codex_patch_service`, `system__networks__*`, and
`system__wb_cloud_agent__*`) are service type and default off. Anything with
insufficient hardware evidence is `other` and also defaults off.
`ignored_devices` is available for site-specific exclusions and has an empty
default.

Important non-secret settings:

```json
{
  "include_virtual_devices": false,
  "ignored_devices": [],
  "service_devices": ["system", "network"],
  "module_policy": {
    "physical_default": true,
    "service_default": false,
    "overrides": {}
  },
  "control_policy": {
    "default_selected": true,
    "default_heartbeat_sec": 60,
    "devices": {
      "WB-MSWv4": {
        "Temperature": {
          "selected": true,
          "heartbeat_sec": 60,
          "threshold": 0.5
        },
        "Noise": {
          "selected": false
        }
      }
    }
  },
  "max_modules": 256,
  "max_controls_per_module": 512,
  "max_pending_requests": 128,
  "max_payload_bytes": 65536,
  "max_p2d_entries": 128
}
```

The platform transport profile is configured as follows; omitted fields retain
the released TCP/TLS/8883 and MQTT 3.1.1 behavior:

```json
{
  "platform": {
    "host": "iot.umec.space",
    "port": 8883,
    "tls": true,
    "transport": "tcp",
    "websocket_path": "/mqtt",
    "protocol_version": "3.1.1",
    "client_cert_file": null,
    "client_key_file": null
  }
}
```

For WSS set `transport` to `websocket`, use the broker's WSS port, and set its
absolute path if it differs from `/mqtt`. For mTLS, configure both client file
paths in public config and optionally `platform.client_key_password` in the
root-only secret config. The files must be regular non-symlinks, owned by root,
and inaccessible to group/others. Their paths and contents never appear in
HomeUI, status, or logs.

Plain TCP and `ws` are not public platform profiles and are never offered by
HomeUI. The existing low-level `tls: false` setting remains only for an
explicitly configured trusted development/LAN endpoint. It has no automatic
fallback and cannot be combined with mTLS, a CA file, or `insecure_tls`.

### One-run state diagnostics

On a physical WB, add a temporary systemd drop-in containing:

```ini
[Service]
Environment=WB_UMEC_STATE_DIAGNOSTICS=1
```

Restart `wb-umec-mqtt-v3-agent`, reproduce one state cycle, and collect only
records containing `state diagnostic`. Remove the drop-in, run
`systemctl daemon-reload`, and restart the service immediately afterward. Any
value other than the exact string `1`, including an unset variable, leaves the
diagnostic off. The mechanism does not change state scheduling or payloads.

HomeUI integration is explicit in public config:

```json
{
  "web": {
    "enabled": true,
    "socket_path": "/run/wb-umec-mqtt-v3-agent/homeui.sock"
  }
}
```

HomeUI proxies same-origin extension requests to the Unix-domain socket and
forwards sanitized extension id and user role headers. The agent rejects missing
or wrong forwarded context; non-GET requests require Admin. The socket trust
boundary is Linux service permissions plus HomeUI backend mediation, so the
socket must remain under `/run` and is not a network API. The operator UI shows
only "Through WirenBoard WebUI" for access status, never raw socket paths or
transport limits. Its configuration API exposes only platform host, port,
tenant, device id, secure transport/profile controls, credential-configured
flags, mTLS configured/not-configured state, and that access status. It never
accepts secret updates.
Local broker settings, CA paths, insecure TLS, raw limits, and internal web
transport remain available only in the agent config and setup workflow.
The extension initially follows the HomeUI locale (`en*` selects English and
all other or unknown locales safely select Russian). Its compact RU/EN control
then switches every extension label immediately in either read-only or
Administrator view, without reload, config write, or separate browser token.
The device table keeps its whole-device publication switch and opens a separate
control editor with search, native IDs, WB type and live/error status, filtered
Select all/Clear selection actions, and per-value heartbeat/threshold inputs.
Opening or saving that editor never enables the containing device. User and
Operator roles can inspect it but cannot mutate it.

The package-owned manifest is installed at
`/usr/share/wb-mqtt-homeui/extensions.d/umec-mqtt-v3.json` with route
`integrations/umec-mqtt-v3`, entry
`/extensions/umec-mqtt-v3/entry.js`, socket
`/run/wb-umec-mqtt-v3-agent/homeui.sock`, and allowlisted extension endpoints:

```text
GET /status
GET /config
GET /modules
POST /controls/query
PUT /config
PUT /modules
PUT /controls
```

Control reads use JSON `{ "deviceId": "..." }` on the query-free
`POST /controls/query` route. This read-only POST is required because the
installed trusted HomeUI extension proxy forwards allowlisted paths but drops
URL query strings. It has the same verified User/Operator/Administrator read
access as the other extension reads; `PUT /controls` remains Administrator-only.

The agent package has one direct HomeUI runtime dependency:
`wb-mqtt-homeui (>= 2.238.3)`. The matching `wb-homeui-backend` is an exact,
transitive dependency of `wb-mqtt-homeui`; it is deliberately not duplicated in
the agent metadata. Incompatible HomeUI firmware fails APT dependency resolution
instead of silently falling back to a public port.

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

The Unix-socket server uses a bounded request pool of 8 daemon request threads,
a backlog of 16, and a 2 second per-connection/read timeout. `start()` and
`stop()` are idempotent; `stop()` is bounded by its caller-supplied timeout.

## Live Installation Gate

Do not install, restart services, change MQTT/Wi-Fi credentials, or send
production platform traffic from development verification. Build and test
locally first. Install on a real WirenBoard only during an approved live
deployment window with the correct tenant credentials.

## One-package Installation / Установка одним пакетом

Once the configured UMEC/WB APT source provides `wb-mqtt-homeui >= 2.238.3` and
its matching backend, the operator receives one application artifact and runs
one install command:

```bash
apt install ./wb-umec-mqtt-v3-agent_0.3.1_all.deb
```

APT installs the agent and resolves the HomeUI packages from the configured
repository. The local agent `.deb` is therefore not a standalone/static bundle.
Its `Conflicts`/`Replaces` metadata handles the old `umec-agent`; no v1 runtime
is included.

Когда настроенный APT-репозиторий UMEC/WB содержит `wb-mqtt-homeui >= 2.238.3`
и соответствующий backend, оператор получает один прикладной артефакт и
выполняет одну приведённую выше команду. APT сам подтягивает HomeUI-зависимости.
Локальный `.deb` агента не является автономным статическим комплектом и не
содержит v1 runtime.

We intentionally do not build an embedded “mega-deb”. Bundling foreign `.deb`
files or invoking `apt`/`dpkg` from maintainer scripts would bypass the Debian
solver and break supported upgrade, rollback, and dependency ownership. / Мы
намеренно не собираем встроенный «mega-deb»: вложенные чужие `.deb` или запуск
`apt`/`dpkg` из maintainer scripts обходят Debian solver и нарушают штатные
upgrade, rollback и владение зависимостями.

## Configuration And Migration

Configure v3 either through HomeUI at `integrations/umec-mqtt-v3` or with the
setup command:

```bash
wb-umec-mqtt-v3-agent-setup \
  --host iot.umec.space \
  --tenant tenant-a \
  --device-id wb-controller-v3 \
  --username mqtt-user \
  --password-stdin
```

The setup command writes the MQTT password only to the secret generation and
does not ask for or generate HomeUI credentials. Package upgrades remove stale
Python bytecode only from `/usr/lib/python3/dist-packages/umec_agent/__pycache__`;
manual cache cleanup is not required on a clean controller. Legacy web token
and bind-host settings are ignored during migration and are not written by new
saves.

On a fresh install, the Debian maintainer script enables and starts
`wb-umec-mqtt-v3-agent.service`. On upgrade, an enabled service is restarted so
it loads the new code. The standard `deb-systemd-helper` and
`deb-systemd-invoke` paths preserve an administrator-disabled service and obey
`policy-rc.d`; an explicitly masked unit is never unmasked. Service-management
errors are non-fatal, as in debhelper-generated maintainer scripts, so a package
does not remain half-configured on a non-systemd/chroot system. On a controller,
an inactive unit after installation is therefore an explicit policy decision or
an operational error to inspect with `systemctl status` and the journal. The
agent continues to expose HomeUI only through its Unix socket and does not start
a public HTTP listener.
Existing `module_policy.overrides` and legacy `selected_modules` migration
overrides are preserved and still win over defaults. On upgrade to `0.2.1`,
previously auto-published service or unknown modules are excluded from new
inventory unless explicitly overridden on. Existing OpenRemote child assets are
not deleted by this agent; after inventory omits them, the platform bridge can
mark them missing/offline while retaining history.
Missing `control_policy` migrates to explicit safe defaults: all controls remain
selected, heartbeat is 60 seconds, and numeric threshold is zero. Thus an
upgrade does not silently remove existing telemetry. Control overrides are
sparse and keyed first by stable native device ID and then native control ID.
HomeUI rejects unknown controls, duplicate updates, type-incompatible threshold
or heartbeat fields, out-of-range heartbeat values, non-finite/negative
thresholds, and oversized requests before the existing atomic public/secret
generation write.

Version `0.2.14` migrates the extension-internal control read contract from the
non-working `GET /controls?deviceId=...` form to body-bearing
`POST /controls/query`. No configuration migration is required. The release
remains one `wb-umec-mqtt-v3-agent` Debian package, uses the existing trusted
HomeUI Unix-socket proxy, and adds no public TCP agent endpoint.

Version `0.3.1` fixes the `0.3.0` TLS compatibility regression on the stock
WirenBoard 8 Paho 1.5.1 package. Default TLS and unencrypted mTLS never pass the
unsupported `keyfile_password` keyword to `tls_set`. Encrypted mTLS uses
`SSLContext.load_cert_chain(..., password=...)` with Paho `tls_set_context`;
Paho 1.5.1 supports this path. If that API is absent, configuration is rejected
before MQTT connect/loop startup without downgrading TLS. Startup configuration
errors exit with status 78, which the packaged systemd unit does not restart,
so operators get one clear journal error and can correct the configuration and
start the service normally. No configuration-file migration is required.

Clean-device verification:

```bash
systemctl is-active wb-umec-mqtt-v3-agent
test -S /run/wb-umec-mqtt-v3-agent/homeui.sock
journalctl -u wb-umec-mqtt-v3-agent --since "10 min ago" --no-pager
```

Expected runtime state is local WirenBoard MQTT connected, platform MQTT
connected over TLS, inventory/state published to `<tenant>/<deviceId>/d2p`, and
platform ACK responses on `<tenant>/<deviceId>/p2d` classified as responses,
not new requests. In HomeUI, verify the native extension appears at
`integrations/umec-mqtt-v3`, shows access as "Through WirenBoard WebUI", follows
the initial HomeUI locale, and switches every extension label immediately with
the RU/EN control in both read-only and Administrator views. On the OpenRemote
side, verify the provisioned PLC root has one direct
`ThingAsset` child per published inventory module; disabled modules should
naturally become missing/offline after inventory, never deleted by this agent.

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
stock Paho 1.5.1 package on WirenBoard Debian 11. This is the supported runtime
floor. The runtime keeps explicit callback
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

The build script writes `dist/wb-umec-mqtt-v3-agent_0.3.1_all.deb`. The package
builder synchronizes the Debian version from `pyproject.toml`, uses a
deterministic `SOURCE_DATE_EPOCH`, omits cache/pyc files, and normalizes file
modes. It also rejects staged Python packages with missing relative imports.
The package tests extract the `.deb` into a clean root and execute the launcher
referenced by the systemd unit. A WB8/Bullseye gate parses packaged sources with
the Python 3.9 grammar and additionally runs the packaged module under
`python3.9` when that interpreter is installed; the grammar gate is not runtime
emulation.
