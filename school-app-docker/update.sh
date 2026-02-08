#!/bin/bash

echo "🔄 Обновление School Marks Viewer..."

# Останавливаем приложение
echo "🛑 Останавливаем приложение..."
docker-compose down

# Удаляем старые образы
echo "🗑️ Удаляем старые образы..."
docker-compose build --no-cache

# Запускаем обновленное приложение
echo "🚀 Запускаем обновленное приложение..."
docker-compose up -d

echo "✅ Приложение обновлено!"
echo "🌍 Откройте браузер и перейдите по адресу: http://localhost:5000"





