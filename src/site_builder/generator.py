"""Сборка сайта: контент (LLM) → HTML → файлы для деплоя.

Контент по умолчанию строит код (детерминированно, тестируемо), LLM его
переписывает, если задан ключ. Оформление — тема по тематике бизнеса:
``beauty`` (студии красоты), ``coffee`` (кафе и кофейни), ``neutral``.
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

THEMES: dict[str, dict[str, str]] = {
    "beauty": {
        "bg": "#FBF6F3",
        "surface": "#FFFFFF",
        "ink": "#2A2220",
        "muted": "#7A6A64",
        "line": "#EADFD8",
        "accent": "#B4637E",
        "accent_dark": "#944B63",
        "hero": "radial-gradient(1200px 420px at 85% -10%, #F3DCE3 0%, rgba(243,220,227,0) 70%)",
        "display": 'Georgia, "Times New Roman", serif',
        "radius": "18px",
        "badge": "Салон красоты",
    },
    "coffee": {
        "bg": "#FAF5EE",
        "surface": "#FFFFFF",
        "ink": "#2B211A",
        "muted": "#7C6A5B",
        "line": "#E9DDCB",
        "accent": "#A2653A",
        "accent_dark": "#82502C",
        "hero": "radial-gradient(1100px 400px at 90% -15%, #EBD8BE 0%, rgba(235,216,190,0) 70%)",
        "display": '"Palatino Linotype", "Book Antiqua", Georgia, serif',
        "radius": "14px",
        "badge": "Кофейня",
    },
    "barber": {
        "bg": "#F6F4F1",
        "surface": "#FFFFFF",
        "ink": "#1E1B18",
        "muted": "#6E645C",
        "line": "#E4DED6",
        "accent": "#8A5A2B",
        "accent_dark": "#6F4720",
        "hero": "radial-gradient(1100px 420px at 90% -15%, #EBE2D6 0%, rgba(235,226,214,0) 70%)",
        "display": '-apple-system, "Segoe UI", Roboto, Arial, sans-serif',
        "radius": "12px",
        "badge": "Барбершоп",
    },
    "neutral": {
        "bg": "#FFFFFF",
        "surface": "#FFFFFF",
        "ink": "#12151A",
        "muted": "#5B6472",
        "line": "#E6E9EE",
        "accent": "#2F6BFF",
        "accent_dark": "#2456D8",
        "hero": "radial-gradient(900px 360px at 88% -10%, #E8EEFF 0%, rgba(232,238,255,0) 70%)",
        "display": '-apple-system, "Segoe UI", Roboto, Arial, sans-serif',
        "radius": "16px",
        "badge": "Услуги",
    },
}

THEME_COPY = {
    "barber": {
        "title": "Стрижка и борода — за один визит",
        "about": "Мастера с опытом от пяти лет, стерильные инструменты и кофе, пока ждёте. "
                 "Работаем по записи, но если окно свободно — подстрижём сразу.",
    },
    "beauty": {
        "title": "Красота, к которой хочется возвращаться",
        "about": "Небольшая студия в центре: аккуратные мастера, стерильные инструменты "
                 "и запись без ожидания в коридоре. Приходите на свой час — остальное сделаем мы.",
    },
    "coffee": {
        "title": "Кофе свежей обжарки рядом с домом",
        "about": "Обжариваем небольшими партиями и готовим на зерне, которому не больше недели. "
                 "Десерты печём сами — поэтому их иногда разбирают до вечера.",
    },
    "neutral": {},
}

THEME_KEYWORDS = {
    "barber": ("барбер", "стрижк", "борода", "бритв", "парикмахер", "fade", "машинк"),
    "beauty": ("маникюр", "педикюр", "ногт", "салон", "красот", "бров", "ресниц",
               "космет", "массаж", "spa"),
    "coffee": ("кофе", "кофейн", "кафе", "бариста", "обжарк", "десерт", "выпечк",
               "багет", "круассан"),
}


def detect_theme(profile: dict[str, Any]) -> str:
    """Тема из профиля или по словам в описании и услугах."""
    explicit = str(profile.get("theme") or "").lower()
    if explicit in THEMES:
        return explicit
    text = " ".join(
        [str(profile.get("description") or ""), str(profile.get("brand_name") or "")]
        + [str(service.get("name", "")) for service in profile.get("services", [])]
    ).lower()
    for theme, words in THEME_KEYWORDS.items():
        if any(word in text for word in words):
            return theme
    return "neutral"


def build_content(profile: dict[str, Any],
                  payments: dict[str, str] | None = None) -> dict[str, Any]:
    """Структура сайта: заголовки, услуги с ценами и ссылками, тема."""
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
    theme = detect_theme(profile)
    copy = THEME_COPY.get(theme, {})
    return {
        "brand": profile.get("brand_name") or profile.get("name") or "Компания",
        "title": profile.get("headline") or copy.get("title") or words["title"],
        "subtitle": profile.get("description")
        or f"{profile.get('brand_name') or 'Мы'} — {', '.join(s['name'] for s in services[:3])}.",
        "cta": words["cta"],
        "about": profile.get("about") or copy.get("about") or words["about"],
        "tone": tone,
        "theme": theme,
        "services": cards,
        "contacts": profile.get("contacts") or {},
    }


def render_html(content: dict[str, Any]) -> str:
    """Одна страница в теме бизнеса: hero, услуги, о нас, контакты."""
    e = html.escape
    theme = THEMES.get(str(content.get("theme")), THEMES["neutral"])
    cards = []
    for service in content["services"]:
        button = (
            f'<a class="pay" href="{e(service["pay_url"])}" rel="noopener">'
            f'Оплатить · {e(service["price"])} ₽</a>'
            if service.get("pay_url")
            else '<span class="pay disabled">ссылка готовится</span>'
        )
        cards.append(
            f"""<article class="card">
      <div class="card-top"><h3>{e(service['name'])}</h3><div class="price">{e(service['price'])} ₽</div></div>
      <p>{e(service['description'])}</p>
      {button}
    </article>"""
        )
    contacts = content.get("contacts") or {}
    contact_rows = "".join(
        f'<li><span>{e(label)}</span><b>{e(str(value))}</b></li>'
        for label, value in (("Телефон", contacts.get("phone")),
                             ("Адрес", contacts.get("address")),
                             ("Почта", contacts.get("email")))
        if value
    )
    initials = "".join(word[0] for word in str(content["brand"]).split()[:2]).upper()
    return f"""<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(content['brand'])}</title>
