# TASK-066 0.2.11 Verification

Verification date: 2026-07-13 UTC. This record combines repository checks with
sanitized completed live evidence for package `0.2.11`. This documentation
update performs no controller, service, MQTT, or OpenRemote mutation.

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

## Completed Live Evidence

- One `wb-umec-mqtt-v3-agent_0.2.11_all.deb` was installed on the physical
  WirenBoard through Debug USB SSH, upgrading `0.2.10`. Its installed SHA-256
  matched the release verification value below.
- The agent service restarted successfully and is active. Its HomeUI Unix
  socket exists.
- The installed entry bundle contains none of `local_mqtt`, `localHost`, or
  `localPort`. No public `:8088` UI was introduced.
- After the current `c3919e6` code check, the bridge was restarted and reported
  ready, with ingest, publisher, OpenRemote MQTT, and OpenRemote HTTP connected.
- Read-only live OpenRemote evidence shows the provisioned PLC root as a parent
  with separate present/online ThingAsset children: `WB-MSW v.4 137`
  (`WB-MSWv4`), `ADCs` (`wb-adc`), `wb-gpio`, and `CHINT DDSU666`
  (`wb-modbus-0-0`). Historical service child assets remain retained but are
  missing/offline under the new default service policy.
- The root has no module-prefixed telemetry. Active ADC `sensor_v3_3` has a
  value, freshness, timestamps, and readable history.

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

Visual acceptance in the real HomeUI page at desktop and mobile sizes could
not be performed by the automated browser because of its enterprise-network
policy; it is not passed. The remaining manual check is: open the native
WirenBoard HomeUI, use the UMEC MQTT v3 menu item, and confirm no local-MQTT
controls, verified role behavior, RU/EN layout, and module toggle interaction.
This evidence does not complete the full objective or TASK-067.
