# Архитектура сервиса

Один процесс, три слоя: реестр клиентов → API → ядро агента. Клиенты
изолированы файлами баз, а не фильтрами в запросах.

```mermaid
flowchart LR
    subgraph Clients
        A[Клиент A] -->|X-API-Key A| API
        B[Клиент B] -->|X-API-Key B| API
        ADM[Админ] -->|ADMIN_TOKEN| API
    end

    subgraph Service
        API[HTTP API<br/>src/service/app.py] --> AUTH[ключи и роли<br/>tenant_by_key]
        API --> REG[(registry.db<br/>клиенты и ключи)]
        AUTH --> REG
        API --> CORE[ядро агента<br/>src/core/pipeline.py]
        CORE --> DBa[(tenants/A.db)]
        CORE --> DBb[(tenants/B.db)]
        API --> PANEL[панель<br/>src/service/panel.py]
    end

    CORE -->|MCP JSON-RPC| MCP[MCP ЮKassa]
    MCP --> KASSA[магазин клиента]
```

## Почему так

- **Изоляция по конструкции.** Клиент A не может прочитать данные B, потому
  что обработчик открывает только путь `tenants/<id>.db`, а `<id>` берётся из
  его ключа. Ошибка в фильтре не превращается в утечку.
- **Токены — в окружении.** В реестре лежит имя переменной (`token_env`),
  значение читается при вызове. Утечка базы не отдаёт доступ к платежам.
- **Ключ показывается один раз**, в базе только SHA-256. Перевыпуск
  инвалидирует старый ключ (есть тест).
- **Ядро отделено от API.** `src/core/pipeline.py` ничего не знает про HTTP:
  его можно вызвать из CLI, из воркера или из теста с заглушкой MCP.

## Поток прогона

1. `POST /v1/tenants/{id}/run` → ключ проверяется, берётся клиент из реестра.
2. `client_for(tenant)` создаёт MCP-клиент по токену из `token_env`.
3. `pipeline.check_overdue` спрашивает платежи, классифицирует, при `apply`
   создаёт ссылки и записывает напоминания — только в базу этого клиента.
4. Ответ — JSON `{checked, overdue, actions, summary}`; ошибки MCP не роняют
   сервис, а возвращаются в `reason`.
