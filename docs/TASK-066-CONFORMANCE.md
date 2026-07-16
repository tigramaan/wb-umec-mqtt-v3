# TASK-066 HomeUI Extension Conformance Notes

Release validation originally targeted package version `0.2.12`; WB-2606 compatibility validation targets `0.4.23`. These notes include
sanitized completed live evidence; this documentation update itself does not
deploy, restart, or mutate controller, MQTT, or OpenRemote state.

## HomeUI Extension

- The package installs a HomeUI extension manifest and custom-menu entry at
  `/usr/share/wb-mqtt-homeui/custom-menu/umec-mqtt-v3-navigation.json`
  and serves the page through the package nginx include.
- HomeUI route is exactly `integrations/umec-mqtt-v3`; the trusted manifest
  resolves it to the same-origin `/integrations/umec-mqtt-v3/` page.
- The extension asset is a same-origin bundled module at
  `/usr/share/wb-mqtt-homeui/extensions/umec-mqtt-v3/entry.js`.
- The agent exposes its extension API only on
  `/run/wb-umec-mqtt-v3-agent/homeui.sock`.
- The nginx proxy exposes only the integration API namespace to the agent Unix socket;
  the agent keeps the same method-level guards for status, config, modules,
  activation and local identity reset endpoints.
- Non-GET requests require HomeUI `admin` role. Reads require HomeUI context.
  WB-2606 systems without configured HomeUI users are intentionally open; the
  compatible HomeUI backend supplies their effective `admin` role to the
  same-origin extension proxy. A missing role after a successful auth request
  remains a `401`; nginx never invents a role. Once users exist, only the
  verified session or configured autologin user supplies the role.
  the nginx include marks that stock open-access mode as admin through an explicit
  fallback header while keeping the Unix-socket trust boundary.
- The socket trust boundary is Linux file permissions plus HomeUI backend
  mediation. A process that can connect to the socket can spoof forwarded
  headers, so package/service permissions keep the socket under `/run` with
  non-public mode and no TCP listener.
- No browser token, separate password, raw bind host, raw socket path,
  endpoint limits, or technical transport settings are shown in the operator UI.
- HomeUI configuration shows and accepts only the platform host, port, tenant,
  device id, TLS, and platform credentials. Local MQTT, CA file, insecure TLS,
  raw limits, and web transport changes are ignored at this API boundary.
- Initial extension language follows the HomeUI locale: `en*` selects English,
  while Russian, missing, and unknown locales safely select Russian. A compact,
  accessible RU/EN control switches all catalog-backed extension strings
  immediately for read-only and Administrator roles without reload or config
  mutation, and preserves unsaved form values.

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

## Telemetry Truthfulness

- Retained WB control values are treated as the broker's current last-known
  values and included in mode `1` state. A control with no observed value is
  omitted rather than serialized as an empty or null reading.
- Agent/platform start, each successful inventory publication, and a HomeUI
  module-policy change request a full mode `1` state. The request is cleared
  only after platform MQTT accepts the state publish.
- The first snapshot waits for the local broker's retained-topic burst to
  settle. Scheduler runs are serialized, and generation checks preserve local
  changes that arrive during publish admission instead of clearing them with
  an older cursor.
- Published modules represented only by retained WB error metadata remain in
  inventory and state even with no controls or scalar readings. Canonical WB
  model and Modbus slot IDs provide the physical classification needed when no
  other retained discovery metadata exists.
- WB aggregate JSON metadata and legacy metadata subtopics feed the same
  snapshot. Native WB device IDs remain the v3 module IDs.
- Device error flag `r` produces `online=0` and `device_failure`; control flag
  `r` produces `sensor_disconnected`. Read-period flag `p` produces explicit
  `device_stale`/`sensor_stale`. The last good sensor value remains in full
  snapshots beside the active error, as required by WB conventions.
- A device-level stale-only `p` condition remains connected but is never
  reported healthy: `device_stale` is active. A device-level `r` condition is
  never reported online.
