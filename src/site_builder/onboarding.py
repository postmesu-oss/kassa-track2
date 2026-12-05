"""Страница онбординга: форма, которая создаёт нового клиента и его сайт.

Публикуется на Tuqo отдельным сайтом (например, ``constructor.tuqo.app``) и
отправляет данные в наш API ``/v1/onboard``. Если API недоступен, страница
показывает готовую команду ``curl`` — демо не ломается.
"""

from __future__ import annotations

import html
import json
from typing import Any

FORM_TEMPLATE = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Соберите сайт с оплатой</title>
<style>
:root{--ink:#241d1a;--muted:#7b6c64;--line:#eadfd6;--accent:#b4637e;--bg:#fbf7f4}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
 font-family:-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
.wrap{max-width:820px;margin:0 auto;padding:48px 24px 64px}
.kicker{font-size:13px;letter-spacing:.14em;text-transform:uppercase;color:var(--accent);font-weight:700}
h1{font-family:Georgia,serif;font-size:40px;line-height:1.1;margin:12px 0 10px;font-weight:600}
p.sub{color:var(--muted);font-size:17px;line-height:1.5;margin:0 0 28px}
form{background:#fff;border:1px solid var(--line);border-radius:18px;padding:26px;
 box-shadow:0 16px 40px rgba(36,29,26,.06)}
label{display:block;font-size:13px;letter-spacing:.04em;text-transform:uppercase;
 color:var(--muted);margin:16px 0 6px}
input,textarea,select{width:100%;padding:12px 14px;border:1px solid var(--line);border-radius:10px;
 font:inherit;color:var(--ink);background:#fff}
textarea{min-height:84px;resize:vertical}
.row{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.services-row{display:grid;grid-template-columns:2fr 1fr 1.6fr;gap:10px;margin-bottom:8px}
button{margin-top:22px;width:100%;padding:14px;border:none;border-radius:12px;
 background:var(--accent);color:#fff;font-size:16px;font-weight:650;cursor:pointer}
button:disabled{opacity:.6;cursor:progress}
#add{width:auto;padding:8px 14px;margin-top:8px;background:transparent;color:var(--accent);
 border:1px dashed var(--line);font-size:14px;font-weight:600}
.out{margin-top:22px;background:#0f1115;color:#e8eaee;border-radius:14px;padding:16px;
 font-family:ui-monospace,Consolas,monospace;font-size:13px;white-space:pre-wrap;min-height:64px}
a.link{color:#6ee7a8}
.hint{font-size:13px;color:var(--muted);margin-top:10px}
</style></head><body><div class="wrap">
<div class="kicker">конструктор · ЮKassa + Tuqo</div>
<h1>Сайт с оплатой за пару минут</h1>
<p class="sub">Заполните профиль — сервис напишет тексты, выпустит платёжные ссылки и опубликует страницу на вашем поддомене.</p>
<form id="f">
  <div class="row">
    <div><label>Название бизнеса</label><input name="name" required placeholder="Студия Лак"></div>
    <div><label>Поддомен</label><input name="subdomain" required placeholder="lak-studio" pattern="[a-z0-9-]{5,40}"></div>
  </div>
  <label>Чем занимаетесь</label>
  <textarea name="description" required placeholder="Студия маникюра и педикюра в центре Москвы, работаем с 2015 года"></textarea>
  <div class="row">
    <div><label>Тон текстов</label>
      <select name="tone"><option value="friendly">дружелюбный</option>
      <option value="formal">официальный</option><option value="neutral">нейтральный</option></select></div>
    <div><label>Оформление</label>
      <select name="theme"><option value="">подобрать автоматически</option>
      <option value="beauty">салон красоты</option><option value="coffee">кафе и кофейни</option>
      <option value="neutral">универсальное</option></select></div>
  </div>
  <label>Услуги и цены</label>
  <div id="services">
    <div class="services-row"><input placeholder="Название услуги" class="s-name" value="Маникюр с покрытием">
      <input placeholder="Цена, ₽" class="s-price" value="1500">
      <input placeholder="Короткое описание" class="s-desc" value="Гигиенический маникюр и стойкое покрытие"></div>
  </div>
  <button type="button" id="add">+ ещё услуга</button>
  <div class="row">
    <div><label>Телефон</label><input name="phone" placeholder="+7 999 123-45-67"></div>
    <div><label>Адрес</label><input name="address" placeholder="Москва, ул. Примерная, 1"></div>
  </div>
  <label>Почта для чеков</label><input name="email" type="email" placeholder="owner@example.com">
  <button id="send" type="submit">Собрать и опубликовать сайт</button>
  <div class="hint">Публикация произойдёт сразу. Деньги не списываются: это тестовый магазин.</div>
</form>
<div class="out" id="out">здесь появится ссылка на ваш сайт</div>
</div>
<script>
const API = "__API_BASE__";
const out = document.getElementById('out');
document.getElementById('add').onclick = () => {
  const row = document.createElement('div');
  row.className = 'services-row';
  row.innerHTML = '<input placeholder="Название услуги" class="s-name">' +
                  '<input placeholder="Цена, ₽" class="s-price">' +
                  '<input placeholder="Короткое описание" class="s-desc">';
  document.getElementById('services').appendChild(row);
};
document.getElementById('f').onsubmit = async (event) => {
  event.preventDefault();
  const form = event.target;
  const data = Object.fromEntries(new FormData(form).entries());
  const services = Array.from(document.querySelectorAll('.services-row')).map((row, index) => ({
    id: (row.querySelector('.s-name').value || 'service').toLowerCase()
        .replace(/[^a-zа-я0-9]+/gi, '-').replace(/^-|-$/g, '') || ('service-' + index),
    name: row.querySelector('.s-name').value,
    price: Number(row.querySelector('.s-price').value || 0),
    description: row.querySelector('.s-desc').value
  })).filter(s => s.name && s.price > 0);
  const payload = {
    name: data.name, subdomain: data.subdomain, description: data.description,
    tone: data.tone, theme: data.theme || null, services,
    contacts: {phone: data.phone, address: data.address},
    contact_email: data.email
  };
  const button = document.getElementById('send');
  button.disabled = true;
  out.textContent = 'собираю сайт…';
  try {
    const response = await fetch(API + '/v1/onboard', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(payload)
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || ('HTTP ' + response.status));
    out.innerHTML = 'Готово. Сайт: <a class="link" href="' + result.site_url + '" target="_blank">' +
      result.site_url + '</a>\nКлиент: ' + result.tenant_id + '\nКлюч: ' + result.api_key;
  } catch (error) {
    out.textContent = 'API недоступен (' + error.message + ').\nКоманда для локального запуска:\n' +
      'curl -s -X POST ' + API + '/v1/onboard -H "Content-Type: application/json" -d \'' +
      JSON.stringify(payload) + '\'';
  } finally {
    button.disabled = false;
  }
};
</script></body></html>
"""


def render(api_base: str = "http://localhost:8080") -> str:
    return FORM_TEMPLATE.replace("__API_BASE__", api_base)


def files(api_base: str) -> list[dict[str, str]]:
    return [
        {"path": "index.html", "content": render(api_base), "encoding": "utf8"},
        {"path": "robots.txt", "content": "User-agent: *\nDisallow: /\n", "encoding": "utf8"},
    ]
