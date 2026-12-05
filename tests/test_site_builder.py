
"""Тесты конструктора сайтов: контент, HTML, сборка и деплой."""

from __future__ import annotations

import os
import tempfile
import unittest
from unittest.mock import patch

from src.service import sites
from src.service.tenancy import Registry
from src.site_builder import generator, tuqo

PROFILE = {
    "id": "t_test",
    "brand_name": "Студия Лак",
    "name": "Студия Лак",
    "tone": "friendly",
    "description": "Маникюр и педикюр в центре",
    "services": [
        {"id": "manicure", "name": "Маникюр", "price": 1500, "description": "С покрытием"},
        {"id": "pedicure", "name": "Педикюр", "price": 2000, "description": "Аппаратный"},
    ],
    "contacts": {"phone": "+7 999 123-45-67", "address": "Москва"},
    "tax_system_code": 1,
    "contact_email": "buyer@example.com",
}


class GeneratorTests(unittest.TestCase):
    def test_content_has_services_and_prices(self) -> None:
        content = generator.build_content(PROFILE)
        self.assertEqual(content["brand"], "Студия Лак")
        self.assertEqual(len(content["services"]), 2)
        self.assertEqual(content["services"][0]["price"], "1 500")
        self.assertIsNone(content["services"][0]["pay_url"])

    def test_html_contains_pay_buttons_only_with_links(self) -> None:
        without = generator.render_html(generator.build_content(PROFILE))
        self.assertIn("ссылка готовится", without)

        content = generator.build_content(PROFILE, {"manicure": "https://pay/1"})
        html = generator.render_html(content)
        self.assertIn('href="https://pay/1"', html)
        self.assertIn("1 500 ₽", html)

    def test_html_escapes_input(self) -> None:
        profile = dict(PROFILE, brand_name='<script>alert(1)</script>')
        html = generator.render_html(generator.build_content(profile))
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;", html)

    def test_site_files_are_complete(self) -> None:
        files = generator.site_files(generator.build_content(PROFILE))
        paths = [f["path"] for f in files]
        self.assertIn("index.html", paths)
        self.assertIn("robots.txt", paths)

    def test_subdomain_normalization(self) -> None:
        self.assertEqual(tuqo.normalize_subdomain("Студия Лак"), "studiya-lak")
        self.assertEqual(tuqo.normalize_subdomain("Lak Studio!"), "lak-studio")
        self.assertGreaterEqual(len(tuqo.normalize_subdomain("ab")), 5)


class FakeTuqo:
    """Подмена клиента Tuqo для тестов."""

    def __init__(self, *args, **kwargs) -> None:
        self.deployed: list[dict] = []

    def call(self, name, arguments=None):
        if name == "list_sites":
            return {"sites": []}
        return {}

    def create_site(self, name, subdomain, zone="app"):
        return {"site": {"id": "tuqo-1", "url": f"https://{subdomain}.tuqo.app"}}

    def deploy_files(self, site_id, files, activate=True, idempotency_key=None):
        self.deployed.append({"site_id": site_id, "files": files, "activate": activate})
        return {"id": "dep-1", "status": "ready"}

    def get_site(self, site_id):
        return {"site": {"id": site_id, "url": "https://lak-studio.tuqo.app"}}


class ServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["REGISTRY_DB"] = os.path.join(self.tmp.name, "registry.db")
        os.environ["TENANTS_DIR"] = os.path.join(self.tmp.name, "tenants")
        os.environ["KASSA_FAKE_MCP"] = "1"
        os.environ["TUQO_API_KEY"] = "test-token"
        self.registry = Registry()
        self.tenant = self.registry.create_tenant(
            name="Студия Лак", shop_id="1549923", token_env="MCP_TEST",
            tone="friendly", contact_email="buyer@example.com",
            description=PROFILE["description"], services=PROFILE["services"],
            contacts=PROFILE["contacts"], tuqo_token_env="TUQO_API_KEY",
            site_subdomain="lak-studio",
        )

    def tearDown(self) -> None:
        self.registry.close()
        self.tmp.cleanup()

    def test_build_creates_payments_and_records(self) -> None:
        result = sites.build_site(self.registry, self.tenant)
        self.assertEqual(result["services"], 2)
        self.assertEqual(len(result["payments"]), 2)
        self.assertTrue(result["payments"][0]["url"].startswith("https://"))
        store = self.registry.store_for(self.tenant["id"])
        self.assertEqual(len(store.list_site_payments()), 2)
        self.assertIsNotNone(store.get_site())
        store.close()

    def test_build_requires_services(self) -> None:
        bare = self.registry.create_tenant(name="Пусто", shop_id="1", token_env="MCP_TEST")
        with self.assertRaises(sites.SiteError):
            sites.build_site(self.registry, bare)

    def test_deploy_publishes_files(self) -> None:
        sites.build_site(self.registry, self.tenant)
        with patch.object(sites.tuqo, "TuqoClient", FakeTuqo):
            result = sites.deploy_site(self.registry, self.tenant, publish=True)
        self.assertEqual(result["url"], "https://lak-studio.tuqo.app")
        self.assertEqual(result["status"], "published")

    def test_deploy_without_build_fails(self) -> None:
        with patch.object(sites.tuqo, "TuqoClient", FakeTuqo):
            with self.assertRaises(sites.SiteError):
                sites.deploy_site(self.registry, self.tenant)

    def test_report_lists_payments(self) -> None:
        sites.build_site(self.registry, self.tenant)
        report = sites.site_report(self.registry, self.tenant)
        self.assertEqual(len(report["payments"]), 2)
        self.assertEqual(report["payments"][0]["service"], "Маникюр")


if __name__ == "__main__":
    unittest.main()
