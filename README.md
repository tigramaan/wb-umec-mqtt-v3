# WB UMEC MQTT v3 Agent

[Русский](#русский) · [English](#english) · [Website](https://tigramaan.github.io/wb-umec-mqtt-v3/) · [Releases](https://github.com/tigramaan/wb-umec-mqtt-v3/releases)

Open-source agent that connects a Wiren Board controller and its local MQTT devices to an UMEC platform using the UMEC MQTT Connector Protocol v3.

- Native Wiren Board HomeUI integration
- OAuth 2.0 Device Authorization Flow
- mTLS platform connection
- Selective publication of devices and controls
- Debian package and systemd service
- MIT license

## Русский

Агент читает устройства и каналы из локального WB MQTT broker и публикует их в UMEC по протоколу UMEC MQTT Connector v3. Подключение выполняется через стандартный Device Flow: приватный ключ создаётся на контроллере, а выданная identity использует mTLS.

### Совместимость

- Wiren Board с Debian Bullseye и Python 3.9+
- `wb-mqtt-homeui` версии `2.238.6`
- архитектура пакета: `all`
- версия агента: `0.6.3`

Compatibility gate намеренно отклоняет другие версии `wb-mqtt-homeui`, даже если номер версии выше. Это защищает native extension contract от несовместимых изменений.

### Быстрая установка

Запустите на самом контроллере Wiren Board:

```bash
curl -fsSL https://tigramaan.github.io/wb-umec-mqtt-v3/install.sh | sudo sh
```

Скрипт проверяет модель окружения, точную версию HomeUI и SHA-256 пакета перед установкой. Для ручной установки с просмотром каждого шага используйте [подробную инструкцию на русском](docs/guide.ru.md).

После установки:

1. Откройте Wiren Board HomeUI.
2. Перейдите в `Интеграции → UMEC MQTT v3`.
3. Укажите HTTPS-адрес платформы.
4. Откройте предложенную страницу авторизации и подтвердите короткий код.
5. Дождитесь статусов локального MQTT и платформы `Подключено`.

### Проверка

```bash
systemctl status wb-umec-mqtt-v3-agent --no-pager
journalctl -u wb-umec-mqtt-v3-agent --since "10 min ago" --no-pager
test -S /run/wb-umec-mqtt-v3-agent/homeui.sock
```

Секреты, device code, OAuth tokens, CSR и приватный ключ не должны появляться в журналах.

### Документация

- [Полное руководство пользователя](docs/guide.ru.md)
- [Контракт Device Flow](docs/DEVICE-FLOW-SPEC.md)
- [Доступ к лабораторному контроллеру по USB](docs/CONTROLLER-USB-ACCESS.md)
- [Политика безопасности](SECURITY.md)
- [Участие в разработке](CONTRIBUTING.md)

## English

The agent reads devices and controls from the local WB MQTT broker and publishes them to UMEC through the UMEC MQTT Connector Protocol v3. Provisioning uses the standard OAuth 2.0 Device Authorization Flow: the private key is generated on the controller and the issued identity connects over mTLS.

### Compatibility

- Wiren Board running Debian Bullseye and Python 3.9+
- `wb-mqtt-homeui` version `2.238.6`
- package architecture: `all`
- agent version: `0.6.3`

The compatibility gate intentionally rejects other `wb-mqtt-homeui` versions, including newer ones, to protect the native extension contract.

### Quick install

Run on the Wiren Board controller:

```bash
curl -fsSL https://tigramaan.github.io/wb-umec-mqtt-v3/install.sh | sudo sh
```

The installer checks the environment, the exact HomeUI version, and the package SHA-256 before installation. For a reviewable manual flow, use the [detailed English guide](docs/guide.en.md).

After installation:

1. Open Wiren Board HomeUI.
2. Go to `Integrations → UMEC MQTT v3`.
3. Enter the HTTPS platform address.
4. Open the displayed authorization page and confirm the short code.
5. Wait until both local MQTT and platform statuses are `Connected`.

### Verification

```bash
systemctl status wb-umec-mqtt-v3-agent --no-pager
journalctl -u wb-umec-mqtt-v3-agent --since "10 min ago" --no-pager
test -S /run/wb-umec-mqtt-v3-agent/homeui.sock
```

Secrets, device codes, OAuth tokens, CSRs, and private keys must never appear in logs.

### Documentation

- [Complete user guide](docs/guide.en.md)
- [Device Flow contract](docs/DEVICE-FLOW-SPEC.md)
- [Laboratory USB controller access](docs/CONTROLLER-USB-ACCESS.md)
- [Security policy](SECURITY.md)
- [Contributing](CONTRIBUTING.md)

## Development

```bash
python -m pip install -e .
python -m pytest -q
```

Build a deterministic release from an immutable Git commit:

```bash
python tools/release.py --revision HEAD --output-dir dist/release
```

The release builder performs two independent builds and publishes the result only if the package, manifest, and checksums are identical.

## License

[MIT](LICENSE) © 2026 UMEC
