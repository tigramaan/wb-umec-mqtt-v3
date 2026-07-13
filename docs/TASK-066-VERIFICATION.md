# TASK-066 0.2.11 Verification

Verification date: 2026-07-13 UTC. Scope is repository-only; no controller
deployment, service restart, credential change, or production MQTT traffic was
performed.

## Result

- `python3 -m pytest -q`: 114 passed. The two warnings are Python 3.12
  `tarfile.extractall` notices in clean package-extraction tests.
- `python3 -m compileall -q src tests tools`: passed.
- `git diff --check`: passed.
- Focused scheduler regressions cover retained `wb-adc` and `wb-gpio` plus
  offline `WB-MSWv4` and `wb-modbus-0-0`: exactly one mode `1` four-module
  startup snapshot, no unchanged delta publish, and one mode `0` publish after
  a real local value change. A publish-window race regression verifies that a
  concurrent local change remains pending after the snapshot cursor advances.
- Raw WB MQTT fixtures cover retained startup values and `r`/`p` errors for
  stable modules `WB-MSWv4` (`WB-MSW v.4 137`) and `wb-modbus-0-0`
  (`CHINT DDSU666`). An exact serialized D2P regression uses retained
  `meta/error=r` and control error topics with no scalar values and requires
  both modules in mode `1` with `online=0` and stable error codes. Follow-up
  clear/error deltas and reconnect snapshot bypass are also asserted.
- Package metadata/content inspection passed for version `0.2.11`, architecture
  `all`, the v3 service/launcher, and the trusted HomeUI extension. No legacy v1
  runtime, public TCP UI, or fallback transport was added.

## Release Change

- HomeUI no longer renders or submits local MQTT host/port fields.
- HomeUI config responses now expose only operator-safe platform fields and
  access status; internal transport, limits, CA file, and insecure TLS are
  absent.
- HomeUI config writes ignore internal settings and local credentials while
  preserving admin-only mutation and authenticated read roles.

## Artifact

`wb-umec-mqtt-v3-agent_0.2.11_all.deb`

SHA-256: `c2eafc727398741f91260025a8e88ddba64992fa9dc0da1da09f204e5e782f31`

Two consecutive deterministic builds produced the same SHA-256.

## Remaining Real Limitation

Physical verification of `0.2.11` remains for an approved deployment window:
confirm the live controller's complete retained topic set and OpenRemote's
rendering of preserved values with active `device_failure`, `device_stale`,
`sensor_disconnected`, and `sensor_stale` states. This task intentionally did
not deploy the package.
