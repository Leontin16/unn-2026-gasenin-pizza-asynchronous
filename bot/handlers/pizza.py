"""Обработчик выбора пиццы."""

from typing import Any

from ..catalog import PIZZAS, SIZE_MENU_TEXT, SIZES, keyboard
from .base import BaseHandler
from .callback_actions import answer_callback_and_replace_message


class PizzaSelectionHandler(BaseHandler):
    """Сохраняет выбранную пиццу и показывает размеры."""

    priority = 20

    def can_handle(self, update: dict[str, Any]) -> bool:
        callback = update.get("callback_query")
        return isinstance(callback, dict) and callback.get("data") in PIZZAS

    async def handle(self, user_id: int, update: dict[str, Any]) -> None:
        callback = update["callback_query"]
        pizza_code = callback["data"]
        order = self.orders.setdefault(user_id, {})
        order["pizza"] = pizza_code
        # После смены пиццы старые размер и напиток больше не актуальны.
        order.pop("size", None)
        order.pop("drink", None)
        await answer_callback_and_replace_message(
            self.api,
            callback,
            SIZE_MENU_TEXT,
            keyboard(SIZES),
        )
