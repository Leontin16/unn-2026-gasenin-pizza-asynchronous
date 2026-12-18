"""Ядро бота: long polling и персональные последовательные очереди."""

import asyncio
import logging
from typing import Any

from .api import TelegramAPI
from .dispatcher import Dispatcher
from .handlers import build_handlers

log = logging.getLogger("pizza-bot")

POLL_TIMEOUT = 30  # long polling, допустимый диапазон 5..60
POLL_LIMIT = 100  # допустимый диапазон 1..100


def next_offset(updates: list[dict[str, Any]], offset: int) -> int:
    """Возвращает offset после последнего update во всей полученной пачке."""
    for update in updates:
        offset = max(offset, update["update_id"] + 1)
    return offset


def identity(update: dict[str, Any]) -> tuple[int | None, int | None, int | None]:
    """Извлекает Telegram user_id, chat_id и message_id из update."""
    message = update.get("message")
    if message is not None and message.get("from") is not None:
        return (
            message["from"]["id"],
            message["chat"]["id"],
            message.get("message_id"),
        )

    callback = update.get("callback_query")
    if callback is not None:
        pressed = callback.get("message") or {}
        return (
            callback["from"]["id"],
            pressed.get("chat", {}).get("id"),
            pressed.get("message_id"),
        )

    return None, None, None


class PizzaBot:
    """Принимает updates и запускает отдельную последовательную очередь на пользователя.

    Разные пользователи обслуживаются параллельно. Один пользователь ждёт завершения
    всех запросов своего текущего шага до обработки следующего update.
    """

    def __init__(self, api: TelegramAPI) -> None:
        self.api = api
        self.orders: dict[int, dict[str, str]] = {}
        self.queues: dict[int, asyncio.Queue[dict[str, Any]]] = {}
        self.workers: dict[int, asyncio.Task[None]] = {}

        # Обработчики автоматически обнаруживаются в bot/handlers/.
        self.dispatcher = Dispatcher(build_handlers(api, self.orders))

    async def run(self) -> None:
        """Long polling не ждёт завершения исходящих ответов обработчиков."""
        offset = 0
        while True:
            try:
                updates = await self.api.call(
                    "getUpdates",
                    offset=offset,
                    timeout=POLL_TIMEOUT,
                    limit=POLL_LIMIT,
                    allowed_updates=["message", "callback_query"],
                )
            except Exception as exc:
                log.warning("getUpdates failed: %s", exc)
                await asyncio.sleep(1)
                continue

            offset = next_offset(updates, offset)
            for update in updates:
                self.dispatch(update)

    def dispatch(self, update: dict[str, Any]) -> None:
        """Быстро помещает update в очередь соответствующего пользователя."""
        user_id, _, _ = identity(update)
        if user_id is None:
            return

        queue = self.queues.get(user_id)
        if queue is None:
            queue = asyncio.Queue()
            self.queues[user_id] = queue
            self.workers[user_id] = asyncio.create_task(self.worker(user_id, queue))

        queue.put_nowait(update)

    async def worker(
        self,
        user_id: int,
        queue: asyncio.Queue[dict[str, Any]],
    ) -> None:
        """Последовательно обрабатывает события одного пользователя."""
        while True:
            update = await queue.get()
            try:
                await self.handle_update(user_id, update)
            except Exception:
                log.exception(
                    "Не удалось обработать update %s",
                    update.get("update_id"),
                )
            finally:
                queue.task_done()

    async def handle_update(self, user_id: int, update: dict[str, Any]) -> None:
        """Передаёт update диспетчеру; метод оставлен для unit-тестов."""
        await self.dispatcher.dispatch(user_id, update)
