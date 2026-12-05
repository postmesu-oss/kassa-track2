"""Минимальный MCP-клиент для любого сервера (JSON-RPC поверх HTTP)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
import uuid

PROTOCOL_VERSION = "2025-06-18"


class RPCError(RuntimeError):
    pass


class MCPClient:
    def __init__(self, url: str, token: str, timeout: float = 60.0) -> None:
        self.url = url
        self.token = token
        self.timeout = timeout
        self._ready = False

    def _post(self, payload: dict) -> str:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": PROTOCOL_VERSION,
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        request = urllib.request.Request(
            self.url, data=json.dumps(payload).encode(), headers=headers, method="POST"
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return response.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            raise RPCError(f"HTTP {exc.code}: {exc.read().decode()[:300]}") from None
        except urllib.error.URLError as exc:
            raise RPCError(f"нет связи с {self.url}: {exc.reason}") from None

    def rpc(self, method: str, params: dict | None = None) -> dict:
        body = self._post({"jsonrpc": "2.0", "id": str(uuid.uuid4()),
                           "method": method, "params": params or {}})
        message = _parse(body)
        if message is None:
            raise RPCError(f"пустой ответ на {method}")
        if "error" in message:
            raise RPCError(f"{method}: {message['error']}")
        return message.get("result", {})

    def notify(self, method: str, params: dict | None = None) -> None:
        self._post({"jsonrpc": "2.0", "method": method, "params": params or {}})

    def initialize(self) -> dict:
        if self._ready:
            return {}
        result = self.rpc("initialize", {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {"name": "kassa-site-builder", "version": "1.0"},
        })
        self.notify("notifications/initialized")
        self._ready = True
        return result

    def tools(self) -> list[dict]:
        self.initialize()
        return self.rpc("tools/list").get("tools", [])

    def call(self, name: str, arguments: dict | None = None) -> dict:
        self.initialize()
        raw = self.rpc("tools/call", {"name": name, "arguments": arguments or {}})
        if raw.get("isError"):
            raise RPCError(_text(raw))
        structured = raw.get("structuredContent")
        if isinstance(structured, dict):
            return structured
        text = _text(raw)
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"raw": text}


def _parse(body: str) -> dict | None:
    body = body.strip()
    if not body:
        return None
    if body.startswith("{"):
        return json.loads(body)
    result = None
    for line in body.splitlines():
        if line.startswith("data:"):
            chunk = line[5:].strip()
            if chunk and chunk != "[DONE]":
                result = json.loads(chunk)
    return result


def _text(raw: dict) -> str:
    return "\n".join(
        c.get("text", "") for c in raw.get("content", []) if isinstance(c, dict)
    )
