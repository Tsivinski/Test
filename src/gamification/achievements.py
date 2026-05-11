"""
Модуль системы достижений и геймификации для Telegram бота.
"""
import logging
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class Achievement:
    """Класс для представления достижения."""
    id: str
    title: str
    description: str
    icon: str
    condition: Callable[[Dict[str, Any]], bool]
    reward: str = ""
    category: str = "general"
    rarity: str = "common"  # common, rare, epic, legendary


class AchievementSystem:
    """Система достижений и геймификации."""
    
    def __init__(self):
        self.achievements = {}
        self._initialize_achievements()
    
    def _initialize_achievements(self):
        """Инициализация всех доступных достижений."""
        
        # Первый чек
        self.achievements["first_check"] = Achievement(
            id="first_check",
            title="Первые шаги",
            description="Загрузите ваш первый чек",
            icon="🎯",
            condition=lambda stats: stats.get('total_checks', 0) >= 1,
            reward="+10 опыта",
            category="beginner",
            rarity="common"
        )
        
        # Мастер подлинности
        self.achievements["authentic_master"] = Achievement(
            id="authentic_master",
            title="Мастер подлинности",
            description="Обработайте 10 подлинных чеков",
            icon="✅",
            condition=lambda stats: stats.get('authentic_checks', 0) >= 10,
            reward="+25 опыта",
            category="quality",
            rarity="rare"
        )
        
        # Активный пользователь
        self.achievements["power_user"] = Achievement(
            id="power_user",
            title="Активный пользователь",
            description="Обработайте 50 чеков",
            icon="⚡",
            condition=lambda stats: stats.get('total_checks', 0) >= 50,
            reward="+50 опыта",
            category="activity",
            rarity="epic"
        )
        
        # Строитель компании
        self.achievements["company_builder"] = Achievement(
            id="company_builder",
            title="Строитель компании",
            description="Создайте компанию",
            icon="🏢",
            condition=lambda stats: stats.get('companies_created', 0) >= 1,
            reward="+30 опыта",
            category="management",
            rarity="rare"
        )
        
        # Контролер качества
        self.achievements["quality_controller"] = Achievement(
            id="quality_controller",
            title="Контролер качества",
            description="Разметьте 20 чеков",
            icon="🎖️",
            condition=lambda stats: stats.get('labeled_checks', 0) >= 20,
            reward="+40 опыта",
            category="quality",
            rarity="epic"
        )
        
        # Эксперт по подозрительным
        self.achievements["suspicious_expert"] = Achievement(
            id="suspicious_expert",
            title="Эксперт по подозрительным",
            description="Обработайте 5 подозрительных чеков",
            icon="🔍",
            condition=lambda stats: stats.get('suspicious_checks', 0) >= 5,
            reward="+20 опыта",
            category="analysis",
            rarity="rare"
        )
        
        # Неделя активности
        self.achievements["week_warrior"] = Achievement(
            id="week_warrior",
            title="Воин недели",
            description="Активны 7 дней подряд",
            icon="🗓️",
            condition=lambda stats: stats.get('activity_streak', 0) >= 7,
            reward="+35 опыта",
            category="consistency",
            rarity="rare"
        )
        
        # Месяц активности
        self.achievements["month_master"] = Achievement(
            id="month_master",
            title="Мастер месяца",
            description="Активны 30 дней подряд",
            icon="📅",
            condition=lambda stats: stats.get('activity_streak', 0) >= 30,
            reward="+100 опыта",
            category="consistency",
            rarity="legendary"
        )
        
        # Перфекционист
        self.achievements["perfectionist"] = Achievement(
            id="perfectionist",
            title="Перфекционист",
            description="100% точность разметки (минимум 10 чеков)",
            icon="💎",
            condition=lambda stats: (
                stats.get('labeled_checks', 0) >= 10 and
                stats.get('labeling_accuracy', 0) >= 100.0
            ),
            reward="+75 опыта",
            category="quality",
            rarity="legendary"
        )
    
    def check_achievements(self, user_id: int, stats: Dict[str, Any]) -> List[Achievement]:
        """
        Проверка новых достижений для пользователя.
        
        Args:
            user_id: ID пользователя
            stats: Статистика пользователя
            
        Returns:
            List[Achievement]: Список новых достижений
        """
        new_achievements = []
        
        for achievement in self.achievements.values():
            try:
                if achievement.condition(stats):
                    # Проверяем, не получено ли уже это достижение
                    if not self._is_achievement_earned(user_id, achievement.id):
                        new_achievements.append(achievement)
            except Exception as e:
                logger.error(f"Error checking achievement {achievement.id}: {e}")
        
        return new_achievements
    
    def _is_achievement_earned(self, user_id: int, achievement_id: str) -> bool:
        """
        Проверка, получено ли достижение пользователем.
        
        Args:
            user_id: ID пользователя
            achievement_id: ID достижения
            
        Returns:
            bool: True если достижение получено
        """
        try:
            # TODO: Интеграция с базой данных
            # Пока возвращаем False для демонстрации
            return False
        except Exception as e:
            logger.error(f"Error checking if achievement {achievement_id} is earned: {e}")
            return False
    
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
            # TODO: Интеграция с базой данных
            logger.info(f"Achievement {achievement_id} earned by user {user_id}")
            return True
        except Exception as e:
            logger.error(f"Error marking achievement {achievement_id} as earned: {e}")
            return False
    
    def get_user_achievements(self, user_id: int) -> List[Achievement]:
        """
        Получение всех достижений пользователя.
        
        Args:
            user_id: ID пользователя
            
        Returns:
            List[Achievement]: Список достижений пользователя
        """
        try:
            # TODO: Интеграция с базой данных
            # Пока возвращаем пустой список для демонстрации
            return []
        except Exception as e:
            logger.error(f"Error getting user achievements for {user_id}: {e}")
            return []
    
    def get_achievement_progress(self, user_id: int, stats: Dict[str, Any]) -> Dict[str, Any]:
        """
        Получение прогресса по достижениям.
        
        Args:
            user_id: ID пользователя
            stats: Статистика пользователя
            
        Returns:
            Dict: Информация о прогрессе
        """
        try:
            earned_achievements = self.get_user_achievements(user_id)
            total_achievements = len(self.achievements)
            earned_count = len(earned_achievements)
            
            # Находим ближайшее достижение
            next_achievement = None
            for achievement in self.achievements.values():
                if not self._is_achievement_earned(user_id, achievement.id):
                    try:
                        if achievement.condition(stats):
                            # Достижение готово к получению
                            next_achievement = achievement
                            break
                    except:
                        continue
            
            return {
                'earned_achievements': earned_count,
                'total_achievements': total_achievements,
                'progress_percentage': (earned_count / total_achievements) * 100,
                'next_achievement': next_achievement,
                'recent_achievements': earned_achievements[-3:] if earned_achievements else []
            }
        except Exception as e:
            logger.error(f"Error getting achievement progress: {e}")
            return {
                'earned_achievements': 0,
                'total_achievements': len(self.achievements),
                'progress_percentage': 0,
                'next_achievement': None,
                'recent_achievements': []
            }
    
    def send_achievement_notification(self, update, context, achievement: Achievement) -> bool:
        """
        Отправка уведомления о новом достижении.
        
        Args:
            update: Telegram update
            context: Callback context
            achievement: Достижение
            
        Returns:
            bool: True если уведомление отправлено успешно
        """
        try:
            # Определяем редкость достижения
            rarity_emoji = {
                "common": "🥉",
                "rare": "🥈", 
                "epic": "🥇",
                "legendary": "💎"
            }
            
            rarity_text = {
                "common": "Обычное",
                "rare": "Редкое",
                "epic": "Эпическое", 
                "legendary": "Легендарное"
            }
            
            message = f"""
🏆 **Новое достижение!**

{achievement.icon} **{achievement.title}**
{rarity_emoji.get(achievement.rarity, '🏆')} {rarity_text.get(achievement.rarity, 'Достижение')}

{achievement.description}

🎁 **Награда:** {achievement.reward}
            """.strip()
            
            update.message.reply_text(message, parse_mode='Markdown')
            
            # Отправляем подсказку о достижении
            from src.bot.ui.contextual_tips import send_achievement_tip
            send_achievement_tip(update, context)
            
            logger.info(f"Achievement notification sent: {achievement.id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send achievement notification: {e}")
            return False
    
    def get_achievement_by_id(self, achievement_id: str) -> Optional[Achievement]:
        """
        Получение достижения по ID.
        
        Args:
            achievement_id: ID достижения
            
        Returns:
            Optional[Achievement]: Достижение или None
        """
        return self.achievements.get(achievement_id)
    
    def get_all_achievements(self) -> Dict[str, Achievement]:
        """
        Получение всех доступных достижений.
        
        Returns:
            Dict[str, Achievement]: Словарь всех достижений
        """
        return self.achievements.copy()
    
    def get_achievements_by_category(self, category: str) -> List[Achievement]:
        """
        Получение достижений по категории.
        
        Args:
            category: Категория достижений
            
        Returns:
            List[Achievement]: Список достижений категории
        """
        return [achievement for achievement in self.achievements.values() 
                if achievement.category == category]
    
    def get_achievements_by_rarity(self, rarity: str) -> List[Achievement]:
        """
        Получение достижений по редкости.
        
        Args:
            rarity: Редкость достижений
            
        Returns:
            List[Achievement]: Список достижений редкости
        """
        return [achievement for achievement in self.achievements.values() 
                if achievement.rarity == rarity]


