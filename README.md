# WB UMEC MQTT v3 Agent

Агент для контроллеров Wiren Board. Он читает устройства и каналы из локального
WB MQTT broker и публикует их в UMEC platform по UMEC MQTT Connector Protocol
v3.

Пакет устанавливает:

- systemd service: `wb-umec-mqtt-v3-agent`;
- setup CLI: `wb-umec-mqtt-v3-agent-setup`;
- пункт штатного меню Wiren Board HomeUI:
  `integrations/umec-mqtt-v3/`;
- встроенный раздел помощи в основной интеграции;
- Unix socket для HomeUI proxy:
  `/run/wb-umec-mqtt-v3-agent/homeui.sock`.

Агент не открывает публичный HTTP-порт и не имеет отдельной web-админки.
Оператор работает через штатный Wiren Board WebUI.

## Подключение через Device Authorization

1. Скопировать `.deb` на контроллер.
2. Подключить подписанный UMEC APT-репозиторий, содержащий согласованную пару
   `wb-mqtt-homeui` и `wb-homeui-backend` точной версии `2.238.6` с native
   extension contract v1. Другие версии намеренно отклоняются compatibility
   gate, даже если их номер выше.
3. Установить единственный пакет агента:

```bash
apt install ./wb-umec-mqtt-v3-agent_0.6.3_all.deb
```

4. Открыть `Интеграции → UMEC MQTT v3`, ввести только HTTPS-адрес платформы,
   например `https://iot.company.example`, и нажать «Продолжить».
5. Открыть показанную страницу активации, сверить короткий код и подтвердить
   подключение. Контроллер сам создаст закрытый ключ, получит сертификат и
   подключится по mTLS. Код, OAuth-токены, CSR и ключ не выводятся в журнал.

6. Проверить сервис:

```bash
systemctl status wb-umec-mqtt-v3-agent --no-pager
journalctl -u wb-umec-mqtt-v3-agent --since "10 min ago" --no-pager
```

7. Открыть в HomeUI раздел:

```text
integrations/umec-mqtt-v3/
```

Инструкция доступна во вкладке `Помощь` / `Help` внутри основной интеграции.

## Диагностика и миграция

### В HomeUI

Ручные MQTT-поля сохранены для администраторской диагностики и совместимости
при обновлении. Они не являются основным способом первоначального подключения
и не ослабляют Device Flow: выданная им identity всегда использует mTLS,
проверку имени, TLS 1.2+ и точные назначенные topics.

| Поле | Что писать | Где взять |
| --- | --- | --- |
| `Хост` | MQTT broker host | Выданный platform connection profile |
| `Порт` | Порт защищенного endpoint | Выданный platform connection profile |
| `Тенант` | MQTT namespace | Выданный platform connection profile |
| `Устройство` | Выданный платформой логический UMEC MQTT v3 device ID | Выданный platform connection profile; не придумывать на контроллере |
| `Транспорт` | `Защищенный MQTT TCP` или `Защищенный MQTT WebSocket` | Только выбранный в профиле transport, без перебора вариантов |
| `Версия протокола MQTT` | Версия, указанная для endpoint | Выданный platform connection profile |
| `Путь WebSocket` | Путь из WSS endpoint; для TLS/TCP не используется | Выданный profile, только для WSS |

### В CLI или root-only config

Секреты не редактируются через HomeUI. Это сделано намеренно, чтобы не
показывать их пользователям WebUI и не писать в browser/session logs.

От root через `wb-umec-mqtt-v3-agent-setup` задаются:

- MQTT username;
- MQTT password;
- password для encrypted client key, если используется mTLS.

Через public config можно задать пути mTLS certificate/key:

- `platform.client_cert_file`;
- `platform.client_key_file`.

Файлы mTLS должны быть обычными файлами, без symlink, owned by root и без
доступа для group/others.

Setup получает пароль через `--password-stdin` либо через скрытый интерактивный
prompt и записывает secret store с mode `0600`. Не редактируйте generation-файлы
хранилища вручную.

## Откуда брать данные

Контроллер сообщает физическую WB identity, например hostname или hardware
serial. Платформа связывает эту identity с tenant и выдает отдельный логический
UMEC MQTT v3 device ID. Оператор контроллера не придумывает этот ID.

