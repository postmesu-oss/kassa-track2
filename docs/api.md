# API: примеры

Аутентификация — заголовок `X-API-Key`. Админский токен задаётся переменной
`ADMIN_TOKEN`, клиентские выдаются при подключении.

## Подключить клиента (админ)

```bash
curl -s -X POST localhost:8080/v1/tenants \
  -H "X-API-Key: $ADMIN_TOKEN" -H "Content-Type: application/json" \
  -d '{"name":"Кофейня","shop_id":"123456","token_env":"MCP_TOKEN_COFFEE",
       "threshold_amount":30000,"tone":"formal","schedule_days":2,
       "contact_email":"owner@coffee.ru"}'
```

```json
{"id":"t_kofejnya-1a2b3c","name":"Кофейня","api_key":"tk_…","threshold_amount":30000}
```

## Прогон просрочек (клиент)

```bash
curl -s -X POST localhost:8080/v1/tenants/t_kofejnya-1a2b3c/run \
  -H "X-API-Key: tk_…" -H "Content-Type: application/json" \
  -d '{"apply": false}'
```

```json
{"checked":3,"overdue":3,
 "actions":[{"payment_id":"…","strategy":"firm","action":"remind",
             "reason":"просрочка 5 дн. (4–7), сумма ниже порога",
             "new_payment_url":null,"message_text":"…"}],
 "summary":"Проверено платежей: 3, просрочено: 3. …"}
```

`apply: true` создаёт реальные ссылки на оплату (с чеком по 54-ФЗ) и пишет
напоминания. `use_llm: true` добавляет переписывание текста моделью.

## Сводка

```bash
curl -s localhost:8080/v1/tenants/t_kofejnya-1a2b3c/report -H "X-API-Key: tk_…"
```

```json
{"tenant":"t_kofejnya-1a2b3c","invoices":5,"amount_total":175000.0,
 "amount_paid":0.0,"overdue":0,"reminders":2,"items":[…]}
```

## Ошибки

| Код | Когда |
|---|---|
| 401 | нет ключа или ключ неизвестен |
| 403 | ключ валиден, но принадлежит другому клиенту; админ-роут без админ-токена |
| 404 | клиент или роут не найден |
| 409 | у клиента не задан токен MCP в окружении |
| 400 | нет обязательных полей при подключении |
