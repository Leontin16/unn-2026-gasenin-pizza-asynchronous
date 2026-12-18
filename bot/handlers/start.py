"""Обработчик команды /start."""

from typing import Any

from ..catalog import PIZZA_MENU_TEXT, PIZZAS, keyboard
from .base import BaseHandler


class StartHandler(BaseHandler):
    """Сбрасывает текущий заказ и показывает меню пицц."""

    priority = 10

    def can_handle(self, update: dict[str, Any]) -> bool:
        message = update.get("message")
        if not isinstance(message, dict):
            return False
        text = message.get("text")
        if not isinstance(text, str) or not text.strip():
            return False
        command = text.strip().split(maxsplit=1)[0].split("@", maxsplit=1)[0]
        return command == "/start"

    async def handle(self, user_id: int, update: dict[str, Any]) -> None:
        message = update["message"]
        chat_id = message["chat"]["id"]
        self.orders[user_id] = {}
        await self.api.call(
            "sendMessage",
            chat_id=chat_id,
            text=PIZZA_MENU_TEXT,
            reply_markup=keyboard(PIZZAS),
        )
