# Security / Безопасность

## Reporting a vulnerability / Сообщение об уязвимости

Please do not publish credentials, certificates, private keys, tokens, controller configuration, or production logs in a public issue.

Не публикуйте credentials, сертификаты, приватные ключи, токены, конфигурацию контроллера или production-журналы в публичных issue.

Send a minimal, redacted report to `support@umec.space`. Include the affected version, expected behavior, observed behavior, and a reproduction that does not contain secrets.

Отправьте минимальный обезличенный отчёт на `support@umec.space`. Укажите версию, ожидаемое и фактическое поведение, а также воспроизведение без секретов.

## Security model / Модель безопасности

- HomeUI serves the integration through its existing nginx endpoint and the agent's Unix socket. The agent resolves each API request against the root-owned stock HomeUI authentication backend. Only administrators can change settings.
- Device provisioning uses OAuth 2.0 Device Authorization Flow.
- A controller generates its private key locally.
- Provisioned platform connections use mTLS and TLS 1.2+.
- Secrets stored by the service are accessible to its account with mode `0600`.
- Logs redact device codes, tokens, credentials, CSRs, and private key material.
- Disconnect and removal are fail-closed: local identity is removed only after durable platform acceptance.

- Интеграция работает через штатный nginx HomeUI и Unix-сокет агента. Агент проверяет сессию каждого API-запроса через штатный сервер авторизации HomeUI, запущенный от root. Настройки меняет администратор.
- Подключение устройства использует OAuth 2.0 Device Authorization Flow.
- Контроллер создаёт приватный ключ локально.
- Выданное платформой подключение использует mTLS и TLS 1.2+.
- Файл секретов службы доступен её учётной записи с правами `0600`.
- Device codes, токены, credentials, CSR и приватные ключи редактируются в журналах.
- Отключение выполняется fail-closed: локальная identity удаляется только после durable acceptance платформой.

## Supported versions / Поддерживаемые версии

Security fixes are published in the latest GitHub release. The compatibility matrix is documented in the bilingual user guides.

Исправления безопасности публикуются в последнем GitHub Release. Матрица совместимости приведена в двуязычных руководствах пользователя.
