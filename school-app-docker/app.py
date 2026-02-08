#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🌐 ВЕБ-САЙТ ДЛЯ ПРОСМОТРА ОЦЕНОК ШКОЛЫ
Flask приложение с локальным хостингом

Улучшенная версия с:
- Rate limiting
- Кэширование
- Структурированное логирование
- Улучшенная обработка ошибок
"""

import logging
import time
import hashlib
from functools import wraps
from flask import Flask, render_template, request, jsonify, g
import requests
import json
import re
from datetime import datetime, timedelta
from datetime import datetime as dt
import os
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from contextlib import contextmanager

# Настройка логирования
LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
logging.basicConfig(level=logging.INFO, format=LOG_FORMAT)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Конфигурация
app.config['JSON_SORT_KEYS'] = False
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max


@dataclass
class RateLimitConfig:
    """Конфигурация rate limiting"""
    requests_per_minute: int = 30
    requests_per_hour: int = 200


@dataclass
class CacheConfig:
    """Конфигурация кэширования"""
    marks_cache_seconds: int = 300  # 5 минут
    homework_cache_seconds: int = 600  # 10 минут
    users_cache_seconds: int = 60  # 1 минута


# Глобальные конфигурации
RATE_LIMIT = RateLimitConfig()
CACHE_CONFIG = CacheConfig()

# Кэш в памяти
_cache: Dict[str, Dict[str, Any]] = {}


class RateLimiter:
    """Rate limiter с использованием скользящего окна"""
    
    def __init__(self, requests_per_minute: int, requests_per_hour: int):
        self.requests_per_minute = requests_per_minute
        self.requests_per_hour = requests_per_hour
        self._minute_counts: Dict[str, List[float]] = {}
        self._hour_counts: Dict[str, List[float]] = {}
    
    def _cleanup_old(self, counts: Dict[str, List[float]], window: float):
        """Удалить устаревшие записи"""
        current_time = time.time()
        for key in list(counts.keys()):
            counts[key] = [t for t in counts[key] if current_time - t < window]
            if not counts[key]:
                del counts[key]
    
    def _get_key(self) -> str:
        """Получить ключ для rate limiting"""
        if request.is_json:
            # Для API запросов используем IP + endpoint
            return f"{request.remote_addr}:{request.endpoint}"
        return f"{request.remote_addr}:{request.path}"
    
    def is_allowed(self) -> bool:
        """Проверить, разрешен ли запрос"""
        key = self._get_key()
        current_time = time.time()
        
        # Очистка старых записей
        self._cleanup_old(self._minute_counts, 60)
        self._cleanup_old(self._hour_counts, 3600)
        
        # Проверка лимитов
        minute_count = len(self._minute_counts.get(key, []))
        hour_count = len(self._hour_counts.get(key, []))
        
        if minute_count >= self.requests_per_minute or hour_count >= self.requests_per_hour:
            return False
        
        # Записываем запрос
        if key not in self._minute_counts:
            self._minute_counts[key] = []
        if key not in self._hour_counts:
            self._hour_counts[key] = []
        
        self._minute_counts[key].append(current_time)
        self._hour_counts[key].append(current_time)
        
        return True


class CacheManager:
    """Менеджер кэша в памяти"""
    
    @staticmethod
    def get(key: str) -> Optional[Any]:
        """Получить значение из кэша"""
        if key in _cache:
            data = _cache[key]
            if time.time() - data['timestamp'] < data['ttl']:
                return data['value']
            del _cache[key]
        return None
    
    @staticmethod
    def set(key: str, value: Any, ttl: int):
        """Установить значение в кэш"""
        _cache[key] = {
            'value': value,
            'timestamp': time.time(),
            'ttl': ttl
        }
    
    @staticmethod
    def delete(key: str):
        """Удалить из кэша"""
        if key in _cache:
            del _cache[key]
    
    @staticmethod
    def clear():
        """Очистить весь кэш"""
        _cache.clear()


# Глобальный rate limiter
rate_limiter = RateLimiter(
    RATE_LIMIT.requests_per_minute,
    RATE_LIMIT.requests_per_hour
)


def rate_limit_decorator(f):
    """Декоратор для rate limiting"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not rate_limiter.is_allowed():
            logger.warning(f"Rate limit exceeded for {request.remote_addr}")
            return jsonify({
                'success': False,
                'error': 'Слишком много запросов. Попробуйте позже.',
                'retry_after': 60
            }), 429
        return f(*args, **kwargs)
    return decorated_function


