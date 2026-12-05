"""CLI сервиса: поднять API, подключить клиента, прогнать агента вручную.

    python -m src.main serve --port 8080
    python -m src.main create-tenant --name "Кофейня" --shop-id 123456 \
        --token-env MCP_TOKEN_COFFEE --threshold 30000 --tone formal
    python -m src.main tenants
    python -m src.main run --tenant t_kofejnya-1a2b3c --apply
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def load_env(path: Path) -> None:
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def cmd_serve(args: argparse.Namespace) -> int:
    from .service.app import serve

    serve(args.host, args.port)
    return 0


def cmd_create_tenant(args: argparse.Namespace) -> int:
    from .service.tenancy import Registry

    registry = Registry()
    tenant = registry.create_tenant(
        name=args.name,
        shop_id=str(args.shop_id),
        token_env=args.token_env,
        threshold_amount=args.threshold,
        tone=args.tone,
        schedule_days=args.schedule_days,
        tax_system_code=args.tax_system_code,
        contact_email=args.email,
        description=args.description,
        services=json.loads(args.services) if args.services else [],
        contacts=json.loads(args.contacts) if args.contacts else {},
        return_url=args.return_url,
        tuqo_token_env=args.tuqo_token_env,
        site_subdomain=args.subdomain,
        theme=args.theme,
    )
    print(f"клиент создан: {tenant['id']}")
    print(f"API-ключ (показывается один раз): {tenant['api_key']}")
    print(f"токен MCP берётся из переменной окружения {tenant['token_env']}")
    return 0


def cmd_tenants(_args: argparse.Namespace) -> int:
    from .service.tenancy import Registry

    for tenant in Registry().list_tenants():
        print(f"{tenant['id']:<28} {tenant['name']:<24} shop={tenant['shop_id']:<10} "
              f"порог={tenant['threshold_amount'] / 100:.0f} ₽ тон={tenant['tone']}")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    from .service.app import Api
    from .service.tenancy import Registry

    registry = Registry()
    api = Api(registry)
    tenant = registry.get_tenant(args.tenant)
    if tenant is None:
        print(f"клиент {args.tenant} не найден", file=sys.stderr)
        return 1
    code, payload = api.run_tenant(tenant, apply=args.apply, use_llm=args.use_llm)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if code == 200 else 1


def cmd_onboard_page(args: argparse.Namespace) -> int:
    """Публикует форму онбординга отдельным сайтом на Tuqo."""
    from .service import sites

    try:
        result = sites.deploy_onboarding_page(args.subdomain, args.api_base)
    except Exception as exc:  # noqa: BLE001
        print(f"ошибка: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def cmd_demo_seed(args: argparse.Namespace) -> int:
    """Три счёта с истёкшим сроком — чтобы прогон показал все стратегии."""
    from .service.tenancy import Registry

    registry = Registry()
    tenant = registry.get_tenant(args.tenant)
    if tenant is None:
        print(f"клиент {args.tenant} не найден", file=sys.stderr)
        return 1
    store = registry.store_for(args.tenant)
    plan = [(80000, "Годовая поддержка", 5), (45000, "Внедрение, второй этап", 5),
            (2500, "Онлайн-консультация", 2)]
    today = date.today()
    for rub, title, days_ago in plan:
        store.add_invoice(
            client_id=args.tenant, kind="payment", mcp_id=f"demo-{args.tenant}-{rub}",
            amount_kopecks=rub * 100, status="pending",
            created_at=f"{(today - timedelta(days=days_ago + 1)).isoformat()}T10:00:00Z",
            due_date=(today - timedelta(days=days_ago)).isoformat(),
            description=title, pay_url="https://yoomoney.ru/checkout/payments/v2/contract?orderId=demo",
        )
        print(f"  + {rub:>6} ₽, срок {(today - timedelta(days=days_ago)).isoformat()} · {title}")
    store.close()
    print("готово: python -m src.main run --tenant " + args.tenant)
    return 0


def cmd_site(args: argparse.Namespace) -> int:
    from .service import sites
    from .service.tenancy import Registry

    registry = Registry()
    tenant = registry.get_tenant(args.tenant)
    if tenant is None:
        print(f"клиент {args.tenant} не найден", file=sys.stderr)
        return 1
    try:
        if args.action == "build":
            result = sites.build_site(registry, tenant, create_payments=not args.no_payments)
        elif args.action == "deploy":
            result = sites.deploy_site(registry, tenant, publish=not args.preview)
        else:
            result = sites.site_report(registry, tenant)
    except (sites.SiteError, Exception) as exc:  # noqa: BLE001
        print(f"ошибка: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="kassa-service", description="Платёжный агент как сервис")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("serve", help="поднять HTTP API")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8080)
    p.set_defaults(func=cmd_serve)

    p = sub.add_parser("create-tenant", help="подключить клиента")
    p.add_argument("--name", required=True)
    p.add_argument("--shop-id", required=True)
    p.add_argument("--token-env", required=True, help="имя переменной окружения с MCP-токеном")
    p.add_argument("--threshold", type=int, default=50000, help="порог эскалации, ₽")
    p.add_argument("--tone", default="friendly", choices=["friendly", "formal", "neutral"])
    p.add_argument("--schedule-days", type=int, default=3)
    p.add_argument("--tax-system-code", type=int, default=1)
    p.add_argument("--email", default=None)
    p.add_argument("--description", default=None)
    p.add_argument("--services", default=None, help='JSON: [{"id":"man","name":"Маникюр","price":1500}]')
    p.add_argument("--contacts", default=None, help='JSON: {"phone":"...","address":"..."}')
    p.add_argument("--return-url", default=None)
    p.add_argument("--tuqo-token-env", default=None)
    p.add_argument("--subdomain", default=None)
    p.add_argument("--theme", default=None, choices=["beauty", "coffee", "neutral"])
    p.set_defaults(func=cmd_create_tenant)

    p = sub.add_parser("tenants", help="список клиентов")
    p.set_defaults(func=cmd_tenants)

    p = sub.add_parser("site", help="сборка и публикация сайта клиента")
    p.add_argument("action", choices=["build", "deploy", "show"])
    p.add_argument("--tenant", required=True)
    p.add_argument("--no-payments", action="store_true", help="собрать без ссылок на оплату")
    p.add_argument("--preview", action="store_true", help="деплой без публикации")
    p.set_defaults(func=cmd_site)

    p = sub.add_parser("onboard-page", help="опубликовать форму онбординга")
    p.add_argument("--subdomain", default="kassa-konstruktor")
    p.add_argument("--api-base", default=os.environ.get("PUBLIC_API_URL", "http://localhost:8080"))
    p.set_defaults(func=cmd_onboard_page)

    p = sub.add_parser("demo-seed", help="демо-счета для клиента")
    p.add_argument("--tenant", required=True)
    p.set_defaults(func=cmd_demo_seed)

    p = sub.add_parser("run", help="прогон просрочек для клиента")
    p.add_argument("--tenant", required=True)
    p.add_argument("--apply", action="store_true")
    p.add_argument("--use-llm", action="store_true")
    p.set_defaults(func=cmd_run)
    return parser


def main(argv: list[str] | None = None) -> int:
    load_env(REPO_ROOT / ".env")
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
