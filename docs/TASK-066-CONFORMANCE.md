# TASK-066 Local Conformance Notes

This repository implementation is intentionally repo-only. It does not require
or perform access to a real WirenBoard controller, production MQTT broker,
OpenRemote, PostgreSQL, SSH, USB, or service restarts.

## HTTP WebUI

- The Debian package includes a v3-only HTTP WebUI served by the existing
  `umec-agent` process. No second daemon or service is added.
- Packaged static assets live under `/usr/share/umec-agent/web/`; HTTP code
  lives in the `umec_agent` Python package.
- Supported endpoints are `GET /`, `GET /healthz`, `GET /api/v3/status`,
  `GET /api/v3/config`, and `PUT /api/v3/config`.
- `/api/v1`, `/v1`, legacy aliases, redirects, and compatibility handlers are
  absent.
- Config/status APIs require a dedicated bearer token from the secret file.
  Static assets and `/healthz` are public.
- API responses expose credential booleans only. MQTT passwords, WebUI tokens,
  Authorization headers, and secret file contents are not returned or rendered.
- Config updates reject unknown fields, enforce bounded JSON request bodies and
  content type, validate by constructing an `AgentConfig`, and atomically write
  public config as `0644` and secrets as `0600`.
- Empty credential fields preserve existing secrets. Explicit removal uses
  `remove_*` booleans.
- Saving does not call `systemctl`, restart the service, execute shell commands,
  or mutate a live PLC. The response returns deterministic `restartRequired`.
- The default WebUI bind is explicit: enabled on `0.0.0.0:8088` because this
  controller package is required to include a LAN WebUI. API authentication is
  mandatory, and the package does not open firewall rules.
- English and Russian labels are selected client-side; transport/status keys
  remain stable and are not localized in MQTT mapping.
- Status polling uses one bounded interval, stops while the document is hidden,
  and resumes when visible.

## Inventory

- Primary and module `DeviceInfo` entries use only `id`, `modelCode`, and
  optional version fields.
- Native WB device IDs are module IDs.
- Controls are represented in tenant-local `ModelEntry.definition` schemas and
  in state entries, never as child modules/assets.
- Model definitions omit `vendorCode` and expose `sensorsSchema`,
  `parametersSchema`, and `commandsSchema`.
- Control codes are module-local and normalized from the WB control ID only.

## State

- `state.params` never contains `ack`.
- `mode:1` resets the cursor and sends the current snapshot.
- `mode:0` sends changed sensor/parameter values, online heartbeats, active
  error starts, and explicit error clears.
- Retained WB values do not become fresh telemetry until a non-retained echo is
  observed.
- Error codes are stable transport codes, currently `device_failure` and
  `sensor_disconnected`.

## P2D

- Requests and responses are classified before any local publish.
- UTF-8, JSON-RPC envelope, safe numeric IDs, timestamps, duplicate targets,
  payload shape, and entry limits are validated.
- Only top-level PDF `commands`/`config` sections and `modules[]` are accepted.
- `params.device`, RAW/direct fallbacks, and global command code resolution are
  rejected.
- ACK success is returned only after local publish admission and means
  `accepted`, not applied.
- Firmware config is rejected with `-32010 Unsupported mode`.

## Package

- Debian version is synchronized from `pyproject.toml`.
- `SOURCE_DATE_EPOCH` defaults to a deterministic value.
- File modes are normalized and `__pycache__`/`.pyc` files are excluded.
- Tests inspect package contents with pure-Python tooling.
- Package scans require the v3 HTTP module and static UI assets to be present
  while v1 protocol/API/topic/compatibility assets remain absent.
