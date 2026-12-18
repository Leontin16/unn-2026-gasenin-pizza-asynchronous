# Асинхронный бот заказа пиццы

Лабораторная работа: асинхронный Telegram-бот на Python (aiohttp, long polling).
Сценарий заказа: `/start` -> пицца -> размер -> напиток -> итог словами с кнопок.

## Структура

    unn-2026-gasenin-pizza-asynchronous/
    ├── .github/
    │   └── workflows/
    │       └── ci.yml            # lint + тесты на каждый push
    ├── bot/
    │   ├── __init__.py
    │   ├── __main__.py           # точка входа: env и запуск процесса
    │   ├── api.py                # клиент Bot API: {BASE}/bot{TOKEN}/{method}
    │   ├── catalog.py            # каталог, клавиатуры, итог
    │   └── core.py               # long polling, очереди, шаги заказа
    ├── tests/
    │   ├── conftest.py           # фикстуры и конструкторы update
    │   ├── fake_api.py           # фальшивый Bot API: записывает вызовы, умеет задерживать ответы
    │   ├── test_catalog.py
    │   ├── test_ordering.py
    │   └── test_single_update.py
    ├── .dockerignore
    ├── .gitignore
    ├── Dockerfile
    ├── Makefile
    ├── README.md
    ├── pyproject.toml
    ├── requirements-dev.txt
    └── requirements.txt

## Запуск

Нужен Python 3.10+. Токен берётся из окружения, адрес Bot API переопределяется
переменной `TELEGRAM_BASE_URL` (по умолчанию `https://api.telegram.org`).

    TELEGRAM_TOKEN=123456:ABC make run

То же через Docker (токен и адрес API приходят через окружение):

    TELEGRAM_TOKEN=123456:ABC make docker-build docker-run

## Make-цели

    make install       # зависимости
    make install-dev   # зависимости + pytest, pytest-asyncio, ruff
    make run           # запуск бота
    make test          # тесты
    make lint          # ruff check bot tests
    make format        # ruff format bot tests
    make docker-build  # сборка образа
    make docker-run    # запуск контейнера
    make clean         # кеши

## Как это устроено

- Один цикл `getUpdates`: `timeout=30` (5..60), `limit=100` (1..100), первый
  `offset=0`, `allowed_updates=["message", "callback_query"]`. Второй poll не
  отправляется, пока первый ждёт ответа; после ответа следующий уходит сразу и
  не ждёт `sendMessage`/`deleteMessage`/`answerCallbackQuery`.
- `offset` сдвигается на `update_id + 1` последнего принятого update за всю
  пачку сразу; на пустом результате повторяется тот же offset.
- На нажатие кнопки уходят вместе три вызова: `deleteMessage` нажатого
  сообщения, `sendMessage` следующего шага и `answerCallbackQuery`. Каждый метод
  ровно один раз, порядок любой; все запросы отправлены до первого ответа.
- У каждого пользователя своя очередь: шаги одного человека идут по очереди,
  разные люди обслуживаются одновременно.
- `/start` в любой момент сбрасывает заказ и открывает меню пицц.
- Каталог: 5 пицц x 3 размера x 5 напитков = 75 комбинаций. В итог попадают
  подписи выбранных кнопок; для напитка `none` — подпись «Без напитка».
- Посторонний текст и неизвестные кнопки не роняют бота.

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
