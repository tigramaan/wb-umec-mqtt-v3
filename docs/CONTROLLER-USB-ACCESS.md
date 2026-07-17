# WirenBoard USB access runbook

This runbook records the supported local access path for the physical WirenBoard controller used in UMEC MQTT v3 acceptance tests.

## Scope

- Controller USB network address: `10.200.200.1`.
- Host-side USB network address used during tests: `10.200.200.2`.
- HomeUI and extension HTTP entrypoint: `http://10.200.200.1/`.
- Local WB MQTT broker: `10.200.200.1:1883`.
- This path does not require SSH access to the controller.

Do not treat SSH failure as a blocker for controller diagnostics when USB HTTP and local MQTT are reachable.

## Agent extension checks

Use the HomeUI extension proxy endpoints from the operator host:

```powershell
$base = 'http://10.200.200.1/api/extensions/umec-mqtt-v3'
Invoke-WebRequest -UseBasicParsing -Uri "$base/status"
Invoke-WebRequest -UseBasicParsing -Uri "$base/provisioning-status"
Invoke-WebRequest -UseBasicParsing -Uri "$base/modules"
```

Expected connected state:

- `localMqttConnected: true`;
- `platformMqttConnected: true`;
- `lastError: null`;
- `moduleCount` equals the number of modules published by policy.

## Local MQTT-RPC

WirenBoard RPC requests are published through the local broker. Use a unique client suffix in the request topic and listen for `/reply` topics:

```text
/rpc/v1/wbrules/Editor/List/<client-id>
/rpc/v1/wbrules/Editor/Save/<client-id>
/rpc/v1/wbrules/Editor/Remove/<client-id>
```

The request body is JSON-RPC-like:

```json
{"id": 1, "params": {}}
```

For file operations, use the `path` parameter, for example:

```json
{"id": 2, "params": {"path": "temporary-file.js"}}
```

Temporary rules used during diagnostics must be removed before acceptance finishes. A clean `Editor/List` result should contain only the operator-owned rules, normally `rules.js` on a clean controller.

## Retained topic cleanup

If a temporary local MQTT device was created during diagnostics, clear its retained topics explicitly and restart only the UMEC agent:

```text
/devices/<temporary-device>/#
```

Publish zero-byte retained messages to all retained topics under the temporary prefix. Then restart `wb-umec-mqtt-v3-agent.service` and verify that `/api/extensions/umec-mqtt-v3/modules` no longer contains the temporary device.

## Safe one-shot agent restart without SSH

When SSH is unavailable, a one-shot `wbrules` file may be used to restart only the UMEC agent:

```js
runShellCommand("systemctl restart wb-umec-mqtt-v3-agent.service");
```

Procedure:

1. Save the temporary file through `Editor/Save`.
2. Wait for the agent to restart.
3. Remove the temporary file through `Editor/Remove`.
4. Check `Editor/List` and confirm the temporary file is gone.
5. Check the extension status and modules endpoint.

Do not leave helper rules, virtual devices, retained diagnostic topics, passwords, tokens, activation codes, or package-transfer artifacts on the controller.

## Package transfer over USB

For local package installation tests, serve the `.deb` from the operator host on the USB network and download it from the controller via the one-shot rule path.

Example host-side server:

```powershell
