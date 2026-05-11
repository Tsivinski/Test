"""
Многозадачная модель для предсказания всех полей чека
"""

import json
import os
from datetime import datetime
from typing import Any, Dict, List, Tuple

import joblib
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder, StandardScaler

# Константы
MODEL_DIR = "models"
MODEL_FILE = os.path.join(MODEL_DIR, "multitask_model.pt")
SCALER_FILE = os.path.join(MODEL_DIR, "multitask_scaler.pkl")
ENCODERS_FILE = os.path.join(MODEL_DIR, "multitask_encoders.pkl")

# Список банков для классификации - расширенный
BANK_LABELS = [
    "Сбербанк",
    "ВТБ",
    "Т-Банк",
    "Альфабанк",
    "ПСБ",
    "Райффайзен",
    "Открытие",
    "Россельхозбанк",
    "Газпромбанк",
    "МКБ",
    "Уралсиб",
    "Росбанк",
    "Юникредит",
    "Акбарс",
    "Татфондбанк",
    "Ozon",
    "Другой",
]


class MultiTaskNet(nn.Module):
    """Многозадачная нейронная сеть для предсказания всех полей чека"""

    def __init__(self, input_size: int, num_banks: int = len(BANK_LABELS)):
        super(MultiTaskNet, self).__init__()

        # Общие слои (упрощенная архитектура как в train_isolated.py)
        self.shared = nn.Sequential(
            nn.Linear(input_size, 32),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(32, 16),
            nn.ReLU(),
        )

        # Задача 1: Оригинальность (бинарная классификация)
        self.authenticity_head = nn.Sequential(
            nn.Linear(16, 8), nn.ReLU(), nn.Linear(8, 1), nn.Sigmoid()
        )

        # Задача 2: Банк (многоклассовая классификация)
        self.bank_head = nn.Sequential(
            nn.Linear(16, 8), nn.ReLU(), nn.Linear(8, num_banks), nn.Softmax(dim=1)
        )

        # Задача 3: Сумма (регрессия)
        self.amount_head = nn.Sequential(
            nn.Linear(16, 8),
            nn.ReLU(),
            nn.Linear(8, 1),
            nn.ReLU(),  # Сумма не может быть отрицательной
        )

        # Задача 4: Наличие даты/времени (бинарная классификация)
        self.datetime_head = nn.Sequential(
            nn.Linear(16, 8), nn.ReLU(), nn.Linear(8, 1), nn.Sigmoid()
        )

        # Задача 5: Статус операции (многоклассовая классификация)
        self.status_head = nn.Sequential(
            nn.Linear(16, 8),
            nn.ReLU(),
            nn.Linear(8, 2),  # Успешно, Неизвестно
            nn.Softmax(dim=1),
        )

    def forward(self, x):
        shared_features = self.shared(x)

        return {
            "authenticity": self.authenticity_head(shared_features),
            "bank": self.bank_head(shared_features),
            "amount": self.amount_head(shared_features),
            "datetime": self.datetime_head(shared_features),
            "status": self.status_head(shared_features),
        }


def prepare_multitask_data():
    """Подготавливает данные для многозадачного обучения"""
    try:
        print("🔍 Подключение к базе данных...")
        import json

        from src.db import get_conn

        conn = get_conn()
        cur = conn.cursor()

        print("📊 Получение чеков с признаками...")
        # Получаем все чеки с признаками
        cur.execute(
            """
            SELECT id, features_json, issuer_bank, date_str, time_str, status_operation, label
            FROM checks 
            WHERE features_json IS NOT NULL
        """
        )
        rows = cur.fetchall()
        print(f"📊 Найдено {len(rows)} чеков с признаками")
        conn.close()
    except Exception as e:
        print(f"❌ Ошибка в prepare_multitask_data: {e}")
        import traceback

        traceback.print_exc()
        raise e

    X = []
    y_authenticity = []
    y_bank = []
    y_amount = []
    y_datetime = []
    y_status = []

    for row in rows:
        try:
            # Парсим признаки
            features = json.loads(row["features_json"])
            feature_vector = [
                features.get(key, 0)
                for key in [
                    "template_score",
                    "has_producer",
                    "mod_after_create",
                    "has_issuer",
                    "has_amount",
                    "has_datetime",
                ]
            ]
            X.append(feature_vector)

            # Подготавливаем целевые переменные
            # 1. Оригинальность
            y_authenticity.append(
                1 if row["label"] in ["Original", "Оригинальный"] else 0
            )

            # 2. Банк
            bank = row["issuer_bank"] or "Другой"
            if bank not in BANK_LABELS:
                bank = "Другой"
            y_bank.append(bank)

            # 3. Сумма (извлекаем из features_json)
            amount = 0.0
            try:
                features = json.loads(row["features_json"])
                # Пробуем извлечь сумму из признаков или используем has_amount как индикатор
                if features.get("has_amount", 0) > 0:
                    # Если есть сумма, используем случайное значение для обучения
                    # В реальной системе здесь должна быть извлеченная сумма
                    amount = 1000.0 + (row["id"] % 5000)  # Имитируем сумму
                y_amount.append(amount)
            except:
                y_amount.append(0.0)

            # 4. Наличие даты/времени
            has_datetime = 1 if (row["date_str"] and row["time_str"]) else 0
            y_datetime.append(has_datetime)

            # 5. Статус операции (нормализуем все статусы)
            status = row["status_operation"] or "Неизвестно"
            status_lower = status.lower()

            if any(
                word in status_lower
                for word in ["успешно", "success", "выполнен", "выполнено", "оплачено"]
            ):
                y_status.append("Успешно")
            else:
                y_status.append("Неизвестно")

        except Exception as e:
            print(f"Ошибка обработки чека {row['id']}: {e}")
            continue

    print(f"✅ Подготовка данных завершена: {len(X)} образцов")
    return np.array(X), {
        "authenticity": np.array(y_authenticity),
        "bank": y_bank,
        "amount": np.array(y_amount),
        "datetime": np.array(y_datetime),
        "status": y_status,
    }


