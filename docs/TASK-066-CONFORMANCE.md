# TASK-066 Local Conformance Notes

This repository implementation is intentionally repo-only. It does not require
or perform access to a real WirenBoard controller, production MQTT broker,
OpenRemote, PostgreSQL, SSH, USB, or service restarts.

## HTTP WebUI

- The Debian package includes a v3-only HTTP WebUI served by the
  `wb-umec-mqtt-v3-agent` process. No second daemon or service is added.
- Packaged static assets live under `/usr/share/wb-umec-mqtt-v3-agent/web/`; HTTP code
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
  content type, and validate the complete merged public+secret result by
  constructing an `AgentConfig` before any write.
- Public config and secret config are written as one crash-consistent
  generation selected by an atomic pointer manifest. New public and secret JSON
  are staged under the common config parent using private random temp files,
  written with a complete-write loop, assigned exact modes (`0644` and `0600`),
  file-`fsync`ed, atomically placed under safe generation names, and followed by
  a generation-directory `fsync`. Only after both generation files are durable
  does the store write+`fsync` a small current-generation manifest, atomically
  replace the pointer, and `fsync` the config directory. That pointer replace is
  the commit point.
- Readers validate the pointer generation and load public+secret files only
  from that same generation. The legacy direct file pair is accepted only when
  no pointer exists, as one-time migration input. Once a pointer exists, unsafe
  or corrupt pointers and missing generation data fail closed and never fall
  back to direct files. Failures before pointer replacement preserve the
  previously active pair; failures after pointer replacement expose the new
  complete pair. Commit and cleanup errors are reported, and inactive generation
  pruning is bounded without deleting the active generation.
- Empty credential fields preserve existing secrets. Explicit removal uses
  `remove_*` booleans.
- If the WebUI is enabled, a non-empty bounded bearer token is mandatory.
  Removing it is rejected unless the same validated config disables the WebUI or
  supplies a replacement.
- Saving does not call `systemctl`, restart the service, execute shell commands,
  or mutate a live PLC. The response returns deterministic `restartRequired`.
- Saving a replacement WebUI token rotates HTTP authentication immediately. MQTT
  clients, subscriptions, D2P/P2D topics, command parser identity, and intervals
  continue using the active config loaded at process start until restart.
- The default WebUI bind is explicit: enabled on `0.0.0.0:8088` because this
  controller package is required to include a LAN WebUI. API authentication is
  mandatory, and the package does not open firewall rules.
- Public package, unit, command, setup command, config, secret, and static asset
  paths use the `wb-umec-mqtt-v3-agent` name. The package conflicts with the
  old `umec-agent` package so both control surfaces are not co-installed.
- English and Russian labels are selected client-side; transport/status keys
  remain stable and are not localized in MQTT mapping.
- The HTTP listener uses 8 daemon request workers, backlog 16, and a 2 second
  per-connection/read timeout. `start()`/`stop()` are idempotent and `stop()` is
  bounded by its timeout even with partial-body clients.
- Status polling uses one bounded interval, one in-flight load with
  `AbortController` timeout, stops while the document is hidden, and resumes
  when visible. A saved replacement token updates the page session token only
  after a successful response.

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
- `mode:0` sends changed sensor/parameter values, root/module online
  transitions, active error starts, and explicit error clears. Unchanged root
  online may be omitted while root `device.id` remains present; unchanged
  modules with no changed sensor/parameter/error/online fields are omitted
  entirely.
- The state cursor advances only after D2P publish admission succeeds; failed
  publish retries still contain the uncommitted changes.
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
