"""
Модуль валидации входных данных для API endpoints
"""

import re
from typing import Any, Dict, List, Optional

from src.utils.exception_handlers import ValidationError


def validate_telegram_id(telegram_id: Any) -> int:
    """
    Валидирует Telegram ID

    Args:
        telegram_id: ID для валидации

    Returns:
        Валидный Telegram ID

    Raises:
        ValidationError: Если ID невалидный
    """
    if not isinstance(telegram_id, (int, str)):
        raise ValidationError(
            f"Telegram ID must be int or string, got {type(telegram_id)}"
        )

    try:
        telegram_id = int(telegram_id)
    except (ValueError, TypeError):
        raise ValidationError(f"Cannot convert Telegram ID to int: {telegram_id}")

    if telegram_id <= 0:
        raise ValidationError(f"Telegram ID must be positive, got {telegram_id}")

    if telegram_id > 2**63 - 1:  # Максимальное значение для 64-bit signed int
        raise ValidationError(f"Telegram ID too large: {telegram_id}")

    return telegram_id


def validate_company_name(name: str) -> str:
    """
    Валидирует название компании

    Args:
        name: Название компании

    Returns:
        Валидное название компании

    Raises:
        ValidationError: Если название невалидное
    """
    if not isinstance(name, str):
        raise ValidationError(f"Company name must be string, got {type(name)}")

    name = name.strip()

    if not name:
        raise ValidationError("Company name cannot be empty")

    if len(name) < 2:
        raise ValidationError("Company name must be at least 2 characters long")

    if len(name) > 100:
        raise ValidationError("Company name must be less than 100 characters")

    # Проверка на недопустимые символы
    if not re.match(r"^[a-zA-Zа-яА-Я0-9\s\-_\.]+$", name):
        raise ValidationError("Company name contains invalid characters")

    return name


def validate_password(password: str) -> str:
    """
    Валидирует пароль с усиленными требованиями безопасности

    Args:
        password: Пароль для валидации

    Returns:
        Валидный пароль

    Raises:
        ValidationError: Если пароль невалидный
    """
    if not isinstance(password, str):
        raise ValidationError(f"Password must be string, got {type(password)}")

    # Минимальная длина 8 символов
    if len(password) < 8:
        raise ValidationError("Password must be at least 8 characters long")

    # Максимальная длина 64 символа (ограничение bcrypt)
    if len(password) > 64:
        raise ValidationError("Password must be less than 64 characters")

    # Проверка сложности пароля
    has_uppercase = any(c.isupper() for c in password)
    has_lowercase = any(c.islower() for c in password)
    has_digit = any(c.isdigit() for c in password)
    has_special = any(c in "!@#$%^&*()_+-=[]{}|;:,.<>?" for c in password)

    if not has_uppercase:
        raise ValidationError("Password must contain at least one uppercase letter")
    
    if not has_lowercase:
        raise ValidationError("Password must contain at least one lowercase letter")
    
    if not has_digit:
        raise ValidationError("Password must contain at least one digit")
    
    if not has_special:
        raise ValidationError("Password must contain at least one special character (!@#$%^&*()_+-=[]{}|;:,.<>?)")

    # Проверка на распространенные слабые пароли
    weak_passwords = [
        "password", "123456", "12345678", "qwerty", "abc123", 
        "password123", "admin", "letmein", "welcome", "monkey"
    ]
    
    if password.lower() in weak_passwords:
        raise ValidationError("Password is too common, please choose a stronger password")

    return password


def validate_name(name: str, field_name: str = "name") -> str:
    """
    Валидирует имя (first_name, last_name)

    Args:
        name: Имя для валидации
        field_name: Название поля для ошибок

    Returns:
        Валидное имя

    Raises:
        ValidationError: Если имя невалидное
    """
    if not isinstance(name, str):
        raise ValidationError(f"{field_name} must be string, got {type(name)}")

    name = name.strip()

    if not name:
        raise ValidationError(f"{field_name} cannot be empty")

    if len(name) < 1:
        raise ValidationError(f"{field_name} must be at least 1 character long")

    if len(name) > 50:
        raise ValidationError(f"{field_name} must be less than 50 characters")

    # Проверка на недопустимые символы
    if not re.match(r"^[a-zA-Zа-яА-Я\s\-\.]+$", name):
        raise ValidationError(f"{field_name} contains invalid characters")

    return name


