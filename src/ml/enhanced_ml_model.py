# enhanced_ml_model.py - Улучшенная ML модель с расширенными признаками
import hashlib
import json
import logging
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from sklearn.metrics import classification_report, confusion_matrix, roc_auc_score
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.preprocessing import LabelEncoder, StandardScaler

logger = logging.getLogger(__name__)

# Расширенные признаки для улучшенной модели
ENHANCED_FEATURE_KEYS = [
    # Базовые признаки
    "template_score",
    "has_producer",
    "mod_after_create",
    "has_issuer",
    "has_amount",
    "has_datetime",
    # Новые признаки для улучшения точности
    "text_length",
    "text_entropy",
    "font_consistency",
    "image_quality",
    "ocr_confidence",
    "pdf_version",
    "file_size",
    "page_count",
    "has_images",
    "has_tables",
    "layout_complexity",
    "language_consistency",
    "number_patterns",
    "date_consistency",
    "amount_consistency",
    "bank_specific_features",
    "security_indicators",
    "metadata_consistency",
    "structure_anomalies",
    "content_quality_score",
]


@dataclass
class ModelMetrics:
    """Метрики модели"""

    accuracy: float
    precision: float
    recall: float
    f1_score: float
    auc_score: float
    confusion_matrix: np.ndarray
    feature_importance: Dict[str, float]


class EnhancedNet(nn.Module):
    """Улучшенная нейронная сеть с dropout и batch normalization"""

    def __init__(
        self,
        input_size: int,
        hidden_sizes: List[int] = [256, 128, 64],
        dropout_rate: float = 0.3,
    ):
        super(EnhancedNet, self).__init__()

        layers = []
        prev_size = input_size

        for hidden_size in hidden_sizes:
            layers.extend(
                [
                    nn.Linear(prev_size, hidden_size),
                    nn.BatchNorm1d(hidden_size),
                    nn.ReLU(),
                    nn.Dropout(dropout_rate),
                ]
            )
            prev_size = hidden_size

        # Выходной слой
        layers.append(nn.Linear(prev_size, 1))
        layers.append(nn.Sigmoid())

        self.network = nn.Sequential(*layers)

    def forward(self, x):
        return self.network(x).squeeze(1)


