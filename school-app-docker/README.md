# 🎓 School Marks Viewer - Docker Edition

Современное веб-приложение для просмотра школьных оценок и домашних заданий с красивым интерфейсом и мобильной оптимизацией.

## ✨ Особенности

- 🎨 **Современный дизайн** - Glassmorphism эффекты и анимации
- 📱 **Мобильная оптимизация** - Адаптивный интерфейс для всех устройств
- 🌙 **Темная тема** - Переключение между светлой и темной темой
- 🎤 **Голосовой ассистент** - Управление голосовыми командами
- 👤 **Множественные пользователи** - Поддержка нескольких аккаунтов
- 📊 **Статистика и аналитика** - Детальная статистика успеваемости
- 📤 **Экспорт данных** - Выгрузка в PDF, Excel, JSON
- 🔒 **Безопасность** - Изолированная среда Docker

## 🚀 Быстрый запуск

### Требования
- Docker
- Docker Compose
- 512MB RAM
- 1GB свободного места

### Установка

```bash
# 1. Скачайте или клонируйте проект
git clone <repository-url>
cd school-app-docker

# 2. Запустите приложение
docker-compose up -d

# 3. Откройте браузер
# http://localhost:5000
```

### Альтернативный запуск

```bash
# Linux/macOS
chmod +x *.sh
./start.sh

# Windows PowerShell
docker-compose up -d
```

## 📁 Структура проекта

```
school-app-docker/
├── 🐳 Docker файлы
│   ├── Dockerfile              # Docker образ
│   ├── docker-compose.yml      # Конфигурация
│   └── requirements.txt        # Python зависимости
├── 🐍 Python приложение
│   └── app.py                  # Flask сервер
├── 🌐 Веб-интерфейс
│   └── templates/
│       └── index.html          # HTML интерфейс
├── 📊 Данные
│   └── data/                   # Пользователи (создается автоматически)
│       └── users.json
├── 🛠 Скрипты управления
│   ├── start.sh               # Запуск
│   ├── stop.sh                # Остановка
│   └── update.sh              # Обновление
└── 📚 Документация
    ├── README.md              # Полная документация
    └── QUICK_START.md         # Быстрый старт
```

## 🛠 Управление приложением

### Основные команды

```bash
# 🚀 Запуск
docker-compose up -d

# 🛑 Остановка
docker-compose down

# 🔄 Перезапуск
docker-compose restart

# 📋 Логи
docker-compose logs -f

# 🔄 Обновление
docker-compose down
docker-compose build --no-cache
docker-compose up -d
```

### Скрипты (Linux/macOS)

```bash
# 🚀 Запуск
./start.sh

# 🛑 Остановка
./stop.sh

# 🔄 Обновление
./update.sh
```

## 🌐 Доступ к приложению

После запуска приложение доступно по адресам:

- **Локально**: http://localhost:5000
- **В локальной сети**: http://your-ip:5000
- **В Docker сети**: http://container-ip:5000

## ⚙️ Настройка

### Переменные окружения

```yaml
# docker-compose.yml
environment:
  - FLASK_ENV=production      # Режим Flask
  - FLASK_DEBUG=0            # Отладка (0/1)
```

### Персистентные данные

Данные пользователей сохраняются в папке `./data/` на хосте:

```bash
data/
└── users.json              # Пользователи и настройки
```

### Порты

```yaml
ports:
  - "5000:5000"             # Веб-интерфейс
```

## 🔧 Конфигурация

### Docker Compose

```yaml
version: '3.8'
services:
  school-app:
    build: .
    ports:
      - "5000:5000"
    volumes:
      - ./data:/app/data     # Персистентные данные
    environment:
      - FLASK_ENV=production
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:5000/"]
      interval: 30s
      timeout: 10s
      retries: 3
```

### Изменение порта

```yaml
ports:
  - "8080:5000"             # Изменить на порт 8080
```

## 📱 Функции приложения

### 🏠 Главная панель
- Просмотр домашних заданий
- Просмотр оценок за дату
- Журнал оценок
- Статистика успеваемости

### ⚙️ Настройки
- Управление пользователями
- Переключение темы
- Голосовой ассистент
- Экспорт данных

### 📱 Мобильная версия
- Адаптивный дизайн
- Нижняя навигация
- Touch-friendly интерфейс
- Оптимизация для iOS/Android

### 🎨 Дизайн
- Glassmorphism эффекты
- Плавные анимации
- Темная/светлая тема
- Современный UI/UX

## 🔒 Безопасность

- **Изолированная среда** - Приложение работает в Docker контейнере
- **Непривилегированный пользователь** - Безопасный запуск
- **Локальные данные** - Все данные хранятся локально
- **HTTPS готовность** - Поддержка SSL сертификатов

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

### Ошибки подключения

```bash
# Проверьте статус
docker-compose ps

# Перезапустите
docker-compose restart

# Пересоберите
docker-compose build --no-cache
```

### Проблемы с данными

```bash
# Проверьте права доступа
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

# Логи в реальном времени
docker-compose logs -f

# Использование ресурсов
docker stats
```

### Резервное копирование

```bash
# Копирование данных
cp -r data/ backup-$(date +%Y%m%d)/

# Восстановление
cp -r backup-20240101/data/ ./
```

## 🚀 Развертывание в продакшене

### Nginx прокси

```nginx
server {
    listen 80;
    server_name your-domain.com;
    
    location / {
        proxy_pass http://localhost:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

### SSL сертификат

```bash
# Let's Encrypt
certbot --nginx -d your-domain.com
```

### Автозапуск

```bash
# systemd сервис
sudo systemctl enable docker
sudo systemctl start docker
```

## 📄 Лицензия

MIT License - свободное использование и модификация.

## 🤝 Поддержка

При возникновении проблем:

1. 📋 Проверьте логи: `docker-compose logs`
2. 🔍 Убедитесь, что порт 5000 свободен
3. 📁 Проверьте права доступа к папке `data/`
4. 🐳 Перезапустите Docker: `docker-compose restart`

---

**🎓 School Marks Viewer** - Современное решение для просмотра школьных оценок!
