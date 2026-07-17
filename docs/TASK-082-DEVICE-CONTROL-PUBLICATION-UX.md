# TASK-082 Device and control publication policy UX

P24 clarification and acceptance are recorded in
[`P24-UI-UX-ACCEPTANCE.md`](P24-UI-UX-ACCEPTANCE.md). P24 replaces ambiguous
connect/disconnect row buttons with a publication toggle and removes transport
implementation details from the connected user surface.

## Implemented contract

The Devices page presents publication as one state-dependent action: a
published device can only be disconnected and an unpublished device can only
be connected. This publication state is independent of WB online/offline
state. Discovery remains the source of the table, so offline and error-only
devices are not removed.

The control editor keeps sensors, writable parameters, and commands as
independently selectable native WB control IDs. Selected measured/reported
controls expose the resolved `heartbeatSec` default and numeric controls expose
the resolved non-negative threshold. Commands expose neither value-policy
field. The API mutation boundary remains admin-only and validates discovery,
duplicates, kinds, numeric values, and bounds before committing the existing
crash-consistent config pair.

Each control summary includes `lastSource` (`wb_live`, `wb_retained`, or
`unknown`), an ISO-8601 UTC `receivedAt` for the last value, and
`platformRetention`. The latter describes publication policy, not an invented
platform acknowledgement: `publishing` means selected; `retained_not_deleted`
means deselection retains any existing platform asset and history. The UI
shows this context for online, offline, stale, and disconnected controls.

An empty control view always identifies one of three conditions: the query
failed, the discovered device currently has metadata/error only and reports no
controls, or the current search matches none. All messages and actions have EN
and RU catalog entries.

Changing either module or control policy uses the existing config callback,
which resets publication tracking and marks inventory and full state dirty.
The following inventory describes the selected schema while omitted modules or
controls remain platform-retained; this agent never issues asset/history delete
operations.

## Security boundaries

TASK-082 adds no endpoint and does not change the trusted HomeUI Unix-socket
boundary. Reads remain available to authenticated HomeUI roles; module and
control writes require the verified admin role. Responses contain no MQTT
credentials, OAuth tokens, private keys, browser bearer token, bind address,
or socket path. TASK-069 metadata remains authoritative: published schema
entries retain native `sourceId` and validated `publishPolicy` metadata.

## Traceability

| Requirement | Implementation | Automated verification |
| --- | --- | --- |
| State-dependent connect/disconnect action | HomeUI `deviceRow` | `test_web_static.py` |
| Offline/error-only inventory remains visible | `WirenBoardSnapshot.discovered_devices`, summaries | `test_local_wb.py` |
| Independent sensor/parameter/command selection and defaults | config, HTTP validation, protocol schemas | `test_config.py`, `test_http.py`, `test_protocol.py` |
| Source, receipt time, retention status | `ControlState`, `control_summaries`, HomeUI `controlRow` | `test_local_wb.py`, `test_web_static.py` |
| No deletion; inventory/full-state trigger | `AgentService._config_updated` | `test_service.py`, `test_protocol.py` |
| Precise empty-control diagnostics | HomeUI control loading/rendering | `test_web_static.py` |
| RU/EN parity, admin guard, no browser secret/token | HomeUI/API boundary | `test_web_static.py`, `test_http.py` |

## Remaining live gate

Automated repository verification does not constitute production acceptance.
On an approved controller, an operator still needs to confirm the installed
HomeUI layout in RU and EN and observe connect/disconnect, offline source/time,
and retained platform assets/history without bypassing normal deployment and
change-control procedures.
