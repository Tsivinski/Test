"""
Система persistence для FSM состояний Telegram бота.
"""
import json
import pickle
import time
from typing import Dict, Any, Optional, Union
from datetime import datetime, timedelta
import logging

from src.utils.redis_client import get_redis_client
from src.monitoring.logging import get_logger

logger = get_logger(__name__)


class FSMStateManager:
    """Менеджер состояний FSM с persistence."""
    
    def __init__(self, use_redis: bool = True, ttl_hours: int = 24):
        self.use_redis = use_redis
        self.ttl_seconds = ttl_hours * 3600
        self.redis_client = None
        
        if self.use_redis:
            try:
                self.redis_client = get_redis_client()
                if self.redis_client.is_healthy():
                    logger.info("Redis persistence enabled for FSM states")
                else:
                    logger.warning("Redis not available, using in-memory storage")
                    self.use_redis = False
            except Exception as e:
                logger.warning(f"Failed to initialize Redis for FSM persistence: {e}")
                self.use_redis = False
        
        # In-memory fallback storage
        self.memory_storage = {}
        self.stats = {
            'states_saved': 0,
            'states_loaded': 0,
            'states_cleared': 0,
            'redis_errors': 0
        }
    
    def save_state(self, user_id: int, state: str, data: Dict[str, Any]) -> bool:
        """
        Сохранение состояния пользователя.
        
        Args:
            user_id: ID пользователя
            state: Текущее состояние FSM
            data: Данные состояния
            
        Returns:
            True если успешно сохранено
        """
        try:
            state_data = {
                'state': state,
                'data': data,
                'timestamp': time.time(),
                'created_at': datetime.now().isoformat()
            }
            
            if self.use_redis and self.redis_client:
                key = f"fsm_state:{user_id}"
                serialized_data = json.dumps(state_data, default=str)
                self.redis_client.setex(key, self.ttl_seconds, serialized_data)
                self.stats['states_saved'] += 1
                logger.debug(f"FSM state saved to Redis for user {user_id}")
                return True
            else:
                # Fallback to memory storage
                self.memory_storage[user_id] = state_data
                self.stats['states_saved'] += 1
                logger.debug(f"FSM state saved to memory for user {user_id}")
                return True
                
        except Exception as e:
            self.stats['redis_errors'] += 1
            logger.error(f"Error saving FSM state for user {user_id}: {e}")
            return False
    
    def load_state(self, user_id: int) -> Optional[Dict[str, Any]]:
        """
        Загрузка состояния пользователя.
        
        Args:
            user_id: ID пользователя
            
        Returns:
            Данные состояния или None
        """
        try:
            if self.use_redis and self.redis_client:
                key = f"fsm_state:{user_id}"
                data = self.redis_client.get(key)
                if data:
                    state_data = json.loads(data)
                    self.stats['states_loaded'] += 1
                    logger.debug(f"FSM state loaded from Redis for user {user_id}")
                    return state_data
            else:
                # Fallback to memory storage
                if user_id in self.memory_storage:
                    state_data = self.memory_storage[user_id]
                    self.stats['states_loaded'] += 1
                    logger.debug(f"FSM state loaded from memory for user {user_id}")
                    return state_data
            
            return None
            
        except Exception as e:
            self.stats['redis_errors'] += 1
            logger.error(f"Error loading FSM state for user {user_id}: {e}")
            return None
    
    def clear_state(self, user_id: int) -> bool:
        """
        Очистка состояния пользователя.
        
        Args:
            user_id: ID пользователя
            
        Returns:
            True если успешно очищено
        """
        try:
            if self.use_redis and self.redis_client:
                key = f"fsm_state:{user_id}"
                self.redis_client.delete(key)
                self.stats['states_cleared'] += 1
                logger.debug(f"FSM state cleared from Redis for user {user_id}")
                return True
            else:
                # Fallback to memory storage
                if user_id in self.memory_storage:
                    del self.memory_storage[user_id]
                    self.stats['states_cleared'] += 1
                    logger.debug(f"FSM state cleared from memory for user {user_id}")
                    return True
            
            return True
            
        except Exception as e:
            self.stats['redis_errors'] += 1
            logger.error(f"Error clearing FSM state for user {user_id}: {e}")
            return False
    
    def get_user_state(self, user_id: int) -> Optional[str]:
        """
        Получение текущего состояния пользователя.
        
        Args:
            user_id: ID пользователя
            
        Returns:
            Состояние или None
        """
        state_data = self.load_state(user_id)
        if state_data:
            return state_data.get('state')
        return None
    
    def get_user_data(self, user_id: int) -> Dict[str, Any]:
        """
        Получение данных состояния пользователя.
        
        Args:
            user_id: ID пользователя
            
        Returns:
            Данные состояния
        """
        state_data = self.load_state(user_id)
        if state_data:
            return state_data.get('data', {})
        return {}
    
    def update_user_data(self, user_id: int, data: Dict[str, Any]) -> bool:
        """
        Обновление данных состояния пользователя.
        
        Args:
            user_id: ID пользователя
            data: Новые данные
            
        Returns:
            True если успешно обновлено
        """
        current_state = self.get_user_state(user_id)
        if current_state:
            return self.save_state(user_id, current_state, data)
        return False
    
    def cleanup_expired_states(self) -> int:
        """
        Очистка истекших состояний.
        
        Returns:
            Количество очищенных состояний
        """
        cleaned_count = 0
        
        try:
            if self.use_redis and self.redis_client:
                # Redis автоматически удаляет истекшие ключи
                # Но можно добавить дополнительную очистку
                pass
            else:
                # Очистка из памяти
                current_time = time.time()
                expired_users = []
                
                for user_id, state_data in self.memory_storage.items():
                    if current_time - state_data.get('timestamp', 0) > self.ttl_seconds:
                        expired_users.append(user_id)
                
                for user_id in expired_users:
                    del self.memory_storage[user_id]
                    cleaned_count += 1
                
                logger.info(f"Cleaned up {cleaned_count} expired FSM states")
        
        except Exception as e:
            logger.error(f"Error cleaning up expired states: {e}")
        
        return cleaned_count
    
    def get_stats(self) -> Dict[str, Any]:
        """Получение статистики FSM persistence."""
        return self.stats.copy()
    
    def reset_stats(self):
        """Сброс статистики."""
        self.stats = {
            'states_saved': 0,
            'states_loaded': 0,
            'states_cleared': 0,
            'redis_errors': 0
        }


# Глобальный экземпляр менеджера состояний
fsm_state_manager = FSMStateManager()


def save_user_state(user_id: int, state: str, data: Dict[str, Any]) -> bool:
    """Удобная функция для сохранения состояния пользователя."""
    return fsm_state_manager.save_state(user_id, state, data)


def load_user_state(user_id: int) -> Optional[Dict[str, Any]]:
    """Удобная функция для загрузки состояния пользователя."""
    return fsm_state_manager.load_state(user_id)


def clear_user_state(user_id: int) -> bool:
    """Удобная функция для очистки состояния пользователя."""
    return fsm_state_manager.clear_state(user_id)


def get_user_current_state(user_id: int) -> Optional[str]:
    """Удобная функция для получения текущего состояния пользователя."""
    return fsm_state_manager.get_user_state(user_id)


def get_user_state_data(user_id: int) -> Dict[str, Any]:
    """Удобная функция для получения данных состояния пользователя."""
    return fsm_state_manager.get_user_data(user_id)


def update_user_state_data(user_id: int, data: Dict[str, Any]) -> bool:
    """Удобная функция для обновления данных состояния пользователя."""
    return fsm_state_manager.update_user_data(user_id, data)
