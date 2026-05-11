"""
Формализованная система ансамбля для определения подлинности чеков

Реализует предложенную систему с:
- Hard rules (автоматический FAKE для критических вердиктов)
- Взвешенная сигмоида для rules_risk
- Интеграция template_score и quality score
- Прозрачные пороги и объяснимые решения
"""

import logging
import os
import numpy as np
from datetime import datetime
from typing import Dict, List, Any, Tuple

from src.parsers.advanced_parser import AdvancedCheckParser
from src.utils.bank_templates_manager import BankTemplatesManager
from src.utils.quality_aggregator import QualityAggregator
from src.utils.verdict_types_refined import (
    VERDICT_WEIGHTS,
    HARD_CRITICAL_VERDICTS,
    get_verdict_category_from_message,
    is_hard_critical,
    get_verdict_weight
)
from src.ml.multitask_model import predict_multitask

logger = logging.getLogger(__name__)


class FormalizedEnsembleSystem:
    """Формализованная система ансамбля"""
    
    def __init__(self,
                 ml_weight: float = 0.40,
                 vision_weight: float = 0.25,
                 rules_weight: float = 0.25,
                 template_weight: float = 0.10,
                 sigmoid_a: float = 1.0,
                 sigmoid_b: float = 2.5,
                 quality_gating_k: float = 0.15,
                 threshold_fake: float = 0.70,
                 threshold_suspicious: float = 0.35,
                 quality_min: float = 0.50):
        """
        Инициализация системы
        
        Args:
            ml_weight: Вес ML сигнала (по умолчанию 0.40)
            vision_weight: Вес Vision AI сигнала (по умолчанию 0.25)
            rules_weight: Вес rules сигнала (по умолчанию 0.25)
            template_weight: Вес template сигнала (по умолчанию 0.10)
            sigmoid_a: Параметр крутизны сигмоиды (по умолчанию 1.0)
            sigmoid_b: Порог нейтральности сигмоиды (по умолчанию 2.5)
            quality_gating_k: Коэффициент quality gating (по умолчанию 0.15)
            threshold_fake: Порог для статуса "Поддельный" (по умолчанию 0.70)
            threshold_suspicious: Порог для статуса "Подозрительный" (по умолчанию 0.35)
            quality_min: Минимальное качество для статуса "Оригинальный" (по умолчанию 0.50)
        """
        # Проверяем веса
        total_weight = ml_weight + vision_weight + rules_weight + template_weight
        if abs(total_weight - 1.0) > 0.01:
            raise ValueError(f"Веса должны суммироваться в 1.0, получено {total_weight}")
        
        self.ml_weight = ml_weight
        self.vision_weight = vision_weight
        self.rules_weight = rules_weight
        self.template_weight = template_weight
        self.sigmoid_a = sigmoid_a
        self.sigmoid_b = sigmoid_b
        self.quality_gating_k = quality_gating_k
        self.threshold_fake = threshold_fake
        self.threshold_suspicious = threshold_suspicious
        self.quality_min = quality_min
        
        # Инициализируем компоненты
        self.parser = AdvancedCheckParser()
        self.templates_manager = BankTemplatesManager()
        self.quality_aggregator = QualityAggregator()
    
    def calculate_rules_risk(self, verdicts: List[str]) -> float:
        """
        Вычислить rules_risk через взвешенную сигмоиду
        
        Args:
            verdicts: Список вердиктов (строки)
        
        Returns:
            rules_risk: float (0.0-1.0) - риск от правил
        """
        if not verdicts:
            return 0.0
        
        # Суммируем веса вердиктов
        total_weight = 0.0
        for verdict in verdicts:
            category = get_verdict_category_from_message(verdict)
            if category:
                weight = get_verdict_weight(category)
                total_weight += weight
        
        # Применяем сигмоиду: sigmoid(a * (S - b))
        # где S - сумма весов, a - крутизна, b - порог нейтральности
        sigmoid_input = self.sigmoid_a * (total_weight - self.sigmoid_b)
        rules_risk = 1.0 / (1.0 + np.exp(-sigmoid_input))
        
        return float(np.clip(rules_risk, 0.0, 1.0))
    
    def check_hard_critical(self, verdicts: List[str]) -> Tuple[bool, List[str]]:
        """
        Проверить наличие hard critical вердиктов
        
        Args:
            verdicts: Список вердиктов (строки)
        
        Returns:
            (has_hard_critical, hard_verdicts): Tuple[bool, List[str]]
        """
        hard_verdicts = []
        
        for verdict in verdicts:
            # Пытаемся определить тип вердикта из сообщения
            # Ищем ключевые слова из HARD_CRITICAL_VERDICTS
            for hard_type in HARD_CRITICAL_VERDICTS:
                # Проверяем по ключевым словам в сообщении
                if self._verdict_matches_type(verdict, hard_type):
                    hard_verdicts.append(verdict)
                    break
        
        return len(hard_verdicts) > 0, hard_verdicts[:3]  # Возвращаем топ-3
    
    def _verdict_matches_type(self, verdict_message: str, verdict_type: str) -> bool:
        """Проверить, соответствует ли вердикт типу"""
        # Маппинг типов на ключевые слова в сообщениях
        type_keywords = {
            "DATE_MODIFIED_BEFORE_CREATED": ["модификации раньше", "раньше даты создания"],
            "FUTURE_DATE_METADATA": ["Будущая дата", "будущем"],
            "TEXT_OVERLAY_DETECTED": ["наложение текста", "overlay"],
            "SIGNATURE_ANOMALY": ["цифровой подписи", "подпись"],
            "INVALID_PDF_STRUCTURE": ["Нарушена структура", "структура PDF"]
        }
        
        keywords = type_keywords.get(verdict_type, [])
        verdict_lower = verdict_message.lower()
        
        return any(keyword.lower() in verdict_lower for keyword in keywords)
    
    def calculate_ensemble_probability(self, 
                                      p_ml: float, 
                                      p_vis: float, 
                                      rules_risk: float, 
                                      template_risk: float) -> float:
        """
        Вычислить ensemble вероятность подделки
        
        Args:
            p_ml: Вероятность подделки от ML (0.0-1.0)
            p_vis: Вероятность подделки от Vision AI (0.0-1.0)
            rules_risk: Риск от правил (0.0-1.0)
            template_risk: Риск от шаблона (0.0-1.0)
        
        Returns:
            p_ens: Ensemble вероятность подделки (0.0-1.0)
        """
        p_ens = (
            self.ml_weight * p_ml +
            self.vision_weight * p_vis +
            self.rules_weight * rules_risk +
            self.template_weight * template_risk
        )
        
        return float(np.clip(p_ens, 0.0, 1.0))
    
    def apply_quality_gating(self, p_ens: float, quality: float, k: float = None) -> float:
        """
        Применить quality gating к ensemble вероятности
        
        Args:
            p_ens: Ensemble вероятность подделки (0.0-1.0)
            quality: Качество данных (0.0-1.0)
            k: Коэффициент gating (по умолчанию self.quality_gating_k)
        
        Returns:
            p_final: Скорректированная вероятность подделки (0.0-1.0)
        """
        if k is None:
            k = self.quality_gating_k
        
        # p_final = clamp(p_ens + k*(1 - quality), 0, 1)
        p_final = p_ens + k * (1.0 - quality)
        
        return float(np.clip(p_final, 0.0, 1.0))
    
    def determine_status(self, 
                        p_final: float, 
                        has_hard_critical: bool, 
                        quality: float, 
                        has_soft_critical: bool = False) -> str:
        """
        Определить итоговый статус подлинности
        
        Args:
            p_final: Финальная вероятность подделки (0.0-1.0)
            has_hard_critical: Есть ли hard critical вердикты
            quality: Качество данных (0.0-1.0)
            has_soft_critical: Есть ли soft critical вердикты
        
        Returns:
            status: "Поддельный", "Подозрительный" или "Оригинальный"
        """
        # Hard critical → автоматически "Поддельный"
        if has_hard_critical:
            return "Поддельный"
        
        # Высокая вероятность подделки → "Поддельный"
        if p_final >= self.threshold_fake:
            return "Поддельный"
        
        # Средняя вероятность или низкое качество или soft critical → "Подозрительный"
        if (p_final >= self.threshold_suspicious or 
            quality < self.quality_min or 
            has_soft_critical):
            return "Подозрительный"
        
        # Иначе → "Оригинальный"
        return "Оригинальный"
    
    def calculate_final_confidence(self, 
                                   status: str, 
                                   p_final: float, 
                                   quality: float, 
                                   has_hard_critical: bool) -> float:
        """
        Вычислить итоговую уверенность для пользователя
        
        Args:
            status: Итоговый статус
            p_final: Финальная вероятность подделки (0.0-1.0)
            quality: Качество данных (0.0-1.0)
            has_hard_critical: Есть ли hard critical вердикты
        
        Returns:
            confidence: Итоговая уверенность (0.0-1.0)
        """
        if status == "Поддельный":
            if has_hard_critical:
                return 0.98
            else:
                return max(p_final, 0.85)
        
        elif status == "Оригинальный":
            # confidence = max(1 - p_final, 0.75) * quality
            base_confidence = max(1.0 - p_final, 0.75)
            return base_confidence * quality
        
        else:  # Подозрительный
            # confidence = 0.50 + 0.5*abs(p_final - 0.5) * quality
            deviation = abs(p_final - 0.5)
            confidence = 0.50 + 0.5 * deviation * quality
            return float(np.clip(confidence, 0.0, 1.0))
    
    def analyze_check(self, check_path: str) -> Dict[str, Any]:
        """
        Главный метод анализа чека
        
        Args:
            check_path: Путь к PDF файлу чека
        
        Returns:
            result: Словарь с результатами анализа
        """
        try:
            # 1. Базовый анализ
            basic_analysis = self.parser.extract_all_data(check_path)
            if not basic_analysis:
                return self._create_error_result("Не удалось проанализировать чек")
            
            # 2. Получаем вердикты
            bank_prediction, bank_confidence = self.templates_manager.get_bank_prediction(check_path)
            anomalies = self.templates_manager.detect_anomalies(check_path)
            
            # Формируем вердикты (используем существующую логику)
            verdicts = self._build_verdicts(basic_analysis, bank_confidence, anomalies, check_path)
            
            # 3. Проверяем hard critical
            has_hard_critical, hard_verdicts = self.check_hard_critical(verdicts)
            
            # 4. Вычисляем rules_risk
            rules_risk = self.calculate_rules_risk(verdicts)
            
            # 5. Получаем ML сигнал (p_ml)
            features = basic_analysis.get("features", {})
            ml_result = predict_multitask(features)
            p_ml = ml_result.get("fake_probability", 0.5) if ml_result else 0.5
            
            # 6. Получаем Vision AI сигнал (p_vis)
            visual_analysis = self.parser.extract_visual_features(check_path)
            visual_authenticity = visual_analysis.get('visual_authenticity', 0.5)
            p_vis = 1.0 - visual_authenticity  # Инвертируем: 1.0 = оригинал → 0.0 = подделка
            
            # 7. Получаем template_score и вычисляем template_risk
            template_score = self.templates_manager.get_template_score(check_path)
            template_risk = 1.0 - template_score
            
            # 8. Вычисляем quality
            quality = self.quality_aggregator.calculate_quality(basic_analysis)
            
            # 9. Ensemble формула
            p_ens = self.calculate_ensemble_probability(p_ml, p_vis, rules_risk, template_risk)
            
            # 10. Quality gating
            p_final = self.apply_quality_gating(p_ens, quality)
            
            # 11. Определяем статус
            has_soft_critical = any(
                get_verdict_category_from_message(v) == "CRITICAL" 
                for v in verdicts 
                if v not in hard_verdicts
            )
            status = self.determine_status(p_final, has_hard_critical, quality, has_soft_critical)
            
            # 12. Вычисляем итоговую уверенность
            confidence = self.calculate_final_confidence(status, p_final, quality, has_hard_critical)
            
            # 13. Формируем объяснение
            explanation = self._generate_explanation(
                status, p_final, has_hard_critical, hard_verdicts,
                p_ml, p_vis, rules_risk, template_risk, quality
            )
            
            return {
                "filename": os.path.basename(check_path),
                "analysis_timestamp": datetime.now().isoformat(),
                "status": status,
                "confidence": confidence,
                "p_final": p_final,
                "signals": {
                    "p_ml": p_ml,
                    "p_vis": p_vis,
                    "rules_risk": rules_risk,
                    "template_risk": template_risk,
                    "template_score": template_score,
                    "quality": quality
                },
                "hard_reasons": hard_verdicts,
                "explanation": explanation,
                "verdicts": verdicts,
                "bank_prediction": bank_prediction,
                "bank_confidence": bank_confidence
            }
            
        except Exception as e:
            logger.error(f"Ошибка в формализованном ансамбле: {e}")
            return self._create_error_result(str(e))
    
    def _build_verdicts(self, analysis: Dict, bank_confidence: float, anomalies: List[str], check_path: str) -> List[str]:
        """Построение вердиктов используя существующую логику из EnhancedAIAnalyzer"""
        # Импортируем EnhancedAIAnalyzer для использования его метода построения вердиктов
        from src.ml.enhanced_ai_analyzer import EnhancedAIAnalyzer
        
        # Создаем временный экземпляр для использования метода
        temp_analyzer = EnhancedAIAnalyzer(use_formalized_ensemble=False)
        
        # Используем существующий метод построения вердиктов
        verdicts = temp_analyzer._build_comprehensive_verdicts(
            analysis, bank_confidence, anomalies, check_path
        )
        
        return verdicts
    
    def _generate_explanation(self, 
                              status: str, 
                              p_final: float, 
                              has_hard_critical: bool,
                              hard_verdicts: List[str],
                              p_ml: float,
                              p_vis: float,
                              rules_risk: float,
                              template_risk: float,
                              quality: float) -> str:
        """Генерировать текстовое объяснение решения"""
        parts = []
        
        if has_hard_critical:
            parts.append(f"Обнаружены критические проблемы: {', '.join(hard_verdicts[:2])}")
        
        parts.append(f"Вероятность подделки: {p_final:.1%}")
        parts.append(f"ML модель: {p_ml:.1%}, Vision AI: {p_vis:.1%}, Правила: {rules_risk:.1%}, Шаблон: {template_risk:.1%}")
        
        if quality < 0.5:
            parts.append(f"Внимание: низкое качество данных ({quality:.1%})")
        
        return ". ".join(parts)
    
    def _create_error_result(self, error_message: str) -> Dict[str, Any]:
        """Создать результат с ошибкой"""
        return {
            "status": "Неизвестно",
            "confidence": 0.0,
            "p_final": 0.5,
            "signals": {},
            "hard_reasons": [],
            "explanation": f"Ошибка: {error_message}",
            "error": error_message
        }