def validate_company_id(company_id: Any) -> int:
    """
    Валидирует ID компании

    Args:
        company_id: ID компании

    Returns:
        Валидный ID компании

    Raises:
        ValidationError: Если ID невалидный
    """
    if not isinstance(company_id, (int, str)):
        raise ValidationError(
            f"Company ID must be int or string, got {type(company_id)}"
        )

    try:
        company_id = int(company_id)
    except (ValueError, TypeError):
        raise ValidationError(f"Cannot convert Company ID to int: {company_id}")

    if company_id <= 0:
        raise ValidationError(f"Company ID must be positive, got {company_id}")

    return company_id


def validate_check_id(check_id: Any) -> int:
    """
    Валидирует ID чека

    Args:
        check_id: ID чека

    Returns:
        Валидный ID чека

    Raises:
        ValidationError: Если ID невалидный
    """
    if not isinstance(check_id, (int, str)):
        raise ValidationError(f"Check ID must be int or string, got {type(check_id)}")

    try:
        check_id = int(check_id)
    except (ValueError, TypeError):
        raise ValidationError(f"Cannot convert Check ID to int: {check_id}")

    if check_id <= 0:
        raise ValidationError(f"Check ID must be positive, got {check_id}")

    return check_id


def validate_pagination_params(page: Any, per_page: Any) -> tuple:
    """
    Валидирует параметры пагинации

    Args:
        page: Номер страницы
        per_page: Количество элементов на странице

    Returns:
        Валидные параметры пагинации

    Raises:
        ValidationError: Если параметры невалидные
    """
    # Валидация page
    if page is None:
        page = 1
    else:
        try:
            page = int(page)
        except (ValueError, TypeError):
            raise ValidationError(f"Page must be integer, got {page}")

        if page < 1:
            raise ValidationError(f"Page must be positive, got {page}")

        if page > 10000:  # Разумный лимит
            raise ValidationError(f"Page too large: {page}")

    # Валидация per_page
    if per_page is None:
        per_page = 20
    else:
        try:
            per_page = int(per_page)
        except (ValueError, TypeError):
            raise ValidationError(f"Per page must be integer, got {per_page}")

        if per_page < 1:
            raise ValidationError(f"Per page must be positive, got {per_page}")

        if per_page > 100:  # Разумный лимит
            raise ValidationError(f"Per page too large: {per_page}")

    return page, per_page


def validate_authenticity_status(status: str) -> str:
    """
    Валидирует статус аутентичности

    Args:
        status: Статус для валидации

    Returns:
        Валидный статус

    Raises:
        ValidationError: Если статус невалидный
    """
    if not isinstance(status, str):
        raise ValidationError(f"Authenticity status must be string, got {type(status)}")

    valid_statuses = {"authentic", "fake", "uncertain"}
    status = status.lower().strip()

    if status not in valid_statuses:
        raise ValidationError(
            f"Invalid authenticity status: {status}. Must be one of: {', '.join(valid_statuses)}"
        )

    return status


def validate_file_extension(filename: str, allowed_extensions: List[str]) -> str:
    """
    Валидирует расширение файла

    Args:
        filename: Имя файла
        allowed_extensions: Разрешенные расширения

    Returns:
        Валидное имя файла

    Raises:
        ValidationError: Если расширение недопустимо
    """
    if not isinstance(filename, str):
        raise ValidationError(f"Filename must be string, got {type(filename)}")

    if not filename:
        raise ValidationError("Filename cannot be empty")

    # Получаем расширение
    if "." not in filename:
        raise ValidationError(f"File must have extension: {filename}")

    extension = filename.lower().split(".")[-1]

    if extension not in allowed_extensions:
        raise ValidationError(
            f"File extension '{extension}' not allowed. Allowed: {', '.join(allowed_extensions)}"
        )

    return filename


