# P35 acceptance evidence

Release `0.5.20` preserves the P24 simplified main UI, channel threshold and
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

`tools/release.py` resolves a commit itself, builds twice from independent
`git archive` exports with the commit timestamp as `SOURCE_DATE_EPOCH`, and
checks every exported blob and tracked input against `git ls-tree` and
`git show`. It compares both package and wrapper-created manifest bytes before
atomically publishing the package, manifest and `SHA256SUMS`. Caller provenance
assertions are not accepted. Regression tests cover worktree junk exclusion and
fail-closed extra, tampered and revision-mismatched exports.

Physical install, service/socket checks, Administrator and Operator checks in
the stock HomeUI shell, and platform-side MQTT/publication observation remain
live prerequisites. No deploy or live controller/platform mutation is part of
this repository acceptance run.
