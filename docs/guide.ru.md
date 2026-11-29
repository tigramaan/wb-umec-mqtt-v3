# WB UMEC MQTT v3 Agent — руководство пользователя

[English version](guide.en.md) · [Главная](../README.md) · [Сайт](https://tigramaan.github.io/wb-umec-mqtt-v3/)

## 1. Назначение

Агент подключает контроллер Wiren Board и выбранные локальные MQTT-устройства к платформе UMEC. Он:

- читает inventory и state из локального WB MQTT broker;
- публикует выбранные устройства и каналы по UMEC MQTT Connector Protocol v3;
- принимает разрешённые команды платформы;
- добавляет пункт `Интеграции → UMEC MQTT v3` в штатном HomeUI;
- подключает контроллер через OAuth 2.0 Device Authorization Flow;
- использует выданную identity и mTLS для последующих соединений.

Страница открывается на обычном порту HomeUI по пути `/umec-mqtt-v3/`. Nginx обращается к агенту через Unix-сокет `/run/wb-umec-mqtt-v3-agent/homeui.sock`. Просмотр доступен ролям «Пользователь», «Оператор» и «Администратор». Действия, которые меняют настройки, доступны администратору.

## 2. Требования

| Компонент | Требование |
| --- | --- |
| Контроллер | Wiren Board 8, `wb-2609` |
| ОС | Debian 13 Trixie |
| HomeUI | Штатный `wb-mqtt-homeui` от `2.248.1-wb104` в серии `2.248.1` |
| Права | root или `sudo` для установки |
| Сеть контроллера | HTTPS и MQTT TLS до платформы |

В `wb-2609` переход на Debian 13 выполняется по [инструкции Wiren Board](https://wiki.wirenboard.com/wiki/Wb-2609). При переходе с v0.6.3 проверьте план APT. Замена пакета в режиме обновления сохраняет профиль. Операция удаления запускает процедуру отзыва профиля.

Проверка перед установкой:

```bash
cat /etc/wb-release
dpkg-query -W -f='${Version}\n' wb-mqtt-homeui
python3 --version
```

## 3. Быстрая установка

Запустите на контроллере:

```bash
curl -fsSL https://tigramaan.github.io/wb-umec-mqtt-v3/install.sh | sudo sh
```

Установщик:

1. проверит обязательные системные команды;
2. проверит выпуск контроллера и версию HomeUI;
3. скачает `.deb` и `SHA256SUMS` из GitHub Release;
4. проверит имя и SHA-256 пакета;
5. установит пакет через `apt-get`;
6. проверит systemd service.

## 4. Ручная установка с проверкой

```bash
version=0.6.4
base="https://github.com/tigramaan/wb-umec-mqtt-v3/releases/download/v${version}"
deb="wb-umec-mqtt-v3-agent_${version}_all.deb"

curl --proto '=https' --tlsv1.2 -fLO "${base}/${deb}"
curl --proto '=https' --tlsv1.2 -fLO "${base}/SHA256SUMS"
grep "  ${deb}$" SHA256SUMS | sha256sum -c -
sudo apt-get install "./${deb}"
```

Ожидаемый результат проверки: `<имя пакета>: OK`.

## 5. Подключение через Device Flow

1. Откройте Wiren Board HomeUI.
2. Перейдите в `Интеграции → UMEC MQTT v3`.
3. Введите HTTPS origin платформы, например `https://iot.example.com`.
4. Нажмите `Продолжить`.
5. HomeUI покажет страницу активации и короткий код.
6. Откройте эту страницу в браузере, войдите в нужную учётную запись и подтвердите код.
7. Дождитесь завершения. Контроллер локально создаст приватный ключ, получит сертификат и подключится по mTLS.

Никогда не копируйте device code, токены, CSR, private key или secret config в issue и чаты.

## 6. Выбор устройств и каналов

1. В основной интеграции выберите физические устройства для публикации.
2. Откройте `Выбрать каналы` у нужного устройства.
3. Включите каналы, которые должны публиковаться.
4. Для числового канала при необходимости задайте heartbeat.
5. Сохраните конфигурацию.

Включение канала не включает само устройство автоматически. Offline/error-only устройства остаются видимыми для диагностики.

## 7. Проверка работы

```bash
systemctl is-enabled wb-umec-mqtt-v3-agent
systemctl is-active wb-umec-mqtt-v3-agent
systemctl status wb-umec-mqtt-v3-agent --no-pager
test -S /run/wb-umec-mqtt-v3-agent/homeui.sock
journalctl -u wb-umec-mqtt-v3-agent --since "10 min ago" --no-pager
```

В HomeUI должны быть видны:

- local MQTT: подключено;
- platform MQTT: подключено;
- выданная identity;
- опубликованные устройства и каналы;
- последнее принятие inventory/state платформой.

`local_accepted` означает только передачу payload локальному MQTT-клиенту. Платформенное принятие фиксируется отдельно после JSON-RPC ответа `accepted: 1`.

## 8. Обновление и повторная установка

Повторно выполните команду установки для нужной версии. Установщик не выполняет Device Flow и не меняет network profile контроллера. Существующая identity и конфигурация сохраняются по package lifecycle contract.

После обновления:

```bash
systemctl restart wb-umec-mqtt-v3-agent
systemctl status wb-umec-mqtt-v3-agent --no-pager
```

## 9. Отключение и удаление

Используйте действие `Отключить` в HomeUI. Агент сначала отправляет идемпотентный запрос отзыва, подписанный активным сертификатом. Локальная identity удаляется только после durable acceptance платформой.

Обычное удаление:

```bash
sudo apt-get remove wb-umec-mqtt-v3-agent
```

Break-glass локальное удаление identity без подтверждения платформы предназначено только для аварийного восстановления и требует явного `WB_UMEC_FORCE_LOCAL_PURGE=1`.

## 10. Диагностика

### Сервис не запускается

```bash
journalctl -u wb-umec-mqtt-v3-agent -b --no-pager
python3 -m json.tool /etc/umec/wb-umec-mqtt-v3-agent.json
```

Проверьте права на secret config:

```bash
stat -c '%U %G %a %n' /etc/umec/wb-umec-mqtt-v3-agent.secret.json
```

Ожидается owner `root` и mode `600`.

### Не подключается к платформе

Проверьте на контроллере:

- DNS и системное время;
- доступность HTTPS/MQTT TLS endpoint;
- TLS certificate chain;
- выданные tenant/device ID;
- отсутствие proxy/firewall-блокировки;
- что Device Flow завершён под нужной учётной записью.

### Платформа подключена, но данных нет

Проверьте:

- выбрано ли устройство;
- выбраны ли его каналы;
- есть ли retained values в локальном WB MQTT;
- не находится ли устройство в offline/error state;
- ответы platform acceptance в статусе HomeUI.

## 11. Конфигурация и безопасность

Public config:

```text
/etc/umec/wb-umec-mqtt-v3-agent.json
```

Secret config:

```text
/etc/umec/wb-umec-mqtt-v3-agent.secret.json
```

Секреты вводятся через скрытый prompt или `--password-stdin`, но не через argv. Public и secret config записываются через crash-consistent generation store. Не редактируйте generation-файлы вручную.

Поддерживаются только явно заданные secure transport profiles: TLS TCP MQTT и TLS WebSocket MQTT. Plain TCP и `ws` не являются fallback.

## 12. Ссылки

- [GitHub](https://github.com/tigramaan/wb-umec-mqtt-v3)
- [Releases](https://github.com/tigramaan/wb-umec-mqtt-v3/releases)
- [Device Flow contract](DEVICE-FLOW-SPEC.md)
- [Security policy](../SECURITY.md)
- [MIT License](../LICENSE)
