"""
Модуль расширенной статистики для Telegram бота.
"""
import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

logger = logging.getLogger(__name__)


class StatisticsSystem:
    """Система расширенной статистики."""
    
    def __init__(self):
        self.stat_types = {
            "overview": "📊 Обзор",
            "detailed": "📈 Детальная",
            "trends": "📈 Тренды",
            "comparison": "📊 Сравнение",
            "leaderboard": "🏆 Лидеры",
            "achievements": "🏆 Достижения",
            "company": "🏢 Компания",
            "personal": "👤 Личная"
        }
        
        self.time_periods = {
            "today": "Сегодня",
            "week": "Неделя",
            "month": "Месяц",
            "quarter": "Квартал",
            "year": "Год",
            "all": "Все время"
        }
    
    def calculate_user_statistics(self, user_id: int, period: str = "month") -> Dict[str, Any]:
        """Рассчитать статистику пользователя за период."""
        try:
            # Здесь будет интеграция с базой данных
            # Пока возвращаем заглушку
            stats = {
                "total_checks": 0,
                "authentic_checks": 0,
                "suspicious_checks": 0,
                "average_amount": 0.0,
                "total_amount": 0.0,
                "checks_per_day": 0.0,
                "authenticity_rate": 0.0,
                "activity_streak": 0,
                "last_check_date": None,
                "most_active_day": None,
                "most_active_hour": None,
                "bank_distribution": {},
                "amount_distribution": {},
                "quality_score": 0.0,
                "efficiency_score": 0.0,
                "consistency_score": 0.0,
                "period": period,
                "generated_at": datetime.now().isoformat()
            }
            
            return stats
            
        except Exception as e:
            logger.error(f"Error calculating user statistics: {e}")
            return {}
    
    def calculate_company_statistics(self, company_id: int, period: str = "month") -> Dict[str, Any]:
        """Рассчитать статистику компании за период."""
        try:
            # Здесь будет интеграция с базой данных
            stats = {
                "total_checks": 0,
                "total_users": 0,
                "authentic_checks": 0,
                "suspicious_checks": 0,
                "average_amount": 0.0,
                "total_amount": 0.0,
                "authenticity_rate": 0.0,
                "most_active_user": None,
                "bank_distribution": {},
                "amount_distribution": {},
                "user_activity": {},
                "quality_score": 0.0,
                "efficiency_score": 0.0,
                "consistency_score": 0.0,
                "period": period,
                "generated_at": datetime.now().isoformat()
            }
            
            return stats
            
        except Exception as e:
            logger.error(f"Error calculating company statistics: {e}")
            return {}
    
    def get_leaderboard(self, period: str = "month", limit: int = 10) -> List[Dict[str, Any]]:
        """Получить таблицу лидеров."""
        try:
            # Здесь будет интеграция с базой данных
            leaderboard = []
            
            for i in range(min(limit, 10)):
                leaderboard.append({
                    "rank": i + 1,
                    "user_id": f"user_{i + 1}",
                    "username": f"Пользователь {i + 1}",
                    "total_checks": 100 - i * 10,
                    "authentic_checks": 90 - i * 9,
                    "authenticity_rate": 0.9 - i * 0.05,
                    "quality_score": 95 - i * 5,
                    "achievements_count": 5 - i,
                    "activity_streak": 30 - i * 3
                })
            
            return leaderboard
            
        except Exception as e:
            logger.error(f"Error getting leaderboard: {e}")
            return []
    
    def get_trends(self, user_id: int, period: str = "month") -> Dict[str, Any]:
        """Получить тренды пользователя."""
        try:
            # Здесь будет интеграция с базой данных
            trends = {
                "checks_trend": "increasing",  # increasing, decreasing, stable
                "authenticity_trend": "stable",
                "amount_trend": "increasing",
                "activity_trend": "stable",
                "quality_trend": "increasing",
                "trend_data": {
                    "checks": [10, 12, 15, 18, 20, 22, 25],
                    "authenticity": [0.85, 0.87, 0.89, 0.91, 0.90, 0.92, 0.94],
                    "amounts": [1000, 1200, 1500, 1800, 2000, 2200, 2500],
                    "dates": ["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05", "2024-01-06", "2024-01-07"]
                }
            }
            
            return trends
            
        except Exception as e:
            logger.error(f"Error getting trends: {e}")
            return {}
    
    def get_comparison_data(self, user_id: int, period: str = "month") -> Dict[str, Any]:
        """Получить данные для сравнения."""
        try:
            # Здесь будет интеграция с базой данных
            comparison = {
                "user_stats": self.calculate_user_statistics(user_id, period),
                "company_average": {
                    "total_checks": 50,
                    "authenticity_rate": 0.88,
                    "average_amount": 1500.0,
                    "quality_score": 85.0
                },
                "global_average": {
                    "total_checks": 30,
                    "authenticity_rate": 0.82,
                    "average_amount": 1200.0,
                    "quality_score": 80.0
                },
                "percentiles": {
                    "checks_percentile": 75,
                    "authenticity_percentile": 85,
                    "amount_percentile": 70,
                    "quality_percentile": 90
                }
            }
            
            return comparison
            
        except Exception as e:
            logger.error(f"Error getting comparison data: {e}")
            return {}
    
    def format_statistics_message(self, stats: Dict[str, Any], stat_type: str = "overview") -> str:
        """Форматировать сообщение со статистикой."""
        if not stats:
            return "❌ Не удалось загрузить статистику."
        
        message = f"📊 **{self.stat_types.get(stat_type, 'Статистика')}**\n\n"
        
        if stat_type == "overview":
            message += self._format_overview_stats(stats)
        elif stat_type == "detailed":
            message += self._format_detailed_stats(stats)
        elif stat_type == "trends":
            message += self._format_trends_stats(stats)
        elif stat_type == "comparison":
            message += self._format_comparison_stats(stats)
        elif stat_type == "leaderboard":
            message += self._format_leaderboard_stats(stats)
        elif stat_type == "achievements":
            message += self._format_achievements_stats(stats)
        elif stat_type == "company":
            message += self._format_company_stats(stats)
        elif stat_type == "personal":
            message += self._format_personal_stats(stats)
        
        return message
    
    def _format_overview_stats(self, stats: Dict[str, Any]) -> str:
        """Форматировать обзорную статистику."""
        message = f"📄 **Всего чеков:** {stats.get('total_checks', 0)}\n"
        message += f"✅ **Подлинных:** {stats.get('authentic_checks', 0)}\n"
        message += f"⚠️ **Подозрительных:** {stats.get('suspicious_checks', 0)}\n"
        message += f"📈 **Процент подлинности:** {stats.get('authenticity_rate', 0):.1%}\n"
        message += f"💰 **Средняя сумма:** {stats.get('average_amount', 0):.2f} ₽\n"
        message += f"🔥 **Дней подряд:** {stats.get('activity_streak', 0)}\n"
        
        return message
    
    def _format_detailed_stats(self, stats: Dict[str, Any]) -> str:
        """Форматировать детальную статистику."""
        message = self._format_overview_stats(stats)
        message += f"\n📊 **Детальная информация:**\n"
        message += f"• Чеков в день: {stats.get('checks_per_day', 0):.1f}\n"
        message += f"• Общая сумма: {stats.get('total_amount', 0):.2f} ₽\n"
        message += f"• Качество: {stats.get('quality_score', 0):.1f}/100\n"
        message += f"• Эффективность: {stats.get('efficiency_score', 0):.1f}/100\n"
        message += f"• Постоянство: {stats.get('consistency_score', 0):.1f}/100\n"
        
        return message
    
    def _format_trends_stats(self, stats: Dict[str, Any]) -> str:
        """Форматировать статистику трендов."""
        message = "📈 **Тренды:**\n"
        
        trends = stats.get('trends', {})
        if trends:
            message += f"• Чеки: {self._get_trend_emoji(trends.get('checks_trend', 'stable'))}\n"
            message += f"• Подлинность: {self._get_trend_emoji(trends.get('authenticity_trend', 'stable'))}\n"
            message += f"• Суммы: {self._get_trend_emoji(trends.get('amount_trend', 'stable'))}\n"
            message += f"• Активность: {self._get_trend_emoji(trends.get('activity_trend', 'stable'))}\n"
            message += f"• Качество: {self._get_trend_emoji(trends.get('quality_trend', 'stable'))}\n"
        
        return message
    
    def _format_comparison_stats(self, stats: Dict[str, Any]) -> str:
        """Форматировать статистику сравнения."""
        message = "📊 **Сравнение:**\n"
        
        user_stats = stats.get('user_stats', {})
        company_avg = stats.get('company_average', {})
        global_avg = stats.get('global_average', {})
        percentiles = stats.get('percentiles', {})
        
        if user_stats and company_avg and global_avg:
            message += f"• Ваши чеки: {user_stats.get('total_checks', 0)} (компания: {company_avg.get('total_checks', 0)}, общее: {global_avg.get('total_checks', 0)})\n"
            message += f"• Подлинность: {user_stats.get('authenticity_rate', 0):.1%} (компания: {company_avg.get('authenticity_rate', 0):.1%}, общее: {global_avg.get('authenticity_rate', 0):.1%})\n"
            message += f"• Средняя сумма: {user_stats.get('average_amount', 0):.2f} ₽ (компания: {company_avg.get('average_amount', 0):.2f} ₽, общее: {global_avg.get('average_amount', 0):.2f} ₽)\n"
        
        if percentiles:
            message += f"\n📈 **Процентили:**\n"
            message += f"• Чеки: {percentiles.get('checks_percentile', 0)}%\n"
            message += f"• Подлинность: {percentiles.get('authenticity_percentile', 0)}%\n"
            message += f"• Суммы: {percentiles.get('amount_percentile', 0)}%\n"
            message += f"• Качество: {percentiles.get('quality_percentile', 0)}%\n"
        
        return message
    
    def _format_leaderboard_stats(self, stats: Dict[str, Any]) -> str:
        """Форматировать статистику лидеров."""
        message = "🏆 **Таблица лидеров:**\n"
        
        leaderboard = stats.get('leaderboard', [])
        if leaderboard:
            for user in leaderboard:
                rank = user.get('rank', 0)
                username = user.get('username', 'Неизвестно')
                checks = user.get('total_checks', 0)
                authenticity = user.get('authenticity_rate', 0)
                
                rank_emoji = self._get_rank_emoji(rank)
                message += f"{rank_emoji} **{username}** - {checks} чеков ({authenticity:.1%})\n"
        
        return message
    
    def _format_achievements_stats(self, stats: Dict[str, Any]) -> str:
        """Форматировать статистику достижений."""
        message = "🏆 **Достижения:**\n"
        
        achievements = stats.get('achievements', [])
        if achievements:
            for achievement in achievements:
                title = achievement.get('title', 'Неизвестно')
                description = achievement.get('description', '')
                icon = achievement.get('icon', '🏆')
                earned_at = achievement.get('earned_at', '')
                
                message += f"{icon} **{title}**\n"
                message += f"   {description}\n"
                if earned_at:
                    message += f"   Получено: {earned_at}\n"
                message += "\n"
        
        return message
    
    def _format_company_stats(self, stats: Dict[str, Any]) -> str:
        """Форматировать статистику компании."""
        message = "🏢 **Статистика компании:**\n"
        message += f"📄 **Всего чеков:** {stats.get('total_checks', 0)}\n"
        message += f"👥 **Пользователей:** {stats.get('total_users', 0)}\n"
        message += f"✅ **Подлинных:** {stats.get('authentic_checks', 0)}\n"
        message += f"⚠️ **Подозрительных:** {stats.get('suspicious_checks', 0)}\n"
        message += f"📈 **Процент подлинности:** {stats.get('authenticity_rate', 0):.1%}\n"
        message += f"💰 **Средняя сумма:** {stats.get('average_amount', 0):.2f} ₽\n"
        message += f"📊 **Качество:** {stats.get('quality_score', 0):.1f}/100\n"
        
        return message
    
    def _format_personal_stats(self, stats: Dict[str, Any]) -> str:
        """Форматировать личную статистику."""
        message = "👤 **Личная статистика:**\n"
        message += self._format_overview_stats(stats)
        
        # Добавляем персональные метрики
        message += f"\n🎯 **Персональные метрики:**\n"
        message += f"• Качество: {stats.get('quality_score', 0):.1f}/100\n"
        message += f"• Эффективность: {stats.get('efficiency_score', 0):.1f}/100\n"
        message += f"• Постоянство: {stats.get('consistency_score', 0):.1f}/100\n"
        
        return message
    
    def _get_trend_emoji(self, trend: str) -> str:
        """Получить эмодзи для тренда."""
        trend_emojis = {
            "increasing": "📈",
            "decreasing": "📉",
            "stable": "➡️"
        }
        return trend_emojis.get(trend, "➡️")
    
    def _get_rank_emoji(self, rank: int) -> str:
        """Получить эмодзи для ранга."""
        rank_emojis = {
            1: "🥇",
            2: "🥈",
            3: "🥉"
        }
        return rank_emojis.get(rank, f"{rank}.")
    
    def create_statistics_keyboard(self, stat_type: str = "overview", period: str = "month") -> InlineKeyboardMarkup:
        """Создать клавиатуру для статистики."""
        keyboard = []
        
        # Типы статистики
        stat_types_row = []
        for key, title in self.stat_types.items():
            if key != stat_type:
                stat_types_row.append(InlineKeyboardButton(title, callback_data=f"stats_type_{key}"))
        
        if stat_types_row:
            keyboard.append(stat_types_row)
        
        # Периоды времени
        periods_row = []
        for key, title in self.time_periods.items():
            if key != period:
                periods_row.append(InlineKeyboardButton(title, callback_data=f"stats_period_{key}"))
        
        if periods_row:
            keyboard.append(periods_row)
        
        # Навигация
        keyboard.append([
            InlineKeyboardButton("🔙 Назад", callback_data="nav_back"),
            InlineKeyboardButton("🏠 Главная", callback_data="nav_main")
        ])
        
        return InlineKeyboardMarkup(keyboard)


