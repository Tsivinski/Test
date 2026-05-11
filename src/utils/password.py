"""Password hashing utilities."""
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError
import logging

logger = logging.getLogger(__name__)

# Инициализация PasswordHasher с оптимальными параметрами
password_hasher = PasswordHasher(
    time_cost=2,  # Количество итераций (можно увеличить для production)
    memory_cost=65536,  # Память в KB (64 MB)
    parallelism=2,  # Количество потоков
    hash_len=32,  # Длина хеша
    salt_len=16  # Длина соли
)


def hash_password(password: str) -> str:
    """
    Хеширование пароля с использованием Argon2id.
    
    Args:
        password: Пароль в открытом виде
        
    Returns:
        Хешированный пароль
    """
    try:
        return password_hasher.hash(password)
    except Exception as e:
        logger.error(f"Error hashing password: {e}")
        raise


def verify_password(hashed_password: str, password: str) -> bool:
    """
    Проверка пароля.
    
    Args:
        hashed_password: Хешированный пароль из БД
        password: Пароль для проверки
        
    Returns:
        True если пароль верный, False иначе
    """
    try:
        password_hasher.verify(hashed_password, password)
        return True
    except VerifyMismatchError:
        return False
    except InvalidHashError as e:
        logger.error(f"Invalid hash format: {e}")
        return False
    except Exception as e:
        logger.error(f"Error verifying password: {e}")
        return False


def needs_rehash(hashed_password: str) -> bool:
    """
    Проверка необходимости перехеширования.
    
    Используется когда параметры хеширования изменились
    или пароль был захеширован старым алгоритмом.
    
    Args:
        hashed_password: Хешированный пароль
        
    Returns:
        True если требуется перехеширование
    """
    try:
        return password_hasher.check_needs_rehash(hashed_password)
    except InvalidHashError:
        # Если хеш в неправильном формате, требуется перехеширование
        return True
    except Exception as e:
        logger.error(f"Error checking rehash: {e}")
        return False

