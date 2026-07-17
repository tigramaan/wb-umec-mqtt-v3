# P24 HomeUI UI/UX acceptance and traceability

P24 is a controller-side package only. It does not authorize production/WB
deployment or changes to the platform repository.

| Requirement | Acceptance | Verification |
| --- | --- | --- |
| P24-REQ-01 Typography | The extension root uses HomeUI variables where available and the native sans-serif fallback stack. Letter spacing is zero. | Static CSS test and visual report. |
| P24-REQ-02 Navigation | Connected UI opens on `Devices and channels` / `Устройства и каналы`; `Connection` is present only while disconnected, connecting, or failed; Help is always present. | State-matrix DOM tests. |
| P24-REQ-03 Connection state | Exactly one of Connected, Connecting, Disconnected, or Error is rendered, with one optional short reason. Local/platform transport states are never concatenated. | State-matrix DOM tests. |
| P24-REQ-04 Publication summary | Summary reads `Publishing devices: X of Y` / `Публикуется устройств: X из Y`. Error/stale summaries appear only when non-zero. | Exact-label tests. |
| P24-REQ-05 User-only surface | Connected main DOM contains no device ID, tenant, transport, TLS, authentication, ACK, host, port, or advanced diagnostics/config form. These remain available through API/log/support mechanisms. | Forbidden-marker DOM/static tests. |
| P24-REQ-06 Disconnect action | Connected activation UI exposes one secondary destructive `Disconnect from platform` action. It opens the extension-owned RU/EN accessible modal (Cancel/Disconnect, focus trap, Escape, busy/disabled, retained request error); no browser `window.confirm` is used. Connect and disconnect actions are mutually exclusive, and the action is unavailable to operators. | Deterministic Chromium interaction tests, static contract, and real modal/busy screenshots. |
| P24-REQ-07 Device decisions | Every device has one labelled `Publish` toggle. `Configure channels` is visible only for a published device. No technical stable ID is shown in the device list. | Interaction/state tests. |
| P24-REQ-08 Responsive/accessibility | Primary actions are at least 44 px high; labels do not wrap or clip; focus-visible, disabled and busy states are present; at widths from 320 px upward device rows stack without body overflow. | CSS/DOM checks and local visual QA at the required viewport matrix. |
| P24-REQ-09 Localization | All visible RU/EN strings come from matching message keys and UTF-8 source contains no mojibake. | i18n key parity and encoding tests. |
| P24-REQ-10 Controller naming | Root DeviceInfo carries a stable human controller display name derived from verified hostname/model/serial inputs, separately from logical device ID. A dev UUID is never used to synthesize the name. | Protocol unit tests for precedence, bounds, and ID separation. |

## Live validation gate

The local extension harness loads the production `entry.js` and provides deterministic behavioral and visual DOM evidence. Final installed-HomeUI screenshots and network,
console, focus, and overflow checks inside the real WB HomeUI are mandatory after
an explicitly authorized deployment. They are not part of this packet.
