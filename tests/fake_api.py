"""Фальшивый Bot API для тестов: запоминает вызовы и умеет задерживать ответы."""

import asyncio


class FakeAPI:
    """Записывает все вызовы в `calls` до ожидания, завершённые — в `done`.

    `hold` — функция (method, params) -> bool: какие вызовы держать без ответа,
    пока `gate` не открыт. Так проверяется, что запросы уже отправлены,
    пока предыдущие ещё без ответа.
    """

    def __init__(self):
        self.calls = []
        self.done = []
        self.gate = asyncio.Event()
        self.hold = None
        self.fail_methods = set()

    def calls_of(self, method):
        return [params for (m, params) in self.calls if m == method]

    def done_of(self, method):
        return [params for (m, params) in self.done if m == method]

    async def call(self, method, **params):
        # Вызов сначала регистрируется (запрос отправлен), только потом ждёт ответа.
        self.calls.append((method, params))
        if self.hold is not None and self.hold(method, params):
            await self.gate.wait()
        if method in self.fail_methods:
            raise RuntimeError(f"{method} failed")
        self.done.append((method, params))
        return []


async def until(condition, timeout=1.0):
    """Ждать, пока условие не выполнится (для моментов «запрос уже отправлен»)."""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while not condition():
        if loop.time() > deadline:
            raise TimeoutError("condition not met")
        await asyncio.sleep(0.01)
