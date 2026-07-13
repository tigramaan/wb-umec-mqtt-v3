# TASK-069B Selective Control Publication

## Contract

Device publication remains controlled by `module_policy`; physical modules are
on by default, services and other discovered entities are opt-in. Control policy
is evaluated only after that device-level decision. A published module with no
selected controls remains a module with an empty model schema and a full-state
hub entry containing its module online/error state.

Each selected sensor or writable parameter appears in exactly one of the
existing v3 `sensorsSchema` or `parametersSchema` maps. Its schema metadata has
the stable native WB control ID in `sourceId` and this value policy:

```json
{
  "publishPolicy": {
    "heartbeatSec": 60,
    "threshold": 0
  }
}
```

`threshold` is emitted only for a numeric schema. Selected boolean, text, and
base64 controls have `heartbeatSec` and exact-change behavior but no threshold.
Selected commands have `sourceId` and the existing empty argument declaration;
they have no heartbeat or threshold. Different selected sets or value policies
on devices with the same native model receive distinct model codes, preventing
one shared model schema from becoming a union of controls that are not selected
on every module.

Full snapshots include each selected control with a retained/current value.
Delta publication compares numeric values with the last MQTT-admitted value and
emits when the absolute difference is at least the configured threshold. Zero
means any numeric difference. Other value types compare exactly. A changed
control/device error or online state emits independently. Heartbeat expiry
resends the retained current value in the normal state field and does not create
any source measurement-time field. Failed MQTT admission does not advance value
or heartbeat cursors.

Unselected controls are absent from schemas, state values, state errors, and the
command/parameter routing map. Any module or control policy change resets the
publication tracker and schedules inventory followed by a full state.

## Configuration and migration

Public configuration adds:

```json
{
  "control_policy": {
    "default_selected": true,
    "default_heartbeat_sec": 60,
    "devices": {
      "WB-MSWv4": {
        "Temperature": {
          "selected": true,
          "heartbeat_sec": 120,
          "threshold": 0.5
        }
      }
    }
  }
}
```

The device and control map keys are native stable IDs. Overrides are sparse;
omitting the entire section or a control entry resolves to selected, 60 seconds,
and numeric threshold zero. This preserves every control published before the
upgrade. Existing `module_policy` and `selected_modules` migration behavior is
unchanged. The control policy is committed with the public configuration and
secret file through the existing crash-consistent generation pointer.

Configuration parsing bounds IDs and collection sizes, rejects unknown fields,
requires heartbeat from 1 through 86400, and rejects non-finite or negative
thresholds. The HomeUI mutation boundary additionally resolves live discovery,
rejects unknown/duplicate controls, and rejects heartbeat/threshold fields for
commands or threshold fields for non-numeric controls before any write.

## HomeUI and security

The existing `integrations/umec-mqtt-v3` extension and Unix socket add only
`GET /controls` and `PUT /controls`. All authenticated HomeUI roles may read.
Only verified `admin` role requests may write. The existing same-origin proxy,
extension ID check, request size/thread bounds, and no-store responses remain in
effect. Neither endpoint exposes credentials, local MQTT settings, bind hosts,
Unix paths, tokens, or raw runtime limits.

The device table retains its independent publication switch and adds an explicit
control action. The control view supports search, filtered bulk selection,
stable IDs, WB type/kind, current availability/error state, responsive numeric
inputs, loading/error/save states, keyboard-native controls, and complete EN/RU
catalogs. Saving controls never changes `module_policy`.

## Verification scope

Automated regressions cover default migration and malformed policy, selected-only
inventory/model/state/errors/command routing, empty selected sets, thresholds,
exact change, heartbeat scheduling, MQTT-admission cursors, policy resets, HTTP
roles/redaction/validation, static EN/RU parity and responsive control-editor
markers, package content, reproducibility, and Python 3.9 syntax. No physical
controller install, service restart, platform traffic, or browser visual
acceptance is part of this coding run.
