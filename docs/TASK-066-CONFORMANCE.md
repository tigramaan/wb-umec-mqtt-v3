# TASK-066 HomeUI Extension Conformance Notes

This implementation is repo-only. It does not deploy to, restart, or mutate a
physical WirenBoard controller.

Release validation targets package version `0.2.6`, a strict upgrade from the
currently deployed `0.1.1` package.

## HomeUI Extension

- The package installs a trusted HomeUI extension manifest at
  `/usr/share/wb-mqtt-homeui/extensions.d/umec-mqtt-v3.json`.
- HomeUI route is exactly `integrations/umec-mqtt-v3`.
- The extension asset is a same-origin bundled module at
  `/usr/share/wb-mqtt-homeui/extensions/umec-mqtt-v3/entry.js`.
- The agent exposes its extension API only on
  `/run/wb-umec-mqtt-v3-agent/homeui.sock`.
- Manifest API allowlist is limited to `GET /status`, `GET /config`,
  `GET /modules`, `PUT /config`, and `PUT /modules`.
- Non-GET requests require HomeUI `admin` role. Reads require authenticated
  HomeUI role context. Missing or wrong `X-Homeui-Extension-Id` and
  `X-Homeui-User-Role` headers are rejected by the agent.
- The socket trust boundary is Linux file permissions plus HomeUI backend
  mediation. A process that can connect to the socket can spoof forwarded
  headers, so package/service permissions keep the socket under `/run` with
  non-public mode and no TCP listener.
- No browser token, separate password, raw bind host, raw socket path,
  endpoint limits, or technical transport settings are shown in the operator UI.

## Configuration And Migration

- Existing platform and local MQTT credentials are preserved in the secret
  generation store.
- Legacy `web.host`, `web.port`, and secret web token values are ignored on
  load and are not written by new saves.
- Public config now stores `web.enabled`, `web.socket_path`, and
  `module_policy`.
- `module_policy` defaults to `physical_default=true`,
  `service_default=false`, and empty per-device overrides.
- Legacy `selected_modules` input is accepted as one-time migration input and
  becomes positive module-policy overrides.
- Config writes still use the crash-consistent public+secret generation store:
  both files are validated, durably staged, atomically selected by a pointer,
  and never written with secrets in the public file.

## Module Publication

- Real WB physical devices publish by default. Physical means controller
  built-in I/O (`wb-gpio`, `wb-adc`) or real serial/Modbus hardware identified
  by WB driver/type/name/id facts, such as `WB-MSWv4 #137`.
- Known service devices such as `system`, `network`, `alarms`, `buzzer`,
  `hwmon`, `knx`, `metrics`, `power_status`, `wbrules`, `codex_exec`,
  `codex_patch_service`, `system__networks__*`, and
  `system__wb_cloud_agent__*` are discovered for the table but are not
  published unless explicitly enabled.
- Other virtual or unknown entities are classified as `other` and are off by
  default when hardware evidence is insufficient.
- The actual inventory, state, and command map use the same policy, so disabled
  modules are absent from inventory/state and cannot receive commands through
  the bridge.
- Existing module-policy overrides and legacy `selected_modules` migration
  overrides are preserved and still win over defaults. On upgrade to `0.2.1`,
  previously auto-published service or unknown modules are excluded from new
  inventory unless explicitly overridden on.
- Existing OpenRemote children are not deleted by this agent. After inventory
  excludes a module, the bridge can naturally mark stale children missing or
  offline while retaining history.

## Package

- The agent has one direct HomeUI dependency: `wb-mqtt-homeui (>= 2.238.3)`.
  `wb-homeui-backend (= 2.238.3)` is selected transitively by that compatible
  HomeUI package and is not duplicated in the agent's control metadata.
- The built artifact is `wb-umec-mqtt-v3-agent_0.2.6_all.deb`; do not publish
  this HomeUI extension package as `0.1.1`.
- No fallback public port or standalone admin UI is installed.
- The systemd unit creates `/run/wb-umec-mqtt-v3-agent` for the socket.
- Fresh configure enables and starts `wb-umec-mqtt-v3-agent.service`; upgrade
  configure restarts it when enabled/running. Debian's systemd helpers preserve
  an administrator-disabled service, obey `policy-rc.d`, and the package does
  not unmask an explicitly masked unit. Helper failures are non-fatal so
  non-systemd and chroot installs remain configurable and can be diagnosed by
  the operator.

## Operator Installation / Установка оператором

When the UMEC/WB APT source provides the declared dependencies, installation is
one application artifact and one command:

```bash
apt install ./wb-umec-mqtt-v3-agent_0.2.6_all.deb
```

APT selects `wb-mqtt-homeui` and its exact matching `wb-homeui-backend`. The
agent artifact is not a standalone/static `.deb`. / Когда зависимости доступны
в APT-репозитории UMEC/WB, оператор устанавливает один прикладной артефакт одной
командой; HomeUI и точная версия backend подтягиваются APT автоматически.

An embedded “mega-deb” is intentionally not used. Shipping foreign `.deb` files
inside the agent or calling `apt`/`dpkg` from maintainer scripts bypasses the APT
solver and breaks Debian upgrade/rollback and package ownership. / Встроенный
«mega-deb» намеренно не используется: он обходит APT solver и ломает штатные
обновление, откат и владение файлами пакетов.

## Remaining Acceptance

- Local tests/builds cover the socket API, role guards, redaction, module
  policy, package manifest, and setup behavior where the development
  environment permits.
- Physical acceptance still remains: install the built package on a compatible
  WirenBoard/HomeUI image during an approved maintenance window and verify that
  HomeUI loads `integrations/umec-mqtt-v3`, the backend can connect to the UDS,
  and OpenRemote reflects excluded modules as missing/offline rather than
  deletion.
