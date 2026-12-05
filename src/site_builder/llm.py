"""Опциональная генерация контента через DeepSeek.

Без ключа возвращается детерминированный контент из ``generator.build_content``:
сайт собирается всё равно, а тесты не зависят от сети.
"""

from __future__ import annotations

import json
import os
import urllib.request
from typing import Any

PROMPT = """Ты пишешь контент для лендинга малого бизнеса на русском языке.
На вход — профиль: бренд, описание, тон (friendly/formal/neutral), услуги с ценами.
Верни строго JSON:
{"title": "...", "subtitle": "...", "cta": "...", "about": "..."}
Правила: только факты из профиля, цены не придумывать, тон соблюдать,
title до 70 символов, subtitle до 160, about до 400, без эмодзи и капса."""


def enabled() -> bool:
    return bool(os.environ.get("LLM_API_KEY"))


def refine(content: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    """Переписать тексты моделью. При любой ошибке — исходный контент."""
    if not enabled():
        return content
    base_url = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
    model = os.environ.get("LLM_MODEL", "deepseek-chat")
    payload = {
        "model": model,
        "temperature": 0.5,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": PROMPT},
            {"role": "user", "content": json.dumps({
                "brand": profile.get("brand_name"),
                "description": profile.get("description"),
                "tone": profile.get("tone"),
                "services": [
                    {"name": s["name"], "price": s["price"], "description": s.get("description", "")}
                    for s in profile.get("services", [])
                ],
            }, ensure_ascii=False)},
        ],
    }
    request = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {os.environ['LLM_API_KEY']}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.loads(response.read().decode())
        generated = json.loads(data["choices"][0]["message"]["content"])
        merged = dict(content)
        for field in ("title", "subtitle", "cta", "about"):
            if isinstance(generated.get(field), str) and generated[field].strip():
                merged[field] = generated[field].strip()
        return merged
    except Exception:  # noqa: BLE001 — LLM не должен ломать сборку
        return content
