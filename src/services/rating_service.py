"""
Сервис расчета рейтинга пользователей и компаний.
"""
import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class RatingMetrics:
    """Метрики для расчета рейтинга."""
    total_checks: int
    authentic_checks: int
    suspicious_checks: int
    total_amount: float
    average_amount: float
    activity_streak: int
    days_active: int
    quality_score: float
    consistency_score: float
    efficiency_score: float
    achievements_count: int
    company_contributions: int
    last_activity: Optional[datetime] = None


@dataclass
class UserRating:
    """Рейтинг пользователя."""
    user_id: int
    username: str
    total_rating: float
    quality_rating: float
    activity_rating: float
    efficiency_rating: float
    consistency_rating: float
    achievements_rating: float
    rank: int
    percentile: float
    metrics: RatingMetrics
    calculated_at: datetime


@dataclass
class CompanyRating:
    """Рейтинг компании."""
    company_id: int
    company_name: str
    total_rating: float
    quality_rating: float
    activity_rating: float
    efficiency_rating: float
    consistency_rating: float
    team_rating: float
    rank: int
    percentile: float
    metrics: RatingMetrics
    calculated_at: datetime


class RatingService:
    """Сервис расчета рейтинга."""
    
    def __init__(self):
        self.weights = {
            "quality": 0.30,      # Качество чеков (подлинность)
            "activity": 0.25,     # Активность (количество чеков, регулярность)
            "efficiency": 0.20,   # Эффективность (скорость обработки)
            "consistency": 0.15,  # Постоянство (стабильность результатов)
            "achievements": 0.10  # Достижения и прогресс
        }
        
        self.company_weights = {
            "quality": 0.25,      # Качество чеков
            "activity": 0.20,     # Активность команды
            "efficiency": 0.15,   # Эффективность
            "consistency": 0.15,  # Постоянство
            "team": 0.25          # Командная работа
        }
    
    def calculate_user_rating(self, user_id: int, metrics: RatingMetrics) -> UserRating:
        """Рассчитать рейтинг пользователя."""
        try:
            # Рассчитываем отдельные компоненты рейтинга
            quality_rating = self._calculate_quality_rating(metrics)
            activity_rating = self._calculate_activity_rating(metrics)
            efficiency_rating = self._calculate_efficiency_rating(metrics)
            consistency_rating = self._calculate_consistency_rating(metrics)
            achievements_rating = self._calculate_achievements_rating(metrics)
            
            # Рассчитываем общий рейтинг
            total_rating = (
                quality_rating * self.weights["quality"] +
                activity_rating * self.weights["activity"] +
                efficiency_rating * self.weights["efficiency"] +
                consistency_rating * self.weights["consistency"] +
                achievements_rating * self.weights["achievements"]
            )
            
            # Получаем ранг и процентиль
            rank, percentile = self._get_user_rank_and_percentile(user_id, total_rating)
            
            return UserRating(
                user_id=user_id,
                username="",  # Будет заполнено из базы данных
                total_rating=total_rating,
                quality_rating=quality_rating,
                activity_rating=activity_rating,
                efficiency_rating=efficiency_rating,
                consistency_rating=consistency_rating,
                achievements_rating=achievements_rating,
                rank=rank,
                percentile=percentile,
                metrics=metrics,
                calculated_at=datetime.now()
            )
            
        except Exception as e:
            logger.error(f"Error calculating user rating: {e}")
            return None
    
    def calculate_company_rating(self, company_id: int, metrics: RatingMetrics, team_metrics: List[RatingMetrics]) -> CompanyRating:
        """Рассчитать рейтинг компании."""
        try:
            # Рассчитываем отдельные компоненты рейтинга
            quality_rating = self._calculate_quality_rating(metrics)
            activity_rating = self._calculate_activity_rating(metrics)
            efficiency_rating = self._calculate_efficiency_rating(metrics)
            consistency_rating = self._calculate_consistency_rating(metrics)
            team_rating = self._calculate_team_rating(team_metrics)
            
            # Рассчитываем общий рейтинг
            total_rating = (
                quality_rating * self.company_weights["quality"] +
                activity_rating * self.company_weights["activity"] +
                efficiency_rating * self.company_weights["efficiency"] +
                consistency_rating * self.company_weights["consistency"] +
                team_rating * self.company_weights["team"]
            )
            
            # Получаем ранг и процентиль
            rank, percentile = self._get_company_rank_and_percentile(company_id, total_rating)
            
            return CompanyRating(
                company_id=company_id,
                company_name="",  # Будет заполнено из базы данных
                total_rating=total_rating,
                quality_rating=quality_rating,
                activity_rating=activity_rating,
                efficiency_rating=efficiency_rating,
                consistency_rating=consistency_rating,
                team_rating=team_rating,
                rank=rank,
                percentile=percentile,
                metrics=metrics,
                calculated_at=datetime.now()
            )
            
        except Exception as e:
            logger.error(f"Error calculating company rating: {e}")
            return None
    
    def _calculate_quality_rating(self, metrics: RatingMetrics) -> float:
        """Рассчитать рейтинг качества."""
        if metrics.total_checks == 0:
            return 0.0
        
        # Основной фактор - процент подлинных чеков
        authenticity_rate = metrics.authentic_checks / metrics.total_checks
        
        # Дополнительный фактор - качество чеков
        quality_bonus = metrics.quality_score / 100
        
        # Комбинируем факторы
        quality_rating = (authenticity_rate * 0.7 + quality_bonus * 0.3) * 100
        
        return min(quality_rating, 100.0)
    
    def _calculate_activity_rating(self, metrics: RatingMetrics) -> float:
        """Рассчитать рейтинг активности."""
        if metrics.total_checks == 0:
            return 0.0
        
        # Факторы активности
        checks_factor = min(metrics.total_checks / 100, 1.0)  # Нормализуем до 100 чеков
        streak_factor = min(metrics.activity_streak / 30, 1.0)  # Нормализуем до 30 дней
        days_factor = min(metrics.days_active / 365, 1.0)  # Нормализуем до года
        
        # Комбинируем факторы
        activity_rating = (checks_factor * 0.5 + streak_factor * 0.3 + days_factor * 0.2) * 100
        
        return min(activity_rating, 100.0)
    
    def _calculate_efficiency_rating(self, metrics: RatingMetrics) -> float:
        """Рассчитать рейтинг эффективности."""
        if metrics.total_checks == 0:
            return 0.0
        
        # Основной фактор - эффективность обработки
        efficiency_factor = metrics.efficiency_score / 100
        
        # Дополнительный фактор - средняя сумма (показывает важность чеков)
        amount_factor = min(metrics.average_amount / 10000, 1.0)  # Нормализуем до 10k
        
        # Комбинируем факторы
        efficiency_rating = (efficiency_factor * 0.7 + amount_factor * 0.3) * 100
        
        return min(efficiency_rating, 100.0)
    
    def _calculate_consistency_rating(self, metrics: RatingMetrics) -> float:
        """Рассчитать рейтинг постоянства."""
        if metrics.total_checks == 0:
            return 0.0
        
        # Основной фактор - постоянство результатов
        consistency_factor = metrics.consistency_score / 100
        
        # Дополнительный фактор - стабильность активности
        stability_factor = min(metrics.activity_streak / 30, 1.0)
        
        # Комбинируем факторы
        consistency_rating = (consistency_factor * 0.6 + stability_factor * 0.4) * 100
        
        return min(consistency_rating, 100.0)
    
    def _calculate_achievements_rating(self, metrics: RatingMetrics) -> float:
        """Рассчитать рейтинг достижений."""
        # Нормализуем количество достижений
        achievements_factor = min(metrics.achievements_count / 10, 1.0)
        
        return achievements_factor * 100
    
    def _calculate_team_rating(self, team_metrics: List[RatingMetrics]) -> float:
        """Рассчитать рейтинг команды."""
        if not team_metrics:
            return 0.0
        
        # Рассчитываем средний рейтинг команды
        total_rating = 0.0
        for metrics in team_metrics:
            user_rating = self.calculate_user_rating(0, metrics)  # user_id не важен для расчета
            if user_rating:
                total_rating += user_rating.total_rating
        
        return total_rating / len(team_metrics)
    
    def _get_user_rank_and_percentile(self, user_id: int, rating: float) -> Tuple[int, float]:
        """Получить ранг и процентиль пользователя."""
        try:
            # Здесь будет интеграция с базой данных для получения ранга
            # Пока возвращаем заглушку
            rank = 1
            percentile = 95.0
            
            return rank, percentile
            
        except Exception as e:
            logger.error(f"Error getting user rank: {e}")
            return 1, 50.0
    
    def _get_company_rank_and_percentile(self, company_id: int, rating: float) -> Tuple[int, float]:
        """Получить ранг и процентиль компании."""
        try:
            # Здесь будет интеграция с базой данных для получения ранга
            # Пока возвращаем заглушку
            rank = 1
            percentile = 90.0
            
            return rank, percentile
            
        except Exception as e:
            logger.error(f"Error getting company rank: {e}")
            return 1, 50.0
    
    def get_user_leaderboard(self, period: str = "month", limit: int = 10) -> List[UserRating]:
        """Получить таблицу лидеров пользователей."""
        try:
            # Здесь будет интеграция с базой данных
            # Пока возвращаем заглушку
            leaderboard = []
            
            for i in range(min(limit, 10)):
                metrics = RatingMetrics(
                    total_checks=100 - i * 10,
                    authentic_checks=90 - i * 9,
                    suspicious_checks=10 - i,
                    total_amount=100000 - i * 10000,
                    average_amount=1000 - i * 100,
                    activity_streak=30 - i * 3,
                    days_active=365 - i * 30,
                    quality_score=95 - i * 5,
                    consistency_score=90 - i * 5,
                    efficiency_score=85 - i * 5,
                    achievements_count=10 - i,
                    company_contributions=5 - i
                )
                
                rating = self.calculate_user_rating(i + 1, metrics)
                if rating:
                    rating.username = f"Пользователь {i + 1}"
                    rating.rank = i + 1
                    rating.percentile = 100 - i * 5
                    leaderboard.append(rating)
            
            return leaderboard
            
        except Exception as e:
            logger.error(f"Error getting user leaderboard: {e}")
            return []
    
    def get_company_leaderboard(self, period: str = "month", limit: int = 10) -> List[CompanyRating]:
        """Получить таблицу лидеров компаний."""
        try:
            # Здесь будет интеграция с базой данных
            # Пока возвращаем заглушку
            leaderboard = []
            
            for i in range(min(limit, 10)):
                metrics = RatingMetrics(
                    total_checks=500 - i * 50,
                    authentic_checks=450 - i * 45,
                    suspicious_checks=50 - i * 5,
                    total_amount=500000 - i * 50000,
                    average_amount=1000 - i * 100,
                    activity_streak=30 - i * 3,
                    days_active=365 - i * 30,
                    quality_score=95 - i * 5,
                    consistency_score=90 - i * 5,
                    efficiency_score=85 - i * 5,
                    achievements_count=20 - i * 2,
                    company_contributions=10 - i
                )
                
                team_metrics = [metrics]  # Упрощенная модель
                rating = self.calculate_company_rating(i + 1, metrics, team_metrics)
                if rating:
                    rating.company_name = f"Компания {i + 1}"
                    rating.rank = i + 1
                    rating.percentile = 100 - i * 5
                    leaderboard.append(rating)
            
            return leaderboard
            
        except Exception as e:
            logger.error(f"Error getting company leaderboard: {e}")
            return []
    
    def format_rating_message(self, rating: UserRating) -> str:
        """Форматировать сообщение с рейтингом пользователя."""
        message = f"🏆 **Рейтинг пользователя**\n\n"
        message += f"📊 **Общий рейтинг:** {rating.total_rating:.1f}/100\n"
        message += f"🥇 **Ранг:** #{rating.rank}\n"
        message += f"📈 **Процентиль:** {rating.percentile:.1f}%\n\n"
        
        message += f"📋 **Компоненты рейтинга:**\n"
        message += f"• Качество: {rating.quality_rating:.1f}/100\n"
        message += f"• Активность: {rating.activity_rating:.1f}/100\n"
        message += f"• Эффективность: {rating.efficiency_rating:.1f}/100\n"
        message += f"• Постоянство: {rating.consistency_rating:.1f}/100\n"
        message += f"• Достижения: {rating.achievements_rating:.1f}/100\n\n"
        
        message += f"📊 **Метрики:**\n"
        message += f"• Всего чеков: {rating.metrics.total_checks}\n"
        message += f"• Подлинных: {rating.metrics.authentic_checks}\n"
        message += f"• Дней подряд: {rating.metrics.activity_streak}\n"
        message += f"• Достижений: {rating.metrics.achievements_count}\n"
        
        return message
    
    def format_company_rating_message(self, rating: CompanyRating) -> str:
        """Форматировать сообщение с рейтингом компании."""
        message = f"🏆 **Рейтинг компании**\n\n"
        message += f"📊 **Общий рейтинг:** {rating.total_rating:.1f}/100\n"
        message += f"🥇 **Ранг:** #{rating.rank}\n"
        message += f"📈 **Процентиль:** {rating.percentile:.1f}%\n\n"
        
        message += f"📋 **Компоненты рейтинга:**\n"
        message += f"• Качество: {rating.quality_rating:.1f}/100\n"
        message += f"• Активность: {rating.activity_rating:.1f}/100\n"
        message += f"• Эффективность: {rating.efficiency_rating:.1f}/100\n"
        message += f"• Постоянство: {rating.consistency_rating:.1f}/100\n"
        message += f"• Команда: {rating.team_rating:.1f}/100\n\n"
        
        message += f"📊 **Метрики:**\n"
        message += f"• Всего чеков: {rating.metrics.total_checks}\n"
        message += f"• Подлинных: {rating.metrics.authentic_checks}\n"
        message += f"• Дней подряд: {rating.metrics.activity_streak}\n"
        message += f"• Достижений: {rating.metrics.achievements_count}\n"
        
        return message