<style>
  :root{{
    --bg:{theme['bg']};--surface:{theme['surface']};--ink:{theme['ink']};
    --muted:{theme['muted']};--line:{theme['line']};--accent:{theme['accent']};
    --accent-dark:{theme['accent_dark']};--radius:{theme['radius']};
    --display:{theme['display']};
  }}
  *{{box-sizing:border-box}}
  body{{margin:0;background:var(--bg);color:var(--ink);
    font-family:-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
    -webkit-font-smoothing:antialiased}}
  .wrap{{max-width:1060px;margin:0 auto;padding:0 26px}}
  header{{background:{theme['hero']};padding:44px 0 34px}}
  .top{{display:flex;align-items:center;gap:14px;margin-bottom:34px}}
  .logo{{width:46px;height:46px;border-radius:14px;background:var(--accent);color:#fff;
    display:flex;align-items:center;justify-content:center;font-weight:700;font-size:17px;letter-spacing:.02em}}
  .brand{{font-size:15px;letter-spacing:.16em;text-transform:uppercase;color:var(--muted)}}
  .badge{{margin-left:auto;font-size:12px;letter-spacing:.08em;text-transform:uppercase;
    color:var(--accent-dark);border:1px solid var(--line);background:var(--surface);
    padding:7px 12px;border-radius:999px}}
  h1{{font-family:var(--display);font-size:clamp(34px,4.4vw,54px);line-height:1.06;
    margin:0 0 16px;letter-spacing:-.015em;font-weight:600;max-width:760px}}
  .sub{{font-size:19px;line-height:1.55;color:var(--muted);max-width:620px;margin:0}}
  .hero-cta{{margin-top:26px;display:flex;gap:12px;flex-wrap:wrap}}
  .ghost{{display:inline-block;padding:12px 18px;border-radius:calc(var(--radius) - 6px);
    border:1px solid var(--line);background:var(--surface);color:var(--ink);
    text-decoration:none;font-weight:600;font-size:15px}}
  section{{padding:34px 0}}
  .section-head{{display:flex;align-items:baseline;gap:14px;margin-bottom:22px}}
  h2{{font-family:var(--display);font-size:26px;margin:0;font-weight:600;letter-spacing:-.01em}}
  .section-head span{{font-size:13px;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}}
  .grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:18px}}
  .card{{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);
    padding:22px;display:flex;flex-direction:column;gap:12px;
    box-shadow:0 10px 28px rgba(42,32,30,.05)}}
  .card-top{{display:flex;align-items:baseline;justify-content:space-between;gap:10px}}
  .card h3{{margin:0;font-size:19px;font-weight:650;letter-spacing:-.01em}}
  .card p{{margin:0;color:var(--muted);font-size:15px;line-height:1.55;flex:1}}
  .price{{font-family:var(--display);font-size:22px;font-weight:700;white-space:nowrap}}
  .pay{{display:inline-block;text-align:center;text-decoration:none;background:var(--accent);
    color:#fff;padding:12px 16px;border-radius:calc(var(--radius) - 6px);
    font-weight:650;font-size:15px;white-space:nowrap;transition:background .15s ease}}
  .pay:hover{{background:var(--accent-dark)}}
  .pay.disabled{{background:transparent;border:1px dashed var(--line);color:var(--muted)}}
  .about{{display:grid;grid-template-columns:1.15fr .85fr;gap:26px;align-items:start}}
  .about p{{font-size:17px;line-height:1.65;color:var(--muted);margin:0}}
  .panel{{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);padding:20px}}
  ul.contacts{{list-style:none;padding:0;margin:0;display:grid;gap:10px}}
  ul.contacts li{{display:flex;gap:12px;font-size:15px;justify-content:space-between;border-bottom:1px dashed var(--line);padding-bottom:8px}}
  ul.contacts li:last-child{{border-bottom:none;padding-bottom:0}}
  ul.contacts span{{color:var(--muted)}}
  .legal{{padding:26px 0 44px;color:var(--muted);font-size:13px;display:flex;gap:10px;flex-wrap:wrap}}
  @media(max-width:720px){{.about{{grid-template-columns:1fr}}.badge{{display:none}}}}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="top">
      <div class="logo">{e(initials or 'OK')}</div>
      <div class="brand">{e(content['brand'])}</div>
      <div class="badge">{e(theme['badge'])}</div>
    </div>
    <h1>{e(content['title'])}</h1>
    <p class="sub">{e(content['subtitle'])}</p>
    <div class="hero-cta">
      <a class="ghost" href="#services">Услуги и цены</a>
      <a class="ghost" href="#contacts">Контакты</a>
    </div>
  </header>

  <section id="services">
    <div class="section-head"><h2>Услуги</h2><span>оплата онлайн</span></div>
    <div class="grid">
    {''.join(cards) or '<p class="about">Прайс пока не заполнен.</p>'}
    </div>
  </section>

  <section>
    <div class="section-head"><h2>О нас</h2></div>
    <div class="about">
      <p>{e(content['about'])}</p>
      <div class="panel">
        <ul class="contacts">{contact_rows or '<li>Контакты не указаны</li>'}</ul>
      </div>
    </div>
  </section>

  <section id="contacts">
    <div class="legal">
      <span>Оплата принимается через ЮKassa.</span>
      <span>Страница собрана автоматически по профилю клиента.</span>
    </div>
  </section>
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
