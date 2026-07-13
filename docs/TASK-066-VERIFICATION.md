# TASK-066 0.2.8 Verification

Verification date: 2026-07-13 UTC. Scope is repository-only; no controller
deployment, service restart, credential change, or production MQTT traffic was
performed.

## Result

- `python3 -m pytest -q`: 110 passed. The two warnings are Python 3.12
  `tarfile.extractall` notices in clean package-extraction tests.
- `python3 -m compileall -q src tests tools`: passed.
- `git diff --check`: passed.
- Focused telemetry/package suite: 71 passed.
- Raw WB MQTT fixtures cover retained startup values and `r`/`p` errors for
  stable modules `WB-MSWv4` (`WB-MSW v.4 137`) and `wb-modbus-0-0`
  (`CHINT DDSU666`). An exact serialized D2P regression uses retained
  `meta/error=r` and control error topics with no scalar values and requires
  both modules in mode `1` with `online=0` and stable error codes. Follow-up
  clear/error deltas and reconnect snapshot bypass are also asserted.
- Package metadata/content inspection passed for version `0.2.8`, architecture
  `all`, the v3 service/launcher, and the trusted HomeUI extension. No legacy v1
  runtime, public TCP UI, or fallback transport was added.

## Artifact

`dist/wb-umec-mqtt-v3-agent_0.2.8_all.deb`

SHA-256: `baaff3dc6eb5f27ee08cb1913c1c6727cb7b81c85b9c16b614c5ac8d1f9d9a5c`

## Remaining Real Limitation

Physical verification of `0.2.8` remains for an approved deployment window:
confirm the live controller's complete retained topic set and OpenRemote's
rendering of preserved values with active `device_failure`, `device_stale`,
`sensor_disconnected`, and `sensor_stale` states. This task intentionally did
not deploy the package.
