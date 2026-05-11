"""
Агрегатор качества данных для формализованной системы ансамбля

Объединяет различные метрики качества (OCR, изображение, полнота полей)
в единый quality score (0.0-1.0)
"""

from typing import Dict, Any


class QualityAggregator:
    """Агрегатор качества данных"""
    
    def __init__(self, 
                 ocr_weight: float = 0.4,
                 image_weight: float = 0.3,
                 completeness_weight: float = 0.3):
        """
        Инициализация агрегатора
        
        Args:
            ocr_weight: Вес OCR confidence (по умолчанию 0.4)
            image_weight: Вес качества изображения (по умолчанию 0.3)
            completeness_weight: Вес полноты полей (по умолчанию 0.3)
        """
        self.ocr_weight = ocr_weight
        self.image_weight = image_weight
        self.completeness_weight = completeness_weight
        
        # Проверяем, что веса суммируются в 1.0
        total = ocr_weight + image_weight + completeness_weight
        if abs(total - 1.0) > 0.01:
            raise ValueError(f"Веса должны суммироваться в 1.0, получено {total}")
    
    def calculate_quality(self, analysis: Dict[str, Any]) -> float:
        """
        Вычислить единый quality score из анализа
        
        Args:
            analysis: Словарь с результатами анализа чека
                - ocr_confidence: float (0.0-1.0) - уверенность OCR
                - image_quality: float (0.0-1.0) - качество изображения
                - bank: str - определенный банк
                - date: str - дата операции
                - time: str - время операции
                - amount: float - сумма операции
                - status: str - статус операции
        
        Returns:
            quality: float (0.0-1.0) - единый показатель качества
        """
        # 1. OCR confidence
        ocr_confidence = analysis.get("ocr_confidence", 1.0)
        if not isinstance(ocr_confidence, (int, float)):
            ocr_confidence = 1.0
        ocr_confidence = max(0.0, min(1.0, float(ocr_confidence)))
        
        # 2. Image quality
        image_quality = analysis.get("image_quality", 1.0)
        if not isinstance(image_quality, (int, float)):
            image_quality = 1.0
        image_quality = max(0.0, min(1.0, float(image_quality)))
        
        # 3. Field completeness (наличие обязательных полей)
        completeness = self._calculate_completeness(analysis)
        
        # Взвешенное среднее
        quality = (
            self.ocr_weight * ocr_confidence +
            self.image_weight * image_quality +
            self.completeness_weight * completeness
        )
        
        return max(0.0, min(1.0, quality))
    
    def _calculate_completeness(self, analysis: Dict[str, Any]) -> float:
        """
        Вычислить полноту обязательных полей
        
        Обязательные поля:
        - bank (банк)
        - amount (сумма)
        - date (дата)
        
        Опциональные (бонус):
        - time (время)
        - status (статус операции)
        
        Returns:
            completeness: float (0.0-1.0)
        """
        score = 0.0
        
        # Обязательные поля (каждое дает 0.3)
        if analysis.get("bank") and analysis["bank"] != "Неизвестно":
            score += 0.3
        if analysis.get("amount") and analysis["amount"] > 0:
            score += 0.3
        if analysis.get("date"):
            score += 0.3
        
        # Опциональные поля (каждое дает 0.05)
        if analysis.get("time"):
            score += 0.05
        if analysis.get("status"):
            score += 0.05
        
        return min(1.0, score)


# Глобальный экземпляр агрегатора
_default_aggregator = QualityAggregator()


def calculate_quality(analysis: Dict[str, Any]) -> float:
    """
    Удобная функция для вычисления quality score
    
    Args:
        analysis: Словарь с результатами анализа чека
    
    Returns:
        quality: float (0.0-1.0)
    """
    return _default_aggregator.calculate_quality(analysis)
