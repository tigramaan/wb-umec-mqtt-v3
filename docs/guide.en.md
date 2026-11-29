# WB UMEC MQTT v3 Agent — user guide

[Русская версия](guide.ru.md) · [Home](../README.md) · [Website](https://tigramaan.github.io/wb-umec-mqtt-v3/)

## 1. Purpose

The agent connects a Wiren Board controller and selected local MQTT devices to an UMEC platform. It:

- reads inventory and state from the local WB MQTT broker;
- publishes selected devices and controls through the UMEC MQTT Connector Protocol v3;
- accepts authorized platform commands;
- adds an `Integrations → UMEC MQTT v3` entry to stock Wiren Board HomeUI;
- provisions the controller through OAuth 2.0 Device Authorization Flow;
- uses the issued identity and mTLS for subsequent connections.

The page opens on the standard HomeUI port at `/umec-mqtt-v3/`. Nginx talks to the agent through `/run/wb-umec-mqtt-v3-agent/homeui.sock`. User, Operator and Administrator roles can view the page. Administrator access is required to change settings.

## 2. Requirements

| Component | Requirement |
| --- | --- |
| Controller | Wiren Board 8, `wb-2609` |
| OS | Debian 13 Trixie |
| HomeUI | Stock `wb-mqtt-homeui` `2.248.1-wb104` or later within `2.248.1` |
| Privileges | root or `sudo` for installation |
| Controller network | HTTPS and MQTT TLS access to the platform |

Follow the [Wiren Board instructions](https://wiki.wirenboard.com/wiki/Wb-2609/en) for the Debian 13 update. Check the APT plan when moving from v0.6.3. Upgrading the package preserves the device profile. Removing the package triggers profile revocation.

Pre-install check:

```bash
cat /etc/wb-release
dpkg-query -W -f='${Version}\n' wb-mqtt-homeui
python3 --version
```

## 3. Quick install

Run on the controller:

```bash
curl -fsSL https://tigramaan.github.io/wb-umec-mqtt-v3/install.sh | sudo sh
```

The installer:

1. checks required system commands;
2. verifies the controller release and HomeUI version;
3. downloads the `.deb` and `SHA256SUMS` from GitHub Releases;
4. verifies the package filename and SHA-256;
5. installs the package with `apt-get`;
6. verifies the systemd service.

## 4. Reviewable manual installation

```bash
version=0.6.4
base="https://github.com/tigramaan/wb-umec-mqtt-v3/releases/download/v${version}"
deb="wb-umec-mqtt-v3-agent_${version}_all.deb"

curl --proto '=https' --tlsv1.2 -fLO "${base}/${deb}"
curl --proto '=https' --tlsv1.2 -fLO "${base}/SHA256SUMS"
grep "  ${deb}$" SHA256SUMS | sha256sum -c -
sudo apt-get install "./${deb}"
```

The checksum command must report `<package name>: OK`.

## 5. Connect with Device Flow

1. Open Wiren Board HomeUI.
2. Go to `Integrations → UMEC MQTT v3`.
3. Enter the HTTPS platform origin, for example `https://iot.example.com`.
4. Select `Continue`.
5. HomeUI displays an activation page and a short code.
6. Open the page in a browser, sign in to the intended account, and confirm the code.
7. Wait for completion. The controller generates a private key locally, receives a certificate, and connects over mTLS.

Never paste a device code, token, CSR, private key, or secret config into an issue or chat.

## 6. Select devices and controls

1. Select physical devices in the main integration view.
2. Open `Select controls` for a device.
3. Enable the controls that must be published.
4. Configure heartbeat for numeric controls when needed.
5. Save the configuration.

Enabling a control does not automatically enable its parent device. Offline and error-only devices remain visible for diagnostics.

## 7. Verify operation

```bash
systemctl is-enabled wb-umec-mqtt-v3-agent
systemctl is-active wb-umec-mqtt-v3-agent
systemctl status wb-umec-mqtt-v3-agent --no-pager
test -S /run/wb-umec-mqtt-v3-agent/homeui.sock
journalctl -u wb-umec-mqtt-v3-agent --since "10 min ago" --no-pager
```

HomeUI should show:

- local MQTT: connected;
- platform MQTT: connected;
- the issued identity;
- published devices and controls;
- the latest platform acceptance for inventory and state.

`local_accepted` means only that the payload reached the local MQTT client. Platform acceptance is tracked separately after a JSON-RPC `accepted: 1` response.

## 8. Upgrade and reinstall

Run the installer again for the desired version. Installation does not start Device Flow and does not modify the controller network profile. The existing identity and configuration are retained according to the package lifecycle contract.

After an upgrade:

```bash
systemctl restart wb-umec-mqtt-v3-agent
systemctl status wb-umec-mqtt-v3-agent --no-pager
```

## 9. Disconnect and remove

Use `Disconnect` in HomeUI. The agent first sends an idempotent revocation request signed with the active certificate. Local identity is removed only after durable platform acceptance.

Normal removal:

```bash
sudo apt-get remove wb-umec-mqtt-v3-agent
```

Break-glass local identity removal without platform confirmation is reserved for recovery and requires an explicit `WB_UMEC_FORCE_LOCAL_PURGE=1`.

## 10. Troubleshooting

### Service does not start

```bash
journalctl -u wb-umec-mqtt-v3-agent -b --no-pager
python3 -m json.tool /etc/umec/wb-umec-mqtt-v3-agent.json
```

Check the secret config permissions:

```bash
stat -c '%U %G %a %n' /etc/umec/wb-umec-mqtt-v3-agent.secret.json
```

Expected owner is `root` and mode is `600`.

### Platform connection fails

Check on the controller:

- DNS and system time;
- HTTPS/MQTT TLS endpoint reachability;
- TLS certificate chain;
- issued tenant/device ID;
- proxy or firewall restrictions;
- that Device Flow was completed with the intended account.

### Platform is connected but no data appears

Check:

- whether the device is selected;
- whether its controls are selected;
- retained values in local WB MQTT;
- device offline/error state;
- platform acceptance responses in HomeUI status.

## 11. Configuration and security

Public config:

```text
/etc/umec/wb-umec-mqtt-v3-agent.json
```

Secret config:

```text
/etc/umec/wb-umec-mqtt-v3-agent.secret.json
```

Secrets are accepted through a hidden prompt or `--password-stdin`, never through argv. Public and secret config use a crash-consistent generation store. Do not edit generation files manually.

Only explicit secure transport profiles are supported: TLS TCP MQTT and TLS WebSocket MQTT. Plain TCP and `ws` are not fallback options.

## 12. Links

- [GitHub](https://github.com/tigramaan/wb-umec-mqtt-v3)
- [Releases](https://github.com/tigramaan/wb-umec-mqtt-v3/releases)
- [Device Flow contract](DEVICE-FLOW-SPEC.md)
- [Security policy](../SECURITY.md)
- [MIT License](../LICENSE)