# Глобальный экземпляр системы статистики
statistics_system = StatisticsSystem()


def calculate_user_statistics(user_id: int, period: str = "month") -> Dict[str, Any]:
    """Рассчитать статистику пользователя за период."""
    return statistics_system.calculate_user_statistics(user_id, period)


def calculate_company_statistics(company_id: int, period: str = "month") -> Dict[str, Any]:
    """Рассчитать статистику компании за период."""
    return statistics_system.calculate_company_statistics(company_id, period)


def get_leaderboard(period: str = "month", limit: int = 10) -> List[Dict[str, Any]]:
    """Получить таблицу лидеров."""
    return statistics_system.get_leaderboard(period, limit)


def get_trends(user_id: int, period: str = "month") -> Dict[str, Any]:
    """Получить тренды пользователя."""
    return statistics_system.get_trends(user_id, period)


def get_comparison_data(user_id: int, period: str = "month") -> Dict[str, Any]:
    """Получить данные для сравнения."""
    return statistics_system.get_comparison_data(user_id, period)


def format_statistics_message(stats: Dict[str, Any], stat_type: str = "overview") -> str:
    """Форматировать сообщение со статистикой."""
    return statistics_system.format_statistics_message(stats, stat_type)


def create_statistics_keyboard(stat_type: str = "overview", period: str = "month") -> InlineKeyboardMarkup:
    """Создать клавиатуру для статистики."""
    return statistics_system.create_statistics_keyboard(stat_type, period)
