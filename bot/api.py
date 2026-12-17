"""Минимальный асинхронный клиент Telegram Bot API."""

import os

from aiohttp import ClientSession

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
DEFAULT_BASE_URL = "https://api.telegram.org"


class TelegramAPI:
    """Все запросы идут на {TELEGRAM_BASE_URL}/bot{TELEGRAM_TOKEN}/{method}."""

    def __init__(self, session: ClientSession, base_url: str | None = None):
        if not TELEGRAM_TOKEN:
            raise RuntimeError("Переменная окружения TELEGRAM_TOKEN обязательна")
        self._session = session
        base = (base_url or DEFAULT_BASE_URL).rstrip("/")
        self._base = f"{base}/bot{TELEGRAM_TOKEN}"

    async def call(self, method: str, **params):
        url = f"{self._base}/{method}"
        async with self._session.post(url, json=params) as resp:
            payload = await resp.json(content_type=None)
        if not payload.get("ok"):
            raise RuntimeError(f"{method}: {payload.get('description', 'unknown error')}")
        return payload["result"]
