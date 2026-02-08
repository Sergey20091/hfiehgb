#!/bin/bash

echo "🧪 Тестирование Docker-приложения..."

# Проверяем Docker
if ! command -v docker &> /dev/null; then
    echo "❌ Docker не установлен"
    exit 1
fi

if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose не установлен"
    exit 1
fi

echo "✅ Docker и Docker Compose установлены"

# Проверяем файлы
if [ ! -f "Dockerfile" ]; then
    echo "❌ Dockerfile не найден"
    exit 1
fi

if [ ! -f "docker-compose.yml" ]; then
    echo "❌ docker-compose.yml не найден"
    exit 1
fi

if [ ! -f "app.py" ]; then
    echo "❌ app.py не найден"
    exit 1
fi

if [ ! -f "templates/index.html" ]; then
    echo "❌ templates/index.html не найден"
    exit 1
fi

echo "✅ Все необходимые файлы найдены"

# Создаем папку data если не существует
mkdir -p data

# Проверяем порт
if lsof -Pi :5000 -sTCP:LISTEN -t >/dev/null 2>&1; then
    echo "⚠️  Порт 5000 уже занят"
    echo "Остановите другие приложения или измените порт в docker-compose.yml"
    exit 1
fi

echo "✅ Порт 5000 свободен"

echo ""
echo "🚀 Готово к запуску!"
echo "Выполните: docker-compose up -d"
echo "Затем откройте: http://localhost:5000"





