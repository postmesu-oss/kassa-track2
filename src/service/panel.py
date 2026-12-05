"""Панель администратора: список клиентов и запуск прогона в один клик."""

from __future__ import annotations

import html
from typing import Any


def render(registry: Any, admin: bool) -> str:
    tenants = registry.list_tenants()
    rows = []
    for tenant in tenants:
        store = registry.store_for(tenant["id"])
        invoices = store.list_invoices()
        overdue = sum(1 for i in invoices if i["status"] == "overdue")
        total = sum(i["amount_kopecks"] for i in invoices) / 100
        store.close()
        rows.append(
            f"<tr><td><code>{html.escape(tenant['id'])}</code></td>"
            f"<td>{html.escape(tenant['name'])}</td>"
            f"<td>{html.escape(str(tenant['shop_id']))}</td>"
            f"<td>{tenant['threshold_amount'] / 100:.0f} ₽</td>"
            f"<td>{html.escape(tenant['tone'])}</td>"
            f"<td>{len(invoices)}</td><td>{overdue}</td>"
            f"<td>{total:,.0f} ₽</td>"
            f"<td><button onclick=\"runTenant('{html.escape(tenant['id'])}')\">Прогон</button></td></tr>"
        )
    table = (
        "<table><thead><tr><th>ID</th><th>Клиент</th><th>ShopID</th><th>Порог</th>"
        "<th>Тон</th><th>Счетов</th><th>Просрочено</th><th>Сумма</th><th></th></tr></thead>"
        f"<tbody>{''.join(rows) or '<tr><td colspan=9>клиентов пока нет</td></tr>'}</tbody></table>"
    )
    hint = (
        "Введите токен администратора — он нужен для прогона и создания клиентов."
        if not admin else "Токен принят: доступны создание клиентов и прогон."
    )
    return f"""<!doctype html><html lang="ru"><head><meta charset="utf-8">
<title>Платёжный агент как сервис</title>
<style>
 body{{font-family:-apple-system,Segoe UI,Roboto,Arial,sans-serif;margin:0;padding:40px;background:#f7f8fa;color:#12151a}}
 h1{{font-size:28px;margin:0 0 6px}} p.sub{{color:#5b6472;margin:0 0 24px}}
 table{{width:100%;border-collapse:collapse;background:#fff;border:1px solid #e3e6ea;border-radius:12px;overflow:hidden}}
 th,td{{padding:12px 14px;border-bottom:1px solid #eef0f3;text-align:left;font-size:14px}}
 th{{background:#fafbfc;font-size:12px;text-transform:uppercase;letter-spacing:.05em;color:#5b6472}}
 tr:last-child td{{border-bottom:none}}
 code{{background:#f0f2f5;padding:2px 6px;border-radius:6px;font-size:13px}}
 button{{padding:8px 14px;border-radius:8px;border:1px solid #3b6cf6;background:#3b6cf6;color:#fff;font-size:13px;cursor:pointer}}
 button:hover{{background:#2f5ad8}}
 #log{{margin-top:24px;background:#0f1115;color:#e8eaee;border-radius:12px;padding:16px;font-family:ui-monospace,Consolas,monospace;font-size:13px;white-space:pre-wrap;min-height:80px}}
 .hint{{background:#fff8e6;border:1px solid #f2d999;border-radius:10px;padding:12px 14px;margin-bottom:20px;font-size:14px}}
</style></head><body>
<h1>Платёжный агент как сервис</h1>
<p class="sub">Клиенты подключают свой магазин ЮKassa и получают агента сбора просрочек. Данные клиентов изолированы по отдельным базам.</p>
<div class="hint">{hint}</div>
{table}
<div id="log">журнал прогона появится здесь</div>
<script>
const token = new URLSearchParams(location.search).get('key') || '';
async function runTenant(id) {{
  const log = document.getElementById('log');
  log.textContent = 'запускаю прогон для ' + id + '…';
  try {{
    const res = await fetch('/v1/tenants/' + id + '/run', {{
      method: 'POST',
      headers: {{'Content-Type': 'application/json', 'X-API-Key': token}},
      body: JSON.stringify({{apply: false}})
    }});
    const data = await res.json();
    log.textContent = 'HTTP ' + res.status + '\n' + JSON.stringify(data, null, 2);
  }} catch (e) {{
    log.textContent = 'ошибка: ' + e;
  }}
}}
</script></body></html>"""
