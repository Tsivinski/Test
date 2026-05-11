# caching_system.py - Система кэширования для ML моделей и данных
import hashlib
import logging
import os
import pickle
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import wraps
from typing import Any, Callable, Dict, Optional

from src.utils.redis_client import get_redis_client, get_redis_cache

logger = logging.getLogger(__name__)


@dataclass
class CacheEntry:
    """Запись в кэше"""

    value: Any
    created_at: datetime
    access_count: int = 0
    last_accessed: datetime = None


class MLModelCache:
    """Кэш для ML моделей с автоматическим управлением памятью"""

    def __init__(self, max_size_mb: int = 500, ttl_hours: int = 24, use_redis: bool = True):
        self.cache = {}
        self.max_size_bytes = max_size_mb * 1024 * 1024
        self.ttl = timedelta(hours=ttl_hours)
        self.lock = threading.RLock()
        self.stats = {"hits": 0, "misses": 0, "evictions": 0, "loads": 0}
        
        # Redis integration
        self.use_redis = use_redis
        self.redis_client = None
        self.redis_cache = None
        
        if self.use_redis:
            try:
                self.redis_client = get_redis_client()
                self.redis_cache = get_redis_cache()
                if self.redis_client.is_healthy():
                    logger.info("Redis cache enabled for ML models")
                else:
                    logger.warning("Redis not available, falling back to in-memory cache")
                    self.use_redis = False
            except Exception as e:
                logger.warning(f"Failed to initialize Redis cache: {e}")
                self.use_redis = False

    def _calculate_size(self, obj: Any) -> int:
        """Вычисляет размер объекта в байтах"""
        try:
            return len(pickle.dumps(obj))
        except:
            return 1024  # Примерный размер если не удается сериализовать

    def _is_expired(self, entry: CacheEntry) -> bool:
        """Проверяет, истек ли срок действия записи"""
        return datetime.now() - entry.created_at > self.ttl

    def _evict_lru(self):
        """Удаляет наименее используемые записи"""
        if not self.cache:
            return

        # Сортируем по времени последнего доступа
        sorted_items = sorted(
            self.cache.items(), key=lambda x: x[1].last_accessed or x[1].created_at
        )

        # Удаляем 20% самых старых записей
        to_remove = max(1, len(sorted_items) // 5)
        for key, _ in sorted_items[:to_remove]:
            del self.cache[key]
            self.stats["evictions"] += 1

    def _cleanup_expired(self):
        """Удаляет истекшие записи"""
        expired_keys = [
            key for key, entry in self.cache.items() if self._is_expired(entry)
        ]

        for key in expired_keys:
            del self.cache[key]

    def get(self, key: str) -> Optional[Any]:
        """Получает значение из кэша"""
        # Try Redis first if available
        if self.use_redis and self.redis_cache:
            try:
                redis_key = f"ml_model:{key}"
                value = self.redis_cache.get(redis_key)
                if value is not None:
                    self.stats["hits"] += 1
                    logger.debug(f"Redis cache hit for key: {key}")
                    return value
            except Exception as e:
                logger.warning(f"Redis cache get failed: {e}")
        
        # Fallback to in-memory cache
        with self.lock:
            if key in self.cache:
                entry = self.cache[key]

                if self._is_expired(entry):
                    del self.cache[key]
                    self.stats["misses"] += 1
                    return None

                # Обновляем статистику доступа
                entry.access_count += 1
                entry.last_accessed = datetime.now()
                self.stats["hits"] += 1

                logger.debug(f"Memory cache hit for key: {key}")
                return entry.value

            self.stats["misses"] += 1
            logger.debug(f"Cache miss for key: {key}")
            return None

    def set(self, key: str, value: Any):
        """Сохраняет значение в кэш"""
        # Try Redis first if available
        if self.use_redis and self.redis_cache:
            try:
                redis_key = f"ml_model:{key}"
                ttl_seconds = int(self.ttl.total_seconds())
                success = self.redis_cache.set(redis_key, value, ttl_seconds)
                if success:
                    logger.debug(f"Redis cached value for key: {key}")
                    return
            except Exception as e:
                logger.warning(f"Redis cache set failed: {e}")
        
        # Fallback to in-memory cache
        with self.lock:
            # Очищаем истекшие записи
            self._cleanup_expired()

            # Проверяем размер
            value_size = self._calculate_size(value)
            current_size = sum(
                self._calculate_size(entry.value) for entry in self.cache.values()
            )

            # Если новый объект слишком большой, удаляем старые
            while current_size + value_size > self.max_size_bytes and self.cache:
                self._evict_lru()
                current_size = sum(
                    self._calculate_size(entry.value) for entry in self.cache.values()
                )

            # Сохраняем новую запись
            self.cache[key] = CacheEntry(
                value=value,
                created_at=datetime.now(),
                access_count=1,
                last_accessed=datetime.now(),
            )

            logger.debug(f"Memory cached value for key: {key}, size: {value_size} bytes")

    def invalidate(self, key: str):
        """Удаляет запись из кэша"""
        with self.lock:
            if key in self.cache:
                del self.cache[key]
                logger.debug(f"Invalidated cache for key: {key}")

    def clear(self):
        """Очищает весь кэш"""
        with self.lock:
            self.cache.clear()
            logger.info("Cache cleared")

    def get_stats(self) -> Dict[str, Any]:
        """Получает статистику кэша"""
        with self.lock:
            total_requests = self.stats["hits"] + self.stats["misses"]
            hit_rate = self.stats["hits"] / total_requests if total_requests > 0 else 0

            current_size = sum(
                self._calculate_size(entry.value) for entry in self.cache.values()
            )

            return {
                **self.stats,
                "hit_rate": hit_rate,
                "current_size_mb": current_size / (1024 * 1024),
                "max_size_mb": self.max_size_bytes / (1024 * 1024),
                "entries_count": len(self.cache),
                "loads": self.stats["loads"],
            }


class DataCache:
    """Кэш для данных с поддержкой TTL и инвалидации"""

    def __init__(self, default_ttl: int = 300):  # 5 минут по умолчанию
        self.cache = {}
        self.default_ttl = default_ttl
        self.lock = threading.RLock()

    def _is_expired(self, entry: CacheEntry) -> bool:
        """Проверяет, истек ли срок действия записи"""
        return datetime.now() - entry.created_at > timedelta(seconds=entry.ttl)

    def get(self, key: str) -> Optional[Any]:
        """Получает значение из кэша"""
        with self.lock:
            if key in self.cache:
                entry = self.cache[key]

                if self._is_expired(entry):
                    del self.cache[key]
                    return None

                entry.access_count += 1
                entry.last_accessed = datetime.now()
                return entry.value

            return None

    def set(self, key: str, value: Any, ttl: Optional[int] = None):
        """Сохраняет значение в кэш"""
        with self.lock:
            entry = CacheEntry(
                value=value,
                created_at=datetime.now(),
                access_count=1,
                last_accessed=datetime.now(),
            )
            entry.ttl = ttl or self.default_ttl
            self.cache[key] = entry

    def invalidate_pattern(self, pattern: str):
        """Удаляет записи по паттерну"""
        with self.lock:
            keys_to_remove = [key for key in self.cache.keys() if pattern in key]
            for key in keys_to_remove:
                del self.cache[key]


# Глобальные кэши
ml_cache = MLModelCache(max_size_mb=500, ttl_hours=24)
data_cache = DataCache(default_ttl=300)


def cached_ml_model(key_func: Callable = None, ttl_hours: int = 24):
    """Декоратор для кэширования ML моделей"""

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Генерируем ключ кэша
            if key_func:
                cache_key = key_func(*args, **kwargs)
            else:
                # Создаем ключ на основе аргументов
                key_data = str(args) + str(sorted(kwargs.items()))
                cache_key = hashlib.md5(key_data.encode()).hexdigest()

            # Пытаемся получить из кэша
            cached_result = ml_cache.get(cache_key)
            if cached_result is not None:
                logger.debug(f"ML model cache hit for key: {cache_key}")
                return cached_result

            # Выполняем функцию
            logger.debug(f"Loading ML model for key: {cache_key}")
            result = func(*args, **kwargs)

            # Сохраняем в кэш
            ml_cache.set(cache_key, result)
            ml_cache.stats["loads"] += 1

            return result

        return wrapper

    return decorator


def cached_data(key_func: Callable = None, ttl: int = 300):
    """Декоратор для кэширования данных"""

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Генерируем ключ кэша
            if key_func:
                cache_key = key_func(*args, **kwargs)
            else:
                key_data = str(args) + str(sorted(kwargs.items()))
                cache_key = hashlib.md5(key_data.encode()).hexdigest()

            # Пытаемся получить из кэша
            cached_result = data_cache.get(cache_key)
            if cached_result is not None:
                return cached_result

            # Выполняем функцию
            result = func(*args, **kwargs)

            # Сохраняем в кэш
            data_cache.set(cache_key, result, ttl)

            return result

        return wrapper

    return decorator


class ModelManager:
    """Менеджер для управления ML моделями с кэшированием"""

    def __init__(self):
        self.models = {}
        self.model_versions = {}

    @cached_ml_model(ttl_hours=24)
    def load_model(self, model_type: str, version: str = None):
        """Загружает модель с кэшированием"""
        cache_key = f"{model_type}_{version or 'latest'}"

        if model_type == "auth":
            from src.ml.ml_model import load_model_state, load_scaler

            model = load_model_state()
            scaler = load_scaler()
            return {"model": model, "scaler": scaler}

        elif model_type == "multitask":
            from src.ml.multitask_model import load_multitask_model

            model, scaler, bank_encoder, status_encoder = load_multitask_model()
            return {
                "model": model,
                "scaler": scaler,
                "bank_encoder": bank_encoder,
                "status_encoder": status_encoder,
            }

        return None

    def get_model(self, model_type: str, version: str = None):
        """Получает модель из кэша или загружает"""
        return self.load_model(model_type, version)

    def invalidate_model(self, model_type: str, version: str = None):
        """Инвалидирует кэш модели"""
        cache_key = f"{model_type}_{version or 'latest'}"
        ml_cache.invalidate(cache_key)
        logger.info(f"Invalidated cache for model: {cache_key}")


# Глобальный менеджер моделей
model_manager = ModelManager()


def get_caching_stats() -> Dict[str, Any]:
    """Получает статистику всех кэшей"""
    return {
        "ml_cache": ml_cache.get_stats(),
        "data_cache": {
            "entries_count": len(data_cache.cache),
            "default_ttl": data_cache.default_ttl,
        },
    }


def clear_all_caches():
    """Очищает все кэши"""
    ml_cache.clear()
    data_cache.cache.clear()
    logger.info("All caches cleared")


# Интеграция с существующими функциями
def optimize_existing_functions():
    """Оптимизирует существующие функции с кэшированием"""

    # Кэшированная версия get_stats
    @cached_data(ttl=60)  # 1 минута
    def get_stats_cached():
        from src.db import get_stats_optimized

        return get_stats_optimized()

    # Кэшированная версия get_checks
    @cached_data(ttl=30)  # 30 секунд
    def get_checks_cached(page=1, page_size=10, filters=None):
        from src.db import get_checks_optimized

        return get_checks_optimized(page, page_size, filters)

    return {
        "get_stats_cached": get_stats_cached,
        "get_checks_cached": get_checks_cached,
    }