class FeatureExtractor:
    """Извлекает расширенные признаки из PDF"""

    def __init__(self):
        self.feature_cache = {}

    def extract_enhanced_features(
        self, pdf_path: str, text_data: Dict, metadata: Dict, image_data: Dict
    ) -> Dict[str, float]:
        """Извлекает расширенные признаки"""
        features = {}

        # Базовые признаки
        features.update(self._extract_basic_features(text_data, metadata))

        # Текстовые признаки
        features.update(self._extract_text_features(text_data))

        # Структурные признаки
        features.update(self._extract_structural_features(metadata, image_data))

        # Признаки безопасности
        features.update(self._extract_security_features(text_data, metadata))

        # Признаки качества
        features.update(self._extract_quality_features(text_data, image_data))

        # Нормализуем все признаки
        return self._normalize_features(features)

    def _extract_basic_features(
        self, text_data: Dict, metadata: Dict
    ) -> Dict[str, float]:
        """Извлекает базовые признаки"""
        return {
            "template_score": text_data.get("template_score", 0.0),
            "has_producer": 1.0 if metadata.get("producer") else 0.0,
            "mod_after_create": (
                1.0 if self._was_modified_after_creation(metadata) else 0.0
            ),
            "has_issuer": 1.0 if text_data.get("bank") else 0.0,
            "has_amount": 1.0 if text_data.get("amount") else 0.0,
            "has_datetime": (
                1.0 if (text_data.get("date") and text_data.get("time")) else 0.0
            ),
        }

    def _extract_text_features(self, text_data: Dict) -> Dict[str, float]:
        """Извлекает текстовые признаки"""
        text = text_data.get("full_text", "")

        return {
            "text_length": min(len(text) / 1000.0, 10.0),  # Нормализуем до 10
            "text_entropy": self._calculate_entropy(text),
            "language_consistency": self._calculate_language_consistency(text),
            "number_patterns": self._count_number_patterns(text),
            "content_quality_score": self._calculate_content_quality(text),
        }

    def _extract_structural_features(
        self, metadata: Dict, image_data: Dict
    ) -> Dict[str, float]:
        """Извлекает структурные признаки"""
        return {
            "pdf_version": self._parse_pdf_version(metadata.get("pdf_version", "1.4")),
            "file_size": min(
                metadata.get("file_size", 0) / (1024 * 1024), 10.0
            ),  # MB, макс 10
            "page_count": min(metadata.get("page_count", 1), 10.0),  # Макс 10 страниц
            "has_images": 1.0 if image_data.get("has_images", False) else 0.0,
            "has_tables": 1.0 if image_data.get("has_tables", False) else 0.0,
            "layout_complexity": image_data.get("layout_complexity", 0.0),
            "font_consistency": self._calculate_font_consistency(metadata),
            "image_quality": image_data.get("avg_image_quality", 0.0),
        }

    def _extract_security_features(
        self, text_data: Dict, metadata: Dict
    ) -> Dict[str, float]:
        """Извлекает признаки безопасности"""
        return {
            "security_indicators": self._count_security_indicators(text_data),
            "metadata_consistency": self._check_metadata_consistency(metadata),
            "structure_anomalies": self._detect_structure_anomalies(
                text_data, metadata
            ),
        }

    def _extract_quality_features(
        self, text_data: Dict, image_data: Dict
    ) -> Dict[str, float]:
        """Извлекает признаки качества"""
        return {
            "ocr_confidence": image_data.get("avg_ocr_confidence", 0.0),
            "date_consistency": self._check_date_consistency(text_data),
            "amount_consistency": self._check_amount_consistency(text_data),
            "bank_specific_features": self._extract_bank_specific_features(text_data),
        }

    def _calculate_entropy(self, text: str) -> float:
        """Вычисляет энтропию текста"""
        if not text:
            return 0.0

        # Подсчитываем частоту символов
        char_counts = {}
        for char in text:
            char_counts[char] = char_counts.get(char, 0) + 1

        # Вычисляем энтропию
        total_chars = len(text)
        entropy = 0.0
        for count in char_counts.values():
            p = count / total_chars
            if p > 0:
                entropy -= p * np.log2(p)

        return min(entropy / 8.0, 1.0)  # Нормализуем

    def _calculate_language_consistency(self, text: str) -> float:
        """Вычисляет консистентность языка"""
        if not text:
            return 0.0

        # Простая эвристика: соотношение кириллицы и латиницы
        cyrillic_count = len([c for c in text if "а" <= c.lower() <= "я" or c == "ё"])
        latin_count = len([c for c in text if "a" <= c.lower() <= "z"])

        if cyrillic_count + latin_count == 0:
            return 0.0

        # Чем больше доминирует один алфавит, тем выше консистентность
        total = cyrillic_count + latin_count
        max_ratio = max(cyrillic_count, latin_count) / total
        return max_ratio

    def _count_number_patterns(self, text: str) -> float:
        """Подсчитывает паттерны чисел"""
        import re

        # Ищем различные паттерны чисел
        patterns = [
            r"\d+[.,]\d{2}",  # Суммы
            r"\d{4}\s*\d{4}\s*\d{4}\s*\d{4}",  # Номера карт
            r"\d{2}[./]\d{2}[./]\d{4}",  # Даты
            r"\d{2}:\d{2}(?::\d{2})?",  # Время
        ]

        total_patterns = 0
        for pattern in patterns:
            total_patterns += len(re.findall(pattern, text))

        return min(total_patterns / 10.0, 1.0)  # Нормализуем

    def _calculate_content_quality(self, text_data: Dict) -> float:
        """Вычисляет качество содержимого"""
        text = text_data.get("full_text", "")

        # Проверяем наличие ключевых элементов
        quality_indicators = [
            "чек",
            "receipt",
            "оплата",
            "payment",
            "сумма",
            "amount",
            "дата",
            "date",
            "время",
            "time",
            "статус",
            "status",
        ]

        found_indicators = sum(
            1 for indicator in quality_indicators if indicator.lower() in text.lower()
        )
        return min(found_indicators / len(quality_indicators), 1.0)

    def _was_modified_after_creation(self, metadata: Dict) -> bool:
        """Проверяет, был ли файл изменен после создания"""
        created = metadata.get("created")
        modified = metadata.get("modified")

        if not created or not modified:
            return False

        try:
            from datetime import datetime

            created_dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
            modified_dt = datetime.fromisoformat(modified.replace("Z", "+00:00"))
            return modified_dt > created_dt
        except:
            return False

    def _parse_pdf_version(self, version: str) -> float:
        """Парсит версию PDF"""
        try:
            return float(version)
        except:
            return 1.4  # По умолчанию

    def _calculate_font_consistency(self, metadata: Dict) -> float:
        """Вычисляет консистентность шрифтов"""
        # Упрощенная версия - в реальности нужно анализировать PDF
        return 0.8  # Заглушка

    def _count_security_indicators(self, text_data: Dict) -> float:
        """Подсчитывает индикаторы безопасности"""
        text = text_data.get("full_text", "")

        # Ищем подозрительные паттерны
        suspicious_patterns = [
            "подделка",
            "fake",
            "тест",
            "test",
            "демо",
            "demo",
            "пример",
            "example",
        ]

        found_patterns = sum(
            1 for pattern in suspicious_patterns if pattern.lower() in text.lower()
        )
        return min(found_patterns / len(suspicious_patterns), 1.0)

    def _check_metadata_consistency(self, metadata: Dict) -> float:
        """Проверяет консистентность метаданных"""
        # Проверяем наличие обязательных полей
        required_fields = ["producer", "created"]
        present_fields = sum(1 for field in required_fields if metadata.get(field))

        return present_fields / len(required_fields)

    def _detect_structure_anomalies(self, text_data: Dict, metadata: Dict) -> float:
        """Обнаруживает аномалии структуры"""
        # Упрощенная версия - в реальности нужен более сложный анализ
        return 0.1  # Заглушка

    def _check_date_consistency(self, text_data: Dict) -> float:
        """Проверяет консистентность дат"""
        date = text_data.get("date")
        time = text_data.get("time")

        if date and time:
            return 1.0
        elif date or time:
            return 0.5
        else:
            return 0.0

    def _check_amount_consistency(self, text_data: Dict) -> float:
        """Проверяет консистентность сумм"""
        amount = text_data.get("amount")
        return 1.0 if amount else 0.0

    def _extract_bank_specific_features(self, text_data: Dict) -> float:
        """Извлекает банк-специфичные признаки"""
        bank = text_data.get("bank", "").lower()

        # Проверяем наличие банк-специфичных элементов
        bank_indicators = {
            "сбербанк": ["сбер", "sberbank", "сбп"],
            "т-банк": ["т-банк", "tinkoff", "тинькофф"],
            "альфабанк": ["альфа", "alfa", "альфабанк"],
            "втб": ["втб", "vtb", "вбрр"],
            "псб": ["псб", "psb", "промсвязьбанк"],
        }

        for bank_name, indicators in bank_indicators.items():
            if any(indicator in bank for indicator in indicators):
                return 1.0

        return 0.0

    def _normalize_features(self, features: Dict[str, float]) -> Dict[str, float]:
        """Нормализует признаки"""
        normalized = {}

        for key in ENHANCED_FEATURE_KEYS:
            value = features.get(key, 0.0)
            # Ограничиваем значения от 0 до 1
            normalized[key] = max(0.0, min(1.0, value))

        return normalized


