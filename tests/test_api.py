"""Тесты HTTP-API: доступ, изоляция клиентов, прогон на заглушке."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
import urllib.error
import urllib.request
from datetime import date

from src.service.app import serve_in_thread
from src.service.tenancy import Registry

ADMIN = "admin-test-token"


class ApiTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        os.environ["REGISTRY_DB"] = os.path.join(cls.tmp.name, "registry.db")
        os.environ["TENANTS_DIR"] = os.path.join(cls.tmp.name, "tenants")
        os.environ["KASSA_FAKE_MCP"] = "1"
        os.environ["ADMIN_TOKEN"] = ADMIN
        cls.registry = Registry()
        cls.httpd, cls.thread, cls.port = serve_in_thread(registry=cls.registry)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.registry.close()
        cls.tmp.cleanup()

    # --- помощники -----------------------------------------------------
    def call(self, method: str, path: str, body: dict | None = None,
             key: str | None = None) -> tuple[int, dict]:
        url = f"http://127.0.0.1:{self.port}{path}"
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(url, data=data, method=method)
        request.add_header("Content-Type", "application/json")
        if key:
            request.add_header("X-API-Key", key)
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, json.loads(response.read().decode() or "{}")
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode() or "{}")

    def new_tenant(self, name: str, threshold: int = 50000) -> dict:
        code, payload = self.call("POST", "/v1/tenants", {
            "name": name, "shop_id": "1549923",
            "token_env": f"MCP_TOKEN_{name.upper()}", "threshold_amount": threshold,
            "contact_email": "buyer@example.com",
        }, key=ADMIN)
        self.assertEqual(code, 201, payload)
        return payload


class AccessTests(ApiTestCase):
    def test_health(self) -> None:
        code, payload = self.call("GET", "/health")
        self.assertEqual(code, 200)
        self.assertEqual(payload["status"], "ok")

    def test_create_tenant_requires_admin(self) -> None:
        code, payload = self.call("POST", "/v1/tenants", {
            "name": "X", "shop_id": "1", "token_env": "MCP_TOKEN_X",
        })
        self.assertEqual(code, 403)
        self.assertIn("администратора", payload["error"])

    def test_tenant_sees_only_itself(self) -> None:
        first = self.new_tenant("Первый")
        second = self.new_tenant("Второй")
        code, _ = self.call("GET", f"/v1/tenants/{first['id']}", key=first["api_key"])
        self.assertEqual(code, 200)
        code, payload = self.call("GET", f"/v1/tenants/{first['id']}", key=second["api_key"])
        self.assertEqual(code, 403)
        self.assertIn("ключ", payload["error"].lower())

    def test_no_key_is_rejected(self) -> None:
        tenant = self.new_tenant("Без ключа")
        code, _ = self.call("GET", f"/v1/tenants/{tenant['id']}")
        self.assertEqual(code, 401)

    def test_rotate_key_invalidates_old(self) -> None:
        tenant = self.new_tenant("Ротация")
        code, payload = self.call("POST", f"/v1/tenants/{tenant['id']}/rotate-key", {},
                                  key=ADMIN)
        self.assertEqual(code, 200)
        new_key = payload["api_key"]
        old_code, _ = self.call("GET", f"/v1/tenants/{tenant['id']}", key=tenant["api_key"])
        self.assertEqual(old_code, 401)
        new_code, _ = self.call("GET", f"/v1/tenants/{tenant['id']}", key=new_key)
        self.assertEqual(new_code, 200)

    def test_tenant_cannot_rotate_own_key(self) -> None:
        tenant = self.new_tenant("Сам себе")
        code, _ = self.call("POST", f"/v1/tenants/{tenant['id']}/rotate-key", {},
                            key=tenant["api_key"])
        self.assertEqual(code, 403)


class IsolationTests(ApiTestCase):
    def test_invoices_do_not_leak_between_tenants(self) -> None:
        first = self.new_tenant("Альфа")
        second = self.new_tenant("Бета")
        store_a = self.registry.store_for(first["id"])
        store_a.add_invoice(
            client_id=first["id"], kind="payment", mcp_id="pay-a-1",
            amount_kopecks=100000, status="overdue",
            created_at="2026-12-01T10:00:00Z", due_date="2026-11-30",
            description="Долг клиента А",
        )
        store_a.close()

        code, report_a = self.call("GET", f"/v1/tenants/{first['id']}/report", key=first["api_key"])
        self.assertEqual(code, 200)
        self.assertEqual(report_a["invoices"], 1)
        self.assertEqual(report_a["amount_total"], 1000.0)

        code, report_b = self.call("GET", f"/v1/tenants/{second['id']}/report", key=second["api_key"])
        self.assertEqual(code, 200)
        self.assertEqual(report_b["invoices"], 0)

    def test_separate_database_files(self) -> None:
        first = self.new_tenant("Файл-А")
        second = self.new_tenant("Файл-Б")
        path_a = self.registry.store_for(first["id"]).path
        path_b = self.registry.store_for(second["id"]).path
        self.assertNotEqual(path_a, path_b)


class RunTests(ApiTestCase):
    def _seed(self, tenant: dict, amount_rub: int = 2500, due: str = "2026-12-03") -> None:
        store = self.registry.store_for(tenant["id"])
        store.add_invoice(
            client_id=tenant["id"], kind="payment", mcp_id=f"seed-{tenant['id']}",
            amount_kopecks=amount_rub * 100, status="pending",
            created_at="2026-11-20T10:00:00Z", due_date=due,
            description="Консультация", pay_url="https://pay/1",
        )
        store.close()

    def test_run_dry_and_apply(self) -> None:
        tenant = self.new_tenant("Прогон")
        self._seed(tenant)
        code, dry = self.call("POST", f"/v1/tenants/{tenant['id']}/run", {"apply": False},
                              key=tenant["api_key"])
        self.assertEqual(code, 200, dry)
        self.assertEqual(dry["checked"], 1)
        self.assertEqual(dry["actions"][0]["action"], "remind")
        self.assertIsNone(dry["actions"][0]["new_payment_url"])

        code, applied = self.call("POST", f"/v1/tenants/{tenant['id']}/run", {"apply": True},
                                  key=tenant["api_key"])
        self.assertEqual(code, 200, applied)
        self.assertEqual(applied["actions"][0]["action"], "remind")
        self.assertTrue(applied["actions"][0]["new_payment_url"].startswith("https://"))

    def test_run_requires_own_key(self) -> None:
        tenant = self.new_tenant("Чужой прогон")
        other = self.new_tenant("Посторонний")
        code, _ = self.call("POST", f"/v1/tenants/{tenant['id']}/run", {}, key=other["api_key"])
        self.assertEqual(code, 403)

    def test_missing_token_returns_conflict(self) -> None:
        tenant = self.new_tenant("Без токена")
        os.environ.pop("KASSA_FAKE_MCP", None)
        try:
            code, payload = self.call("POST", f"/v1/tenants/{tenant['id']}/run", {},
                                      key=tenant["api_key"])
            self.assertEqual(code, 409)
            self.assertIn("токен", payload["error"])
        finally:
            os.environ["KASSA_FAKE_MCP"] = "1"

    def test_sync_endpoint(self) -> None:
        tenant = self.new_tenant("Синк")
        code, payload = self.call("POST", f"/v1/tenants/{tenant['id']}/sync", {},
                                  key=tenant["api_key"])
        self.assertEqual(code, 200)
        self.assertIn("changed", payload)


class PanelTests(ApiTestCase):
    def test_panel_renders_html(self) -> None:
        self.new_tenant("Панель")
        url = f"http://127.0.0.1:{self.port}/?key={ADMIN}"
        with urllib.request.urlopen(url, timeout=10) as response:
            body = response.read().decode()
            self.assertEqual(response.status, 200)
        self.assertIn("Платёжный агент как сервис", body)
        self.assertIn("Панель", body)

    def test_panel_requires_hint_without_key(self) -> None:
        url = f"http://127.0.0.1:{self.port}/"
        with urllib.request.urlopen(url, timeout=10) as response:
            body = response.read().decode()
        self.assertIn("токен администратора", body)


if __name__ == "__main__":
    unittest.main()