- Error metadata changes do not create inventory churn. Active and cleared
  errors are emitted as mode `0` transitions; startup, inventory refresh, and
  reconnect mode `1` snapshots bypass the value/error delta tracker.
- A redacted state-publish event and HomeUI status evidence expose only mode,
  module count, and module IDs. They never include readings, error details,
  credentials, or raw MQTT payloads.

## Package

- The agent has one direct HomeUI dependency: `wb-mqtt-homeui (>= 2.208.1+wb101.umec1)`.
  Stock `2.208.1-wb101` has no route for package-owned integration pages. The
  custom HomeUI package is built from that stock source with only the manifest,
  route and proxy contract.
  `wb-homeui-backend` remains selected transitively.
- The built artifact for this compatibility package is
  `wb-umec-mqtt-v3-agent_0.4.23_all.deb`; do not publish this package as a
  legacy `0.1.x` artifact.
- No fallback public port or standalone admin UI is installed.
- The systemd unit creates `/run/wb-umec-mqtt-v3-agent` for the socket.
- Fresh configure enables and starts `wb-umec-mqtt-v3-agent.service`; upgrade
  configure restarts it when enabled/running. Debian's systemd helpers preserve
  an administrator-disabled service, obey `policy-rc.d`, and the package does
  not unmask an explicitly masked unit. Helper failures are non-fatal so
  non-systemd and chroot installs remain configurable and can be diagnosed by
  the operator.

## Completed Live Conformance Evidence

- `wb-umec-mqtt-v3-agent_0.4.23_all.deb` was installed through Debug USB SSH on
  the physical WirenBoard after updating the controller to WB-2606. The
  installed artifact SHA-256 is
  `c17097cbc201137e7416d0fee24af30f806951a691d6973a333c940ae2e5d505`.
- After the upgrade, the agent service is active and its HomeUI Unix socket
  exists. The installed entry bundle contains the RU/EN language control and
  has no `local_mqtt`, `localHost`, or `localPort` fields.
- After the upgrade, bridge health remains ready with all three MQTT
  connections and the OpenRemote HTTP connection connected.
- Read-only OpenRemote evidence confirms that the provisioned PLC root is a
  parent of separate present/online ThingAsset children: `WB-MSW v.4 137`
  (`WB-MSWv4`), `ADCs` (`wb-adc`), `wb-gpio`, and `CHINT DDSU666`
  (`wb-modbus-0-0`). Retained historical service children are missing/offline,
  as required by the new default service policy.
- The root has no module-prefixed telemetry. Current ADC telemetry continues
  with a value, freshness, and timestamps; readable history also remains
  available.

## Operator Installation / Установка оператором

When the UMEC/WB APT source provides the declared dependencies, installation is
one application artifact and one command:

```bash
apt install ./wb-umec-mqtt-v3-agent_0.4.23_all.deb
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

- Local tests/builds cover raw retained WB snapshots for `WB-MSW v.4 137` and
  `CHINT DDSU666`, full refresh semantics, timestamps, `r`/`p` availability,
  preserved last-good values, socket API, role guards, redaction, package
  custom-menu/nginx integration, and setup behavior.
- Visual acceptance must additionally confirm that English and Russian HomeUI
  locales select the matching initial language, the RU/EN control is compact,
  keyboard operable, and switches every label immediately in both read-only and
  Administrator views without losing unsaved Administrator form values.
- Automated browser access to the real HomeUI page at desktop and mobile sizes
  is blocked by its enterprise-network policy, so visual acceptance is not
  passed. Manually open the native WirenBoard HomeUI, use the UMEC MQTT v3 menu
  item at `integrations/umec-mqtt-v3/`, and confirm the language acceptance
  point above, no local-MQTT controls,
  verified role behavior, responsive layout, and module toggle interaction.
- The completed package, service, bridge, and read-only OpenRemote evidence does
  not complete the full objective or TASK-067.

- `wb-umec-mqtt-v3-agent_0.4.23_all.deb` SHA256: `4f1ff0e33d7dc9ffd38227e9687bc22aeab42f8751092236310fd0a0718752a1`.
