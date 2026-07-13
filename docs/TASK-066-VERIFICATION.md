# TASK-066 0.2.7 Verification

Verification date: 2026-07-13 UTC. Scope is repository-only; no controller
deployment, service restart, credential change, or production MQTT traffic was
performed.

## Result

- `python3 -m pytest -q`: 107 passed. The two warnings are Python 3.12
  `tarfile.extractall` notices in clean package-extraction tests.
- `python3 -m compileall -q src tests tools`: passed.
- `git diff --check`: passed.
- Focused telemetry/package suite: 68 passed.
- Raw WB MQTT fixtures cover retained startup values and `r`/`p` errors for
  stable modules `WB-MSWv4` (`WB-MSW v.4 137`) and `wb-modbus-0-0`
  (`CHINT DDSU666`). Assertions cover inventory/state shapes, mode `1`, integer
  timestamps, preserved last-good readings, active stale/disconnected errors,
  and `online=0` for a device-level read failure.
- Package metadata/content inspection passed for version `0.2.7`, architecture
  `all`, the v3 service/launcher, and the trusted HomeUI extension. No legacy v1
  runtime, public TCP UI, or fallback transport was added.

## Artifact

`dist/wb-umec-mqtt-v3-agent_0.2.7_all.deb`

SHA-256: `45adc543bf73d5ce6fffbf5756e08941d08a08537d35229f6ee90730fa5f0e6b`

## Remaining Real Limitation

Physical verification of `0.2.7` remains for an approved deployment window:
confirm the live controller's complete retained topic set and OpenRemote's
rendering of preserved values with active `device_failure`, `device_stale`,
`sensor_disconnected`, and `sensor_stale` states. This task intentionally did
not deploy the package.
