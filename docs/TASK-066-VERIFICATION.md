# TASK-066 0.2.12 Verification

Verification date: 2026-07-13 UTC. This record combines repository checks with
sanitized live deployment evidence for package `0.2.12`. This documentation
update performs no controller, service, MQTT, or OpenRemote mutation.

## Result

- `python3 -m pytest -q`: 115 passed. The two warnings are Python 3.12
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
- Package metadata/content inspection passed for version `0.2.12`, architecture
  `all`, the v3 service/launcher, and the trusted HomeUI extension. No legacy v1
  runtime, public TCP UI, or fallback transport was added.

## Completed Live Evidence

- `wb-umec-mqtt-v3-agent_0.2.12_all.deb` was installed on the physical
  WirenBoard through Debug USB SSH, upgrading the previously installed
  `0.2.11`. The installed artifact SHA-256 is
  `28309b81ba50d34da54d3068498a65fdc61bd6668bd233af2d4a593491ab7ac6`.
- After the upgrade, the agent service is active and its HomeUI Unix socket
  exists.
- The installed entry bundle contains the RU/EN language control and contains
  none of `local_mqtt`, `localHost`, or `localPort`.
- After the upgrade, bridge health remains ready with all three MQTT
  connections and the OpenRemote HTTP connection connected.
- Read-only live OpenRemote evidence shows the provisioned PLC root as a parent
  with separate present/online ThingAsset children: `WB-MSW v.4 137`
  (`WB-MSWv4`), `ADCs` (`wb-adc`), `wb-gpio`, and `CHINT DDSU666`
  (`wb-modbus-0-0`). Historical service child assets remain retained but are
  missing/offline under the new default service policy.
- The root has no module-prefixed telemetry. Current ADC telemetry continues
  with a value, freshness, and timestamps; readable history also remains
  available.

## Release Change

- HomeUI no longer renders or submits local MQTT host/port fields.
- HomeUI config responses now expose only operator-safe platform fields and
  access status; internal transport, limits, CA file, and insecure TLS are
  absent.
- HomeUI config writes ignore internal settings and local credentials while
  preserving admin-only mutation and authenticated read roles.
- HomeUI locale selects the initial extension language, with Russian as the
  safe fallback for missing or unknown locales.
- An accessible RU/EN control immediately rerenders every catalog-backed
  extension string for read-only and Administrator roles. It performs no API
  write or reload and preserves unsaved form values.

## Artifact

`wb-umec-mqtt-v3-agent_0.2.12_all.deb`

SHA-256: `28309b81ba50d34da54d3068498a65fdc61bd6668bd233af2d4a593491ab7ac6`

Two consecutive deterministic builds produced the same SHA-256.

## Remaining Real Limitation

Visual acceptance in the real HomeUI page at desktop and mobile sizes could
not be performed by the automated browser because of its enterprise-network
policy; it is not passed. The remaining manual check is: open the native
WirenBoard HomeUI at desktop and mobile sizes; confirm matching initial English
and Russian locales; keyboard-switch RU/EN in both read-only and Administrator
views; verify all labels change immediately, unsaved Administrator form values
remain, and no local-MQTT controls appear; then verify role behavior and module
toggle interaction. This evidence does not complete the full objective or
TASK-067.
