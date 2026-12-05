"""Страница онбординга: форма, которая создаёт нового клиента и его сайт.

Публикуется на Tuqo отдельным сайтом (``kassa-konstruktor.tuqo.app``) и
отправляет заявку в ``POST /v1/onboard``. Если API недоступен, страница
показывает готовую команду ``curl`` — демо не ломается.
"""

from __future__ import annotations

FORM_TEMPLATE = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Конструктор сайтов с оплатой</title>
<style>
:root{
  --ink:#2a2220;--muted:#7d6c64;--line:#e9ded5;--accent:#b4637e;--accent-dark:#944b63;
  --bg:#fbf6f3;--surface:#fff;--ok:#1f7a52;--radius:18px;
}
*{box-sizing:border-box}
body{margin:0;background:
  radial-gradient(900px 420px at 92% -10%, #f6dde4 0%, rgba(246,221,228,0) 65%),
  radial-gradient(700px 380px at -5% 8%, #f3e7dd 0%, rgba(243,231,221,0) 60%),
  var(--bg);
  color:var(--ink);font-family:-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  -webkit-font-smoothing:antialiased}
a{color:var(--accent-dark)}
.wrap{max-width:1180px;margin:0 auto;padding:28px 24px 72px}
nav{display:flex;align-items:center;gap:12px;padding:6px 0 34px}
.mark{width:40px;height:40px;border-radius:12px;background:var(--accent);color:#fff;
  display:flex;align-items:center;justify-content:center;font-weight:700;font-size:17px}
.nav-name{font-size:15px;letter-spacing:.14em;text-transform:uppercase;color:var(--muted)}
.nav-badge{margin-left:auto;font-size:12px;letter-spacing:.06em;text-transform:uppercase;
  color:var(--accent-dark);background:#fff;border:1px solid var(--line);padding:7px 12px;border-radius:999px}
h1{font-family:Georgia,"Times New Roman",serif;font-weight:600;font-size:clamp(30px,4.2vw,50px);
  line-height:1.06;margin:0 0 14px;letter-spacing:-.015em;max-width:620px}
p.lead{font-size:18px;line-height:1.55;color:var(--muted);max-width:560px;margin:0 0 26px}
.layout{display:grid;grid-template-columns:1.25fr .75fr;gap:26px;align-items:start}
.card{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);
  padding:24px;box-shadow:0 18px 44px rgba(42,34,32,.07)}
.step{display:flex;align-items:center;gap:10px;margin:0 0 14px}
.step b{width:26px;height:26px;border-radius:50%;background:#f7ecef;color:var(--accent-dark);
  display:flex;align-items:center;justify-content:center;font-size:13px}
.step span{font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
label{display:block;font-size:12px;letter-spacing:.05em;text-transform:uppercase;color:var(--muted);margin:14px 0 6px}
input,textarea,select{width:100%;padding:13px 14px;border:1px solid var(--line);border-radius:11px;
  font:inherit;color:var(--ink);background:#fffdfc}
input:focus,textarea:focus,select:focus{outline:2px solid #f0d7df;border-color:var(--accent)}
textarea{min-height:80px;resize:vertical}
.row{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.pills{display:flex;gap:8px;flex-wrap:wrap;margin-top:6px}
.pill{border:1px solid var(--line);background:#fffdfc;color:var(--ink);border-radius:999px;
  padding:9px 14px;font-size:14px;cursor:pointer;transition:.15s}
.pill[aria-pressed="true"]{background:var(--accent);border-color:var(--accent);color:#fff}
.svc{display:grid;grid-template-columns:1.3fr .55fr 1.9fr 40px;gap:8px;margin-bottom:8px;align-items:center}
.svc button{width:34px;height:34px;border-radius:10px;border:1px solid var(--line);
  background:transparent;color:var(--muted);cursor:pointer;font-size:16px;padding:0}
.ghost{width:auto;padding:9px 14px;border-radius:10px;border:1px dashed var(--line);
  background:transparent;color:var(--accent-dark);font-size:14px;font-weight:600;cursor:pointer;margin-top:2px}
.submit{width:100%;margin-top:22px;padding:15px;border:none;border-radius:13px;
  background:var(--accent);color:#fff;font-size:16px;font-weight:650;cursor:pointer}
.submit:hover{background:var(--accent-dark)}
.submit:disabled{opacity:.55;cursor:progress}
.note{font-size:13px;color:var(--muted);margin-top:10px;line-height:1.5}
.preview{position:sticky;top:24px}
.preview .card{padding:0;overflow:hidden}
.pv-head{padding:22px 22px 18px;background:linear-gradient(180deg,#fff 0%,#fdf7f9 100%)}
.pv-brand{font-size:12px;letter-spacing:.16em;text-transform:uppercase;color:var(--muted)}
.pv-title{font-family:Georgia,serif;font-size:24px;line-height:1.15;margin:10px 0 8px;font-weight:600}
.pv-sub{font-size:13px;color:var(--muted);line-height:1.5;min-height:38px}
.pv-body{padding:0 22px 22px}
.pv-item{display:flex;justify-content:space-between;gap:10px;padding:11px 0;
  border-bottom:1px dashed var(--line);font-size:14px}
.pv-price{font-family:Georgia,serif;font-weight:700;white-space:nowrap}
.pv-btn{margin-top:14px;text-align:center;background:var(--accent);color:#fff;
  border-radius:11px;padding:11px;font-size:14px;font-weight:650}
.caption{font-size:12px;color:var(--muted);margin-top:10px;text-align:center}
.result{margin-top:18px;border-radius:14px;padding:16px;font-size:14px;line-height:1.55;display:none}
.result.ok{display:block;background:#eef8f2;border:1px solid #cbe7d8;color:#1c6b48}
.result.err{display:block;background:#fdf0ee;border:1px solid #f3cfc8;color:#9a3b2b}
.result code{background:#fff;padding:2px 6px;border-radius:6px;font-size:13px}
.result a{font-weight:700}
.copy{margin-left:8px;border:1px solid #cbe7d8;background:#fff;border-radius:8px;
  padding:3px 8px;font-size:12px;cursor:pointer;color:#1c6b48}
@media(max-width:900px){.layout{grid-template-columns:1fr}.preview{position:static;order:-1}}
</style></head><body><div class="wrap">
<nav>
  <div class="mark">К</div>
  <div class="nav-name">Конструктор сайтов</div>
  <div class="nav-badge">ЮKassa + Tuqo</div>
</nav>

<h1>Сайт с оплатой за пару минут</h1>
<p class="lead">Заполните профиль — сервис напишет тексты под ваш тон, выпустит платёжную ссылку на каждую услугу и опубликует страницу на вашем поддомене.</p>

<div class="layout">
  <form class="card" id="f">
    <div class="step"><b>1</b><span>о бизнесе</span></div>
    <div class="row">
      <div><label>Название</label><input name="name" required value="Студия Лак" placeholder="Студия Лак"></div>
      <div><label>Поддомен</label><input name="subdomain" required value="lak-studio-2" pattern="[a-z0-9-]{5,40}" placeholder="lak-studio"></div>
    </div>
    <label>Чем занимаетесь</label>
    <textarea name="description" required>Студия маникюра и педикюра в центре Москвы. Работаем с 2015 года.</textarea>

    <label>Тон текстов</label>
    <div class="pills" id="tone">
      <button type="button" class="pill" data-v="friendly" aria-pressed="true">дружелюбный</button>
      <button type="button" class="pill" data-v="formal" aria-pressed="false">официальный</button>
      <button type="button" class="pill" data-v="neutral" aria-pressed="false">нейтральный</button>
    </div>

    <label>Оформление</label>
    <div class="pills" id="theme">
      <button type="button" class="pill" data-v="" aria-pressed="true">автоматически</button>
      <button type="button" class="pill" data-v="beauty" aria-pressed="false">салон</button>
      <button type="button" class="pill" data-v="coffee" aria-pressed="false">кафе</button>
      <button type="button" class="pill" data-v="neutral" aria-pressed="false">универсальное</button>
    </div>

    <div class="step" style="margin-top:22px"><b>2</b><span>услуги и цены</span></div>
    <div id="services"></div>
    <button type="button" class="ghost" id="add">+ добавить услугу</button>

    <div class="step" style="margin-top:22px"><b>3</b><span>контакты</span></div>
    <div class="row">
      <div><label>Телефон</label><input name="phone" value="+7 999 123-45-67"></div>
      <div><label>Адрес</label><input name="address" value="Москва, ул. Примерная, 1"></div>
    </div>
    <label>Почта для чеков</label><input name="email" type="email" value="owner@example.com">

    <button class="submit" id="send" type="submit">Собрать и опубликовать сайт</button>
    <div class="note">Публикация сразу на вашем поддомене. Деньги не списываются — это тестовый магазин.</div>
    <div class="result" id="result"></div>
  </form>

  <aside class="preview">
    <div class="card">
      <div class="pv-head">
        <div class="pv-brand" id="pv-brand">Студия Лак</div>
        <div class="pv-title" id="pv-title">Красота, к которой хочется возвращаться</div>
        <div class="pv-sub" id="pv-sub">Студия маникюра и педикюра в центре Москвы.</div>
      </div>
      <div class="pv-body">
        <div id="pv-items"></div>
        <div class="pv-btn">Оплатить</div>
      </div>
    </div>
    <div class="caption">предпросмотр — так увидит клиент</div>
  </aside>
</div>
</div>
<script>
const API = "__API_BASE__";
const state = {tone: 'friendly', theme: ''};
const services = [
  {name: 'Маникюр с покрытием', price: 1500, description: 'Гигиенический маникюр и стойкое покрытие'},
  {name: 'Педикюр', price: 2000, description: 'Аппаратный педикюр с покрытием'}
];

function pills(id, key) {
  const box = document.getElementById(id);
  box.addEventListener('click', (event) => {
    const button = event.target.closest('.pill');
    if (!button) return;
    Array.from(box.querySelectorAll('.pill')).forEach((p) => p.setAttribute('aria-pressed', 'false'));
    button.setAttribute('aria-pressed', 'true');
    state[key] = button.dataset.v;
    renderPreview();
  });
}
pills('tone', 'tone');
pills('theme', 'theme');

function renderServices() {
  const box = document.getElementById('services');
  box.innerHTML = '';
  services.forEach((service, index) => {
    const row = document.createElement('div');
    row.className = 'svc';
    row.innerHTML = '<input placeholder="Название" value="' + (service.name || '') + '">' +
      '<input placeholder="Цена, ₽" value="' + (service.price || '') + '">' +
      '<input placeholder="Короткое описание" value="' + (service.description || '') + '">' +
      '<button type="button" title="удалить">×</button>';
    const [name, price, description] = row.querySelectorAll('input');
    name.oninput = () => { service.name = name.value; renderPreview(); };
    price.oninput = () => { service.price = Number(price.value) || 0; renderPreview(); };
    description.oninput = () => { service.description = description.value; };
    row.querySelector('button').onclick = () => { services.splice(index, 1); renderServices(); renderPreview(); };
    box.appendChild(row);
  });
}

function renderPreview() {
  const brand = document.querySelector('[name=name]').value || 'Ваш бизнес';
  const description = document.querySelector('[name=description]').value || '';
  document.getElementById('pv-brand').textContent = brand;
  document.getElementById('pv-sub').textContent = description.slice(0, 120);
  const titles = {
    friendly: 'Красота, к которой хочется возвращаться',
    formal: 'Профессиональные услуги для вашего бизнеса',
    neutral: 'Услуги и цены'
  };
  document.getElementById('pv-title').textContent = state.theme === 'coffee'
    ? 'Кофе свежей обжарки рядом с домом' : (titles[state.tone] || titles.friendly);
  const box = document.getElementById('pv-items');
  box.innerHTML = '';
  services.filter((s) => s.name && s.price > 0).slice(0, 4).forEach((service) => {
    const row = document.createElement('div');
    row.className = 'pv-item';
    row.innerHTML = '<span></span><span class="pv-price"></span>';
    row.firstChild.textContent = service.name;
    row.lastChild.textContent = Number(service.price).toLocaleString('ru-RU') + ' ₽';
    box.appendChild(row);
  });
}

document.getElementById('add').onclick = () => {
  services.push({name: '', price: 0, description: ''});
  renderServices();
};
document.querySelector('[name=name]').oninput = renderPreview;
document.querySelector('[name=description]').oninput = renderPreview;

document.getElementById('f').onsubmit = async (event) => {
  event.preventDefault();
  const form = event.target;
  const data = Object.fromEntries(new FormData(form).entries());
  const payload = {
    name: data.name, subdomain: data.subdomain, description: data.description,
    tone: state.tone, theme: state.theme || null,
    services: services.filter((s) => s.name && s.price > 0).map((s, index) => ({
      id: (s.name.toLowerCase().replace(/[^a-zа-я0-9]+/gi, '-').replace(/^-|-$/g, '') || ('service-' + index)),
      name: s.name, price: Number(s.price), description: s.description
    })),
    contacts: {phone: data.phone, address: data.address},
    contact_email: data.email
  };
  const button = document.getElementById('send');
  const result = document.getElementById('result');
  button.disabled = true;
  result.className = 'result';
  result.textContent = 'Собираю сайт: тексты, платёжные ссылки, публикация…';
  result.classList.add('ok');
  try {
    const response = await fetch(API + '/v1/onboard', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(payload)
    });
    const body = await response.json();
    if (!response.ok) throw new Error(body.error || ('HTTP ' + response.status));
    result.className = 'result ok';
    result.innerHTML = 'Готово. Сайт: <a href="' + body.site_url + '" target="_blank">' +
      body.site_url + '</a><button class="copy" type="button">копировать</button><br>Клиент: ' +
      body.tenant_id + ' · API-ключ: <code>' + body.api_key + '</code>';
    result.querySelector('.copy').onclick = () => navigator.clipboard.writeText(body.site_url);
  } catch (error) {
    result.className = 'result err';
    result.innerHTML = 'API недоступен (' + error.message + ').<br>Команда для локального запуска:<br><code>' +
      ('curl -s -X POST ' + API + '/v1/onboard -H "Content-Type: application/json" -d \\'' +
        JSON.stringify(payload) + '\\'').replace(/</g, '&lt;') + '</code>';
  } finally {
    button.disabled = false;
  }
};

renderServices();
renderPreview();
</script></body></html>
"""


def render(api_base: str = "http://localhost:8080") -> str:
    return FORM_TEMPLATE.replace("__API_BASE__", api_base)


def files(api_base: str) -> list[dict[str, str]]:
    return [
        {"path": "index.html", "content": render(api_base), "encoding": "utf8"},
        {"path": "robots.txt", "content": "User-agent: *\nDisallow: /\n", "encoding": "utf8"},
    ]
