"""Сборка сайта клиента: платёжные ссылки → контент → HTML → деплой в Tuqo."""

from __future__ import annotations

import json
import os
from typing import Any

from ..core import logic
from ..site_builder import generator, llm, onboarding, tuqo
from .mcp_factory import client_for


class SiteError(RuntimeError):
    pass


def build_site(registry: Any, tenant: dict[str, Any], create_payments: bool = True) -> dict[str, Any]:
    """Собирает сайт. При create_payments=True выпускает ссылку на каждую услугу."""
    profile = registry.profile(tenant)
    services = profile.get("services") or []
    if not services:
        raise SiteError("у клиента не заполнены услуги: нечего показывать и оплачивать")

    payments: dict[str, str] = {}
    created: list[dict[str, Any]] = []
    if create_payments:
        mcp = client_for(tenant)
        for service in services:
            value = f"{float(service['price']):.2f}"
            receipt = logic.build_receipt(
                customer_email=profile.get("contact_email"),
                items=[logic.receipt_item(service["name"], value)],
                tax_system_code=int(profile.get("tax_system_code", 1)),
            )
            payment = mcp.create_payment(
                amount={"value": value, "currency": "RUB"},
                description=f"{profile['brand_name']}: {service['name']}",
                receipt=receipt,
            )
            url = payment.get("confirmation_url")
            payments[str(service["id"])] = url
            created.append({
                "service_id": str(service["id"]),
                "service_name": service["name"],
                "payment_id": payment.get("id"),
                "amount_kopecks": int(round(float(value) * 100)),
                "url": url,
            })

    content = generator.build_content(profile, payments)
    content = llm.refine(content, profile)
    html = generator.render_html(content)

    store = registry.store_for(tenant["id"])
    try:
        site = store.add_site(
            profile=profile["id"], html=html, content=content,
            subdomain=profile.get("site_subdomain"),
        )
        for item in created:
            store.add_site_payment(
                site["id"], item["service_id"], item["service_name"],
                item["payment_id"], item["amount_kopecks"], item["url"],
            )
    finally:
        store.close()

    return {
        "site_id": site["id"],
        "status": site["status"],
        "services": len(services),
        "payments": created,
        "content": content,
        "html_bytes": len(html.encode()),
        "llm_used": llm.enabled(),
    }


def deploy_site(registry: Any, tenant: dict[str, Any], publish: bool = True) -> dict[str, Any]:
    """Публикует собранную страницу на Tuqo. Без publish — превью без публикации."""
    profile = registry.profile(tenant)
    store = registry.store_for(tenant["id"])
    try:
        site = store.get_site()
        if site is None:
            raise SiteError("сначала соберите сайт: /site/build")
        content = json.loads(site["content_json"])
        subdomain = site.get("subdomain") or tuqo.normalize_subdomain(
            profile.get("site_subdomain") or profile["brand_name"]
        )
        token_env = profile.get("tuqo_token_env")
        token = os.environ.get(token_env, "") if token_env else os.environ.get("TUQO_API_KEY", "")
        if not token:
            raise SiteError(f"не задан токен Tuqo: переменная {token_env or 'TUQO_API_KEY'}")
        client = tuqo.TuqoClient(token=token)

        # если поддомен уже занят нашим же сайтом — переиспользуем его
        existing = None
        try:
            for item in client.call("list_sites").get("sites", []):
                if item.get("subdomain") == subdomain:
                    existing = item
                    break
        except Exception:  # noqa: BLE001
            existing = None
        if existing:
            tuqo_site_id = existing["id"]
            created = existing
        else:
            created = client.create_site(name=profile["brand_name"], subdomain=subdomain)
            site_payload = created.get("site") or created
            tuqo_site_id = site_payload.get("id") or site_payload.get("site_id") or ""
        if not tuqo_site_id:
            raise SiteError(f"Tuqo не вернул идентификатор сайта: {created}")

        deploy = client.deploy_files(
            tuqo_site_id, generator.site_files(content), activate=publish,
            idempotency_key=f"{tenant['id']}-{site['id']}",
        )
        info = client.get_site(tuqo_site_id)
        info = info.get("site") or info
        url = info.get("url") or created.get("url")
        status = "published" if publish else "preview"
        store.update_site_deploy(site["id"], tuqo_site_id, url or "", subdomain, status)
        return {
            "site_id": site["id"],
            "tuqo_site_id": tuqo_site_id,
            "url": url,
            "subdomain": subdomain,
            "status": status,
            "deploy_id": deploy.get("id") or deploy.get("deploy_id"),
            "deploy_status": deploy.get("status"),
        }
    finally:
        store.close()


def deploy_onboarding_page(subdomain: str, api_base: str,
                           name: str = "Конструктор сайтов") -> dict[str, Any]:
    """Публикует страницу-форму отдельным сайтом (третья ссылка для демо)."""
    token = os.environ.get("TUQO_API_KEY", "")
    if not token:
        raise SiteError("не задан токен Tuqo: переменная TUQO_API_KEY")
    client = tuqo.TuqoClient(token=token)
    existing = None
    for item in client.call("list_sites").get("sites", []):
        if item.get("subdomain") == subdomain:
            existing = item
            break
    if existing:
        site_id, url = existing["id"], existing.get("url")
    else:
        created = client.create_site(name=name, subdomain=subdomain)
        payload = created.get("site") or created
        site_id, url = payload.get("id"), payload.get("url")
    deploy = client.deploy_files(site_id, onboarding.files(api_base), activate=True,
                                 idempotency_key=f"onboarding-{subdomain}")
    return {"site_id": site_id, "url": url, "api_base": api_base,
            "deploy_id": deploy.get("id"), "status": deploy.get("status")}


def site_report(registry: Any, tenant: dict[str, Any]) -> dict[str, Any]:
    store = registry.store_for(tenant["id"])
    try:
        site = store.get_site()
        payments = store.list_site_payments(site["id"]) if site else []
        return {
            "tenant": tenant["id"],
            "site": {k: site[k] for k in ("id", "url", "subdomain", "status", "created_at")} if site else None,
            "payments": [
                {"service": p["service_name"], "amount": p["amount_kopecks"] / 100,
                 "payment_id": p["payment_id"], "url": p["url"]}
                for p in payments
            ],
        }
    finally:
        store.close()
