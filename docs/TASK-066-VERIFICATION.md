# TASK-066 0.2.9 Verification

Verification date: 2026-07-13 UTC. Scope is repository-only; no controller
deployment, service restart, credential change, or production MQTT traffic was
performed.

## Result

- `python3 -m pytest -q`: 112 passed. The two warnings are Python 3.12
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
- Package metadata/content inspection passed for version `0.2.9`, architecture
  `all`, the v3 service/launcher, and the trusted HomeUI extension. No legacy v1
  runtime, public TCP UI, or fallback transport was added.

## Artifact

`dist/wb-umec-mqtt-v3-agent_0.2.9_all.deb`

SHA-256: `c2941ab6a940c0535b436755676f2bef2f24e132bc8b2a30d1b0bc1bc126be80`

Two consecutive deterministic builds produced the same SHA-256.

## Remaining Real Limitation

Physical verification of `0.2.9` remains for an approved deployment window:
confirm the live controller's complete retained topic set and OpenRemote's
rendering of preserved values with active `device_failure`, `device_stale`,
`sensor_disconnected`, and `sensor_stale` states. This task intentionally did
not deploy the package.
