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
