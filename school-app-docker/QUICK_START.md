# 🚀 Быстрый старт

## Установка и запуск

### 1. Клонируйте или скачайте проект
```bash
git clone <repository-url>
cd school-app-docker
```

### 2. Запустите приложение
```bash
# Linux/macOS
chmod +x *.sh
./start.sh

# Windows (PowerShell)
docker-compose up -d
```

### 3. Откройте браузер
Перейдите по адресу: **http://localhost:5000**

## Управление

### Остановка
```bash
# Linux/macOS
./stop.sh

# Windows
docker-compose down
```

### Обновление
```bash
# Linux/macOS
./update.sh

# Windows
docker-compose down
docker-compose build --no-cache
docker-compose up -d
```

### Просмотр логов
```bash
docker-compose logs -f
```

## Структура проекта

```
school-app-docker/
├── Dockerfile              # Docker образ
├── docker-compose.yml      # Конфигурация
├── requirements.txt        # Python зависимости
├── app.py                 # Flask приложение
├── templates/
│   └── index.html         # Веб-интерфейс
├── data/                  # Данные (создается автоматически)
├── start.sh              # Скрипт запуска
├── stop.sh               # Скрипт остановки
├── update.sh             # Скрипт обновления
└── README.md             # Полная документация
```

## Требования

- Docker
- Docker Compose
- 512MB RAM
- 1GB свободного места

## Поддержка

При проблемах проверьте:
1. Установлен ли Docker
2. Свободен ли порт 5000
3. Логи: `docker-compose logs`





