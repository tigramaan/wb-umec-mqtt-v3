# TASK-066 Local Conformance Notes

This repository implementation is intentionally repo-only. It does not require
or perform access to a real WirenBoard controller, production MQTT broker,
OpenRemote, PostgreSQL, SSH, USB, or service restarts.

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
