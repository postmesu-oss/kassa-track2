# Демо трека 2: 3 минуты

Идея: не «агент», а продукт — профиль клиента превращается в сайт с оплатой.

## Подготовка (за 5 минут)

```bash
cp .env.example .env             # ADMIN_TOKEN, MCP_YOOKASSA_API_KEY, TUQO_API_KEY
python -m src.main serve --port 8080
```

Оба клиента уже подключены; сайты опубликованы:
`https://lak-studio.tuqo.app` и `https://zerno-coffee.tuqo.app`.
Ссылки на оплату живут около часа — перед выходом пересобрать:
`python -m src.main site build --tenant <id>` и `site deploy --tenant <id>`.

## 0:00–0:25 — боль

«Сайт с оплатой — это недели и десятки тысяч: разработчик, вёрстка, договор
с платежной системой. Мы делаем то же из профиля за минуты.»

## 0:25–0:55 — профиль клиента

Показываем `configs`-профиль или `create-tenant`: бренд, услуги, цены, тон,
магазин ЮKassa, аккаунт Tuqo. Проговариваем: токены лежат в окружении, в базе
только имена переменных.

## 0:55–1:40 — сборка (вживую)

```bash
python -m src.main site build --tenant <id>
```

В выводе: три платёжные ссылки от MCP ЮKassa и тексты от LLM (или шаблон,
если ключа нет). Затем:

```bash
python -m src.main site deploy --tenant <id>
```

Открываем `https://lak-studio.tuqo.app` — живой сайт, кнопки «Оплатить»
ведут на страницу ЮKassa.

## 1:40–2:10 — оплата

Кликаем «Оплатить · 1 500 ₽», платим тестовой картой
`5555 5555 5555 4477`, возвращаемся. Проверяем статус:

```bash
curl -s -X POST localhost:8080/v1/tenants/<id>/sync -H "X-API-Key: tk_…"
```

## 2:10–2:40 — второй клиент

```bash
python -m src.main create-tenant --name "Кофейня Зерно" ... --tone formal --subdomain zerno-coffee
python -m src.main site build  --tenant <id2>
python -m src.main site deploy --tenant <id2>
```

Открываем `https://zerno-coffee.tuqo.app`: другой бренд, другие услуги и цены,
код не менялся.

## 2:40–3:00 — итог

Метрики: запуск сайта — минуты вместо недель; второй клиент — минута;
публикация — только после подтверждения (превью → deploy); данные клиентов
изолированы по базам.

## Если что-то упало

- Tuqo недоступен → показываем сохранённый черновик: `python -m src.main site show --tenant <id>`;
- ЮKassa недоступна → `KASSA_FAKE_MCP=1`, сборка идёт со ссылками-заглушками;
- сайт не открылся → скриншоты в `docs/` и локальный `index.html` из черновика.
