#!/usr/bin/env bash
set -euo pipefail

# Run from the root of unn-2026-gasenin-pizza-asynchronous.
if [[ ! -f bot/core.py || ! -f bot/catalog.py ]]; then
  echo "Ошибка: запусти скрипт из корня проекта (рядом с bot/core.py и bot/catalog.py)." >&2
  exit 1
fi

mkdir -p bot/handlers

# Keep a local copy of the old core before replacing it.
cp bot/core.py "/tmp/pizza-core-before-handlers-$(date +%Y%m%d%H%M%S).bak"

cat > bot/handlers/__init__.py <<'PY'
"""Отдельные обработчики и их автоматическое обнаружение."""

from importlib import import_module
from inspect import getmembers, isclass
from pkgutil import iter_modules
from typing import Any

from .base import BaseHandler
from .callback_fallback import CallbackFallbackHandler
from .drink import DrinkSelectionHandler
from .message_fallback import MessageFallbackHandler
from .pizza import PizzaSelectionHandler
from .size import SizeSelectionHandler
from .start import StartHandler

__all__ = [
    "BaseHandler",
    "CallbackFallbackHandler",
    "DrinkSelectionHandler",
    "MessageFallbackHandler",
    "PizzaSelectionHandler",
    "SizeSelectionHandler",
    "StartHandler",
    "build_handlers",
]


def build_handlers(api: Any, orders: dict[int, dict[str, str]]) -> list[BaseHandler]:
    """Находит все классы-обработчики в пакете и создаёт их экземпляры.

    Новый обработчик подключается добавлением нового Python-файла в этот каталог.
    Диспетчер и core.py менять не требуется. Порядок задаёт class attribute priority.
    """
    handler_classes: list[type[BaseHandler]] = []
    for module_info in iter_modules(__path__):
        module = import_module(f"{__name__}.{module_info.name}")
        for _, candidate in getmembers(module, isclass):
            if (
                candidate is not BaseHandler
                and issubclass(candidate, BaseHandler)
                and candidate.__module__ == module.__name__
            ):
                handler_classes.append(candidate)

    handler_classes.sort(key=lambda handler_class: handler_class.priority)
    return [handler_class(api, orders) for handler_class in handler_classes]
PY

cat > bot/handlers/base.py <<'PY'
"""Общий интерфейс обработчика."""

from abc import ABC, abstractmethod
from typing import Any


class BaseHandler(ABC):
    """Базовый обработчик: распознаёт update и выполняет его."""

    priority = 100

    def __init__(self, api: Any, orders: dict[int, dict[str, str]]) -> None:
        self.api = api
        self.orders = orders

    @abstractmethod
    def can_handle(self, update: dict[str, Any]) -> bool:
        """Возвращает True, если обработчик отвечает за это обновление."""

    @abstractmethod
    async def handle(self, user_id: int, update: dict[str, Any]) -> None:
        """Обрабатывает обновление пользователя."""
PY