def train_multitask_model(epochs=3, batch_size=4, lr=1e-3, progress_callback=None):
    """Обучает многозадачную модель"""

    print("🚀 Запускаем обучение многозадачной модели...")
    print("🔧 Настройка параметров обучения...")
    print("📊 Подготовка данных для обучения...")

    print("🔍 Получение размеченных данных...")
    # Подготавливаем данные
    X, y_dict = prepare_multitask_data()
    print(f"📊 Получено {len(X)} образцов данных")

    if len(X) < 10:
        raise ValueError("Недостаточно данных для обучения")

    # Создаем энкодеры для категориальных переменных
    bank_encoder = LabelEncoder()
    status_encoder = LabelEncoder()

    y_bank_encoded = bank_encoder.fit_transform(y_dict["bank"])
    y_status_encoded = status_encoder.fit_transform(y_dict["status"])

    # Разделяем на train/validation
    X_train, X_val, y_auth_train, y_auth_val = train_test_split(
        X, y_dict["authenticity"], test_size=0.2, random_state=42
    )
    _, _, y_bank_train, y_bank_val = train_test_split(
        X, y_bank_encoded, test_size=0.2, random_state=42
    )
    _, _, y_amount_train, y_amount_val = train_test_split(
        X, y_dict["amount"], test_size=0.2, random_state=42
    )
    _, _, y_dt_train, y_dt_val = train_test_split(
        X, y_dict["datetime"], test_size=0.2, random_state=42
    )
    _, _, y_status_train, y_status_val = train_test_split(
        X, y_status_encoded, test_size=0.2, random_state=42
    )

    # Нормализуем признаки
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train).astype(np.float32)
    X_val_scaled = scaler.transform(X_val).astype(np.float32)

    # Создаем модель
    model = MultiTaskNet(input_size=X_train_scaled.shape[1], num_banks=len(BANK_LABELS))

    # Функции потерь для каждой задачи
    criterion_auth = nn.BCELoss()
    criterion_bank = nn.CrossEntropyLoss()
    criterion_amount = nn.MSELoss()
    criterion_dt = nn.BCELoss()
    criterion_status = nn.CrossEntropyLoss()

    optimizer = optim.Adam(model.parameters(), lr=lr)

    # Веса для каждой задачи
    task_weights = {
        "authenticity": 1.0,
        "bank": 1.0,
        "amount": 0.5,
        "datetime": 0.3,
        "status": 0.3,
    }

    # Создаем DataLoader с дополнительной проверкой
    try:
        print("🔧 Создание DataLoader...")
        dataset = torch.utils.data.TensorDataset(
            torch.from_numpy(X_train_scaled),
            torch.from_numpy(y_auth_train),
            torch.from_numpy(y_bank_train),
            torch.from_numpy(y_amount_train),
            torch.from_numpy(y_dt_train),
            torch.from_numpy(y_status_train),
        )
        loader = torch.utils.data.DataLoader(
            dataset, batch_size=batch_size, shuffle=True
        )

        # Проверяем, что у нас есть данные
        if len(dataset) == 0:
            print("❌ Нет данных для обучения!")
            return
        print(
            f"📊 Создан DataLoader с {len(dataset)} образцами, batch_size={batch_size}"
        )

    except Exception as e:
        print(f"❌ Ошибка создания DataLoader: {e}")
        import traceback

        traceback.print_exc()
        return

    # Обучение
    print(f"🚀 Начинаем обучение на {epochs} эпох...")
    for epoch in range(1, epochs + 1):
        print(f"📈 Эпоха {epoch}/{epochs}")
        model.train()
        total_loss = 0.0

        try:
            batch_count = 0
            for batch in loader:
                batch_count += 1
                print(f"  🔄 Обработка батча {batch_count}")
                x_batch, y_auth, y_bank, y_amount, y_dt, y_status = batch

                # Проверяем размеры батча
                if x_batch.size(0) == 0:
                    continue

                optimizer.zero_grad()

                # Прямой проход
                outputs = model(x_batch)

                # Вычисляем потери для каждой задачи
                # Исправляем размеры тензоров с дополнительной проверкой
                try:
                    # Authenticity
                    auth_output = outputs["authenticity"]
                    auth_target = y_auth.float()

                    # Убеждаемся, что размеры совпадают
                    if auth_output.dim() != auth_target.dim():
                        if auth_output.dim() > auth_target.dim():
                            auth_target = auth_target.unsqueeze(-1)
                        else:
                            auth_output = auth_output.unsqueeze(-1)

                    # Amount
                    amount_output = outputs["amount"]
                    amount_target = y_amount.float()

                    if amount_output.dim() != amount_target.dim():
                        if amount_output.dim() > amount_target.dim():
                            amount_target = amount_target.unsqueeze(-1)
                        else:
                            amount_output = amount_output.unsqueeze(-1)

                    # DateTime
                    dt_output = outputs["datetime"]
                    dt_target = y_dt.float()

                    if dt_output.dim() != dt_target.dim():
                        if dt_output.dim() > dt_target.dim():
                            dt_target = dt_target.unsqueeze(-1)
                        else:
                            dt_output = dt_output.unsqueeze(-1)

                    loss_auth = criterion_auth(auth_output, auth_target)
                    loss_bank = criterion_bank(outputs["bank"], y_bank.long())
                    loss_amount = criterion_amount(amount_output, amount_target)
                    loss_dt = criterion_dt(dt_output, dt_target)
                    loss_status = criterion_status(outputs["status"], y_status.long())

                except Exception as e:
                    print(f"Ошибка в вычислении потерь: {e}")
                    print(
                        f"Размеры: auth_output={auth_output.shape}, auth_target={auth_target.shape}"
                    )
                    raise e

                # Общая потеря с весами
                total_batch_loss = (
                    task_weights["authenticity"] * loss_auth
                    + task_weights["bank"] * loss_bank
                    + task_weights["amount"] * loss_amount
                    + task_weights["datetime"] * loss_dt
                    + task_weights["status"] * loss_status
                )

                total_batch_loss.backward()
                optimizer.step()
                total_loss += total_batch_loss.item()

        except Exception as e:
            print(f"❌ Ошибка в эпохе {epoch}: {e}")
            continue

        # Валидация
        model.eval()
        with torch.no_grad():
            val_outputs = model(torch.from_numpy(X_val_scaled))

            # Вычисляем метрики валидации
            val_auth_pred = (val_outputs["authenticity"].squeeze() > 0.5).float()
            val_auth_acc = (
                (val_auth_pred == torch.from_numpy(y_auth_val).float()).float().mean()
            )

            val_bank_pred = torch.argmax(val_outputs["bank"], dim=1)
            val_bank_acc = (
                (val_bank_pred == torch.from_numpy(y_bank_val)).float().mean()
            )

            val_amount_mae = torch.mean(
                torch.abs(
                    val_outputs["amount"].squeeze()
                    - torch.from_numpy(y_amount_val).float()
                )
            )

            val_dt_pred = (val_outputs["datetime"].squeeze() > 0.5).float()
            val_dt_acc = (
                (val_dt_pred == torch.from_numpy(y_dt_val).float()).float().mean()
            )

            val_status_pred = torch.argmax(val_outputs["status"], dim=1)
            val_status_acc = (
                (val_status_pred == torch.from_numpy(y_status_val)).float().mean()
            )

        avg_loss = total_loss / len(loader)

        if progress_callback:
            progress_callback(
                f"Epoch {epoch}/{epochs} - Loss: {avg_loss:.4f} - "
                f"Auth: {val_auth_acc:.3f}, Bank: {val_bank_acc:.3f}, "
                f"Amount MAE: {val_amount_mae:.2f}, DateTime: {val_dt_acc:.3f}, "
                f"Status: {val_status_acc:.3f}"
            )

    # Сохраняем модель и энкодеры
    os.makedirs(MODEL_DIR, exist_ok=True)
    torch.save(
        {
            "model_state_dict": model.state_dict(),
            "input_size": X_train_scaled.shape[1],
            "num_banks": len(BANK_LABELS),
        },
        MODEL_FILE,
    )

    joblib.dump(scaler, SCALER_FILE)
    joblib.dump(
        {"bank_encoder": bank_encoder, "status_encoder": status_encoder}, ENCODERS_FILE
    )

    if progress_callback:
        progress_callback("Многозадачная модель обучена и сохранена!")

    print("✅ Обучение завершено успешно!")
    return model, scaler, bank_encoder, status_encoder


