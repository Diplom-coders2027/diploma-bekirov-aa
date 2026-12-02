# ==============================================================================
# Makefile — команды быстрого управления проектом
# ==============================================================================

PYTHON ?= python

.PHONY: help install run check docker-up docker-down clean

help:
	@echo "Доступные команды:"
	@echo "  make install      - Установка зависимостей проекта"
	@echo "  make run          - Локальный запуск приложения"
	@echo "  make check        - Проверка синтаксиса Python"
	@echo "  make docker-up    - Сборка и запуск контейнеров в фоне"
	@echo "  make docker-down  - Остановка контейнеров проекта"
	@echo "  make clean        - Очистка временных файлов и кэша"

install:
	$(PYTHON) -m pip install -r requirements.txt

run:
	$(PYTHON) src/app.py

check:
	$(PYTHON) -m compileall -q src

# 5. Управление Docker Compose
docker-up:
	docker compose up --build -d

docker-down:
	docker compose down

# 6. Очистка временных файлов
clean:
	@echo "Очистка временных файлов..."
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
