PYTHON ?= python3
PIP ?= $(PYTHON) -m pip
TOKEN ?=

.PHONY: help install install-dev run test lint format docker-build docker-run clean

help:
	@echo "make install      - установить зависимости"
	@echo "make install-dev  - зависимости + инструменты разработки"
	@echo "make run          - запустить бота (TELEGRAM_TOKEN=... make run)"
	@echo "make test         - прогнать тесты"
	@echo "make lint         - проверить код ruff'ом"
	@echo "make format       - отформатировать код"
	@echo "make docker-build - собрать образ"
	@echo "make docker-run   - запустить контейнер (TELEGRAM_TOKEN=...)"
	@echo "make clean        - убрать кеши"

install:
	$(PIP) install -r requirements.txt

install-dev: install
	$(PIP) install -r requirements-dev.txt

run:
	$(PYTHON) -m bot

test:
	$(PYTHON) -m pytest

lint:
	$(PYTHON) -m ruff check bot tests

format:
	$(PYTHON) -m ruff format bot tests

docker-build:
	docker build -t unn-2026-gasenin-pizza-asynchronous .

docker-run:
	docker run --rm -e TELEGRAM_TOKEN='$(TOKEN)' unn-2026-gasenin-pizza-asynchronous

clean:
	rm -rf .pytest_cache .ruff_cache dist build
	find . -type d -name __pycache__ -exec rm -rf {} +