def api_error_handler(message: str, status_code: int = 400) -> tuple:
    """Создать стандартный ответ об ошибке API"""
    return jsonify({
        'success': False,
        'error': message
    }), status_code


class UserManager:
    """Менеджер пользователей с улучшенной обработкой ошибок"""
    
    def __init__(self, users_file: str = 'data/users.json'):
        self.users_file = users_file
        self.users: List[Dict] = []
        self.current_user_id: Optional[int] = None
        self.load_users()
    
    def load_users(self):
        """Загрузить пользователей из файла с улучшенной обработкой"""
        try:
            os.makedirs(os.path.dirname(self.users_file), exist_ok=True)
            
            if os.path.exists(self.users_file):
                with open(self.users_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                    if not content.strip():
                        logger.warning("Файл users.json пуст")
                        self.users = []
                        return
                    
                    data = json.loads(content)
                    self.users = data.get('users', [])
                    self.current_user_id = data.get('current_user')
                    
                    logger.info(f"Загружено пользователей: {len(self.users)}")
                    if self.current_user_id:
                        logger.info(f"Текущий пользователь ID: {self.current_user_id}")
            else:
                logger.info("Файл users.json не найден, создаю пустой список")
                self.users = []
                
        except json.JSONDecodeError as e:
            logger.error(f"Ошибка парсинга JSON: {e}")
            self.users = []
            self.current_user_id = None
        except PermissionError as e:
            logger.error(f"Ошибка доступа к файлу: {e}")
            self.users = []
        except Exception as e:
            logger.error(f"Неожиданная ошибка загрузки: {e}")
            self.users = []
    
    def save_users(self) -> bool:
        """Сохранить пользователей в файл"""
        try:
            os.makedirs(os.path.dirname(self.users_file), exist_ok=True)
            
            data = {
                'users': self.users,
                'current_user': self.current_user_id
            }
            
            # Атомарная запись через временный файл
            temp_file = f"{self.users_file}.tmp"
            with open(temp_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            # Атомарная замена
            os.replace(temp_file, self.users_file)
            
            logger.info(f"Пользователи сохранены: {len(self.users)}")
            return True
            
        except Exception as e:
            logger.error(f"Ошибка сохранения пользователей: {e}")
            return False
    
    def get_current_user(self) -> Optional[Dict]:
        """Получить текущего пользователя"""
        for user in self.users:
            if user.get('id') == self.current_user_id:
                return user
        return None
    
    def add_user(self, name: str, sessionid: str, cookies: str) -> Optional[Dict]:
        """Добавить нового пользователя с валидацией"""
        # Валидация входных данных
        if not name or not name.strip():
            logger.error("Попытка добавить пользователя с пустым именем")
            return None
        
        if not sessionid or len(sessionid) < 10:
            logger.error("Попытка добавить пользователя с некорректным sessionid")
            return None
        
        new_id = max([u.get('id', 0) for u in self.users], default=0) + 1
        user = {
            'id': new_id,
            'name': name.strip(),
            'sessionid': sessionid,
            'cookies': cookies,
            'is_active': True,
            'created_at': dt.now().isoformat()
        }
        
        self.users.append(user)
        
        # Если это первый пользователь, делаем его текущим
        if self.current_user_id is None:
            self.current_user_id = new_id
        
        if self.save_users():
            logger.info(f"Добавлен пользователь: {name} (ID: {new_id})")
            return user
        
        # Откат при ошибке сохранения
        self.users.pop()
        return None
    
    def switch_user(self, user_id: int) -> bool:
        """Переключиться на другого пользователя"""
        # Проверяем существование пользователя
        user_exists = any(u.get('id') == user_id for u in self.users)
        if not user_exists:
            logger.warning(f"Попытка переключиться на несуществующего пользователя {user_id}")
            return False
        
        self.current_user_id = user_id
        if self.save_users():
            logger.info(f"Переключен на пользователя {user_id}")
            CacheManager.clear()  # Очищаем кэш при смене пользователя
            return True
        return False
    
    def get_all_users(self) -> List[Dict]:
        """Получить всех пользователей (без чувствительных данных)"""
        return [
            {
                'id': u.get('id'),
                'name': u.get('name'),
                'is_active': u.get('is_active', True)
            }
            for u in self.users
        ]
    
    def update_user_token(self, user_id: int, new_sessionid: str, new_cookies: str) -> bool:
        """Обновить токен пользователя"""
        for user in self.users:
            if user.get('id') == user_id:
                user['sessionid'] = new_sessionid
                user['cookies'] = new_cookies
                user['updated_at'] = dt.now().isoformat()
                if self.save_users():
                    logger.info(f"Обновлен токен для пользователя {user_id}")
                    CacheManager.clear()
                    return True
                return False
        return False
    
    def delete_user(self, user_id: int) -> bool:
        """Удалить пользователя"""
        original_count = len(self.users)
        self.users = [u for u in self.users if u.get('id') != user_id]
        
        if len(self.users) < original_count:
            if self.current_user_id == user_id:
                self.current_user_id = self.users[0].get('id') if self.users else None
            
            if self.save_users():
                logger.info(f"Удален пользователь {user_id}")
                CacheManager.clear()
                return True
        
        return False

class SchoolAPI:
    """API клиент для школьного сервиса с улучшенной обработкой ошибок"""
    
    def __init__(self, user_manager: UserManager):
        self.base_url = "https://xn--80atdl2c.xn--33-6kcadhwnl3cfdx.xn--p1ai/api/MarkService/GetSummaryMarks"
        self.homework_url = "https://xn--80atdl2c.xn--33-6kcadhwnl3cfdx.xn--p1ai/api/HomeworkService/GetHomeworkFromRange"
        self.profiles_url = "https://xn--80atdl2c.xn--33-6kcadhwnl3cfdx.xn--p1ai/api/MultiprofileService/getProfiles"
        self.user_manager = user_manager
        self.session = requests.Session()
        self._update_session()
    
    def _get_current_user(self) -> Optional[Dict]:
        """Безопасное получение текущего пользователя"""
        return self.user_manager.get_current_user()
    
    def _update_session(self):
        """Обновить сессию с данными текущего пользователя"""
        current_user = self._get_current_user()
        if current_user:
            self.session.headers.update({
                'Accept': 'application/json, text/javascript, */*; q=0.01',
                'Accept-Encoding': 'gzip, deflate, br, zstd',
                'Accept-Language': 'ru,en;q=0.9',
                'Connection': 'keep-alive',
                'Cookie': current_user.get('cookies', ''),
                'Host': 'xn--80atdl2c.xn--33-6kcadhwnl3cfdx.xn--p1ai',
                'Referer': 'https://xn--80atdl2c.xn--33-6kcadhwnl3cfdx.xn--p1ai/personal-area/',
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 YaBrowser/25.12.0.0 Safari/537.36',
                'X-Requested-With': 'XMLHttpRequest'
            })
            logger.debug("Сессия обновлена")
    
    def _extract_sessionid_from_cookie(self, set_cookie: str) -> Optional[str]:
        """Извлечь sessionid из Set-Cookie заголовка"""
        if 'sessionid=' not in set_cookie:
            return None
        
        try:
            start = set_cookie.find('sessionid=') + len('sessionid=')
            end = set_cookie.find(';', start)
            end = end if end != -1 else len(set_cookie)
            return set_cookie[start:end]
        except Exception:
            return None
    
    def _update_token_from_response(self, response) -> bool:
        """Обновить токен из Set-Cookie заголовка ответа"""
        if 'Set-Cookie' not in response.headers:
            return False
        
        set_cookie = response.headers.get('Set-Cookie', '')
        new_sessionid = self._extract_sessionid_from_cookie(set_cookie)
        
        if not new_sessionid:
            return False
        
        current_user = self._get_current_user()
        if not current_user:
            return False
        
        old_sessionid = current_user.get('sessionid', '')
        if new_sessionid == old_sessionid:
            return False  # Токен не изменился
        
        cookies = current_user.get('cookies', '')
        cookies = re.sub(r'sessionid=[^;]+', f'sessionid={new_sessionid}', cookies)
        
        if f'sessionid={new_sessionid}' not in cookies:
            cookies = f"{cookies}; sessionid={new_sessionid}" if cookies else f"sessionid={new_sessionid}"
        
        result = self.user_manager.update_user_token(
            current_user.get('id'),
            new_sessionid,
            cookies
        )
        
        if result:
            self._update_session()
            logger.info(f"Токен обновлен: {new_sessionid[:20]}...")
        
        return result
    
    def check_token_validity(self) -> bool:
        """Проверить валидность токена"""
        try:
            response = self.session.get(self.profiles_url, timeout=10)
            
            # Обновляем токен если он изменился
            self._update_token_from_response(response)
            
            if response.status_code == 200:
                try:
                    response.json()
                    return True
                except json.JSONDecodeError:
                    return False
            elif response.status_code in [401, 403]:
                logger.warning("Токен невалиден (401/403)")
                return False
            
            return True  # Другие ошибки считаем временными
            
        except requests.exceptions.Timeout:
            logger.warning("Таймаут при проверке токена")
            return True  # Считаем токен валидным при проблемах с сетью
        except Exception as e:
            logger.error(f"Ошибка проверки токена: {e}")
            return True
    
    def _make_request(self, method: str, url: str, **kwargs) -> Optional[requests.Response]:
        """Выполнить запрос с автоматической проверкой и обновлением токена"""
        if not self.check_token_validity():
            logger.warning("Токен невалиден перед запросом")
            return None
        
        try:
            if method.upper() == 'GET':
                response = self.session.get(url, timeout=10, **kwargs)
            elif method.upper() == 'POST':
                response = self.session.post(url, timeout=10, **kwargs)
            else:
                response = self.session.request(method, url, timeout=10, **kwargs)
            
            # Обновляем токен из ответа
            self._update_token_from_response(response)
            
            if response.status_code in [401, 403]:
                logger.warning(f"Получен статус {response.status_code}")
                return None
            
            return response
            
        except requests.exceptions.Timeout:
            logger.warning(f"Таймаут запроса к {url}")
            return None
        except Exception as e:
            logger.error(f"Ошибка запроса: {e}")
            return None
    
    def get_homework_active_week(self) -> List[Dict]:
        """Получить домашние задания за активную неделю"""
        cache_key = f"homework_active_week"
        cached = CacheManager.get(cache_key)
        if cached is not None:
            logger.debug("Возврат кэшированных домашних заданий")
            return cached
        
        try:
            response = self._make_request('GET', self.homework_url)
            if response and response.status_code == 200:
                try:
                    data = response.json()
                    CacheManager.set(cache_key, data, CACHE_CONFIG.homework_cache_seconds)
                    return data
                except json.JSONDecodeError:
                    return []
            return []
        except Exception:
            return []
    
    def parse_date(self, date_str: str) -> Optional[datetime]:
        """Парсинг даты в разных форматах"""
        date_str = date_str.strip()
        formats = [
            '%Y-%m-%d',      # 2025-09-04
            '%d-%m-%Y',      # 04-09-2025
            '%d.%m.%Y',      # 04.09.2025
            '%d/%m/%Y',      # 04/09/2025
            '%Y.%m.%d',      # 2025.09.04
        ]
        
        for fmt in formats:
            try:
                return datetime.strptime(date_str, fmt)
            except ValueError:
                continue
        
        logger.warning(f"Не удалось распознать дату: {date_str}")
        return None
    
    def get_marks_for_date(self, date: str) -> Optional[Dict]:
        """Получить оценки за дату"""
        cache_key = f"marks_{date}"
        cached = CacheManager.get(cache_key)
        if cached is not None:
            logger.debug(f"Возврат кэшированных оценок за {date}")
            return cached
        
        response = self._make_request('GET', self.base_url, params={'date': date})
        if response and response.status_code == 200:
            try:
                data = response.json()
                CacheManager.set(cache_key, data, CACHE_CONFIG.marks_cache_seconds)
                return data
            except json.JSONDecodeError:
                return None
        return None
    
    def get_marks_for_period(self, start_date: str, end_date: str) -> List[Dict]:
        """Получить оценки за период"""
        start = self.parse_date(start_date)
        end = self.parse_date(end_date)
        
        if not start or not end:
            return []
        
        if start > end:
            start, end = end, start  # Меняем местами
        
        all_marks = []
        current = start
        
        while current <= end:
            date_str = current.strftime('%Y-%m-%d')
            data = self.get_marks_for_date(date_str)
            
            if data and data.get('summary_marks_data'):
                marks_data = data['summary_marks_data'][0]
                disciplines = marks_data.get('discipline_marks', [])
                
                for discipline in disciplines:
                    name = discipline.get('discipline', 'Неизвестно')
                    marks = discipline.get('marks', [])
                    
                    for mark in marks:
                        if mark.get('date') == date_str:
                            all_marks.append({
                                'date': date_str,
                                'subject': name,
                                'mark': mark.get('mark', ''),
                                'description': mark.get('description', '')
                            })
            
            current += timedelta(days=1)
        
        return all_marks
    
    def get_homework_for_date(self, date: str) -> List[Dict]:
        """Получить домашние задания за конкретную дату"""
        target_date = self.parse_date(date)
        if not target_date:
            return []
        
        cache_key = f"homework_{date}"
        cached = CacheManager.get(cache_key)
        if cached is not None:
            return cached
        
        try:
            params = {'date': target_date.strftime('%Y-%m-%d')}
            response = self._make_request('GET', self.homework_url, params=params)
            
            if response and response.status_code == 200:
                try:
                    data = response.json()
                    CacheManager.set(cache_key, data, CACHE_CONFIG.homework_cache_seconds)
                    return data
                except json.JSONDecodeError:
                    return []
            return []
        except Exception:
            return []

# Создаем экземпляры
user_manager = UserManager()
school_api = SchoolAPI(user_manager)


@app.before_request
def before_request():
    """Выполняется перед каждым запросом"""
    g.start_time = time.time()


@app.after_request
def after_request(response):
    """Добавляем заголовки безопасности и время выполнения"""
    # Заголовки безопасности
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'SAMEORIGIN'
    
    # Время выполнения для отладки
    if hasattr(g, 'start_time'):
        response.headers['X-Response-Time'] = f"{time.time() - g.start_time:.3f}s"
    
    return response


@app.errorhandler(404)
def not_found(error):
    """Обработка 404 ошибки"""
    return jsonify({
        'success': False,
        'error': 'Страница не найдена'
    }), 404


@app.errorhandler(500)
def internal_error(error):
    """Обработка 500 ошибки"""
    logger.error(f"Внутренняя ошибка сервера: {error}")
    return jsonify({
        'success': False,
        'error': 'Внутренняя ошибка сервера'
    }), 500


@app.route('/')
def index():
    """Главная страница"""
    current_user = user_manager.get_current_user()
    return render_template('index.html', current_user=current_user)


@app.route('/api/health')
def health_check():
    """Проверка здоровья сервиса"""
    return jsonify({
        'status': 'healthy',
        'timestamp': dt.now().isoformat(),
        'version': '2.0.0'
    })


@app.route('/api/users')
@rate_limit_decorator
def get_users():
    """Получить всех пользователей"""
    cache_key = "users_list"
    cached = CacheManager.get(cache_key)
    if cached is not None:
        return jsonify(cached)
    
    result = {
        'success': True,
        'users': user_manager.get_all_users(),
        'current_user': user_manager.get_current_user()
    }
    CacheManager.set(cache_key, result, CACHE_CONFIG.users_cache_seconds)
    return jsonify(result)


@app.route('/api/users/switch', methods=['POST'])
@rate_limit_decorator
def switch_user():
    """Переключиться на другого пользователя"""
    try:
        data = request.get_json()
        if not data:
            return api_error_handler("Нет данных в запросе", 400)
        
        user_id = data.get('user_id')
        if not user_id:
            return api_error_handler("ID пользователя не указан", 400)
        
        if user_manager.switch_user(user_id):
            school_api._update_session()
            return jsonify({
                'success': True,
                'message': 'Пользователь успешно переключен',
                'current_user': user_manager.get_current_user()
            })
        else:
            return api_error_handler("Пользователь не найден", 404)
            
    except Exception as e:
        logger.error(f"Ошибка переключения пользователя: {e}")
        return api_error_handler(str(e), 500)


@app.route('/api/users/add', methods=['POST'])
@rate_limit_decorator
def add_user():
    """Добавить нового пользователя"""
    try:
        data = request.get_json()
        if not data:
            return api_error_handler("Нет данных в запросе", 400)
        
        name = data.get('name', '').strip()
        sessionid = data.get('sessionid', '').strip()
        cookies = data.get('cookies', '').strip()
        
        if not all([name, sessionid, cookies]):
            return api_error_handler("Все поля (name, sessionid, cookies) обязательны", 400)
        
        user = user_manager.add_user(name, sessionid, cookies)
        if user:
            school_api._update_session()
            return jsonify({
                'success': True,
                'message': 'Пользователь успешно добавлен',
                'user': {
                    'id': user.get('id'),
                    'name': user.get('name')
                }
            })
        else:
            return api_error_handler("Не удалось добавить пользователя", 500)
            
    except Exception as e:
        logger.error(f"Ошибка добавления пользователя: {e}")
        return api_error_handler(str(e), 500)


@app.route('/api/users/delete/<int:user_id>', methods=['DELETE'])
@rate_limit_decorator
def delete_user(user_id):
    """Удалить пользователя"""
    try:
        if user_manager.delete_user(user_id):
            return jsonify({
                'success': True,
                'message': 'Пользователь удален'
            })
        else:
            return api_error_handler("Пользователь не найден", 404)
    except Exception as e:
        logger.error(f"Ошибка удаления пользователя: {e}")
        return api_error_handler(str(e), 500)


@app.route('/api/users/update-token', methods=['POST'])
@rate_limit_decorator
def update_token():
    """Обновить токен текущего пользователя"""
    try:
        data = request.get_json()
        if not data:
            return api_error_handler("Нет данных в запросе", 400)
        
        new_sessionid = data.get('sessionid', '').strip()
        new_cookies = data.get('cookies', '').strip()
        
        if not new_sessionid or not new_cookies:
            return api_error_handler("sessionid и cookies обязательны", 400)
        
        current_user = user_manager.get_current_user()
        if not current_user:
            return api_error_handler("Текущий пользователь не найден", 404)
        
        # Обновляем токен
        if user_manager.update_user_token(current_user.get('id'), new_sessionid, new_cookies):
            school_api._update_session()
            is_valid = school_api.check_token_validity()
            
            return jsonify({
                'success': True,
                'message': 'Токен успешно обновлен',
                'token_valid': is_valid,
                'current_user': user_manager.get_current_user()
            })
        else:
            return api_error_handler("Не удалось обновить токен", 500)
            
    except Exception as e:
        logger.error(f"Ошибка обновления токена: {e}")
        return api_error_handler(str(e), 500)


@app.route('/api/users/check-token', methods=['GET'])
@rate_limit_decorator
def check_token():
    """Проверить валидность токена текущего пользователя"""
    try:
        current_user = user_manager.get_current_user()
        if not current_user:
            return api_error_handler("Пользователь не выбран", 404)
        
        is_valid = school_api.check_token_validity()
        return jsonify({
            'success': True,
            'token_valid': is_valid,
            'current_user': user_manager.get_current_user()
        })
    except Exception as e:
        logger.error(f"Ошибка проверки токена: {e}")
        return api_error_handler(str(e), 500)


@app.route('/api/marks/<date>')
@rate_limit_decorator
def get_marks(date):
    """API для получения оценок за дату"""
    try:
        # Валидация формата даты
        parsed_date = school_api.parse_date(date)
        if not parsed_date:
            return api_error_handler("Неверный формат даты", 400)
        
        data = school_api.get_marks_for_date(date)
        if data and data.get('summary_marks_data'):
            marks_data = data['summary_marks_data'][0]
            subperiod = marks_data.get('subperiod', {})
            disciplines = marks_data.get('discipline_marks', [])
            
            # Ищем оценки за конкретную дату
            found_marks = []
            for discipline in disciplines:
                name = discipline.get('discipline', 'Неизвестно')
                marks = discipline.get('marks', [])
                
                date_marks = [m for m in marks if m.get('date') == date]
                for mark in date_marks:
                    found_marks.append({
                        'subject': name,
                        'mark': mark.get('mark', ''),
                        'description': mark.get('description', '')
                    })
            
            return jsonify({
                'success': True,
                'period': subperiod.get('name', 'Неизвестно'),
                'marks': found_marks,
                'all_subjects': [
                    {
                        'name': d.get('discipline', 'Неизвестно'),
                        'average': d.get('average_mark', 'N/A'),
                        'count': len(d.get('marks', []))
                    }
                    for d in disciplines
                ]
            })
        else:
            return jsonify({
                'success': True,
                'marks': [],
                'message': 'Оценки не найдены за указанную дату'
            })
    except Exception as e:
        logger.error(f"Ошибка получения оценок: {e}")
        return api_error_handler(str(e), 500)


@app.route('/api/period/<start_date>/<end_date>')
@rate_limit_decorator
def get_marks_period(start_date, end_date):
    """API для получения оценок за период"""
    try:
        marks = school_api.get_marks_for_period(start_date, end_date)
        return jsonify({
            'success': True,
            'marks': marks,
            'count': len(marks)
        })
    except Exception as e:
        logger.error(f"Ошибка получения оценок за период: {e}")
        return api_error_handler(str(e), 500)


@app.route('/api/homework/<date>')
@rate_limit_decorator
def get_homework_date(date):
    """API для получения домашних заданий за дату"""
    try:
        parsed_date = school_api.parse_date(date)
        if not parsed_date:
            return api_error_handler("Неверный формат даты", 400)
        
        homework = school_api.get_homework_for_date(date)
        return jsonify({
            'success': True,
            'homework': homework
        })
    except Exception as e:
        logger.error(f"Ошибка получения домашних заданий: {e}")
        return api_error_handler(str(e), 500)


@app.route('/api/homework/active-week')
@rate_limit_decorator
def get_homework_active_week():
    """API для получения домашних заданий за активную неделю"""
    try:
        homework = school_api.get_homework_active_week()
        return jsonify({
            'success': True,
            'homework': homework
        })
    except Exception as e:
        logger.error(f"Ошибка получения домашних заданий: {e}")
        return api_error_handler(str(e), 500)


@app.route('/api/journal/<date>')
@rate_limit_decorator
def get_journal(date):
    """API для получения журнала оценок"""
    try:
        parsed_date = school_api.parse_date(date)
        if not parsed_date:
            return api_error_handler("Неверный формат даты", 400)
        
        data = school_api.get_marks_for_date(date)
        if not data or not data.get('summary_marks_data'):
            return jsonify({
                'success': True,
                'journal': None,
                'message': 'Данные не найдены'
            })
        
        marks_data = data['summary_marks_data'][0]
        subperiod = marks_data.get('subperiod', {})
        disciplines = marks_data.get('discipline_marks', [])
        dates = marks_data.get('dates', [])
        
        journal_data = {
            'period': subperiod.get('name', 'Неизвестно'),
            'dates': dates,
            'subjects': []
        }
        
        for discipline in disciplines:
            name = discipline.get('discipline', 'Неизвестно')
            avg_mark = discipline.get('average_mark', '0')
            marks = discipline.get('marks', [])
            
            marks_by_date = {}
            for mark in marks:
                mark_date = mark.get('date', '')
                if mark_date:
                    if mark_date not in marks_by_date:
                        marks_by_date[mark_date] = []
                    marks_by_date[mark_date].append({
                        'mark': mark.get('mark', ''),
                        'description': mark.get('description', '')
                    })
            
            journal_data['subjects'].append({
                'name': name,
                'average': avg_mark,
                'marks_by_date': marks_by_date
            })
        
        return jsonify({
            'success': True,
            'journal': journal_data
        })
    except Exception as e:
        logger.error(f"Ошибка получения журнала: {e}")
        return api_error_handler(str(e), 500)


@app.route('/api/statistics/<date>')
@rate_limit_decorator
def get_statistics(date):
    """API для получения статистики"""
    try:
        parsed_date = school_api.parse_date(date)
        if not parsed_date:
            return api_error_handler("Неверный формат даты", 400)
        
        data = school_api.get_marks_for_date(date)
        if not data or not data.get('summary_marks_data'):
            return jsonify({
                'success': True,
                'stats': None,
                'message': 'Данные не найдены'
            })
        
        marks_data = data['summary_marks_data'][0]
        disciplines = marks_data.get('discipline_marks', [])
        
        all_marks = []
        subject_stats = []
        
        for discipline in disciplines:
            name = discipline.get('discipline', 'Неизвестно')
            avg_mark = discipline.get('average_mark', '0')
            marks = discipline.get('marks', [])
            
            try:
                avg_float = float(avg_mark)
                subject_stats.append({
                    'name': name,
                    'average': avg_float,
                    'count': len(marks)
                })
            except (ValueError, TypeError):
                pass
            
            for mark in marks:
                try:
                    all_marks.append(int(mark.get('mark', 0)))
                except (ValueError, TypeError):
                    continue
        
        if all_marks:
            stats = {
                'total_marks': len(all_marks),
                'average': round(sum(all_marks) / len(all_marks), 2),
                'best': max(all_marks),
                'worst': min(all_marks)
            }
            
            mark_distribution = {}
            for mark in all_marks:
                mark_distribution[mark] = mark_distribution.get(mark, 0) + 1
            
            subject_stats.sort(key=lambda x: x['average'], reverse=True)
            
            return jsonify({
                'success': True,
                'stats': stats,
                'distribution': mark_distribution,
                'subjects': subject_stats[:10]
            })
        else:
            return jsonify({
                'success': True,
                'stats': None,
                'message': 'Оценки не найдены'
            })
    except Exception as e:
        logger.error(f"Ошибка получения статистики: {e}")
        return api_error_handler(str(e), 500)


@app.route('/api/cache/clear', methods=['POST'])
@rate_limit_decorator
def clear_cache():
    """Очистить кэш"""
    try:
        CacheManager.clear()
        logger.info("Кэш очищен")
        return jsonify({
            'success': True,
            'message': 'Кэш очищен'
        })
    except Exception as e:
        logger.error(f"Ошибка очистки кэша: {e}")
        return api_error_handler(str(e), 500)


if __name__ == '__main__':
    logger.info("🌐 Запуск веб-сайта для просмотра оценок (v2.0)")
    logger.info("📱 Откройте браузер: http://localhost:5000")
    logger.info("🛑 Для остановки нажмите Ctrl+C")
    
    app.run(debug=False, host='0.0.0.0', port=5000)
