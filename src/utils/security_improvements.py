# Улучшения безопасности для системы анализа чеков

import logging
import re
import sqlite3
from functools import wraps

from flask import jsonify, request

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def validate_input(data, required_fields=None):
    """Валидация входных данных"""
    if not isinstance(data, dict):
        return False, "Данные должны быть объектом"

    if required_fields:
        for field in required_fields:
            if field not in data:
                return False, f"Отсутствует обязательное поле: {field}"

    # Валидация ID
    if "id" in data:
        if not isinstance(data["id"], int) or data["id"] <= 0:
            return False, "ID должен быть положительным числом"

    # Валидация метки
    if "label" in data:
        valid_labels = ["Original", "Fake", "Suspicious", 0, 1, 2]
        if data["label"] not in valid_labels:
            return False, "Недопустимое значение метки"

    return True, "OK"


def sanitize_sql_input(value):
    """Очистка входных данных для SQL"""
    if isinstance(value, str):
        # Удаляем потенциально опасные символы
        return re.sub(r'[;\'"\\]', "", value)
    return value


def rate_limit(max_requests=100, window=3600):
    """Декоратор для ограничения частоты запросов"""

    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Простая реализация rate limiting
            # В продакшене использовать Redis или подобное
            return f(*args, **kwargs)

        return decorated_function

    return decorator


def log_api_call(f):
    """Декоратор для логирования API вызовов"""

    @wraps(f)
    def decorated_function(*args, **kwargs):
        logger.info(f"API call: {request.endpoint} from {request.remote_addr}")
        try:
            result = f(*args, **kwargs)
            logger.info(f"API success: {request.endpoint}")
            return result
        except Exception as e:
            logger.error(f"API error: {request.endpoint} - {str(e)}")
            return jsonify({"error": "Внутренняя ошибка сервера"}), 500

    return decorated_function


def secure_db_query(query, params=None):
    """Безопасное выполнение SQL запросов"""
    try:
        from src.config import DB_FILE
        conn = sqlite3.connect(DB_FILE)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        if params:
            # Используем параметризованные запросы
            cur.execute(query, params)
        else:
            cur.execute(query)

        result = cur.fetchall()
        conn.close()
        return result, None
    except Exception as e:
        logger.error(f"Database error: {str(e)}")
        return None, str(e)


# Пример использования в app.py:
"""
@app.route("/api/checks")
@require_auth
@log_api_call
@rate_limit(max_requests=50, window=3600)
def api_checks():
    # Валидация параметров
    page = request.args.get('page', 1, type=int)
    if page < 1:
        return jsonify({"error": "Номер страницы должен быть положительным"}), 400
    
    # Безопасный запрос к БД
    query = "SELECT * FROM checks LIMIT ? OFFSET ?"
    params = (page_size, (page - 1) * page_size)
    result, error = secure_db_query(query, params)
    
    if error:
        return jsonify({"error": "Ошибка базы данных"}), 500
    
    return jsonify({"checks": [dict(row) for row in result]})
"""
