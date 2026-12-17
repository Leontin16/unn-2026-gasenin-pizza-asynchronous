"""Ядро бота: long polling, персональные очереди, шаги заказа."""

import asyncio
import logging

from .catalog import (
    DRINK_MENU_TEXT,
    DRINKS,
    PIZZA_MENU_TEXT,
    PIZZAS,
    SIZE_MENU_TEXT,
    SIZES,
    UNKNOWN_BUTTON_TEXT,
    UNKNOWN_TEXT_HINT,
    keyboard,
    summary_text,
)

log = logging.getLogger("pizza-bot")

POLL_TIMEOUT = 30  # long polling, допустимый диапазон 5..60
POLL_LIMIT = 100  # допустимый диапазон 1..100


def next_offset(updates, offset):
    """Новый offset: update_id + 1 последнего принятого update; пустая пачка не меняет его."""
    for update in updates:
        offset = max(offset, update["update_id"] + 1)
    return offset


def identity(update):
    """(user_id, chat_id, message_id) из текущего update.

    Пользователь заказа — from.id из сообщения или из callback;
    чат и сообщение — тоже из текущего update.
    """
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
    """Опрос обновлений и пошаговый заказ пиццы.

    У каждого пользователя своя очередь: его шаги обрабатываются строго по очереди,
    а разные пользователи обслуживаются параллельно.
    """

    def __init__(self, api):
        self.api = api
        self.orders = {}  # user_id -> {"pizza": код, "size": код, "drink": код}
        self.queues = {}  # user_id -> asyncio.Queue обновлений
        self.workers = {}  # user_id -> задача-обработчик очереди

    async def run(self):
        offset = 0  # первый offset равен 0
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

            # Сдвигаем offset за всю пачку сразу, до ответов на исходящие вызовы.
            offset = next_offset(updates, offset)

            # Второй getUpdates не отправляется, пока первый ждёт ответа:
            # следующая итерация начинается сразу после возврата и не ждёт
            # завершения sendMessage/deleteMessage/answerCallbackQuery.
            for update in updates:
                self.dispatch(update)

    def dispatch(self, update):
        user_id, _, _ = identity(update)
        if user_id is None:
            return
        queue = self.queues.get(user_id)
        if queue is None:
            queue = asyncio.Queue()
            self.queues[user_id] = queue
            self.workers[user_id] = asyncio.create_task(self.worker(user_id, queue))
        queue.put_nowait(update)

    async def worker(self, user_id, queue):
        while True:
            update = await queue.get()
            try:
                await self.handle_update(user_id, update)
            except Exception:
                log.exception("Не удалось обработать update %s", update.get("update_id"))
            finally:
                queue.task_done()

    async def handle_update(self, user_id, update):
        if update.get("message") is not None:
            await self.handle_message(user_id, update["message"])
        elif update.get("callback_query") is not None:
            await self.handle_callback(user_id, update["callback_query"])

    async def handle_message(self, user_id, message):
        chat_id = message["chat"]["id"]
        text = message.get("text", "")
        if text == "/start":
            # Сброс: начинаем новый заказ, прошлый выбор забывается.
            self.orders[user_id] = {}
            # Ровно один sendMessage с меню пицц; без deleteMessage и answerCallbackQuery.
            await self.api.call(
                "sendMessage",
                chat_id=chat_id,
                text=PIZZA_MENU_TEXT,
                reply_markup=keyboard(PIZZAS),
            )
        else:
            # Посторонний ввод: бот не падает, предлагаем команду.
            await self.api.call("sendMessage", chat_id=chat_id, text=UNKNOWN_TEXT_HINT)

    async def handle_callback(self, user_id, callback):
        data = callback.get("data", "")
        pressed = callback.get("message") or {}
        chat_id = pressed.get("chat", {}).get("id")
        order = dict(self.orders.get(user_id, {}))

        if data in PIZZAS:
            order["pizza"] = data
            text, markup = SIZE_MENU_TEXT, keyboard(SIZES)
        elif data in SIZES:
            order["size"] = data
            text, markup = DRINK_MENU_TEXT, keyboard(DRINKS)
        elif data in DRINKS:
            order["drink"] = data
            text, markup = summary_text(order), None
        else:
            text, markup = UNKNOWN_BUTTON_TEXT, None

        if data in PIZZAS or data in SIZES or data in DRINKS:
            self.orders[user_id] = order

        calls = [
            # Три вызова одного нажатия уходят вместе: задачи создаются сразу,
            # и ни один ответ не ожидается до отправки остальных.
            asyncio.create_task(
                self.api.call("answerCallbackQuery", callback_query_id=callback["id"])
            ),
        ]
        if chat_id is not None and pressed.get("message_id") is not None:
            calls.append(
                asyncio.create_task(
                    self.api.call(
                        "deleteMessage", chat_id=chat_id, message_id=pressed["message_id"]
                    )
                )
            )
        if chat_id is not None:
            params = {"chat_id": chat_id, "text": text}
            if markup is not None:
                params["reply_markup"] = markup
            calls.append(asyncio.create_task(self.api.call("sendMessage", **params)))

        # Ожидаем только здесь, внутри персональной очереди: пока по этому нажатию
        # не пришли ответы, следующее обновление этого же пользователя не трогаем.
        await asyncio.gather(*calls, return_exceptions=True)
