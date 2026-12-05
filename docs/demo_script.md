# Демо трека 2 на 3 минуты

Идея: показать не «агента», а **сервис**, которым пользуются чужие компании.

## Подготовка

```bash
cp .env.example .env       # ADMIN_TOKEN и токен MCP клиента
rm -rf data                # чистое состояние
python -m src.main serve --port 8080
```

## 0:00–0:25 — проблема интегратора

«Компании не хотят писать агента сами. Им нужен сервис: подключил магазин —
получил напоминания о просрочке. Но у каждого свои правила и свои данные,
которые нельзя смешивать.»

## 0:25–0:55 — подключение клиента (вживую)

```bash
curl -s -X POST localhost:8080/v1/tenants \
  -H "X-API-Key: $ADMIN_TOKEN" -H "Content-Type: application/json" \
  -d '{"name":"Ромашка","shop_id":"1549923","token_env":"MCP_YOOKASSA_API_KEY",
       "threshold_amount":50000,"tone":"friendly"}'
```

Показываем ответ: `id` и `api_key`. Проговариваем: токен MCP остался в
окружении, в базе только имя переменной.

## 0:55–1:35 — прогон и отчёт (вживую)

```bash
python -m src.main demo-seed --tenant <id>
python -m src.main run --tenant <id>            # холостой
python -m src.main run --tenant <id> --apply     # реальные ссылки
curl -s localhost:8080/v1/tenants/<id>/report -H "X-API-Key: tk_…"
```

Ожидаемый вывод: три долга, две ссылки, одна эскалация, сводка по счетам.

## 1:35–2:10 — изоляция и ключи

```bash
curl -s -o /dev/null -w "%{http_code}\n" localhost:8080/v1/tenants/<id>          # 401
curl -s -o /dev/null -w "%{http_code}\n" -H "X-API-Key: tk_<чужой>" localhost:8080/v1/tenants/<id>   # 403
python -m unittest tests.test_api.IsolationTests -v
```

Проговариваем: у каждого клиента **своя база**, путь собирается из ключа,
а не из URL.

## 2:10–2:40 — настройка под клиента

```bash
python -m src.main create-tenant --name "Кофейня" --shop-id 123456 \
  --token-env MCP_TOKEN_COFFEE --threshold 30000 --tone formal --schedule-days 2
```

Другие правила — тот же код. Панель: `http://localhost:8080/?key=$ADMIN_TOKEN`.

## 2:40–3:00 — польза и границы

Метрики те же, что в треке 1 (время до напоминания, доля просрочек, ноль
дублей), но теперь на клиента: подключение — минута, изоляция — по
конструкции, отзыв доступа — один роут.

## Если что-то упало

- MCP недоступен → `KASSA_FAKE_MCP=1` и тот же прогон на заглушке;
- порт занят → `--port 8081`;
- панель не открылась → показываем `/v1/tenants` через curl.
