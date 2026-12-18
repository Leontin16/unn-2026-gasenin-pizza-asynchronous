"""Общие параллельные запросы, отправляемые в ответ на нажатие кнопки."""

import asyncio
import logging
from typing import Any

log = logging.getLogger("pizza-bot.handlers")


async def answer_callback_and_replace_message(
    api: Any,
    callback: dict[str, Any],
    text: str,
    reply_markup: dict[str, Any] | None = None,
) -> None:
    """Параллельно подтверждает callback, удаляет старое меню и отправляет новое.

    Все задачи создаются до первого ожидания. Поэтому один клик запускает три
    независимых HTTP-запроса, не ожидая ответа на первый из них.
    """
    pressed_message = callback.get("message") or {}
    chat = pressed_message.get("chat") or {}
    chat_id = chat.get("id")
    message_id = pressed_message.get("message_id")
    callback_id = callback.get("id")

    tasks: list[asyncio.Task[Any]] = []

    if callback_id is not None:
        tasks.append(
            asyncio.create_task(api.call("answerCallbackQuery", callback_query_id=callback_id))
        )

    if chat_id is not None and message_id is not None:
        tasks.append(
            asyncio.create_task(api.call("deleteMessage", chat_id=chat_id, message_id=message_id))
        )

    if chat_id is not None:
        params: dict[str, Any] = {"chat_id": chat_id, "text": text}
        if reply_markup is not None:
            params["reply_markup"] = reply_markup
        tasks.append(asyncio.create_task(api.call("sendMessage", **params)))

    results = await asyncio.gather(*tasks, return_exceptions=True)
    for result in results:
        if isinstance(result, BaseException):
            log.error("Ошибка запроса Telegram Bot API: %s", result)