cat > bot/handlers/callback_actions.py <<'PY'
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
            asyncio.create_task(
                api.call("answerCallbackQuery", callback_query_id=callback_id)
            )
        )

    if chat_id is not None and message_id is not None:
        tasks.append(
            asyncio.create_task(
                api.call("deleteMessage", chat_id=chat_id, message_id=message_id)
            )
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
PY

cat > bot/handlers/start.py <<'PY'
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
PY

cat > bot/handlers/pizza.py <<'PY'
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
PY

cat > bot/handlers/size.py <<'PY'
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
            await answer_callback_and_replace_message(
                self.api, callback, UNKNOWN_BUTTON_TEXT
            )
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
PY

cat > bot/handlers/drink.py <<'PY'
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
            await answer_callback_and_replace_message(
                self.api, callback, UNKNOWN_BUTTON_TEXT
            )
            return

        order["drink"] = callback["data"]
        await answer_callback_and_replace_message(
            self.api,
            callback,
            summary_text(order),
        )
PY

cat > bot/handlers/message_fallback.py <<'PY'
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
PY

cat > bot/handlers/callback_fallback.py <<'PY'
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
PY

cat > bot/dispatcher.py <<'PY'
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
PY

cat > bot/core.py <<'PY'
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
PY

# Add architecture-focused tests without replacing the existing test suite.
cat > tests/test_handler_architecture.py <<'PY'
"""Проверки разделения сценариев на отдельные обработчики."""

from bot.catalog import DRINKS, PIZZAS, SIZES
from bot.handlers import (
    CallbackFallbackHandler,
    DrinkSelectionHandler,
    MessageFallbackHandler,
    PizzaSelectionHandler,
    SizeSelectionHandler,
    StartHandler,
    build_handlers,
)


def test_order_steps_are_separate_handler_classes(api):
    orders = {}
    handlers = [
        StartHandler(api, orders),
        PizzaSelectionHandler(api, orders),
        SizeSelectionHandler(api, orders),
        DrinkSelectionHandler(api, orders),
    ]

    assert [type(handler).__name__ for handler in handlers] == [
        "StartHandler",
        "PizzaSelectionHandler",
        "SizeSelectionHandler",
        "DrinkSelectionHandler",
    ]
    assert all(callable(handler.can_handle) for handler in handlers)
    assert all(callable(handler.handle) for handler in handlers)

    discovered = build_handlers(api, {})
    assert [type(handler).__name__ for handler in discovered] == [
        "StartHandler",
        "PizzaSelectionHandler",
        "SizeSelectionHandler",
        "DrinkSelectionHandler",
        "MessageFallbackHandler",
        "CallbackFallbackHandler",
    ]


def test_each_selection_handler_recognizes_only_its_catalog(api):
    orders = {}
    pizza = PizzaSelectionHandler(api, orders)
    size = SizeSelectionHandler(api, orders)
    drink = DrinkSelectionHandler(api, orders)

    for code in PIZZAS:
        update = {"callback_query": {"data": code}}
        assert pizza.can_handle(update)
        assert not size.can_handle(update)
        assert not drink.can_handle(update)

    for code in SIZES:
        update = {"callback_query": {"data": code}}
        assert size.can_handle(update)
        assert not pizza.can_handle(update)
        assert not drink.can_handle(update)

    for code in DRINKS:
        update = {"callback_query": {"data": code}}
        assert drink.can_handle(update)
        assert not pizza.can_handle(update)
        assert not size.can_handle(update)


def test_start_and_fallback_are_separate_handlers(api):
    orders = {}
    start = StartHandler(api, orders)
    message_fallback = MessageFallbackHandler(api, orders)
    callback_fallback = CallbackFallbackHandler(api, orders)

    start_update = {"message": {"text": "/start", "chat": {"id": 1}}}
    text_update = {"message": {"text": "hello", "chat": {"id": 1}}}
    callback_update = {"callback_query": {"data": "unknown"}}

    assert start.can_handle(start_update)
    assert not message_fallback.can_handle(start_update)
    assert message_fallback.can_handle(text_update)
    assert callback_fallback.can_handle(callback_update)
PY

# Add explicit pytest asyncio fixture loop scope, if not already configured.
python3 - <<'PY'
from pathlib import Path
path = Path("pyproject.toml")
text = path.read_text(encoding="utf-8")
if "asyncio_default_fixture_loop_scope" not in text:
    marker = 'asyncio_mode = "auto"\n'
    if marker in text:
        text = text.replace(marker, marker + 'asyncio_default_fixture_loop_scope = "function"\n', 1)
        path.write_text(text, encoding="utf-8")
PY

# Update README with the new handler layout and routing explanation.
cat >> README.md <<'MD'

## Архитектура Dispatcher — Handlers

Каждое событие обрабатывается отдельным классом с собственными методами
`can_handle(update)` и `handle(user_id, update)`:

- `bot/handlers/start.py` — команда `/start`;
- `bot/handlers/pizza.py` — выбор пиццы;
- `bot/handlers/size.py` — выбор размера;
- `bot/handlers/drink.py` — выбор напитка и итог заказа;
- `bot/handlers/message_fallback.py` — неизвестный текст;
- `bot/handlers/callback_fallback.py` — неизвестная кнопка.

`bot/dispatcher.py` только перебирает обнаруженные обработчики и передаёт
update первому, для которого `can_handle()` вернул `True`. Для добавления нового
события достаточно создать новый Python-файл в `bot/handlers/`, определить в нём
класс-наследник `BaseHandler` со своими `can_handle()` и `handle()` и задать
`priority`. Обработчик будет найден автоматически: `dispatcher.py` и `core.py`
менять не требуется.

Асинхронная модель не меняется: long polling кладёт обновления в персональные
очереди, один worker последовательно обрабатывает шаги пользователя, а workers
разных пользователей работают параллельно. Три запроса на callback-кнопку
создаются отдельными asyncio-задачами и ожидаются совместно.
MD

python3 -m compileall -q bot tests

echo "Готово. Запусти: make format && make lint && make test"
