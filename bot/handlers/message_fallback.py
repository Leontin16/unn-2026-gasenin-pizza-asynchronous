"""Обработчик обычного текста, который не является командой /start."""

from typing import Any

from ..catalog import UNKNOWN_TEXT_HINT
from .base import BaseHandler


class MessageFallbackHandler(BaseHandler):
    """Объясняет, что бот ожидает команду /start."""

    priority = 900

    def can_handle(self, update: dict[str, Any]) -> bool:
        message = update.get("message")
        if not isinstance(message, dict):
            return False
        text = message.get("text")
        if isinstance(text, str) and text.strip():
            command = text.strip().split(maxsplit=1)[0].split("@", maxsplit=1)[0]
            return command != "/start"
        return True

    async def handle(self, user_id: int, update: dict[str, Any]) -> None:
        message = update["message"]
        await self.api.call(
            "sendMessage",
            chat_id=message["chat"]["id"],
            text=UNKNOWN_TEXT_HINT,
        )
