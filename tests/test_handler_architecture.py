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