# Глобальный экземпляр системы достижений
achievement_system = AchievementSystem()


def check_user_achievements(user_id: int, stats: Dict[str, Any]) -> List[Achievement]:
    """
    Функция для проверки новых достижений пользователя.
    
    Args:
        user_id: ID пользователя
        stats: Статистика пользователя
        
    Returns:
        List[Achievement]: Список новых достижений
    """
    return achievement_system.check_achievements(user_id, stats)


def send_achievement_notification(update, context, achievement: Achievement) -> bool:
    """
    Функция для отправки уведомления о достижении.
    
    Args:
        update: Telegram update
        context: Callback context
        achievement: Достижение
        
    Returns:
        bool: True если уведомление отправлено
    """
    return achievement_system.send_achievement_notification(update, context, achievement)


def get_achievement_progress(user_id: int, stats: Dict[str, Any]) -> Dict[str, Any]:
    """
    Функция для получения прогресса по достижениям.
    
    Args:
        user_id: ID пользователя
        stats: Статистика пользователя
        
    Returns:
        Dict: Информация о прогрессе
    """
    return achievement_system.get_achievement_progress(user_id, stats)


def get_user_achievements(user_id: int) -> List[Achievement]:
    """
    Функция для получения достижений пользователя.
    
    Args:
        user_id: ID пользователя
        
    Returns:
        List[Achievement]: Список достижений
    """
    return achievement_system.get_user_achievements(user_id)
