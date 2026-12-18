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
