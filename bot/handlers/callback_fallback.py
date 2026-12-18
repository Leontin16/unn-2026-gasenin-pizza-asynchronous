"""Обработчик неизвестных callback-кнопок."""

from typing import Any

from ..catalog import UNKNOWN_BUTTON_TEXT
from .base import BaseHandler
from .callback_actions import answer_callback_and_replace_message


class CallbackFallbackHandler(BaseHandler):
    """Подтверждает неизвестное нажатие и предлагает начать заказ заново."""

    priority = 910

    def can_handle(self, update: dict[str, Any]) -> bool:
        return isinstance(update.get("callback_query"), dict)

    async def handle(self, user_id: int, update: dict[str, Any]) -> None:
        await answer_callback_and_replace_message(
            self.api,
            update["callback_query"],
            UNKNOWN_BUTTON_TEXT,
        )
