"""Data extraction from OCR text."""
import re
from typing import Optional, Dict, Any
from datetime import datetime
from decimal import Decimal
import logging

logger = logging.getLogger(__name__)


class DataExtractor:
    """Сервис для извлечения структурированных данных из текста чека."""
    
    # Паттерны для извлечения данных
    AMOUNT_PATTERNS = [
        r'(?:итого|сумма|total)[:\s]*(\d+[.,]\d{2})',
        r'(?:к оплате)[:\s]*(\d+[.,]\d{2})',
        r'(\d+[.,]\d{2})\s*(?:руб|rub|₽)',
    ]
    
    DATE_PATTERNS = [
        r'(\d{2}[./]\d{2}[./]\d{4})',
        r'(\d{2}[./]\d{2}[./]\d{2})',
        r'(\d{4}[-/]\d{2}[-/]\d{2})',
    ]
    
    TIME_PATTERNS = [
        r'(\d{2}:\d{2}:\d{2})',
        r'(\d{2}:\d{2})',
    ]
    
    CHECK_NUMBER_PATTERNS = [
        r'(?:чек|check|№)[:\s#]*(\d+)',
        r'(?:чековый номер)[:\s]*(\d+)',
    ]
    
    INN_PATTERN = r'(?:инн|inn)[:\s]*(\d{10,12})'
    KPP_PATTERN = r'(?:кпп)[:\s]*(\d{9})'
    
    def __init__(self):
        """Инициализация экстрактора."""
        pass
    
    def extract_amount(self, text: str) -> Optional[Decimal]:
        """
        Извлечение суммы из текста.
        
        Args:
            text: OCR текст
            
        Returns:
            Сумма или None
        """
        text_lower = text.lower()
        
        for pattern in self.AMOUNT_PATTERNS:
            match = re.search(pattern, text_lower, re.IGNORECASE)
            if match:
                amount_str = match.group(1).replace(',', '.')
                try:
                    return Decimal(amount_str)
                except Exception as e:
                    logger.error(f"Error parsing amount: {e}")
                    continue
        
        return None
    
    def extract_date(self, text: str) -> Optional[datetime]:
        """
        Извлечение даты из текста.
        
        Args:
            text: OCR текст
            
        Returns:
            Дата или None
        """
        for pattern in self.DATE_PATTERNS:
            match = re.search(pattern, text)
            if match:
                date_str = match.group(1)
                
                # Попытка парсинга разных форматов
                formats = ['%d.%m.%Y', '%d/%m/%Y', '%d.%m.%y', 
                          '%Y-%m-%d', '%Y/%m/%d']
                
                for fmt in formats:
                    try:
                        return datetime.strptime(date_str, fmt)
                    except ValueError:
                        continue
        
        return None
    
    def extract_time(self, text: str) -> Optional[str]:
        """
        Извлечение времени из текста.
        
        Args:
            text: OCR текст
            
        Returns:
            Время (строка) или None
        """
        for pattern in self.TIME_PATTERNS:
            match = re.search(pattern, text)
            if match:
                return match.group(1)
        
        return None
    
    def extract_check_number(self, text: str) -> Optional[str]:
        """
        Извлечение номера чека.
        
        Args:
            text: OCR текст
            
        Returns:
            Номер чека или None
        """
        text_lower = text.lower()
        
        for pattern in self.CHECK_NUMBER_PATTERNS:
            match = re.search(pattern, text_lower, re.IGNORECASE)
            if match:
                return match.group(1)
        
        return None
    
    def extract_inn(self, text: str) -> Optional[str]:
        """
        Извлечение ИНН.
        
        Args:
            text: OCR текст
            
        Returns:
            ИНН или None
        """
        match = re.search(self.INN_PATTERN, text.lower(), re.IGNORECASE)
        if match:
            return match.group(1)
        return None
    
    def extract_kpp(self, text: str) -> Optional[str]:
        """
        Извлечение КПП.
        
        Args:
            text: OCR текст
            
        Returns:
            КПП или None
        """
        match = re.search(self.KPP_PATTERN, text.lower(), re.IGNORECASE)
        if match:
            return match.group(1)
        return None
    
    def extract_all(self, text: str) -> Dict[str, Any]:
        """
        Извлечение всех доступных данных из текста.
        
        Args:
            text: OCR текст
            
        Returns:
            Словарь с извлеченными данными
        """
        return {
            "amount": self.extract_amount(text),
            "date": self.extract_date(text),
            "time": self.extract_time(text),
            "check_number": self.extract_check_number(text),
            "inn": self.extract_inn(text),
            "kpp": self.extract_kpp(text),
            "raw_text": text
        }

