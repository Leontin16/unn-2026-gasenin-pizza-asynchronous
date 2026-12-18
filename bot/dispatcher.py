"""Диспетчер: выбирает подходящий обработчик и делегирует ему update."""

import logging
from typing import Any

from .handlers.base import BaseHandler

log = logging.getLogger("pizza-bot.dispatcher")


class Dispatcher:
    """Перебирает зарегистрированные обработчики в заданном порядке."""

    def __init__(self, handlers: list[BaseHandler]) -> None:
        self.handlers = handlers

    async def dispatch(self, user_id: int, update: dict[str, Any]) -> None:
        for handler in self.handlers:
            if handler.can_handle(update):
                await handler.handle(user_id, update)
                return
        log.debug("Нет обработчика для update_id=%s", update.get("update_id"))