# Глобальный экземпляр сервиса рейтинга
rating_service = RatingService()


def calculate_user_rating(user_id: int, metrics: RatingMetrics) -> Optional[UserRating]:
    """Рассчитать рейтинг пользователя."""
    return rating_service.calculate_user_rating(user_id, metrics)


def calculate_company_rating(company_id: int, metrics: RatingMetrics, team_metrics: List[RatingMetrics]) -> Optional[CompanyRating]:
    """Рассчитать рейтинг компании."""
    return rating_service.calculate_company_rating(company_id, metrics, team_metrics)


def get_user_leaderboard(period: str = "month", limit: int = 10) -> List[UserRating]:
    """Получить таблицу лидеров пользователей."""
    return rating_service.get_user_leaderboard(period, limit)


def get_company_leaderboard(period: str = "month", limit: int = 10) -> List[CompanyRating]:
    """Получить таблицу лидеров компаний."""
    return rating_service.get_company_leaderboard(period, limit)


def format_rating_message(rating: UserRating) -> str:
    """Форматировать сообщение с рейтингом пользователя."""
    return rating_service.format_rating_message(rating)


def format_company_rating_message(rating: CompanyRating) -> str:
    """Форматировать сообщение с рейтингом компании."""
    return rating_service.format_company_rating_message(rating)
