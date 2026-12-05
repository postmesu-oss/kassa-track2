"""Клиент Tuqo (MCP): создать сайт и выложить файлы.

Инструменты сервера: create_site, deploy_files, get_site, get_preview_url,
list_sites, set_site_enabled. Деплой принимает полный набор файлов, поэтому
страница собирается целиком и отправляется одним вызовом.
"""

from __future__ import annotations

import os
import re
from typing import Any

from ..core.rpc import MCPClient, RPCError

DEFAULT_URL = "https://mcp.tuqo.ru/mcp"


class TuqoClient(MCPClient):
    def __init__(self, url: str | None = None, token: str | None = None,
                 timeout: float = 90.0) -> None:
        super().__init__(url or os.environ.get("TUQO_MCP_URL", DEFAULT_URL),
                         token or os.environ.get("TUQO_API_KEY", ""), timeout)

    def whoami(self) -> dict[str, Any]:
        return self.call("whoami")

    def create_site(self, name: str, subdomain: str, zone: str = "app") -> dict[str, Any]:
        return self.call("create_site", {"name": name, "subdomain": subdomain, "zone": zone})

    def deploy_files(self, site_id: str, files: list[dict[str, str]],
                     activate: bool = True, idempotency_key: str | None = None) -> dict[str, Any]:
        args: dict[str, Any] = {"site_id": site_id, "files": files, "activate": activate}
        if idempotency_key:
            args["idempotency_key"] = idempotency_key
        return self.call("deploy_files", args)

    def get_site(self, site_id: str) -> dict[str, Any]:
        return self.call("get_site", {"site_id": site_id})

    def get_preview_url(self, deploy_id: str) -> dict[str, Any]:
        return self.call("get_preview_url", {"deploy_id": deploy_id})


TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e", "ж": "zh",
    "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o",
    "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "h", "ц": "c",
    "ч": "ch", "ш": "sh", "щ": "sch", "ъ": "", "ы": "y", "ь": "", "э": "e",
    "ю": "yu", "я": "ya",
}


def normalize_subdomain(text: str) -> str:
    """5–40 символов, латиница/цифры/дефис — как требует Tuqo."""
    transliterated = "".join(TRANSLIT.get(char, char) for char in text.lower())
    slug = re.sub(r"[^a-z0-9-]+", "-", transliterated).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)[:32]
    if len(slug) < 5:
        slug = (slug + "-site")[:40]
    return slug
