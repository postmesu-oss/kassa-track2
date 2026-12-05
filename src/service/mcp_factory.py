"""Откуда берётся MCP-клиент для клиента сервиса.

Токены не лежат в базе: в реестре хранится только имя переменной окружения
(``token_env``), значение читается из окружения процесса. Для демо и тестов
есть ``KASSA_FAKE_MCP=1`` — тогда используется локальная заглушка.
"""

from __future__ import annotations

import os
from typing import Any

from ..core.client import MockYooKassa, YooKassaMCP


class MissingToken(RuntimeError):
    """У клиента не настроен токен MCP."""


def client_for(tenant: dict[str, Any]) -> Any:
    if os.environ.get("KASSA_FAKE_MCP") == "1":
        return MockYooKassa()
    token = os.environ.get(tenant["token_env"], "")
    if not token:
        raise MissingToken(
            f"не задан токен MCP: переменная окружения {tenant['token_env']}"
        )
    return YooKassaMCP(token=token)
