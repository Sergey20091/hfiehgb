# 🚀 Инструкция по запуску

## ✅ Проверка готовности

### 1. Требования
- Docker
- Docker Compose
- Свободный порт 5000

### 2. Проверка файлов
```bash
# Проверьте, что все файлы на месте
ls -la
# Должны быть: Dockerfile, docker-compose.yml, app.py, templates/, data/
```

### 3. Тест готовности
```bash
# Linux/macOS
chmod +x test.sh
./test.sh

# Windows PowerShell
# Проверьте вручную наличие файлов
```

## 🚀 Запуск

### Способ 1: Docker Compose (рекомендуется)
```bash
# Запуск
docker-compose up -d

# Проверка статуса
docker-compose ps

# Логи
docker-compose logs -f
```

### Способ 2: Скрипты (Linux/macOS)
```bash
# Сделать исполняемыми
chmod +x *.sh

# Запуск
./start.sh

# Остановка
./stop.sh

# Обновление
./update.sh
```

## 🌐 Доступ

После запуска откройте браузер:
- **Локально**: http://localhost:5000
- **В сети**: http://your-ip:5000

## 🛠 Управление

### Основные команды
```bash
# Статус
docker-compose ps

# Логи
docker-compose logs -f

# Остановка
docker-compose down

# Перезапуск
docker-compose restart

# Обновление
docker-compose down
docker-compose build --no-cache
docker-compose up -d
```

### Просмотр логов
```bash
# Все логи
docker-compose logs

# Логи в реальном времени
docker-compose logs -f

# Логи конкретного сервиса
docker-compose logs school-app
```

## 🔧 Настройка

### Изменение порта
Отредактируйте `docker-compose.yml`:
```yaml
ports:
  - "8080:5000"  # Изменить на нужный порт
```

### Переменные окружения
```yaml
environment:
  - FLASK_ENV=production
  - FLASK_DEBUG=0
```

## 🆘 Решение проблем

### Приложение не запускается
```bash
# Проверьте Docker
docker --version
docker-compose --version

# Проверьте порт
netstat -tulpn | grep :5000

# Посмотрите логи
docker-compose logs
```

### Ошибки сборки
```bash
# Очистите кэш
docker-compose down
docker system prune -f
docker-compose build --no-cache
docker-compose up -d
```

### Проблемы с данными
```bash
# Проверьте права
ls -la data/

# Восстановите права
chmod 755 data/
chmod 644 data/users.json
```

## 📊 Мониторинг

### Проверка здоровья
```bash
# Статус контейнера
docker-compose ps

# Использование ресурсов
docker stats

# Логи приложения
docker-compose logs school-app
```

### Резервное копирование
```bash
# Копирование данных
cp -r data/ backup-$(date +%Y%m%d)/

# Восстановление
cp -r backup-20240101/data/ ./
```

## 🎯 Готово!

Если все прошло успешно, вы увидите:
- ✅ Контейнер запущен
- ✅ Порт 5000 открыт
- ✅ Приложение доступно в браузере
- ✅ Все функции работают

**Удачного использования! 🎓**





