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
`POST /controls/query` and `PUT /controls`. The read-only query POST accepts an
exact JSON object containing one bounded native `deviceId`; all authenticated
HomeUI roles may read. Only verified `admin` role requests may write. The
existing same-origin proxy, extension ID check, request size/thread bounds, and
no-store responses remain in effect. Neither endpoint exposes credentials,
local MQTT settings, bind hosts, Unix paths, tokens, or raw runtime limits.

The query-free POST is a compatibility correction for the installed trusted
HomeUI proxy, which forwards the allowlisted path but drops URL query strings.
The earlier extension-internal `GET /controls?deviceId=...` call therefore
reached `/controls` without a device ID and returned HTTP 400. Version `0.2.14`
removes that broken UI contract without adding a compatibility route.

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

The regression release remains one `wb-umec-mqtt-v3-agent` deb using the trusted
HomeUI Unix socket. It adds no second package and no public TCP agent endpoint.

## Live acceptance evidence

The build from commit `666d732` produced
`wb-umec-mqtt-v3-agent_0.2.13_all.deb`. Before installation, 135 automated
tests, JavaScript syntax validation, Python compilation, and package checks
passed. These automated results are distinct from the following runtime
observations.

- A physical PLC was upgraded from `0.2.12` to `0.2.13`. Afterwards,
  `wb-umec-mqtt-v3-agent` was active, the platform and local MQTT connections
  were connected, and HomeUI used
  `/run/wb-umec-mqtt-v3-agent/homeui.sock`. The existing configuration was
  preserved.
- The HomeUI control API discovered 30 controls for `WB-MSWv4`, 10 numeric in
  the observed device state. A temporary administrator-only write set the
  `Temperature` threshold to `0.2` and heartbeat to `90` seconds and deselected
  `LED Glow Duration`; API readback confirmed the changes. The test was then
  reverted. Current control policy is at its defaults with no device entries or
  overrides.
- The OpenRemote child `WB-MSW v.4 137` reflected the policy metadata and,
  during the temporary test, omitted the selected-out reported/lifecycle
  attributes. Resetting the policy restored them. No assets or history were
  deleted.
- The root `WB AW4OTJO3 - v3 bridge` had module children, including
  `WB-MSW v.4 137`, rather than a flat module-prefix projection. A 24-hour
  query returned 933 existing ADC history datapoints. The disconnected
  `Temperature` input had no datapoints, as expected without a fresh reading.
- Proxy/runtime checks confirmed the package dependency
  `wb-mqtt-homeui (>= 2.238.3)`, a root-owned `0750` socket directory and `0660`
  socket, and installed-backend handling of trusted manifest directories and
  role-header proxying. No public agent TCP listener was present.
- The authenticated HomeUI config endpoint returned the populated connection
  view with host, tenant, and device ID plus only configured flags for password
  and username; it returned no secret values.
- Enabling publication for the optional `metrics` service added it to the PLC
  inventory/full state and made the existing `Metrics` OpenRemote child
  `present`. Disabling it restored the former inventory and default unpublished
  state; the same child was retained as `missing`, without deletion or history
  changes.

Interactive browser visual acceptance remains pending: enterprise policy blocks
the controlling in-app browser. That policy was not bypassed, and no browser
visual acceptance is claimed.

## Blocked visual acceptance

- **Blocker:** Interactive browser visual QA of the installed
  `integrations/umec-mqtt-v3` HomeUI page cannot be run from the supervising
  Codex session because its in-app browser is blocked by enterprise policy.
- **Components:** Installed extension entry
  `packaging/root/usr/share/wb-mqtt-homeui/extensions/umec-mqtt-v3/entry.js`,
  manifest/proxy route, and physical controller `10.200.200.1`.
- **Completed attempts/evidence:** Package/runtime/API, authenticated proxy,
  config redaction, module and control policy changes, OpenRemote projection,
  and live datapoint history were verified. Visual QA has not passed.
- **Prohibited workaround:** Do not use alternate browser automation,
  Playwright/CDP, direct HTTP rendering, or a policy bypass as a substitute for
  interactive visual QA.
- **Smallest owner decision:** Either open the page in a normal authenticated WB
  WebUI browser and confirm the listed visual checks, or provide an approved
  interactive browser session for the check.
