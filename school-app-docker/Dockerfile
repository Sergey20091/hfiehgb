# Оптимизированный Docker образ для School Marks Viewer
# Используем Python 3.11 slim для минимального размера

# =============================================================================
# ЭТАП 1: Сборка (Builder stage)
# =============================================================================
FROM python:3.11-slim AS builder

WORKDIR /build

# Устанавливаем системные зависимости для сборки
RUN apt-get update && apt-get install -y \
    gcc \
    --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

# Копируем и устанавливаем зависимости
COPY requirements.txt .
RUN pip wheel --no-cache-dir --wheel-dir /wheels -r requirements.txt

# =============================================================================
# ЭТАП 2: Финальный образ
# =============================================================================
FROM python:3.11-slim

# Метаданные образа
LABEL maintainer="School App <support@school.local>"
LABEL description="School Marks Viewer - Web Application"
LABEL version="2.0.0"

WORKDIR /app

# Устанавливаем системные зависимости
RUN apt-get update && apt-get install -y \
    curl \
    --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

# Копируем wheels из этапа сборки
COPY --from=builder /wheels /wheels

# Устанавливаем Python зависимости из wheels
RUN pip install --no-cache-dir --find-links=/wheels -r requirements.txt

# Копируем исходный код
COPY --chown=1000:1000 app.py ./
COPY --chown=1000:1000 templates/ ./templates/

# Создаем директорию для данных
RUN mkdir -p data && chown -R 1000:1000 /app

# Создаем непривилегированного пользователя
RUN useradd -m -u 1000 appuser
USER appuser

# Переменные окружения
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV FLASK_ENV=production

# Открываем порт
EXPOSE 5000

# Healthcheck
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:5000/api/health || exit 1

# Команда запуска
CMD ["python", "app.py"]
