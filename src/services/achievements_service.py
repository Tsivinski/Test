"""
Сервис для работы с достижениями пользователей.
"""
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class AchievementsService:
    """Сервис для работы с достижениями."""
    
    def __init__(self):
        self.cache = {}  # Простой кэш для демонстрации
    
    def get_user_achievements(self, user_id: int) -> List[Dict[str, Any]]:
        """
        Получение всех достижений пользователя.
        
        Args:
            user_id: ID пользователя
            
        Returns:
            List[Dict]: Список достижений пользователя
        """
        try:
            # TODO: Реальная интеграция с базой данных
            # Пока возвращаем демонстрационные данные
            return self.cache.get(f"user_achievements_{user_id}", [])
        except Exception as e:
            logger.error(f"Error getting user achievements for {user_id}: {e}")
            return []
    
    def mark_achievement_earned(self, user_id: int, achievement_id: str) -> bool:
        """
        Отметить достижение как полученное.
        
        Args:
            user_id: ID пользователя
            achievement_id: ID достижения
            
        Returns:
            bool: True если успешно отмечено
        """
        try:
            # TODO: Сохранение в базу данных
            cache_key = f"user_achievements_{user_id}"
            if cache_key not in self.cache:
                self.cache[cache_key] = []
            
            # Проверяем, не получено ли уже
            for achievement in self.cache[cache_key]:
                if achievement['achievement_id'] == achievement_id:
                    return True  # Уже получено
            
            # Добавляем новое достижение
            new_achievement = {
                'achievement_id': achievement_id,
                'earned_at': datetime.now().isoformat(),
                'is_displayed': False
            }
            self.cache[cache_key].append(new_achievement)
            
            logger.info(f"Achievement {achievement_id} marked as earned for user {user_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error marking achievement {achievement_id} as earned: {e}")
            return False
    
    def is_achievement_earned(self, user_id: int, achievement_id: str) -> bool:
        """
        Проверка, получено ли достижение пользователем.
        
        Args:
            user_id: ID пользователя
            achievement_id: ID достижения
            
        Returns:
            bool: True если достижение получено
        """
        try:
            achievements = self.get_user_achievements(user_id)
            return any(achievement['achievement_id'] == achievement_id for achievement in achievements)
        except Exception as e:
            logger.error(f"Error checking if achievement {achievement_id} is earned: {e}")
            return False
    
    def calculate_user_stats(self, user_id: int) -> Dict[str, Any]:
        """
        Расчет статистики пользователя для условий достижений.
        
        Args:
            user_id: ID пользователя
            
        Returns:
            Dict: Статистика пользователя
        """
        try:
            # TODO: Реальная интеграция с базой данных
            # Пока возвращаем демонстрационные данные
            stats = {
                'total_checks': 0,
                'authentic_checks': 0,
                'suspicious_checks': 0,
                'labeled_checks': 0,
                'companies_created': 0,
                'activity_streak': 0,
                'labeling_accuracy': 0.0,
                'last_check_date': None,
                'days_since_last_check': 0
            }
            
            # Получаем реальные данные из базы
            try:
                from src.db import get_user_checks, get_user_by_telegram
                
                user = get_user_by_telegram(user_id)
                if user:
                    company_id = user['company_id']
                    checks = get_user_checks(user_id, company_id)
                    
                    stats['total_checks'] = len(checks)
                    stats['authentic_checks'] = sum(1 for check in checks if check.get('authenticity') == 'Оригинальный')
                    stats['suspicious_checks'] = sum(1 for check in checks if check.get('authenticity') == 'Подозрительный')
                    
                    # TODO: Добавить расчет других метрик
                    
            except Exception as e:
                logger.warning(f"Could not get real user stats: {e}")
            
            return stats
            
        except Exception as e:
            logger.error(f"Error calculating user stats for {user_id}: {e}")
            return {}
    
    def get_achievement_progress(self, user_id: int) -> Dict[str, Any]:
        """
        Получение прогресса по достижениям.
        
        Args:
            user_id: ID пользователя
            
        Returns:
            Dict: Информация о прогрессе
        """
        try:
            stats = self.calculate_user_stats(user_id)
            achievements = self.get_user_achievements(user_id)
            
            # TODO: Интеграция с системой достижений
            from src.gamification.achievements import achievement_system
            
            progress = achievement_system.get_achievement_progress(user_id, stats)
            
            return {
                'earned_achievements': len(achievements),
                'total_achievements': progress['total_achievements'],
                'progress_percentage': progress['progress_percentage'],
                'next_achievement': progress['next_achievement'],
                'recent_achievements': achievements[-3:] if achievements else [],
                'stats': stats
            }
            
        except Exception as e:
            logger.error(f"Error getting achievement progress for {user_id}: {e}")
            return {
                'earned_achievements': 0,
                'total_achievements': 0,
                'progress_percentage': 0,
                'next_achievement': None,
                'recent_achievements': [],
                'stats': {}
            }
    
    def check_and_award_achievements(self, user_id: int) -> List[str]:
        """
        Проверка и награждение новыми достижениями.
        
        Args:
            user_id: ID пользователя
            
        Returns:
            List[str]: Список ID новых достижений
        """
        try:
            stats = self.calculate_user_stats(user_id)
            
            # TODO: Интеграция с системой достижений
            from src.gamification.achievements import achievement_system
            
            new_achievements = achievement_system.check_achievements(user_id, stats)
            awarded_achievements = []
            
            for achievement in new_achievements:
                if self.mark_achievement_earned(user_id, achievement.id):
                    awarded_achievements.append(achievement.id)
            
            if awarded_achievements:
                logger.info(f"User {user_id} earned new achievements: {awarded_achievements}")
            
            return awarded_achievements
            
        except Exception as e:
            logger.error(f"Error checking achievements for user {user_id}: {e}")
            return []
    
    def get_leaderboard(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Получение таблицы лидеров по достижениям.
        
        Args:
            limit: Количество участников в таблице
            
        Returns:
            List[Dict]: Таблица лидеров
        """
        try:
            # TODO: Реальная интеграция с базой данных
            # Пока возвращаем демонстрационные данные
            leaderboard = []
            
            # Демонстрационные данные
            demo_users = [
                {'user_id': 1, 'name': 'Иван Иванов', 'achievements': 8, 'total_checks': 45},
                {'user_id': 2, 'name': 'Мария Петрова', 'achievements': 7, 'total_checks': 38},
                {'user_id': 3, 'name': 'Алексей Сидоров', 'achievements': 6, 'total_checks': 32},
                {'user_id': 4, 'name': 'Елена Козлова', 'achievements': 5, 'total_checks': 28},
                {'user_id': 5, 'name': 'Дмитрий Волков', 'achievements': 4, 'total_checks': 22}
            ]
            
            return demo_users[:limit]
            
        except Exception as e:
            logger.error(f"Error getting leaderboard: {e}")
            return []
    
    def get_achievement_statistics(self) -> Dict[str, Any]:
        """
        Получение общей статистики по достижениям.
        
        Returns:
            Dict: Статистика достижений
        """
        try:
            # TODO: Реальная интеграция с базой данных
            return {
                'total_users_with_achievements': 150,
                'most_popular_achievement': 'first_check',
                'rarest_achievement': 'perfectionist',
                'total_achievements_awarded': 1250,
                'average_achievements_per_user': 3.2
            }
        except Exception as e:
            logger.error(f"Error getting achievement statistics: {e}")
            return {}


# Глобальный экземпляр сервиса
achievements_service = AchievementsService()


def get_user_achievements(user_id: int) -> List[Dict[str, Any]]:
    """
    Функция для получения достижений пользователя.
    
    Args:
        user_id: ID пользователя
        
    Returns:
        List[Dict]: Список достижений
    """
    return achievements_service.get_user_achievements(user_id)


def mark_achievement_earned(user_id: int, achievement_id: str) -> bool:
    """
    Функция для отметки достижения как полученного.
    
    Args:
        user_id: ID пользователя
        achievement_id: ID достижения
        
    Returns:
        bool: True если успешно отмечено
    """
    return achievements_service.mark_achievement_earned(user_id, achievement_id)


def is_achievement_earned(user_id: int, achievement_id: str) -> bool:
    """
    Функция для проверки получения достижения.
    
    Args:
        user_id: ID пользователя
        achievement_id: ID достижения
        
    Returns:
        bool: True если достижение получено
    """
    return achievements_service.is_achievement_earned(user_id, achievement_id)


def calculate_user_stats(user_id: int) -> Dict[str, Any]:
    """
    Функция для расчета статистики пользователя.
    
    Args:
        user_id: ID пользователя
        
    Returns:
        Dict: Статистика пользователя
    """
    return achievements_service.calculate_user_stats(user_id)


def check_and_award_achievements(user_id: int) -> List[str]:
    """
    Функция для проверки и награждения достижениями.
    
    Args:
        user_id: ID пользователя
        
    Returns:
        List[str]: Список новых достижений
    """
    return achievements_service.check_and_award_achievements(user_id)


def get_achievement_progress(user_id: int) -> Dict[str, Any]:
    """
    Функция для получения прогресса по достижениям.
    
    Args:
        user_id: ID пользователя
        
    Returns:
        Dict: Прогресс по достижениям
    """
    return achievements_service.get_achievement_progress(user_id)
