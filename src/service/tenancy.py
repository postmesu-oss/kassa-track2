"""Мультитенантность: реестр клиентов и изоляция данных.

Изоляция сделана по конструкции, а не по фильтрам в запросах: у каждого
клиента своя база (``data/tenants/<id>.db``) и свой ключ доступа. Клиент A
физически не может прочитать таблицы клиента B — ему просто не дают путь.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import sqlite3
import threading
from pathlib import Path
from typing import Any

from ..core.store import Store

REGISTRY_SCHEMA = """
CREATE TABLE IF NOT EXISTS tenants (
    id               TEXT PRIMARY KEY,
    name             TEXT NOT NULL,
    shop_id          TEXT NOT NULL,
    token_env        TEXT NOT NULL,
    threshold_amount INTEGER NOT NULL DEFAULT 50000,
    tone             TEXT NOT NULL DEFAULT 'friendly',
    schedule_days    INTEGER NOT NULL DEFAULT 3,
    tax_system_code  INTEGER NOT NULL DEFAULT 1,
    contact_email    TEXT,
    description      TEXT,
    services_json    TEXT,
    contacts_json    TEXT,
    return_url       TEXT,
    tuqo_token_env   TEXT,
    site_subdomain   TEXT,
    theme            TEXT,
    created_at       TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS api_keys (
    key_hash   TEXT PRIMARY KEY,
    tenant_id  TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:20] or "client"


class Registry:
    """Реестр клиентов сервиса. Живёт отдельно от данных клиентов."""

    def __init__(self, path: str | None = None) -> None:
        self.path = path or os.environ.get("REGISTRY_DB", "./data/registry.db")
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        # соединение используется обработчиками HTTP в разных потоках
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock:
            self.conn.executescript(REGISTRY_SCHEMA)
            self._migrate()
            self.conn.commit()

    def _migrate(self) -> None:
        """Досыпает новые колонки в уже существующую базу."""
        existing = {row[1] for row in self.conn.execute("PRAGMA table_info(tenants)")}
        for column, ddl in (
            ("description", "TEXT"),
            ("services_json", "TEXT"),
            ("contacts_json", "TEXT"),
            ("return_url", "TEXT"),
            ("tuqo_token_env", "TEXT"),
            ("site_subdomain", "TEXT"),
            ("theme", "TEXT"),
        ):
            if column not in existing:
                self.conn.execute(f"ALTER TABLE tenants ADD COLUMN {column} {ddl}")

    # --- клиенты -------------------------------------------------------
    def create_tenant(
        self,
        name: str,
        shop_id: str,
        token_env: str,
        threshold_amount: int = 50000,
        tone: str = "friendly",
        schedule_days: int = 3,
        tax_system_code: int = 1,
        contact_email: str | None = None,
        description: str | None = None,
        services: list[dict[str, Any]] | None = None,
        contacts: dict[str, Any] | None = None,
        return_url: str | None = None,
        tuqo_token_env: str | None = None,
        site_subdomain: str | None = None,
        theme: str | None = None,
    ) -> dict[str, Any]:
        tenant_id = f"t_{_slug(name)}-{secrets.token_hex(3)}"
        with self._lock:
            self.conn.execute(
                "INSERT INTO tenants(id, name, shop_id, token_env, threshold_amount, tone,"
                " schedule_days, tax_system_code, contact_email, description, services_json,"
                " contacts_json, return_url, tuqo_token_env, site_subdomain, theme)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (tenant_id, name, shop_id, token_env, threshold_amount, tone,
                 schedule_days, tax_system_code, contact_email, description,
                 json.dumps(services or [], ensure_ascii=False),
                 json.dumps(contacts or {}, ensure_ascii=False),
                 return_url, tuqo_token_env, site_subdomain, theme),
            )
            api_key = f"tk_{secrets.token_hex(20)}"
            self.conn.execute(
                "INSERT INTO api_keys(key_hash, tenant_id) VALUES (?,?)",
                (_hash(api_key), tenant_id),
            )
            self.conn.commit()
        return {**self.get_tenant(tenant_id), "api_key": api_key}

    def get_tenant(self, tenant_id: str) -> dict[str, Any] | None:
        with self._lock:
            row = self.conn.execute("SELECT * FROM tenants WHERE id=?", (tenant_id,)).fetchone()
        return dict(row) if row else None

    def list_tenants(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self.conn.execute("SELECT * FROM tenants ORDER BY created_at").fetchall()
        return [dict(r) for r in rows]

    def rotate_key(self, tenant_id: str) -> str:
        api_key = f"tk_{secrets.token_hex(20)}"
        with self._lock:
            self.conn.execute("DELETE FROM api_keys WHERE tenant_id=?", (tenant_id,))
            self.conn.execute(
                "INSERT INTO api_keys(key_hash, tenant_id) VALUES (?,?)", (_hash(api_key), tenant_id)
            )
            self.conn.commit()
        return api_key

    # --- доступ --------------------------------------------------------
    def tenant_by_key(self, api_key: str) -> dict[str, Any] | None:
        with self._lock:
            row = self.conn.execute(
                "SELECT t.* FROM api_keys k JOIN tenants t ON t.id = k.tenant_id WHERE k.key_hash=?",
                (_hash(api_key),),
            ).fetchone()
        return dict(row) if row else None

    # --- данные клиента ------------------------------------------------
    def store_for(self, tenant_id: str) -> Store:
        """Своя база на клиента — единственный путь к его данным."""
        tenant = self.get_tenant(tenant_id)
        if not tenant:
            raise KeyError(tenant_id)
        base = Path(os.environ.get("TENANTS_DIR", "./data/tenants"))
        base.mkdir(parents=True, exist_ok=True)
        store = Store(str(base / f"{tenant_id}.db"))
        store.add_client(
            tenant["id"], tenant["name"], tenant["id"], tenant["shop_id"],
            tenant.get("contact_email"),
        )
        return store

    def profile(self, tenant: dict[str, Any]) -> dict[str, Any]:
        """Профиль в том виде, в каком его ждёт ядро агента и сборщик сайта."""
        return {
            "id": tenant["id"],
            "name": tenant["name"],
            "brand_name": tenant["name"],
            "shop_id": tenant["shop_id"],
            "threshold_amount": tenant["threshold_amount"],
            "tone": tenant["tone"],
            "schedule_days": tenant["schedule_days"],
            "tax_system_code": tenant["tax_system_code"],
            "contact_email": tenant.get("contact_email"),
            "description": tenant.get("description"),
            "services": json.loads(tenant.get("services_json") or "[]"),
            "contacts": json.loads(tenant.get("contacts_json") or "{}"),
            "return_url": tenant.get("return_url"),
            "tuqo_token_env": tenant.get("tuqo_token_env"),
            "site_subdomain": tenant.get("site_subdomain"),
            "theme": tenant.get("theme"),
        }

    def close(self) -> None:
        self.conn.close()