def validate_json_data(
    data: Any, required_fields: List[str], optional_fields: List[str] = None
) -> Dict[str, Any]:
    """
    Валидирует JSON данные

    Args:
        data: Данные для валидации
        required_fields: Обязательные поля
        optional_fields: Опциональные поля

    Returns:
        Валидные данные

    Raises:
        ValidationError: Если данные невалидные
    """
    if not isinstance(data, dict):
        raise ValidationError(f"Data must be dictionary, got {type(data)}")

    # Проверяем обязательные поля
    missing_fields = [field for field in required_fields if field not in data]
    if missing_fields:
        raise ValidationError(f"Missing required fields: {', '.join(missing_fields)}")

    # Проверяем, что нет лишних полей
    all_allowed_fields = set(required_fields)
    if optional_fields:
        all_allowed_fields.update(optional_fields)

    extra_fields = [field for field in data.keys() if field not in all_allowed_fields]
    if extra_fields:
        raise ValidationError(f"Unexpected fields: {', '.join(extra_fields)}")

    return data


def validate_features_json(features_json: Any, version: str = "1.1") -> Dict[str, Any]:
    """
    Валидирует структуру features_json согласно схеме
    
    Args:
        features_json: JSON строка или словарь для валидации
        version: Версия схемы для проверки ("1.0" или "1.1")
    
    Returns:
        Валидированный словарь features
    
    Raises:
        ValidationError: Если структура не соответствует схеме
    """
    import json
    
    # Парсим JSON если это строка
    if isinstance(features_json, str):
        try:
            features = json.loads(features_json)
        except json.JSONDecodeError as e:
            raise ValidationError(f"Invalid JSON in features_json: {e}")
    elif isinstance(features_json, dict):
        features = features_json
    else:
        raise ValidationError(f"features_json must be str or dict, got {type(features_json)}")
    
    # Проверяем версию
    features_version = features.get("version", "1.0")
    if features_version not in ["1.0", "1.1"]:
        raise ValidationError(f"Unsupported features_json version: {features_version}")
    
    # Базовые обязательные поля (версия 1.0)
    if "ml_features" not in features:
        raise ValidationError("Missing required field: ml_features")
    
    if "security_data" not in features:
        raise ValidationError("Missing required field: security_data")
    
    # Проверяем ml_features структуру
    ml_features = features["ml_features"]
    if not isinstance(ml_features, dict):
        raise ValidationError("ml_features must be a dictionary")
    
    # Проверяем security_data структуру
    security_data = features["security_data"]
    if not isinstance(security_data, dict):
        raise ValidationError("security_data must be a dictionary")
    
    # Для версии 1.1 проверяем visual_analysis
    if version == "1.1" or features_version == "1.1":
        if "visual_analysis" not in features:
            # Не критично - может быть добавлено позже
            pass
        else:
            visual_analysis = features["visual_analysis"]
            if not isinstance(visual_analysis, dict):
                raise ValidationError("visual_analysis must be a dictionary")
            
            # Проверяем обязательные поля visual_analysis
            if "visual_authenticity" in visual_analysis:
                va = visual_analysis["visual_authenticity"]
                if not isinstance(va, (int, float)) or not (0.0 <= va <= 1.0):
                    raise ValidationError("visual_authenticity must be float between 0.0 and 1.0")
    
    return features


def migrate_features_json_to_version(features_json: Any, target_version: str = "1.1") -> Dict[str, Any]:
    """
    Мигрирует features_json к указанной версии
    
    Args:
        features_json: JSON строка или словарь
        target_version: Целевая версия ("1.0" или "1.1")
    
    Returns:
        Мигрированный словарь features
    """
    import json
    
    # Парсим JSON если это строка
    if isinstance(features_json, str):
        try:
            features = json.loads(features_json)
        except json.JSONDecodeError:
            features = {}
    elif isinstance(features_json, dict):
        features = features_json.copy()
    else:
        features = {}
    
    # Устанавливаем версию если отсутствует
    if "version" not in features:
        features["version"] = "1.0"
    
    current_version = features.get("version", "1.0")
    
    # Миграция с 1.0 на 1.1
    if current_version == "1.0" and target_version == "1.1":
        if "visual_analysis" not in features:
            features["visual_analysis"] = {
                "visual_authenticity": 0.5,
                "visual_anomalies": {},
                "model_anomalies": {},
                "visual_features": {},
                "has_attention_heatmap": False
            }
        features["version"] = "1.1"
    
    return features
