"""
Калибровка confidence с использованием Temperature Scaling

Temperature Scaling - простой и эффективный метод калибровки вероятностей
для нейронных сетей, который использует один параметр (temperature) для
калибровки всех предсказаний.
"""

import json
import logging
import os
import pickle
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import torch
import torch.nn as nn
from scipy.optimize import minimize_scalar

from src.config import MODEL_DIR
from src.db import get_conn
from src.config import DB_TYPE

logger = logging.getLogger(__name__)


class TemperatureScaler:
    """
    Temperature Scaling калибратор для confidence значений
    
    Метод: calibrated_confidence = sigmoid(logit / temperature)
    где logit = log(confidence / (1 - confidence))
    """
    
    def __init__(self, temperature: float = 1.0):
        """
        Args:
            temperature: Параметр температуры (1.0 = без калибровки)
        """
        self.temperature = temperature
        self.is_fitted = False
    
    def fit(self, confidences: List[float], labels: List[int]) -> float:
        """
        Обучает temperature на validation set
        
        Args:
            confidences: Список confidence значений (0.0-1.0)
            labels: Список истинных labels (1=оригинал, 2=подделка)
        
        Returns:
            Оптимальное значение temperature
        """
        if len(confidences) != len(labels):
            raise ValueError("confidences and labels must have same length")
        
        if len(confidences) < 10:
            logger.warning("Недостаточно данных для калибровки, используем temperature=1.0")
            self.temperature = 1.0
            self.is_fitted = False
            return 1.0
        
        # Конвертируем labels: 1 -> 1.0 (оригинал), 2 -> 0.0 (подделка), остальное -> 0.5
        y_true = []
        for label in labels:
            if label == 1:
                y_true.append(1.0)
            elif label == 2:
                y_true.append(0.0)
            else:
                y_true.append(0.5)
        
        y_true = np.array(y_true)
        confidences = np.array(confidences)
        
        # Конвертируем confidence в logits
        # Защита от крайних значений
        confidences = np.clip(confidences, 1e-7, 1.0 - 1e-7)
        logits = np.log(confidences / (1 - confidences))
        
        # Оптимизируем temperature для минимизации NLL (Negative Log Likelihood)
        def nll(temperature):
            scaled_logits = logits / temperature
            scaled_probs = 1.0 / (1.0 + np.exp(-scaled_logits))
            
            # NLL = -sum(y * log(p) + (1-y) * log(1-p))
            nll_value = -np.sum(
                y_true * np.log(scaled_probs + 1e-7) +
                (1 - y_true) * np.log(1 - scaled_probs + 1e-7)
            )
            return nll_value
        
        # Ищем оптимальный temperature в диапазоне [0.1, 10.0]
        result = minimize_scalar(nll, bounds=(0.1, 10.0), method='bounded')
        
        if result.success:
            self.temperature = float(result.x)
            self.is_fitted = True
            logger.info(f"Temperature Scaling обучен: temperature={self.temperature:.4f}")
        else:
            logger.warning("Не удалось найти оптимальный temperature, используем 1.0")
            self.temperature = 1.0
            self.is_fitted = False
        
        return self.temperature
    
    def calibrate(self, confidence: float) -> float:
        """
        Калибрует одно confidence значение
        
        Args:
            confidence: Исходное confidence (0.0-1.0)
        
        Returns:
            Калиброванное confidence (0.0-1.0)
        """
        if not self.is_fitted or self.temperature == 1.0:
            return confidence
        
        # Защита от крайних значений
        confidence = max(1e-7, min(1.0 - 1e-7, confidence))
        
        # Конвертируем в logit
        logit = np.log(confidence / (1 - confidence))
        
        # Применяем temperature scaling
        scaled_logit = logit / self.temperature
        
        # Конвертируем обратно в probability
        calibrated = 1.0 / (1.0 + np.exp(-scaled_logit))
        
        return float(np.clip(calibrated, 0.0, 1.0))
    
    def calibrate_batch(self, confidences: List[float]) -> List[float]:
        """
        Калибрует batch confidence значений
        
        Args:
            confidences: Список confidence значений
        
        Returns:
            Список калиброванных confidence значений
        """
        return [self.calibrate(c) for c in confidences]
    
    def save(self, path: Optional[str] = None):
        """Сохраняет калибратор"""
        if path is None:
            path = MODEL_DIR / "confidence_calibrator.pkl"
        
        os.makedirs(os.path.dirname(path), exist_ok=True)
        
        with open(path, 'wb') as f:
            pickle.dump({
                'temperature': self.temperature,
                'is_fitted': self.is_fitted
            }, f)
        
        logger.info(f"Калибратор сохранен: {path}")
    
    @classmethod
    def load(cls, path: Optional[str] = None) -> 'TemperatureScaler':
        """Загружает калибратор"""
        if path is None:
            path = MODEL_DIR / "confidence_calibrator.pkl"
        
        if not os.path.exists(path):
            logger.warning(f"Калибратор не найден: {path}, создаем новый")
            return cls()
        
        try:
            with open(path, 'rb') as f:
                data = pickle.load(f)
            
            scaler = cls(temperature=data['temperature'])
            scaler.is_fitted = data.get('is_fitted', False)
            logger.info(f"Калибратор загружен: temperature={scaler.temperature:.4f}")
            return scaler
        except Exception as e:
            logger.error(f"Ошибка загрузки калибратора: {e}")
            return cls()


