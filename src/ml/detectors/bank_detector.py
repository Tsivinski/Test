"""Bank detection from OCR text and templates."""
from typing import Optional, List, Tuple
from sqlalchemy.orm import Session
import logging

from src.models import BankTemplate

logger = logging.getLogger(__name__)


class BankDetector:
    """Сервис для определения банка по чеку."""
    
    def __init__(self, db: Session):
        """
        Инициализация детектора.
        
        Args:
            db: Database session
        """
        self.db = db
        self._templates_cache = None
    
    def _load_templates(self) -> List[BankTemplate]:
        """
        Загрузка шаблонов банков из БД.
        
        Returns:
            Список шаблонов
        """
        if self._templates_cache is None:
            self._templates_cache = self.db.query(BankTemplate).filter(
                BankTemplate.is_active == True
            ).all()
        
        return self._templates_cache
    
    def detect_bank_by_text(self, text: str) -> Optional[Tuple[str, float]]:
        """
        Определение банка по тексту чека.
        
        Args:
            text: OCR текст чека
            
        Returns:
            Tuple (bank_name, confidence) или None
        """
        text_lower = text.lower()
        templates = self._load_templates()
        
        if not templates:
            logger.warning("No bank templates found in database")
            return None
        
        # Поиск совпадений с шаблонами
        matches = []
        
        for template in templates:
            confidence = 0.0
            matches_count = 0
            
            # Проверка ключевых слов из шаблона
            if template.template_data and 'keywords' in template.template_data:
                keywords = template.template_data['keywords']
                
                for keyword in keywords:
                    if keyword.lower() in text_lower:
                        matches_count += 1
                
                if matches_count > 0:
                    confidence = matches_count / len(keywords)
                    matches.append((template.bank_name, confidence))
        
        if not matches:
            return None
        
        # Возврат банка с наибольшей уверенностью
        best_match = max(matches, key=lambda x: x[1])
        
        logger.info(f"Detected bank: {best_match[0]} with confidence {best_match[1]:.2f}")
        
        return best_match
    
    def detect_bank_by_inn(self, inn: str) -> Optional[str]:
        """
        Определение банка по ИНН.
        
        Args:
            inn: ИНН организации
            
        Returns:
            Название банка или None
        """
        if not inn:
            return None
        
        templates = self._load_templates()
        
        for template in templates:
            if template.template_data and 'inn' in template.template_data:
                if template.template_data['inn'] == inn:
                    logger.info(f"Detected bank by INN: {template.bank_name}")
                    return template.bank_name
        
        return None
    
    def detect_bank(
        self,
        text: str,
        inn: Optional[str] = None
    ) -> Optional[Tuple[str, float]]:
        """
        Комплексное определение банка.
        
        Args:
            text: OCR текст
            inn: ИНН (опционально)
            
        Returns:
            Tuple (bank_name, confidence) или None
        """
        # Сначала пытаемся определить по ИНН (наиболее точный метод)
        if inn:
            bank_by_inn = self.detect_bank_by_inn(inn)
            if bank_by_inn:
                return (bank_by_inn, 1.0)
        
        # Затем по тексту
        bank_by_text = self.detect_bank_by_text(text)
        if bank_by_text:
            return bank_by_text
        
        return None

