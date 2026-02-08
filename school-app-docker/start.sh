#!/bin/bash

echo "🚀 Запуск School Marks Viewer в Docker..."

# Проверяем наличие Docker
if ! command -v docker &> /dev/null; then
    echo "❌ Docker не установлен. Установите Docker и попробуйте снова."
    exit 1
fi

# Проверяем наличие Docker Compose
if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose не установлен. Установите Docker Compose и попробуйте снова."
    exit 1
fi

# Создаем папку для данных если не существует
mkdir -p data

# Запускаем приложение
echo "📦 Собираем Docker образ..."
docker-compose build

echo "🌐 Запускаем приложение..."
docker-compose up -d

echo "✅ Приложение запущено!"
echo "🌍 Откройте браузер и перейдите по адресу: http://localhost:5000"
echo ""
echo "📋 Полезные команды:"
echo "  docker-compose logs -f    # Посмотреть логи"
echo "  docker-compose down       # Остановить приложение"
echo "  docker-compose restart    # Перезапустить"
echo ""
echo "🛑 Для остановки выполните: docker-compose down"





