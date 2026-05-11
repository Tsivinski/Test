"""
Security middleware for protection against brute force attacks
"""

import time
import logging
from collections import defaultdict, deque
from typing import Dict, Optional, Tuple
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class SecurityMiddleware:
    """Middleware для защиты от брутфорс-атак и подозрительной активности"""
    
    def __init__(self, 
                 max_attempts: int = 5,
                 lockout_duration: int = 300,  # 5 минут
                 max_requests_per_minute: int = 10,
                 max_requests_per_hour: int = 100):
        """
        Инициализация middleware безопасности
        
        Args:
            max_attempts: Максимальное количество неудачных попыток
            lockout_duration: Время блокировки в секундах
            max_requests_per_minute: Максимальное количество запросов в минуту
            max_requests_per_hour: Максимальное количество запросов в час
        """
        self.max_attempts = max_attempts
        self.lockout_duration = lockout_duration
        self.max_requests_per_minute = max_requests_per_minute
        self.max_requests_per_hour = max_requests_per_hour
        
        # Хранилище неудачных попыток: user_id -> deque(timestamps)
        self.failed_attempts: Dict[int, deque] = defaultdict(lambda: deque())
        
        # Хранилище заблокированных пользователей: user_id -> unlock_time
        self.blocked_users: Dict[int, float] = {}
        
        # Хранилище запросов для rate limiting: user_id -> deque(timestamps)
        self.user_requests: Dict[int, deque] = defaultdict(lambda: deque())
        
        # Хранилище IP-адресов для дополнительной защиты
        self.ip_attempts: Dict[str, deque] = defaultdict(lambda: deque())
        self.blocked_ips: Dict[str, float] = {}
    
    def check_brute_force(self, user_id: int, ip_address: str = None) -> Tuple[bool, Optional[str]]:
        """
        Проверка на брутфорс-атаки
        
        Args:
            user_id: ID пользователя
            ip_address: IP-адрес пользователя
            
        Returns:
            Tuple[bool, Optional[str]]: (разрешено, сообщение об ошибке)
        """
        now = time.time()
        
        # Проверка блокировки пользователя
        if user_id in self.blocked_users:
            if now < self.blocked_users[user_id]:
                remaining_time = int(self.blocked_users[user_id] - now)
                return False, f"Аккаунт заблокирован на {remaining_time} секунд из-за множественных неудачных попыток"
            else:
                # Разблокируем пользователя
                del self.blocked_users[user_id]
                self.failed_attempts[user_id].clear()
        
        # Проверка блокировки IP
        if ip_address and ip_address in self.blocked_ips:
            if now < self.blocked_ips[ip_address]:
                remaining_time = int(self.blocked_ips[ip_address] - now)
                return False, f"IP-адрес заблокирован на {remaining_time} секунд"
            else:
                del self.blocked_ips[ip_address]
                self.ip_attempts[ip_address].clear()
        
        return True, None
    
    def record_failed_attempt(self, user_id: int, ip_address: str = None) -> None:
        """
        Записать неудачную попытку аутентификации
        
        Args:
            user_id: ID пользователя
            ip_address: IP-адрес пользователя
        """
        now = time.time()
        
        # Очистка старых попыток (старше 1 часа)
        cutoff_time = now - 3600
        self.failed_attempts[user_id] = deque(
            attempt for attempt in self.failed_attempts[user_id] 
            if attempt > cutoff_time
        )
        
        # Добавляем новую неудачную попытку
        self.failed_attempts[user_id].append(now)
        
        # Проверяем, нужно ли заблокировать пользователя
        if len(self.failed_attempts[user_id]) >= self.max_attempts:
            self.blocked_users[user_id] = now + self.lockout_duration
            logger.warning(f"User {user_id} blocked for {self.lockout_duration}s due to {len(self.failed_attempts[user_id])} failed attempts")
        
        # Аналогично для IP-адреса
        if ip_address:
            self.ip_attempts[ip_address] = deque(
                attempt for attempt in self.ip_attempts[ip_address] 
                if attempt > cutoff_time
            )
            self.ip_attempts[ip_address].append(now)
            
            if len(self.ip_attempts[ip_address]) >= self.max_attempts:
                self.blocked_ips[ip_address] = now + self.lockout_duration
                logger.warning(f"IP {ip_address} blocked for {self.lockout_duration}s due to {len(self.ip_attempts[ip_address])} failed attempts")
    
    def record_successful_attempt(self, user_id: int, ip_address: str = None) -> None:
        """
        Записать успешную попытку аутентификации (очистить неудачные попытки)
        
        Args:
            user_id: ID пользователя
            ip_address: IP-адрес пользователя
        """
        # Очищаем неудачные попытки при успешной аутентификации
        if user_id in self.failed_attempts:
            del self.failed_attempts[user_id]
        
        if user_id in self.blocked_users:
            del self.blocked_users[user_id]
        
        if ip_address and ip_address in self.ip_attempts:
            del self.ip_attempts[ip_address]
        
        if ip_address and ip_address in self.blocked_ips:
            del self.blocked_ips[ip_address]
    
    def check_rate_limit(self, user_id: int) -> Tuple[bool, Optional[str]]:
        """
        Проверка rate limiting для пользователя
        
        Args:
            user_id: ID пользователя
            
        Returns:
            Tuple[bool, Optional[str]]: (разрешено, сообщение об ошибке)
        """
        now = time.time()
        
        # Очистка старых запросов
        cutoff_minute = now - 60
        cutoff_hour = now - 3600
        
        self.user_requests[user_id] = deque(
            req_time for req_time in self.user_requests[user_id] 
            if req_time > cutoff_hour
        )
        
        # Проверка лимита в час
        if len(self.user_requests[user_id]) >= self.max_requests_per_hour:
            return False, f"Превышен лимит запросов: максимум {self.max_requests_per_hour} в час"
        
        # Проверка лимита в минуту
        recent_requests = [
            req_time for req_time in self.user_requests[user_id] 
            if req_time > cutoff_minute
        ]
        
        if len(recent_requests) >= self.max_requests_per_minute:
            return False, f"Превышен лимит запросов: максимум {self.max_requests_per_minute} в минуту"
        
        # Добавляем текущий запрос
        self.user_requests[user_id].append(now)
        
        return True, None
    
    def get_security_stats(self) -> Dict:
        """
        Получить статистику безопасности
        
        Returns:
            Dict: Статистика безопасности
        """
        now = time.time()
        
        # Подсчет активных блокировок
        active_user_blocks = sum(
            1 for unlock_time in self.blocked_users.values() 
            if unlock_time > now
        )
        
        active_ip_blocks = sum(
            1 for unlock_time in self.blocked_ips.values() 
            if unlock_time > now
        )
        
        # Подсчет пользователей с множественными неудачными попытками
        users_with_failed_attempts = len([
            user_id for user_id, attempts in self.failed_attempts.items()
            if len(attempts) >= 3
        ])
        
        return {
            "active_user_blocks": active_user_blocks,
            "active_ip_blocks": active_ip_blocks,
            "users_with_failed_attempts": users_with_failed_attempts,
            "total_tracked_users": len(self.user_requests),
            "blocked_users": list(self.blocked_users.keys()),
            "blocked_ips": list(self.blocked_ips.keys())
        }
    
    def cleanup_expired_blocks(self) -> None:
        """Очистка истекших блокировок"""
        now = time.time()
        
        # Очистка заблокированных пользователей
        expired_users = [
            user_id for user_id, unlock_time in self.blocked_users.items()
            if unlock_time <= now
        ]
        for user_id in expired_users:
            del self.blocked_users[user_id]
            if user_id in self.failed_attempts:
                del self.failed_attempts[user_id]
        
        # Очистка заблокированных IP
        expired_ips = [
            ip for ip, unlock_time in self.blocked_ips.items()
            if unlock_time <= now
        ]
        for ip in expired_ips:
            del self.blocked_ips[ip]
            if ip in self.ip_attempts:
                del self.ip_attempts[ip]
        
        if expired_users or expired_ips:
            logger.info(f"Cleaned up {len(expired_users)} expired user blocks and {len(expired_ips)} expired IP blocks")


# Глобальный экземпляр middleware безопасности
security_middleware = SecurityMiddleware()