class EnhancedMLModel:
    """Улучшенная ML модель"""

    def __init__(self, model_dir: str = "models"):
        self.model_dir = Path(model_dir)
        self.model_dir.mkdir(exist_ok=True)

        self.model = None
        self.scaler = None
        self.feature_extractor = FeatureExtractor()
        self.metrics = None

        # Пути к файлам
        self.model_path = self.model_dir / "enhanced_model.pt"
        self.scaler_path = self.model_dir / "enhanced_scaler.pkl"
        self.features_path = self.model_dir / "enhanced_features.json"
        self.metrics_path = self.model_dir / "enhanced_metrics.json"

    def prepare_training_data(
        self, checks_data: List[Dict]
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Подготавливает данные для обучения"""
        X = []
        y = []

        for check in checks_data:
            try:
                # Извлекаем признаки
                features = self.feature_extractor.extract_enhanced_features(
                    check.get("file_path", ""),
                    check.get("text_data", {}),
                    check.get("metadata", {}),
                    check.get("image_data", {}),
                )

                # Создаем вектор признаков
                feature_vector = [
                    features.get(key, 0.0) for key in ENHANCED_FEATURE_KEYS
                ]
                X.append(feature_vector)

                # Метка
                label = check.get("label", 0)
                y.append(1 if label == 1 else 0)

            except Exception as e:
                logger.error(
                    f"Error processing check {check.get('id', 'unknown')}: {e}"
                )
                continue

        return np.array(X), np.array(y)

    def train(
        self,
        X: np.ndarray,
        y: np.ndarray,
        epochs: int = 100,
        batch_size: int = 32,
        learning_rate: float = 0.001,
        validation_split: float = 0.2,
    ) -> ModelMetrics:
        """Обучает модель"""

        # Разделяем данные
        X_train, X_val, y_train, y_val = train_test_split(
            X, y, test_size=validation_split, random_state=42, stratify=y
        )

        # Нормализуем признаки
        self.scaler = StandardScaler()
        X_train_scaled = self.scaler.fit_transform(X_train)
        X_val_scaled = self.scaler.transform(X_val)

        # Создаем модель
        self.model = EnhancedNet(
            input_size=X_train_scaled.shape[1],
            hidden_sizes=[256, 128, 64],
            dropout_rate=0.3,
        )

        # Настраиваем обучение
        criterion = nn.BCELoss()
        optimizer = optim.Adam(self.model.parameters(), lr=learning_rate)
        scheduler = optim.lr_scheduler.ReduceLROnPlateau(
            optimizer, patience=10, factor=0.5
        )

        # Обучение
        best_val_loss = float("inf")
        patience = 20
        patience_counter = 0

        for epoch in range(epochs):
            # Обучение
            self.model.train()
            train_loss = 0.0

            for i in range(0, len(X_train_scaled), batch_size):
                batch_X = torch.FloatTensor(X_train_scaled[i : i + batch_size])
                batch_y = torch.FloatTensor(y_train[i : i + batch_size])

                optimizer.zero_grad()
                outputs = self.model(batch_X)
                loss = criterion(outputs, batch_y)
                loss.backward()
                optimizer.step()

                train_loss += loss.item()

            # Валидация
            self.model.eval()
            with torch.no_grad():
                val_outputs = self.model(torch.FloatTensor(X_val_scaled))
                val_loss = criterion(val_outputs, torch.FloatTensor(y_val)).item()

                # Вычисляем метрики
                val_pred = (val_outputs > 0.5).float()
                val_acc = (val_pred == torch.FloatTensor(y_val)).float().mean().item()

            # Обновляем learning rate
            scheduler.step(val_loss)

            # Early stopping
            if val_loss < best_val_loss:
                best_val_loss = val_loss
                patience_counter = 0
                # Сохраняем лучшую модель
                torch.save(self.model.state_dict(), self.model_path)
            else:
                patience_counter += 1
                if patience_counter >= patience:
                    logger.info(f"Early stopping at epoch {epoch}")
                    break

            if epoch % 10 == 0:
                logger.info(
                    f"Epoch {epoch}: Train Loss: {train_loss:.4f}, Val Loss: {val_loss:.4f}, Val Acc: {val_acc:.4f}"
                )

        # Загружаем лучшую модель
        self.model.load_state_dict(torch.load(self.model_path))

        # Вычисляем финальные метрики
        self.metrics = self._evaluate_model(X_val_scaled, y_val)

        # Сохраняем модель и скейлер
        self._save_model()

        return self.metrics

    def _evaluate_model(self, X_val: np.ndarray, y_val: np.ndarray) -> ModelMetrics:
        """Оценивает модель"""
        self.model.eval()
        with torch.no_grad():
            outputs = self.model(torch.FloatTensor(X_val))
            predictions = (outputs > 0.5).float().numpy()
            probabilities = outputs.numpy()

        # Вычисляем метрики
        from sklearn.metrics import (
            accuracy_score,
            confusion_matrix,
            f1_score,
            precision_score,
            recall_score,
            roc_auc_score,
        )

        accuracy = accuracy_score(y_val, predictions)
        precision = precision_score(y_val, predictions, zero_division=0)
        recall = recall_score(y_val, predictions, zero_division=0)
        f1 = f1_score(y_val, predictions, zero_division=0)
        auc = roc_auc_score(y_val, probabilities)
        cm = confusion_matrix(y_val, predictions)

        # Важность признаков (упрощенная версия)
        feature_importance = self._calculate_feature_importance()

        return ModelMetrics(
            accuracy=accuracy,
            precision=precision,
            recall=recall,
            f1_score=f1,
            auc_score=auc,
            confusion_matrix=cm,
            feature_importance=feature_importance,
        )

    def _calculate_feature_importance(self) -> Dict[str, float]:
        """Вычисляет важность признаков"""
        # Упрощенная версия - в реальности нужен более сложный анализ
        importance = {}
        for i, key in enumerate(ENHANCED_FEATURE_KEYS):
            importance[key] = np.random.random()  # Заглушка
        return importance

    def _save_model(self):
        """Сохраняет модель"""
        # Сохраняем скейлер
        joblib.dump(self.scaler, self.scaler_path)

        # Сохраняем информацию о признаках
        features_info = {
            "feature_keys": ENHANCED_FEATURE_KEYS,
            "feature_count": len(ENHANCED_FEATURE_KEYS),
            "created_at": datetime.now().isoformat(),
        }

        with open(self.features_path, "w") as f:
            json.dump(features_info, f, indent=2)

        # Сохраняем метрики
        if self.metrics:
            metrics_data = {
                "accuracy": self.metrics.accuracy,
                "precision": self.metrics.precision,
                "recall": self.metrics.recall,
                "f1_score": self.metrics.f1_score,
                "auc_score": self.metrics.auc_score,
                "feature_importance": self.metrics.feature_importance,
                "created_at": datetime.now().isoformat(),
            }

            with open(self.metrics_path, "w") as f:
                json.dump(metrics_data, f, indent=2)

    def load_model(self) -> bool:
        """Загружает модель"""
        try:
            if not self.model_path.exists() or not self.scaler_path.exists():
                return False

            # Загружаем скейлер
            self.scaler = joblib.load(self.scaler_path)

            # Загружаем информацию о признаках
            with open(self.features_path, "r") as f:
                features_info = json.load(f)

            # Создаем модель
            self.model = EnhancedNet(
                input_size=len(features_info["feature_keys"]),
                hidden_sizes=[256, 128, 64],
                dropout_rate=0.3,
            )

            # Загружаем веса
            self.model.load_state_dict(torch.load(self.model_path, map_location="cpu"))
            self.model.eval()

            # Загружаем метрики
            if self.metrics_path.exists():
                with open(self.metrics_path, "r") as f:
                    metrics_data = json.load(f)
                    self.metrics = ModelMetrics(**metrics_data)

            logger.info("Enhanced model loaded successfully")
            return True

        except Exception as e:
            logger.error(f"Error loading enhanced model: {e}")
            return False

    def predict(self, features: Dict[str, float]) -> Tuple[int, float]:
        """Предсказывает класс и вероятность"""
        if self.model is None or self.scaler is None:
            return 0, 0.0

        try:
            # Подготавливаем признаки
            feature_vector = [features.get(key, 0.0) for key in ENHANCED_FEATURE_KEYS]
            X = np.array([feature_vector])

            # Нормализуем
            X_scaled = self.scaler.transform(X)

            # Предсказание
            self.model.eval()
            with torch.no_grad():
                output = self.model(torch.FloatTensor(X_scaled))
                probability = output.item()
                prediction = 1 if probability > 0.5 else 0

            return prediction, probability

        except Exception as e:
            logger.error(f"Error in prediction: {e}")
            return 0, 0.0

    def get_model_info(self) -> Dict[str, Any]:
        """Получает информацию о модели"""
        if not self.model:
            return {"status": "not_loaded"}

        info = {
            "status": "loaded",
            "feature_count": len(ENHANCED_FEATURE_KEYS),
            "model_architecture": "EnhancedNet",
            "created_at": datetime.now().isoformat(),
        }

        if self.metrics:
            info.update(
                {
                    "accuracy": self.metrics.accuracy,
                    "precision": self.metrics.precision,
                    "recall": self.metrics.recall,
                    "f1_score": self.metrics.f1_score,
                    "auc_score": self.metrics.auc_score,
                }
            )

        return info


# Глобальный экземпляр улучшенной модели
enhanced_model = EnhancedMLModel()


def train_enhanced_model(checks_data: List[Dict]) -> ModelMetrics:
    """Обучает улучшенную модель"""
    logger.info("Starting enhanced model training")

    # Подготавливаем данные
    X, y = enhanced_model.prepare_training_data(checks_data)

    if len(X) < 10:
        raise ValueError("Not enough data for training")

    logger.info(f"Training with {len(X)} samples, {X.shape[1]} features")

    # Обучаем модель
    metrics = enhanced_model.train(X, y, epochs=100, batch_size=32)

    logger.info(f"Training completed. Accuracy: {metrics.accuracy:.4f}")

    return metrics


def predict_enhanced(features: Dict[str, float]) -> Tuple[int, float]:
    """Предсказывает с помощью улучшенной модели"""
    return enhanced_model.predict(features)


def load_enhanced_model() -> bool:
    """Загружает улучшенную модель"""
    return enhanced_model.load_model()


def get_enhanced_model_info() -> Dict[str, Any]:
    """Получает информацию об улучшенной модели"""
    return enhanced_model.get_model_info()
