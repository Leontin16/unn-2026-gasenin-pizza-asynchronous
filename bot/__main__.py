"""Точка входа: переменные окружения и запуск процесса."""

import asyncio
import logging
import os
import sys

from aiohttp import ClientSession

from .api import DEFAULT_BASE_URL, TelegramAPI
from .core import PizzaBot


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    if not os.environ.get("TELEGRAM_TOKEN"):
        sys.exit("Переменная окружения TELEGRAM_TOKEN обязательна")
    base_url = os.environ.get("TELEGRAM_BASE_URL", DEFAULT_BASE_URL).rstrip("/")

    async def runner():
        async with ClientSession() as session:
            bot = PizzaBot(TelegramAPI(session, base_url))
            await bot.run()

    try:
        asyncio.run(runner())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
