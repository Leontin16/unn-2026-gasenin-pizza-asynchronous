"""Тесты ответа на одно обновление."""

import asyncio

import pytest
from conftest import callback_update, message_update
from fake_api import until

from bot.catalog import DRINKS, PIZZAS, SIZES, UNKNOWN_TEXT_HINT


async def test_start_sends_single_message_with_pizza_menu(bot, api):
    await bot.handle_update(1, message_update(0, 1, 100, "/start"))

    assert len(api.calls) == 1
    method, params = api.calls[0]
    assert method == "sendMessage"
    assert params["chat_id"] == 100
    assert params["text"] == "Выберите пиццу:"
    rows = params["reply_markup"]["inline_keyboard"]
    assert [row[0]["callback_data"] for row in rows] == list(PIZZAS)
    # На /start нет deleteMessage и answerCallbackQuery.
    assert not api.calls_of("deleteMessage")
    assert not api.calls_of("answerCallbackQuery")


async def test_callback_sends_three_calls_together(bot, api):
    api.hold = lambda method, params: True  # ответы не приходят

    task = asyncio.create_task(
        bot.handle_update(1, callback_update(0, 1, 100, 500, "pepperoni", "cb-1"))
    )
    # Три запроса уже отправлены, пока ни один не получил ответ.
    await until(lambda: len(api.calls) == 3)
    assert not api.done
    assert api.calls_of("answerCallbackQuery") == [{"callback_query_id": "cb-1"}]
    assert api.calls_of("deleteMessage") == [{"chat_id": 100, "message_id": 500}]

    api.gate.set()
    await asyncio.wait_for(task, 1)


async def test_callback_sends_each_method_exactly_once(bot, api):
    await bot.handle_update(1, callback_update(0, 1, 100, 500, "pepperoni", "cb-1"))

    assert len(api.calls) == 3
    assert len(api.calls_of("sendMessage")) == 1
    assert len(api.calls_of("deleteMessage")) == 1
    assert len(api.calls_of("answerCallbackQuery")) == 1


async def test_flow_pizza_size_drink_summary(bot, api):
    await bot.handle_update(1, callback_update(0, 1, 100, 500, "pepperoni", "cb-1"))
    await bot.handle_update(1, callback_update(1, 1, 100, 501, "large", "cb-2"))
    await bot.handle_update(1, callback_update(2, 1, 100, 502, "cola", "cb-3"))

    texts = [p["text"] for p in api.calls_of("sendMessage")]
    assert texts[0] == "Теперь выберите размер:"
    assert texts[1] == "Выберите напиток:"
    assert "Пепперони" in texts[2] and "Большая" in texts[2] and "Кола" in texts[2]
    # На итоге клавиатуры нет.
    assert "reply_markup" not in api.calls_of("sendMessage")[2]


async def test_start_resets_previous_choice(bot, api):
    await bot.handle_update(1, message_update(0, 1, 100, "/start"))
    await bot.handle_update(1, callback_update(1, 1, 100, 500, "pepperoni", "cb-1"))
    await bot.handle_update(1, message_update(2, 1, 100, "/start"))
    await bot.handle_update(1, callback_update(3, 1, 100, 501, "margherita", "cb-2"))
    await bot.handle_update(1, callback_update(4, 1, 100, 502, "small", "cb-3"))
    await bot.handle_update(1, callback_update(5, 1, 100, 503, "juice", "cb-4"))

    final = api.calls_of("sendMessage")[-1]["text"]
    assert "Маргарита" in final and "Сок" in final
    assert "Пепперони" not in final


async def test_unknown_text_does_not_crash(bot, api):
    await bot.handle_update(1, message_update(0, 1, 100, "привет"))

    assert len(api.calls) == 1
    assert api.calls[0][0] == "sendMessage"
    assert api.calls[0][1]["text"] == UNKNOWN_TEXT_HINT


async def test_unknown_callback_does_not_crash(bot, api):
    await bot.handle_update(1, callback_update(0, 1, 100, 500, "hacker", "cb-9"))

    assert api.calls_of("answerCallbackQuery") == [{"callback_query_id": "cb-9"}]
    assert len(api.calls) == 3  # ответ всё равно уходит, бот не падает


@pytest.mark.parametrize("pizza", list(PIZZAS))
@pytest.mark.parametrize("size", list(SIZES))
@pytest.mark.parametrize("drink", list(DRINKS))
async def test_any_combination_is_accepted(bot, api, pizza, size, drink):
    await bot.handle_update(1, callback_update(0, 1, 100, 500, pizza, "cb-1"))
    await bot.handle_update(1, callback_update(1, 1, 100, 501, size, "cb-2"))
    await bot.handle_update(1, callback_update(2, 1, 100, 502, drink, "cb-3"))

    final = api.calls_of("sendMessage")[-1]["text"]
    assert PIZZAS[pizza] in final
    assert SIZES[size] in final
    assert DRINKS[drink] in final
