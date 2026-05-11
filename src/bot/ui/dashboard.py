"""
Модуль персонализированного дашборда для Telegram бота.
"""
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class PersonalizedDashboard:
    """Класс для создания персонализированного дашборда."""
    
    def __init__(self):
        self.dashboard_templates = {
            "welcome": "👋 Добро пожаловать, {name}!",
            "company": "🏢 Компания: {company_name}",
            "role": "👤 Роль: {role}",
            "registration_date": "📅 Регистрация: {date}",
            "monthly_stats": "📊 Статистика за месяц",
            "total_checks": "📄 Всего чеков: {count}",
            "authentic_checks": "✅ Подлинных: {count}",
            "suspicious_checks": "⚠️ Подозрительных: {count}",
            "average_amount": "💰 Средняя сумма: {amount}",
            "recommendations": "💡 Рекомендации",
            "achievements": "🏆 Достижения: {earned}/{total}",
            "activity_streak": "🔥 Дней подряд: {days}",
            "next_achievement": "🎯 До следующего: {progress}"
        }
    
    def create_personalized_dashboard(
        self, 
        user_data: Dict[str, Any], 
        company_data: Dict[str, Any],
        stats_data: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Создание персонализированного дашборда.
        
        Args:
            user_data: Данные пользователя
            company_data: Данные компании
            stats_data: Статистические данные
            
        Returns:
            str: Форматированный текст дашборда
        """
        try:
            dashboard_parts = []
            
            # Заголовок
            dashboard_parts.append(self._create_header(user_data))
            
            # Информация о пользователе
            dashboard_parts.append(self._create_user_info(user_data, company_data))
            
            # Статистика за месяц
            if stats_data:
                dashboard_parts.append(self._create_monthly_stats(stats_data))
            
            # Рекомендации
            dashboard_parts.append(self._create_recommendations(user_data, company_data, stats_data))
            
            # Достижения
            dashboard_parts.append(self._create_achievements_section(user_data, stats_data))
            
            # Активность
            dashboard_parts.append(self._create_activity_section(user_data, stats_data))
            
            return "\n\n".join(filter(None, dashboard_parts))
            
        except Exception as e:
            logger.error(f"Error creating personalized dashboard: {e}")
            return self._create_fallback_dashboard(user_data, company_data)
    
    def _create_header(self, user_data: Dict[str, Any]) -> str:
        """Создание заголовка дашборда."""
        name = user_data.get('first_name', 'Пользователь')
        return self.dashboard_templates["welcome"].format(name=name)
    
    def _create_user_info(self, user_data: Dict[str, Any], company_data: Dict[str, Any]) -> str:
        """Создание информации о пользователе."""
        info_parts = []
        
        # Компания
        company_name = company_data.get('name', 'Не указана')
        info_parts.append(self.dashboard_templates["company"].format(company_name=company_name))
        
        # Роль
        role = "Администратор" if user_data.get('is_company_admin') else "Пользователь"
        info_parts.append(self.dashboard_templates["role"].format(role=role))
        
        # Дата регистрации
        registration_date = user_data.get('created_at', 'Не указана')
        if registration_date and registration_date != 'Не указана':
            try:
                if isinstance(registration_date, str):
                    reg_date = datetime.fromisoformat(registration_date.replace('Z', '+00:00'))
                else:
                    reg_date = registration_date
                formatted_date = reg_date.strftime('%d.%m.%Y')
                info_parts.append(self.dashboard_templates["registration_date"].format(date=formatted_date))
            except:
                info_parts.append(self.dashboard_templates["registration_date"].format(date=registration_date))
        
        return "\n".join(info_parts)
    
    def _create_monthly_stats(self, stats_data: Dict[str, Any]) -> str:
        """Создание статистики за месяц."""
        if not stats_data:
            return ""
        
        stats_parts = [self.dashboard_templates["monthly_stats"]]
        
        # Общее количество чеков
        total_checks = stats_data.get('total_checks', 0)
        stats_parts.append(self.dashboard_templates["total_checks"].format(count=total_checks))
        
        # Подлинные чеки
        authentic_checks = stats_data.get('authentic_checks', 0)
        stats_parts.append(self.dashboard_templates["authentic_checks"].format(count=authentic_checks))
        
        # Подозрительные чеки
        suspicious_checks = stats_data.get('suspicious_checks', 0)
        stats_parts.append(self.dashboard_templates["suspicious_checks"].format(count=suspicious_checks))
        
        # Средняя сумма
        average_amount = stats_data.get('average_amount', 0)
        if average_amount > 0:
            stats_parts.append(self.dashboard_templates["average_amount"].format(amount=f"{average_amount:.2f} ₽"))
        
        return "\n".join(stats_parts)
    
    def _create_recommendations(self, user_data: Dict[str, Any], company_data: Dict[str, Any], stats_data: Optional[Dict[str, Any]]) -> str:
        """Создание рекомендаций."""
        recommendations = []
        
        # Рекомендации на основе статистики
        if stats_data:
            total_checks = stats_data.get('total_checks', 0)
            suspicious_checks = stats_data.get('suspicious_checks', 0)
            
            if total_checks == 0:
                recommendations.append("📤 Загрузите первый чек для начала работы")
            elif suspicious_checks > 0:
                recommendations.append("⚠️ Проверьте подозрительные чеки")
            elif total_checks < 5:
                recommendations.append("📈 Загрузите больше чеков для лучшей статистики")
            else:
                recommendations.append("🎯 Отличная работа! Продолжайте в том же духе")
        
        # Рекомендации на основе роли
        if user_data.get('is_company_admin'):
            recommendations.append("👥 Управляйте участниками компании")
            recommendations.append("⚙️ Настройте параметры компании")
        
        # Рекомендации на основе активности
        if stats_data and stats_data.get('days_since_last_check', 0) > 7:
            recommendations.append("🔄 Загрузите новые чеки для поддержания активности")
        
        if recommendations:
            return self.dashboard_templates["recommendations"] + "\n" + "\n".join(f"• {rec}" for rec in recommendations[:3])
        
        return ""
    
    def _create_achievements_section(self, user_data: Dict[str, Any], stats_data: Optional[Dict[str, Any]]) -> str:
        """Создание секции достижений."""
        try:
            from src.services.achievements_service import get_user_achievements, calculate_user_stats
            from src.gamification.achievements import achievement_system
            
            user_id = user_data.get('id') or user_data.get('telegram_id')
            if not user_id:
                return ""
            
            # Получаем достижения пользователя
            user_achievements = get_user_achievements(user_id)
            user_stats = calculate_user_stats(user_id)
            
            if not user_achievements and not user_stats:
                return ""
            
            achievements_parts = ["🏆 **Достижения**"]
            
            if user_achievements:
                # Показываем последние 3 достижения
                recent_achievements = user_achievements[-3:]
                for achievement in recent_achievements:
                    achievements_parts.append(f"✅ {achievement['icon']} {achievement['title']}")
                
                # Общий счет
                total_achievements = len(achievement_system.achievements)
                achievements_parts.append(f"📊 Получено: {len(user_achievements)}/{total_achievements}")
            else:
                achievements_parts.append("🔒 У вас пока нет достижений")
            
            # Показываем прогресс по ближайшему достижению
            if user_stats:
                closest_achievement = None
                max_progress = 0
                
                for achievement_id, achievement in achievement_system.achievements.items():
                    if achievement_id not in [a['achievement_id'] for a in user_achievements]:
                        progress = self._calculate_achievement_progress(achievement, user_stats)
                        if progress > max_progress and progress < 1.0:
                            max_progress = progress
                            closest_achievement = achievement
                
                if closest_achievement and max_progress > 0:
                    progress_percent = int(max_progress * 100)
                    achievements_parts.append(f"🎯 До следующего: {progress_percent}% ({closest_achievement.title})")
            
            return "\n".join(achievements_parts)
            
        except Exception as e:
            logger.error(f"Error creating achievements section: {e}")
            return ""
    
    def _calculate_achievement_progress(self, achievement, user_stats: Dict[str, Any]) -> float:
        """Расчет прогресса достижения."""
        try:
            condition = achievement.condition
            total_checks = user_stats.get('total_checks', 0)
            authentic_checks = user_stats.get('authentic_checks', 0)
            days_active = user_stats.get('days_active', 0)
            companies_count = user_stats.get('companies_count', 0)
            
            if achievement.id == "first_check":
                return 1.0 if total_checks >= 1 else total_checks
            elif achievement.id == "authentic_master":
                return min(authentic_checks / 10, 1.0)
            elif achievement.id == "power_user":
                return min(total_checks / 50, 1.0)
            elif achievement.id == "company_builder":
                return min(companies_count / 1, 1.0)
            elif achievement.id == "quality_controller":
                if total_checks == 0:
                    return 0.0
                quality_ratio = authentic_checks / total_checks
                return min(quality_ratio / 0.8, 1.0)
            
            return 0.0
            
        except Exception as e:
            logger.error(f"Error calculating achievement progress: {e}")
            return 0.0
    
    def _create_activity_section(self, user_data: Dict[str, Any], stats_data: Optional[Dict[str, Any]]) -> str:
        """Создание секции активности."""
        if not stats_data:
            return ""
        
        activity_parts = []
        
        # Дни подряд
        activity_streak = stats_data.get('activity_streak', 0)
        if activity_streak > 0:
            activity_parts.append(self.dashboard_templates["activity_streak"].format(days=activity_streak))
        
        # Последняя активность
        last_check_date = stats_data.get('last_check_date')
        if last_check_date:
            try:
                if isinstance(last_check_date, str):
                    last_date = datetime.fromisoformat(last_check_date.replace('Z', '+00:00'))
                else:
                    last_date = last_check_date
                days_ago = (datetime.now() - last_date.replace(tzinfo=None)).days
                if days_ago == 0:
                    activity_parts.append("🕐 Последний чек: сегодня")
                elif days_ago == 1:
                    activity_parts.append("🕐 Последний чек: вчера")
                else:
                    activity_parts.append(f"🕐 Последний чек: {days_ago} дней назад")
            except:
                pass
        
        return "\n".join(activity_parts)
    
    def _create_fallback_dashboard(self, user_data: Dict[str, Any], company_data: Dict[str, Any]) -> str:
        """Создание резервного дашборда при ошибке."""
        name = user_data.get('first_name', 'Пользователь')
        company_name = company_data.get('name', 'Не указана')
        
        return f"""👋 Добро пожаловать, {name}!

🏢 Компания: {company_name}

📊 Ваш персональный дашборд готов к использованию."""
    
    def get_dashboard_summary(self, user_data: Dict[str, Any], company_data: Dict[str, Any], stats_data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Получение краткого резюме дашборда.
        
        Args:
            user_data: Данные пользователя
            company_data: Данные компании
            stats_data: Статистические данные
            
        Returns:
            Dict с кратким резюме
        """
        summary = {
            'user_name': user_data.get('first_name', 'Пользователь'),
            'company_name': company_data.get('name', 'Не указана'),
            'role': "Администратор" if user_data.get('is_company_admin') else "Пользователь",
            'total_checks': stats_data.get('total_checks', 0) if stats_data else 0,
            'authentic_checks': stats_data.get('authentic_checks', 0) if stats_data else 0,
            'suspicious_checks': stats_data.get('suspicious_checks', 0) if stats_data else 0,
            'achievements': stats_data.get('earned_achievements', 0) if stats_data else 0,
            'activity_streak': stats_data.get('activity_streak', 0) if stats_data else 0
        }
        
        return summary


# Глобальный экземпляр
dashboard_creator = PersonalizedDashboard()


def create_personalized_dashboard(
    user_data: Dict[str, Any], 
    company_data: Dict[str, Any],
    stats_data: Optional[Dict[str, Any]] = None
) -> str:
    """
    Функция для создания персонализированного дашборда.
    
    Args:
        user_data: Данные пользователя
        company_data: Данные компании
        stats_data: Статистические данные
        
    Returns:
        str: Форматированный текст дашборда
    """
    return dashboard_creator.create_personalized_dashboard(user_data, company_data, stats_data)


def get_dashboard_summary(
    user_data: Dict[str, Any], 
    company_data: Dict[str, Any], 
    stats_data: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Функция для получения краткого резюме дашборда.
    
    Args:
        user_data: Данные пользователя
        company_data: Данные компании
        stats_data: Статистические данные
        
    Returns:
        Dict с кратким резюме
    """
    return dashboard_creator.get_dashboard_summary(user_data, company_data, stats_data)
