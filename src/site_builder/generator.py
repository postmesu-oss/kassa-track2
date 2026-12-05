"""Сборка сайта: контент (LLM) → HTML → файлы для деплоя.

Контент по умолчанию строит код (детерминированно, тестируемо), LLM его
переписывает, если задан ключ. HTML собирается здесь же: одна страница,
инлайн-CSS, кнопки «Оплатить» ведут на платёжные ссылки ЮKassa.
"""

from __future__ import annotations

import html
from typing import Any

TONES = {
    "friendly": {
        "title": "Заботимся о вас — без лишних слов",
        "cta": "Записаться и оплатить",
        "about": "Мы небольшая команда и делаем свою работу хорошо. "
                 "Приходите — расскажем всё на месте.",
    },
    "formal": {
        "title": "Профессиональные услуги для вашего бизнеса",
        "cta": "Оформить заказ",
        "about": "Компания оказывает услуги по профилю деятельности. "
                 "Работаем по договору, предоставляем закрывающие документы.",
    },
    "neutral": {
        "title": "Услуги и цены",
        "cta": "Оплатить",
        "about": "Коротко о нас: делаем то, что указано в прайсе, "
                 "без навязанных допродаж.",
    },
}


def build_content(profile: dict[str, Any],
                  payments: dict[str, str] | None = None) -> dict[str, Any]:
    """Структура сайта: заголовки, услуги с ценами и ссылками."""
    tone = str(profile.get("tone", "friendly"))
    words = TONES.get(tone, TONES["friendly"])
    services = profile.get("services") or []
    cards = []
    for service in services:
        service_id = str(service["id"])
        cards.append(
            {
                "id": service_id,
                "name": service["name"],
                "description": service.get("description") or "",
                "price": f"{float(service['price']):,.0f}".replace(",", " "),
                "pay_url": (payments or {}).get(service_id),
            }
        )
    return {
        "brand": profile.get("brand_name") or profile.get("name") or "Компания",
        "title": profile.get("headline") or words["title"],
        "subtitle": profile.get("description")
        or f"{profile.get('brand_name') or 'Мы'} — {', '.join(s['name'] for s in services[:3])}.",
        "cta": words["cta"],
        "about": profile.get("about") or words["about"],
        "tone": tone,
        "services": cards,
        "contacts": profile.get("contacts") or {},
    }


def render_html(content: dict[str, Any]) -> str:
    """Одна страница: hero, услуги с кнопками оплаты, о нас, контакты."""
    e = html.escape
    cards = []
    for service in content["services"]:
        button = (
            f'<a class="pay" href="{e(service["pay_url"])}" rel="noopener">'
            f'{e(content["cta"])} · {e(service["price"])} ₽</a>'
            if service.get("pay_url")
            else '<span class="pay disabled">ссылка готовится</span>'
        )
        cards.append(
            f"""<article class="card">
      <h3>{e(service['name'])}</h3>
      <p>{e(service['description'])}</p>
      <div class="price">{e(service['price'])} ₽</div>
      {button}
    </article>"""
        )
    contacts = content.get("contacts") or {}
    contact_rows = "".join(
        f"<li><span>{e(label)}</span><b>{e(str(value))}</b></li>"
        for label, value in (("Телефон", contacts.get("phone")),
                             ("Адрес", contacts.get("address")),
                             ("Почта", contacts.get("email")))
        if value
    )
    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(content['brand'])}</title>
<style>
  :root{{--ink:#12151a;--muted:#5b6472;--line:#e6e9ee;--accent:#2f6bff}}
  *{{box-sizing:border-box}}
  body{{margin:0;font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;color:var(--ink);background:#fff}}
  .wrap{{max-width:1040px;margin:0 auto;padding:0 24px}}
  header{{padding:56px 0 40px;border-bottom:1px solid var(--line)}}
  .brand{{font-size:14px;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);margin-bottom:18px}}
  h1{{font-size:44px;line-height:1.1;margin:0 0 16px;letter-spacing:-.02em}}
  .sub{{font-size:19px;color:var(--muted);max-width:640px;margin:0}}
  section{{padding:48px 0;border-bottom:1px solid var(--line)}}
  h2{{font-size:14px;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);margin:0 0 24px}}
  .grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:20px}}
  .card{{border:1px solid var(--line);border-radius:16px;padding:22px;display:flex;flex-direction:column;gap:10px}}
  .card h3{{margin:0;font-size:20px}}
  .card p{{margin:0;color:var(--muted);font-size:15px;line-height:1.5;flex:1}}
  .price{{font-size:26px;font-weight:700}}
  .pay{{display:inline-block;text-align:center;text-decoration:none;background:var(--accent);color:#fff;
       padding:12px 18px;border-radius:10px;font-weight:600;font-size:15px}}
  .pay:hover{{background:#2456d8}}
  .pay.disabled{{background:#eef1f5;color:#8b95a5}}
  .about{{font-size:18px;line-height:1.6;color:var(--muted);max-width:720px}}
  ul.contacts{{list-style:none;padding:0;margin:0;display:grid;gap:10px}}
  ul.contacts li{{display:flex;gap:14px;font-size:17px}}
  ul.contacts span{{color:var(--muted);min-width:90px}}
  footer{{padding:28px 0 48px;color:#9aa4b2;font-size:13px}}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="brand">{e(content['brand'])}</div>
    <h1>{e(content['title'])}</h1>
    <p class="sub">{e(content['subtitle'])}</p>
  </header>

  <section>
    <h2>Услуги</h2>
    <div class="grid">
    {''.join(cards) or '<p class="about">Прайс пока не заполнен.</p>'}
    </div>
  </section>

  <section>
    <h2>О нас</h2>
    <p class="about">{e(content['about'])}</p>
  </section>

  <section>
    <h2>Контакты</h2>
    <ul class="contacts">{contact_rows or '<li>Контакты не указаны</li>'}</ul>
  </section>

  <footer>Оплата принимается через ЮKassa. Сайт собран автоматически.</footer>
</div>
</body>
</html>
"""


def site_files(content: dict[str, Any]) -> list[dict[str, str]]:
    """Полный набор файлов для deploy_files: страница + robots.txt."""
    return [
        {"path": "index.html", "content": render_html(content), "encoding": "utf8"},
        {"path": "robots.txt", "content": "User-agent: *\nAllow: /\n", "encoding": "utf8"},
    ]
