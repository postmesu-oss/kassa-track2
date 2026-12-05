
"""Тесты публичного онбординга: заявка → клиент → сайт."""

from __future__ import annotations

import os
import tempfile
import unittest
from unittest.mock import patch

from src.service.app import Api
from src.service.tenancy import Registry


class OnboardTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["REGISTRY_DB"] = os.path.join(self.tmp.name, "registry.db")
        os.environ["TENANTS_DIR"] = os.path.join(self.tmp.name, "tenants")
        os.environ["KASSA_FAKE_MCP"] = "1"
        self.registry = Registry()
        self.api = Api(self.registry)

    def tearDown(self) -> None:
        self.registry.close()
        self.tmp.cleanup()

    def payload(self, **overrides):
        base = {
            "name": "Барбершоп Топор",
            "subdomain": "topor-barber",
            "description": "Барбершоп: стрижки и борода",
            "tone": "friendly",
            "services": [{"id": "haircut", "name": "Стрижка", "price": 1200}],
            "contacts": {"phone": "+7 999 111-22-33"},
            "contact_email": "barber@example.com",
        }
        base.update(overrides)
        return base

    def test_creates_tenant_and_returns_site(self) -> None:
        with patch("src.service.app.sites.build_site", return_value={"ok": True}), \
             patch("src.service.app.sites.deploy_site",
                   return_value={"url": "https://topor-barber.tuqo.app"}):
            code, body = self.api.onboard(self.payload())
        self.assertEqual(code, 201, body)
        self.assertEqual(body["site_url"], "https://topor-barber.tuqo.app")
        self.assertTrue(body["api_key"].startswith("tk_"))
        tenant = self.registry.get_tenant(body["tenant_id"])
        self.assertEqual(tenant["name"], "Барбершоп Топор")
        self.assertEqual(tenant["site_subdomain"], "topor-barber")

    def test_requires_services(self) -> None:
        code, body = self.api.onboard(self.payload(services=[]))
        self.assertEqual(code, 400)
        self.assertIn("услугу", body["error"])

    def test_requires_name_and_subdomain(self) -> None:
        code, body = self.api.onboard({"description": "без имени"})
        self.assertEqual(code, 400)
        self.assertIn("name", body["error"])

    def test_busy_subdomain_is_rejected(self) -> None:
        with patch("src.service.app.sites.build_site", return_value={}), \
             patch("src.service.app.sites.deploy_site", return_value={"url": "https://x"}):
            self.api.onboard(self.payload(name="Первый клиент"))
        code, body = self.api.onboard(self.payload(name="Второй клиент"))
        self.assertEqual(code, 409)
        self.assertIn("занят", body["error"])

    def test_theme_is_saved(self) -> None:
        with patch("src.service.app.sites.build_site", return_value={}), \
             patch("src.service.app.sites.deploy_site", return_value={"url": "https://x"}):
            code, body = self.api.onboard(self.payload(theme="beauty"))
        self.assertEqual(code, 201)
        self.assertEqual(self.registry.get_tenant(body["tenant_id"])["theme"], "beauty")


if __name__ == "__main__":
    unittest.main()