Авторизованный администратор платформы выполняет существующий operator-run flow
по `/opt/repos/iot/docs/wirenboard-wifi-publisher-runbook.md` и использует
`npm run materialize:device-identities -- --manifest <approved-manifest>` для
подготовки уникального MQTT principal и точного per-device ACL. Это не экран
OpenRemote Manager. После подтверждения provisioned root Hub asset администратор
передает один connection profile: host, secure transport/port/path, tenant,
выданный v3 logical device ID, MQTT login и secret.

Отключение из HomeUI сначала отправляет подписанный активным сертификатом
идемпотентный запрос отзыва. Локальные identity и MQTT profile удаляются только
после durable acceptance платформой. Незавершенная операция восстанавливается
после перезагрузки. Обычное удаление пакета использует тот же fail-closed flow;
локальный break-glass purge требует `WB_UMEC_FORCE_LOCAL_PURGE=1`.

На контроллере данные сверяются с локальным состоянием:

- HomeUI: список устройств и каналов;
- локальный MQTT broker WB;
- `journalctl -u wb-umec-mqtt-v3-agent`;
- `systemctl status wb-umec-mqtt-v3-agent`.

Не отправляйте MQTT username/password, client key, private key и содержимое
secret config в чаты, issue и логи.

## Выбор устройств и каналов

По умолчанию агент публикует физические устройства, если WB metadata позволяет
достоверно определить hardware. Service domains выключены по умолчанию.

В HomeUI:

1. В таблице устройств включить только нужные physical devices.
2. Нажать `Выбрать каналы` у устройства.
3. Для каждого канала выбрать, публиковать ли его в UMEC.
4. Для числовых каналов задать период повторной отправки (`Heartbeat`).
   Изменения числового значения коалесцируются: по умолчанию не чаще одного
   раза в 5 секунд. Heartbeat по умолчанию равен 60 секундам.
5. Сохранить.

Важно:

- включение канала не включает устройство автоматически;
- открытие редактора каналов не меняет настройки само по себе;
- User и Operator могут смотреть настройки, но менять их может только
  Administrator.
- Для устройства показывается одно действие по текущему состоянию публикации:
  `Подключить` или `Отключить`. Это состояние не зависит от online/offline WB.
- Offline/error-only устройства и все обнаруженные каналы остаются в списке.
  Для канала показываются последний источник WB MQTT, время получения и статус
  сохранения на платформе. Отключение не удаляет asset или историю.
- Пустой экран каналов различает ошибку загрузки, устройство без сообщённых
  каналов и отсутствие совпадений с текущим поиском.

## Проверка после настройки

В HomeUI статус должен показывать:

- local MQTT: `подключено`;
- platform MQTT: `подключено`;
- количество опубликованных модулей больше нуля, если устройства выбраны.

`local_accepted` в статусе означает только успешную локальную передачу в MQTT
клиент. Принятие платформой фиксируется отдельно только после JSON-RPC ответа
`accepted: 1`; timeout, rejection и неизвестный результат не считаются успехом.

На контроллере:

```bash
systemctl is-active wb-umec-mqtt-v3-agent
test -S /run/wb-umec-mqtt-v3-agent/homeui.sock
journalctl -u wb-umec-mqtt-v3-agent --since "10 min ago" --no-pager
```

Для физических лабораторных контроллеров, подключенных по USB, используйте
`docs/CONTROLLER-USB-ACCESS.md`. Если USB HTTP/MQTT доступны, отсутствие SSH не
является блокером диагностики.

На стороне UMEC/OpenRemote:

- появился root asset контроллера;
- у него появились дочерние assets по опубликованным модулям;
- state обновляется после изменения значений;
- команды из platform приходят через `<tenant>/<deviceId>/p2d`.

## Диагностика

### Нет подключения к platform MQTT

Проверить:

- DNS с контроллера;
- доступность host/port;
- firewall;
- системное время и NTP;
- TLS certificate chain;
- правильность tenant/device ID;
- MQTT username/password в secret config.

### Подключение есть, но нет данных

Проверить:

- выбрано ли устройство в HomeUI;
- выбраны ли нужные каналы;
- есть ли актуальные retained values в WB MQTT;
- не находится ли устройство offline/error в WB;
- не слишком ли короткий numeric minimum interval.

### Authentication error

Проверить пару:

- `tenant`;
- `device_id`;
- MQTT username;
- MQTT password.

Чаще всего ошибка возникает, когда credentials выданы для другого объекта или
controller ID.

## Конфигурационные файлы

Public config:

```text
/etc/umec/wb-umec-mqtt-v3-agent.json
```

Secret config:

```text
/etc/umec/wb-umec-mqtt-v3-agent.secret.json
```

Secret config должен иметь mode `0600`.

Пример public config установлен в:

```text
/etc/umec/wb-umec-mqtt-v3-agent.json.example
```

Записи config выполняются через crash-consistent generation store под
`/etc/umec`. Точка commit - atomic current-generation pointer. Если запись
сорвалась до commit, остается предыдущая валидная пара public+secret config.

## Transport profiles

Поддерживаются только явные secure profiles:

- TLS TCP MQTT, обычно `host: iot.umec.space`, `port: 8883`,
  `transport: tcp`;
- TLS WebSocket MQTT, если platform выдала WSS endpoint,
  `transport: websocket`, `websocket_path: /mqtt` или другой выданный path.

Plain TCP и `ws` не предлагаются в HomeUI. Низкоуровневое `tls: false`
существует только для доверенного development/LAN endpoint и не является
fallback.

mTLS поддерживается на secure transports. Для него нужно задать both:

- `platform.client_cert_file`;
- `platform.client_key_file`.

## Runtime topics

Агент публикует и читает только эти topics:

```text
<tenant>/<deviceId>/d2p
<tenant>/<deviceId>/p2d
```

Поведение:

- JSON-RPC 2.0 over MQTT QoS 1;
- retain disabled;
- MQTT 3.1.1 по умолчанию, MQTT 5.0 явно;
- inventory и state публикуются в `d2p`;
- platform commands/config приходят через `p2d`;
- global/direct command fallbacks отклоняются;
- firmware/OTA mode этим агентом не поддерживается.

## Что агент публикует

Inventory содержит:

- primary device;
- modules;
- models;
- selected controls;
- control schemas;
- stable native WB `sourceId`;
- publication policy для values.

State содержит:

- snapshot mode `1`;
- delta mode `0`;
- root `device.id`;
- selected module values;
- online/error state;
- no `ack` в state packets.

Агент не логирует sensor values, MQTT payloads, credentials, passwords,
private keys и raw topics. В journal попадают только sanitized status records.

## One-run state diagnostics

Для одного диагностического прохода на физическом WB можно временно включить:

```ini
[Service]
Environment=WB_UMEC_STATE_DIAGNOSTICS=1
```

После воспроизведения проблемы сразу удалить drop-in:

```bash
systemctl daemon-reload
systemctl restart wb-umec-mqtt-v3-agent
```

Диагностика пишет только scheduling reasons, state mode, module IDs/counts,
online/error counts и cursor decisions. Она не пишет values, MQTT payloads,
topics, credentials, tokens или passwords.

## Разработка

Установка зависимостей проекта выполняется стандартными средствами Python.

Запустить tests:

```bash
python -m pytest
```

Проверить syntax/bytecode:

```bash
python -m compileall -q src tests tools
```

Собрать Debian package:

```bash
python tools/build_deb.py
```

Build artifact:

```text
dist/wb-umec-mqtt-v3-agent_0.5.9_all.deb
```

Package builder:

- синхронизирует Debian version из `pyproject.toml`;
- использует deterministic `SOURCE_DATE_EPOCH`;
- не кладет cache/pyc файлы;
- нормализует file modes;
- проверяет, что staged Python package содержит все relative imports.

## Release gate

Перед установкой на живой контроллер:

1. `python -m pytest`;
2. `python -m compileall -q src tests tools`;
3. `python tools/build_deb.py`;
4. установка `.deb` на test controller;
5. проверка HomeUI route `integrations/umec-mqtt-v3/`, включая встроенную помощь;
6. проверка MQTT connection и inventory/state в UMEC platform;
7. проверка rollback command.

Не устанавливать пакет на production controller, не менять MQTT/Wi-Fi
credentials и не отправлять production traffic без approved deployment window.

Rollback:

```bash
systemctl stop wb-umec-mqtt-v3-agent
apt-get install ./wb-umec-mqtt-v3-agent_<previous-version>_all.deb
systemctl start wb-umec-mqtt-v3-agent
```
