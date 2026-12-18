"""Обработчик выбора размера."""

from typing import Any

from ..catalog import DRINK_MENU_TEXT, DRINKS, SIZES, UNKNOWN_BUTTON_TEXT, keyboard
from .base import BaseHandler
from .callback_actions import answer_callback_and_replace_message


class SizeSelectionHandler(BaseHandler):
    """Сохраняет размер выбранной пиццы и показывает напитки."""

    priority = 30

    def can_handle(self, update: dict[str, Any]) -> bool:
        callback = update.get("callback_query")
        return isinstance(callback, dict) and callback.get("data") in SIZES

    async def handle(self, user_id: int, update: dict[str, Any]) -> None:
        callback = update["callback_query"]
        if "pizza" not in self.orders.get(user_id, {}):
            await answer_callback_and_replace_message(self.api, callback, UNKNOWN_BUTTON_TEXT)
            return

        order = self.orders[user_id]
        order["size"] = callback["data"]
        order.pop("drink", None)
        await answer_callback_and_replace_message(
            self.api,
            callback,
            DRINK_MENU_TEXT,
            keyboard(DRINKS),
        )
