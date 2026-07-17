# P31 acceptance evidence

Release `0.5.19` preserves the P24 simplified main UI, channel threshold and
heartbeat policy, `DeviceInfo.displayName`, and the exact
`wb-mqtt-homeui (= 2.238.4)` dependency. The extension has no diagnostics,
technical connection fields, bearer UI, or public/legacy `:8088` route.

`tests/homeui_browser_test.mjs` launches Chromium with
`--remote-debugging-port=0` and its isolated `DevToolsActivePort` profile. It
loads the packaged production `entry.js`, waits for bounded DOM/API conditions,
and verifies exact publication, control-policy, role and disconnect payloads and
states in RU and EN. The visual run covers nine required viewports. Main and
controls states cover both languages and both roles; the destructive modal and
busy states correctly list only `admin` as applicable. Loading and error frames
are captured while those states are actually present in the DOM. `REPORT.json`
contains the expected state and measured assertions for every screenshot.

The release package is built twice from separate `git archive` exports of the
release commit with a fixed `SOURCE_DATE_EPOCH`. The manifest hashes only files
from that tracked export and records `clean: true` only with the explicit export
revision proof. A regression test injects ignored `__pycache__`/`.pyc` data and
proves that neither the package bytes nor `inputs_sha256` changes.

Physical install, service/socket checks, Administrator and Operator checks in
the stock HomeUI shell, and platform-side MQTT/publication observation remain
live prerequisites. No deploy or live controller/platform mutation is part of
this repository acceptance run.
