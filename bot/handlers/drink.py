"""Обработчик выбора напитка и завершения заказа."""

from typing import Any

from ..catalog import DRINKS, UNKNOWN_BUTTON_TEXT, summary_text
from .base import BaseHandler
from .callback_actions import answer_callback_and_replace_message


class DrinkSelectionHandler(BaseHandler):
    """Сохраняет напиток и отправляет итог заказа словами из каталога."""

    priority = 40

    def can_handle(self, update: dict[str, Any]) -> bool:
        callback = update.get("callback_query")
        return isinstance(callback, dict) and callback.get("data") in DRINKS

    async def handle(self, user_id: int, update: dict[str, Any]) -> None:
        callback = update["callback_query"]
        order = self.orders.get(user_id, {})
        if "pizza" not in order or "size" not in order:
            await answer_callback_and_replace_message(self.api, callback, UNKNOWN_BUTTON_TEXT)
            return

        order["drink"] = callback["data"]
        await answer_callback_and_replace_message(
            self.api,
            callback,
            summary_text(order),
        )
