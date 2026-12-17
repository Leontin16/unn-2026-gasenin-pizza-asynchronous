"""Тесты очередей: один человек по очереди, два человека одновременно."""

import asyncio

import pytest
from conftest import callback_update, message_update
from fake_api import until

from bot.catalog import DRINK_MENU_TEXT


async def test_same_user_steps_go_one_by_one(bot, api):
    api.hold = lambda method, params: True  # все ответы зависли

    first = callback_update(0, 1, 100, 500, "pepperoni", "cb-1")
    second = callback_update(1, 1, 100, 501, "large", "cb-2")
    bot.dispatch(first)
    bot.dispatch(second)

    # Пока три вызова первого нажатия без ответа, вызовов второго нет.
    await until(lambda: len(api.calls) == 3)
    await asyncio.sleep(0.05)
    assert len(api.calls) == 3
    assert not api.done

    # Ответы пришли: уходит шаг второго нажатия.
    api.gate.set()
    await asyncio.wait_for(bot.queues[1].join(), 1)
    assert len(api.calls) == 6
    assert [m for (m, _) in api.calls] == [
        "answerCallbackQuery",
        "deleteMessage",
        "sendMessage",
        "answerCallbackQuery",
        "deleteMessage",
        "sendMessage",
    ]
    assert api.calls[3][1] == {"callback_query_id": "cb-2"}
    assert api.calls[4][1] == {"chat_id": 100, "message_id": 501}
    assert api.calls[5][1]["text"] == DRINK_MENU_TEXT


async def test_two_users_are_served_in_parallel(bot, api):
    api.hold = lambda method, params: params.get("chat_id") == 100  # держим только первого

    bot.dispatch(message_update(0, 1, 100, "/start"))
    bot.dispatch(message_update(1, 2, 200, "/start"))
    await until(lambda: len(api.done) == 1)

    # Второй получил меню, не дожидаясь ответа для первого.
    assert api.done[0][1]["chat_id"] == 200
    assert any(p["chat_id"] == 100 for p in api.calls_of("sendMessage"))
    assert not any(p["chat_id"] == 100 for p in api.done_of("sendMessage"))

    api.gate.set()
    await until(lambda: any(p["chat_id"] == 100 for p in api.done_of("sendMessage")))
    assert any(p["chat_id"] == 200 for p in api.done_of("sendMessage"))


async def test_dispatch_ignores_updates_without_identity(bot):
    bot.dispatch({"update_id": 0, "my_chat_member": {}})
    assert not bot.queues


async def test_worker_survives_api_errors(bot, api):
    api.fail_methods = {"sendMessage"}

    bot.dispatch(message_update(0, 1, 100, "/start"))
    bot.dispatch(message_update(1, 1, 100, "/start"))
    await asyncio.wait_for(bot.queues[1].join(), 1)

    assert len(api.calls_of("sendMessage")) == 2  # бот не упал и не перестал отвечать


@pytest.mark.parametrize(
    "updates, current, expected",
    [
        ([], 0, 0),
        ([], 7, 7),
        ([{"update_id": 5}], 0, 6),
        ([{"update_id": 3}, {"update_id": 9}, {"update_id": 4}], 0, 10),
        ([{"update_id": 3}, {"update_id": 9}], 2, 10),
    ],
)
def test_next_offset_covers_whole_batch(updates, current, expected):
    from bot.core import next_offset

    assert next_offset(updates, current) == expected
