# WB UMEC MQTT v3 Agent

Installable WirenBoard agent for publishing controller and device telemetry to
the UMEC platform through the UMEC MQTT Connector Protocol v3.

The package preserves the local UMEC Agent v1 control surface in WirenBoard
Web UI (`umec_agent` virtual device, `umec-agent.service`, and
`http://127.0.0.1:8088/api/status`) while replacing the cloud protocol with
UMEC MQTT v3.

## What It Does

- Reads native WirenBoard MQTT topics from the local broker.
- Builds a controller inventory with physical WB devices as child modules.
- Publishes JSON-RPC v3 `inventory` and `state` messages to the UMEC platform.
- Subscribes to v3 platform-to-device `commands` and `config` messages.
- Applies supported write commands back to local WB controls.
- Exposes a local status HTTP API used by the preserved WirenBoard UI.
- Ships a Debian package layout for clean WirenBoard installation.

## Runtime Topics

Device to platform:

```text
<tenant>/<deviceId>/d2p
```

Platform to device:

```text
<tenant>/<deviceId>/p2d
```

Messages use JSON-RPC 2.0, QoS 1, retain disabled.

## Install On WirenBoard

Build the package on Linux:

```bash
python3 tools/build_deb.py
sudo apt install ./dist/wb-umec-mqtt-v3-agent_0.1.0_all.deb
```

Configure the platform connection:

```bash
sudo umec-agent-setup \
  --host iot.umec.space \
  --port 8883 \
  --tenant tenant-a \
  --device-id wb-aw4otjo3-v3 \
  --username tenant-a__wb-aw4otjo3-v3 \
  --password 'set-real-password'
```

Start the service:

```bash
sudo systemctl enable --now umec-agent
```

Check local status:

```bash
curl http://127.0.0.1:8088/api/status
```

## Development

Run unit tests:

```bash
python -m pytest
```

Build a Debian artifact:

```bash
python tools/build_deb.py
```

The build script writes `dist/wb-umec-mqtt-v3-agent_0.1.0_all.deb`.

## Security Boundaries

- Tenant and device identity are taken from local provisioning config.
- Secrets live in `/etc/umec/umec-agent.secret.json` with mode `0600`.
- Logs must not include passwords or tokens.
- The agent writes only local WB control `/on` topics for mapped commands.
- Production broker ACLs must still restrict each device to its own D2P/P2D
  topics.
