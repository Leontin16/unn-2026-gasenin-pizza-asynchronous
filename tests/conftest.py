"""Общие фикстуры и конструкторы update."""

import pytest
from fake_api import FakeAPI

from bot.core import PizzaBot


@pytest.fixture
def api():
    return FakeAPI()


@pytest.fixture
def bot(api):
    return PizzaBot(api)


def message_update(update_id, user_id, chat_id, text):
    return {
        "update_id": update_id,
        "message": {
            "message_id": 1000 + update_id,
            "from": {"id": user_id},
            "chat": {"id": chat_id},
            "text": text,
        },
    }


def callback_update(update_id, user_id, chat_id, message_id, data, callback_id):
    return {
        "update_id": update_id,
        "callback_query": {
            "id": callback_id,
            "from": {"id": user_id},
            "message": {"message_id": message_id, "chat": {"id": chat_id}},
            "data": data,
        },
    }