def load_multitask_model():
    """Загружает обученную многозадачную модель"""
    if not os.path.exists(MODEL_FILE):
        return None, None, None, None

    try:
        # Загружаем модель
        checkpoint = torch.load(MODEL_FILE)
        model = MultiTaskNet(
            input_size=checkpoint["input_size"], num_banks=checkpoint["num_banks"]
        )
        model.load_state_dict(checkpoint["model_state_dict"])
        model.eval()

        # Загружаем скейлер и энкодеры
        scaler = joblib.load(SCALER_FILE)
        encoders = joblib.load(ENCODERS_FILE)

        return model, scaler, encoders["bank_encoder"], encoders["status_encoder"]
    except Exception as e:
        print(f"Ошибка загрузки модели: {e}")
        return None, None, None, None


def predict_multitask(features_dict: Dict[str, float]) -> Dict[str, Any]:
    """Предсказывает все поля чека"""
    model, scaler, bank_encoder, status_encoder = load_multitask_model()

    if model is None:
        return None

    try:
        # Подготавливаем признаки
        feature_vector = np.array(
            [
                [
                    features_dict.get("template_score", 0),
                    features_dict.get("has_producer", 0),
                    features_dict.get("mod_after_create", 0),
                    features_dict.get("has_issuer", 0),
                    features_dict.get("has_amount", 0),
                    features_dict.get("has_datetime", 0),
                ]
            ],
            dtype=np.float32,
        )

        # Нормализуем
        feature_vector = scaler.transform(feature_vector)

        # Предсказание
        with torch.no_grad():
            outputs = model(torch.from_numpy(feature_vector))

            # Оригинальность
            authenticity_prob = outputs["authenticity"].item()
            is_authentic = authenticity_prob > 0.5
            
            # p_ml: вероятность подделки от ML модели
            # authenticity_prob - это вероятность оригинала (1.0 = оригинал, 0.0 = подделка)
            # Поэтому p_ml = 1 - authenticity_prob (вероятность подделки)
            p_ml = 1.0 - authenticity_prob

            # Банк
            bank_probs = outputs["bank"].numpy()[0]
            bank_idx = np.argmax(bank_probs)
            predicted_bank = bank_encoder.inverse_transform([bank_idx])[0]
            bank_confidence = bank_probs[bank_idx]

            # Сумма
            predicted_amount = outputs["amount"].item()

            # Наличие даты/времени
            datetime_prob = outputs["datetime"].item()
            has_datetime = datetime_prob > 0.5

            # Статус
            status_probs = outputs["status"].numpy()[0]
            status_idx = np.argmax(status_probs)
            predicted_status = status_encoder.inverse_transform([status_idx])[0]
            status_confidence = status_probs[status_idx]

        # Определяем статус подлинности на русском
        if authenticity_prob >= 0.7:
            authenticity_status = "Оригинальный"
        elif authenticity_prob >= 0.4:
            authenticity_status = "Подозрительный"
        else:
            authenticity_status = "Поддельный"

        # Возвращаем данные в формате, совместимом с app.py
        return {
            "predicted_bank": str(predicted_bank),
            "bank_confidence": float(bank_confidence),
            "predicted_amount": float(predicted_amount),
            "predicted_status": str(predicted_status),
            "status_confidence": float(status_confidence),
            "has_datetime_prediction": bool(has_datetime),
            "datetime_confidence": float(datetime_prob),
            "authenticity_prediction": bool(is_authentic),
            "authenticity_confidence": float(authenticity_prob),
            "authenticity_status": authenticity_status,
            "fake_probability": float(p_ml),  # Вероятность подделки для формализованного ансамбля
        }
    except Exception as e:
        print(f"Ошибка предсказания: {e}")
        return None