def load_calibration_data(limit: int = 500) -> Tuple[List[float], List[int]]:
    """
    Загружает данные для калибровки из базы данных
    
    Args:
        limit: Максимальное количество примеров
    
    Returns:
        (confidences, labels) tuple
    """
    conn = get_conn()
    cur = conn.cursor()
    
    if DB_TYPE == 'postgresql':
        cur.execute("""
            SELECT label, probability, authenticity
            FROM checks
            WHERE label IS NOT NULL
            AND probability IS NOT NULL
            AND authenticity IS NOT NULL
            ORDER BY id DESC
            LIMIT %s
        """, (limit,))
    else:
        cur.execute("""
            SELECT label, probability, authenticity
            FROM checks
            WHERE label IS NOT NULL
            AND probability IS NOT NULL
            AND authenticity IS NOT NULL
            ORDER BY id DESC
            LIMIT ?
        """, (limit,))
    
    rows = cur.fetchall()
    conn.close()
    
    confidences = []
    labels = []
    
    for row in rows:
        if DB_TYPE == 'postgresql':
            if hasattr(row, 'keys'):
                label = row['label']
                probability = row['probability']
            else:
                label = row[0]
                probability = row[1]
        else:
            if hasattr(row, 'keys'):
                label = row['label']
                probability = row['probability']
            else:
                label = row[0]
                probability = row[1]
        
        # Используем probability как confidence
        if probability is not None:
            try:
                prob = float(probability)
                if 0.0 <= prob <= 1.0:
                    confidences.append(prob)
                    labels.append(int(label) if label is not None else 0)
            except (ValueError, TypeError):
                continue
    
    logger.info(f"Загружено {len(confidences)} примеров для калибровки")
    return confidences, labels


def train_calibrator(calibration_data_limit: int = 500) -> TemperatureScaler:
    """
    Обучает калибратор на данных из базы
    
    Args:
        calibration_data_limit: Максимальное количество примеров для калибровки
    
    Returns:
        Обученный TemperatureScaler
    """
    logger.info("Загрузка данных для калибровки...")
    confidences, labels = load_calibration_data(limit=calibration_data_limit)
    
    if len(confidences) < 10:
        logger.warning("Недостаточно данных для калибровки, возвращаем калибратор с temperature=1.0")
        return TemperatureScaler(temperature=1.0)
    
    scaler = TemperatureScaler()
    scaler.fit(confidences, labels)
    scaler.save()
    
    return scaler


# Глобальный экземпляр калибратора (lazy loading)
_calibrator: Optional[TemperatureScaler] = None


def get_calibrator() -> TemperatureScaler:
    """Получает глобальный экземпляр калибратора (lazy loading)"""
    global _calibrator
    
    if _calibrator is None:
        _calibrator = TemperatureScaler.load()
    
    return _calibrator


def calibrate_confidence(confidence: float) -> float:
    """
    Калибрует confidence значение используя глобальный калибратор
    
    Args:
        confidence: Исходное confidence (0.0-1.0)
    
    Returns:
        Калиброванное confidence (0.0-1.0)
    """
    calibrator = get_calibrator()
    return calibrator.calibrate(confidence)
