"""HTTP-API сервиса: клиенты подключают свой магазин и получают агента.

Роуты:
  GET  /health                       — живость и число клиентов
  GET  /                             — панель администратора (HTML)
  GET  /v1/tenants                   — список клиентов (админ)
  POST /v1/tenants                   — подключить клиента (админ) → выдаёт API-ключ
  GET  /v1/tenants/{id}              — профиль клиента (свой ключ или админ)
  POST /v1/tenants/{id}/run          — прогон просрочек {"apply": bool}
  POST /v1/tenants/{id}/sync         — сверка статусов с ЮKassa
  GET  /v1/tenants/{id}/report       — сводка по счетам клиента
  POST /v1/tenants/{id}/rotate-key   — перевыпустить ключ (админ)

Зависимостей нет: стандартная библиотека.
"""

from __future__ import annotations

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

from ..core import pipeline
from ..core.store import Store
import time

from . import panel, sites
from .mcp_factory import MissingToken, client_for
from .tenancy import Registry

ADMIN_TOKEN_ENV = "ADMIN_TOKEN"
MAX_BODY = 64 * 1024


def _admin_token() -> str:
    return os.environ.get(ADMIN_TOKEN_ENV, "")


class Api:
    """Логика роутов, отделённая от HTTP — так её проще тестировать."""

    def __init__(self, registry: Registry) -> None:
        self.registry = registry

    # --- доступ --------------------------------------------------------
    def is_admin(self, token: str | None) -> bool:
        expected = _admin_token()
        return bool(expected) and token == expected

    def tenant_by_key(self, key: str | None) -> dict[str, Any] | None:
        return self.registry.tenant_by_key(key) if key else None

    # --- операции ------------------------------------------------------
    def create_tenant(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        required = ("name", "shop_id", "token_env")
        missing = [field for field in required if not payload.get(field)]
        if missing:
            return 400, {"error": f"обязательные поля: {', '.join(missing)}"}
        tenant = self.registry.create_tenant(
            name=payload["name"],
            shop_id=str(payload["shop_id"]),
            token_env=payload["token_env"],
            threshold_amount=int(payload.get("threshold_amount", 50000)),
            tone=payload.get("tone", "friendly"),
            schedule_days=int(payload.get("schedule_days", 3)),
            tax_system_code=int(payload.get("tax_system_code", 1)),
            contact_email=payload.get("contact_email"),
            description=payload.get("description"),
            services=payload.get("services"),
            contacts=payload.get("contacts"),
            return_url=payload.get("return_url"),
            tuqo_token_env=payload.get("tuqo_token_env"),
            site_subdomain=payload.get("site_subdomain"),
        )
        return 201, tenant

    def run_tenant(self, tenant: dict[str, Any], apply: bool = False,
                   use_llm: bool = False) -> tuple[int, dict[str, Any]]:
        try:
            mcp = client_for(tenant)
        except MissingToken as exc:
            return 409, {"error": str(exc)}
        store = self.registry.store_for(tenant["id"])
        try:
            result = pipeline.check_overdue(
                store, mcp, self.registry.profile(tenant), apply=apply, use_llm=use_llm
            )
        finally:
            store.close()
        return 200, result

    def sync_tenant(self, tenant: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        try:
            mcp = client_for(tenant)
        except MissingToken as exc:
            return 409, {"error": str(exc)}
        store = self.registry.store_for(tenant["id"])
        try:
            changed = pipeline.sync_statuses(store, mcp)
        finally:
            store.close()
        return 200, {"changed": changed}

    def onboard(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        """Публичная заявка: клиент → сайт → ссылка."""
        required = ("name", "subdomain", "description")
        missing = [field for field in required if not payload.get(field)]
        if missing:
            return 400, {"error": f"обязательные поля: {', '.join(missing)}"}
        services = payload.get("services") or []
        if not services:
            return 400, {"error": "добавьте хотя бы одну услугу с ценой"}
        # поддомен может принадлежать другому клиенту: не перетираем чужой сайт
        for existing in self.registry.list_tenants():
            if (existing.get("site_subdomain") == payload["subdomain"]
                    and existing["name"] != payload["name"]):
                return 409, {
                    "error": f"поддомен {payload['subdomain']} уже занят клиентом "
                             f"«{existing['name']}», выберите другой"
                }
        tenant = self.registry.create_tenant(
            name=payload["name"],
            shop_id=str(payload.get("shop_id") or os.environ.get("DEFAULT_SHOP_ID", "1549923")),
            token_env=os.environ.get("ONBOARD_MCP_TOKEN_ENV", "MCP_YOOKASSA_API_KEY"),
            tone=payload.get("tone", "friendly"),
            contact_email=payload.get("contact_email"),
            description=payload["description"],
            services=services,
            contacts=payload.get("contacts") or {},
            tuqo_token_env=os.environ.get("ONBOARD_TUQO_TOKEN_ENV", "TUQO_TOKEN_ROMASHKA"),
            site_subdomain=payload["subdomain"],
            theme=payload.get("theme"),
        )
        try:
            sites.build_site(self.registry, tenant)
            deployed = sites.deploy_site(self.registry, tenant, publish=True)
        except (sites.SiteError, MissingToken) as exc:
            return 409, {"error": str(exc), "tenant_id": tenant["id"]}
        except Exception as exc:  # noqa: BLE001
            return 502, {"error": f"сборка не удалась: {exc}", "tenant_id": tenant["id"]}
        return 201, {
            "tenant_id": tenant["id"],
            "api_key": tenant["api_key"],
            "site_url": deployed.get("url"),
            "services": len(services),
        }

    def build_site(self, tenant: dict[str, Any], create_payments: bool = True) -> tuple[int, dict[str, Any]]:
        try:
            return 200, sites.build_site(self.registry, tenant, create_payments)
        except (sites.SiteError, MissingToken) as exc:
            return 409, {"error": str(exc)}
        except Exception as exc:  # noqa: BLE001 — MCP может отказать по-разному
            return 502, {"error": f"сборка не удалась: {exc}"}

    def deploy_site(self, tenant: dict[str, Any], publish: bool = True) -> tuple[int, dict[str, Any]]:
        try:
            return 200, sites.deploy_site(self.registry, tenant, publish)
        except (sites.SiteError, MissingToken) as exc:
            return 409, {"error": str(exc)}
        except Exception as exc:  # noqa: BLE001
            return 502, {"error": f"деплой не удался: {exc}"}

    def site_report(self, tenant: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        return 200, sites.site_report(self.registry, tenant)

    def report(self, tenant: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        store = self.registry.store_for(tenant["id"])
        try:
            invoices = store.list_invoices()
            total = sum(i["amount_kopecks"] for i in invoices) / 100
            paid = sum(i["amount_kopecks"] for i in invoices if i["status"] == "paid") / 100
            overdue = [i for i in invoices if i["status"] == "overdue"]
            return 200, {
                "tenant": tenant["id"],
                "invoices": len(invoices),
                "amount_total": round(total, 2),
                "amount_paid": round(paid, 2),
                "overdue": len(overdue),
                "reminders": len(store.list_reminders(100)),
                "items": [
                    {"id": i["id"], "amount": i["amount_kopecks"] / 100,
                     "status": i["status"], "due_date": i.get("due_date"),
                     "url": i.get("pay_url")}
                    for i in invoices[:50]
                ],
            }
        finally:
            store.close()


class Handler(BaseHTTPRequestHandler):
    api: Api
    server_version = "KassaService/1.0"

    def log_message(self, fmt: str, *args: Any) -> None:  # noqa: A003
        if os.environ.get("SERVICE_VERBOSE") == "1":
            super().log_message(fmt, *args)

    # --- инфраструктура ------------------------------------------------
    def _send(self, code: int, payload: Any, content_type: str = "application/json") -> None:
        body = payload.encode() if isinstance(payload, str) else json.dumps(
            payload, ensure_ascii=False, default=str
        ).encode()
        self.send_response(code)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-API-Key, X-Onboard-Key")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-API-Key, X-Onboard-Key")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        if length > MAX_BODY:
            raise ValueError("тело запроса слишком большое")
        raw = self.rfile.read(length)
        return json.loads(raw.decode() or "{}")

    def _key(self) -> str | None:
        return self.headers.get("X-API-Key") or self._query().get("key")

    def _query(self) -> dict[str, str]:
        return {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}

    def _authz(self, tenant_id: str) -> tuple[dict[str, Any] | None, bool, int]:
        """(клиент, админ?, код_ошибки). Валидный ключ на чужого клиента — 403."""
        key = self._key()
        if self.api.is_admin(key):
            return self.api.tenant_by_key(key), True, 0
        tenant = self.api.tenant_by_key(key)
        if tenant is None:
            return None, False, 401
        if tenant["id"] != tenant_id:
            return None, False, 403
        return tenant, False, 0

    # --- GET -----------------------------------------------------------
    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path.rstrip("/") or "/"
        if path == "/health":
            self._send(200, {"status": "ok", "tenants": len(self.api.registry.list_tenants())})
            return
        if path == "/":
            admin = self.api.is_admin(self._key())
            self._send(200, panel.render(self.api.registry, admin), "text/html")
            return
        if path == "/v1/onboard":
            self._onboard(payload)
            return

        if path == "/v1/tenants":
            if not self.api.is_admin(self._key()):
                self._send(403, {"error": "нужен токен администратора"})
                return
            self._send(200, {"items": self.api.registry.list_tenants()})
            return
        parts = path.split("/")
        if len(parts) == 4 and parts[1] == "v1" and parts[2] == "tenants":
            tenant_id, action = parts[3], None
        elif len(parts) == 5 and parts[1] == "v1" and parts[2] == "tenants":
            tenant_id, action = parts[3], parts[4]
        else:
            self._send(404, {"error": "не найдено"})
            return

        tenant, _admin, err = self._authz(tenant_id)
        if err:
            message = ("неверный или отсутствующий API-ключ" if err == 401
                       else "ключ принадлежит другому клиенту")
            self._send(err, {"error": message})
            return
        target = self.api.registry.get_tenant(tenant_id)
        if target is None:
            self._send(404, {"error": "клиент не найден"})
            return

        if action is None:
            self._send(200, target)
        elif action == "report":
            code, payload = self.api.report(target)
            self._send(code, payload)
        elif action == "site":
            code, payload = self.api.site_report(target)
            self._send(code, payload)
        else:
            self._send(404, {"error": "не найдено"})

    # --- POST ----------------------------------------------------------
    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path.rstrip("/")
        try:
            payload = self._body()
        except (ValueError, json.JSONDecodeError) as exc:
            self._send(400, {"error": f"плохое тело запроса: {exc}"})
            return

        if path == "/v1/onboard":
            self._onboard(payload)
            return

        if path == "/v1/tenants":
            if not self.api.is_admin(self._key()):
                self._send(403, {"error": "нужен токен администратора"})
                return
            code, body = self.api.create_tenant(payload)
            self._send(code, body)
            return

        parts = path.split("/")
        if len(parts) not in (5, 6) or parts[1] != "v1" or parts[2] != "tenants":
            self._send(404, {"error": "не найдено"})
            return
        tenant_id, action = parts[3], parts[4]
        if len(parts) == 6:
            if action != "site":
                self._send(404, {"error": "не найдено"})
                return
            action = f"site/{parts[5]}"
        tenant, admin, err = self._authz(tenant_id)
        if err:
            message = ("неверный или отсутствующий API-ключ" if err == 401
                       else "ключ принадлежит другому клиенту")
            self._send(err, {"error": message})
            return
        target = self.api.registry.get_tenant(tenant_id)
        if target is None:
            self._send(404, {"error": "клиент не найден"})
            return

        if action == "run":
            code, body = self.api.run_tenant(
                target, apply=bool(payload.get("apply")), use_llm=bool(payload.get("use_llm"))
            )
        elif action == "sync":
            code, body = self.api.sync_tenant(target)
        elif action == "site/build":
            code, body = self.api.build_site(
                target, create_payments=bool(payload.get("create_payments", True))
            )
        elif action == "site/deploy":
            code, body = self.api.deploy_site(
                target, publish=bool(payload.get("publish", True))
            )
        elif action == "rotate-key":
            if not admin:
                self._send(403, {"error": "перевыпуск ключа — только админ"})
                return
            code, body = 200, {"tenant": target["id"], "api_key": self.api.registry.rotate_key(target["id"])}
        else:
            code, body = 404, {"error": "не найдено"}
        self._send(code, body)


    # --- онбординг -----------------------------------------------------
    _onboard_hits: dict[str, list[float]] = {}

    def _onboard(self, payload: dict[str, Any]) -> None:
        expected = os.environ.get("ONBOARD_TOKEN", "")
        if expected and self.headers.get("X-Onboard-Key") != expected:
            self._send(403, {"error": "нужен ключ онбординга"})
            return
        ip = self.client_address[0]
        now = time.time()
        hits = [t for t in self._onboard_hits.get(ip, []) if now - t < 3600]
        if len(hits) >= 5:
            self._send(429, {"error": "слишком много заявок с одного адреса"})
            return
        code, body = self.api.onboard(payload)
        if code < 300:
            self._onboard_hits[ip] = hits + [now]
        self._send(code, body)


def create_server(host: str = "127.0.0.1", port: int = 8080,
                  registry: Registry | None = None) -> ThreadingHTTPServer:
    registry = registry or Registry()
    api = Api(registry)
    handler = type("BoundHandler", (Handler,), {"api": api})
    httpd = ThreadingHTTPServer((host, port), handler)
    httpd.registry = registry  # type: ignore[attr-defined]
    return httpd


def serve(host: str = "127.0.0.1", port: int = 8080) -> None:
    httpd = create_server(host, port)
    print(f"сервис слушает http://{host}:{port} (health: /health)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nостановлен")
    finally:
        httpd.server_close()


def serve_in_thread(port: int = 0, registry: Registry | None = None) -> tuple[ThreadingHTTPServer, threading.Thread, int]:
    """Помощник для тестов: поднимает сервер на свободном порту."""
    httpd = create_server("127.0.0.1", port, registry)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, thread, httpd.server_address[1]
