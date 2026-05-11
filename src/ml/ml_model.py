# ml_model.py
import hashlib
import logging
import os
from datetime import datetime
from typing import Callable, Optional, Tuple

import joblib
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.preprocessing import StandardScaler

from src.config import MIN_EXAMPLES_TO_TRAIN, MODEL_DIR, MODEL_FILE, SCALER_FILE
from src.db import save_model_version

# Setup logging
logger = logging.getLogger(__name__)

os.makedirs(MODEL_DIR, exist_ok=True)

FEATURE_KEYS = [
    "template_score",
    "has_producer",
    "mod_after_create",
    "has_issuer",
    "has_amount",
    "has_datetime",
]


def get_feature_keys_hash():
    return hashlib.md5(str(FEATURE_KEYS).encode()).hexdigest()[:8]


def build_feature_vector(features_dict):
    return np.array([features_dict.get(k, 0.0) for k in FEATURE_KEYS], dtype=np.float32)


class Net(nn.Module):
    def __init__(self, input_size):
        super(Net, self).__init__()
        self.net = nn.Sequential(
            nn.Linear(input_size, 64),
            nn.ReLU(),
            nn.Linear(64, 32),
            nn.ReLU(),
            nn.Linear(32, 1),
        )

    def forward(self, x):
        return self.net(x).squeeze(1)


def save_scaler(scaler):
    joblib.dump(scaler, SCALER_FILE)


def load_scaler():
    if os.path.exists(SCALER_FILE):
        return joblib.load(SCALER_FILE)
    return None


def save_model_state(model):
    torch.save(
        {
            "model_state_dict": model.state_dict(),
            "input_size": model.net[0].in_features,
        },
        MODEL_FILE,
    )


def load_model_state():
    """Загружает модель с улучшенной обработкой ошибок"""
    if not os.path.exists(MODEL_FILE):
        logger.warning(f"Model file not found: {MODEL_FILE}")
        return None
    
    try:
        checkpoint = torch.load(MODEL_FILE, map_location="cpu")
        input_size = checkpoint.get("input_size", len(FEATURE_KEYS))
        model = Net(input_size)
        model.load_state_dict(checkpoint["model_state_dict"])
        model.eval()
        logger.info(f"Model loaded successfully from {MODEL_FILE}")
        return model
    except Exception as e:
        logger.error(f"Error loading model: {e}")
        return None


_CACHED_MODEL: Optional[Net] = None
_CACHED_SCALER: Optional[StandardScaler] = None


def train_model(
    X_features_list,
    y_list,
    epochs=200,
    batch_size=16,
    lr=1e-3,
    progress_callback: Optional[Callable[[str], None]] = None,
    val_split: float = 0.2,
) -> Tuple[Net, StandardScaler]:
    Xv = np.vstack([build_feature_vector(x) for x in X_features_list])
    yv = np.array(y_list, dtype=np.float32)

    if len(yv) < MIN_EXAMPLES_TO_TRAIN:
        raise ValueError(
            f"Недостаточно примеров для обучения: нужно минимум {MIN_EXAMPLES_TO_TRAIN}"
        )

    # train/val split
    n = len(yv)
    idx = np.arange(n)
    rng = np.random.default_rng(42)
    rng.shuffle(idx)
    n_val = max(1, int(n * val_split))
    val_idx = idx[:n_val]
    train_idx = idx[n_val:]
    X_train, y_train = Xv[train_idx], yv[train_idx]
    X_val, y_val = Xv[val_idx], yv[val_idx]

    scaler = StandardScaler()
    Xs = scaler.fit_transform(X_train).astype(np.float32)
    Xs_val = scaler.transform(X_val).astype(np.float32)
    save_scaler(scaler)

    input_size = Xs.shape[1]
    model = Net(input_size)
    criterion = nn.BCEWithLogitsLoss()
    optimizer = optim.Adam(model.parameters(), lr=lr)

    dataset = torch.utils.data.TensorDataset(
        torch.from_numpy(Xs), torch.from_numpy(y_train)
    )
    loader = torch.utils.data.DataLoader(dataset, batch_size=batch_size, shuffle=True)

    for epoch in range(1, epochs + 1):
        model.train()
        epoch_loss = 0.0
        for xb, yb in loader:
            optimizer.zero_grad()
            logits = model(xb)
            loss = criterion(logits, yb)
            loss.backward()
            optimizer.step()
            epoch_loss += loss.item() * xb.size(0)
        epoch_loss /= len(dataset)
        # validation metrics
        model.eval()
        with torch.no_grad():
            val_logits = model(torch.from_numpy(Xs_val))
            val_probs = torch.sigmoid(val_logits).numpy()
            y_val_bin = (y_val > 0.5).astype(np.int32)
            try:
                auc = roc_auc_score(y_val_bin, val_probs)
            except Exception:
                auc = float("nan")
            y_val_pred = (val_probs >= 0.5).astype(np.int32)
            f1 = f1_score(y_val_bin, y_val_pred, zero_division=0)
            acc = accuracy_score(y_val_bin, y_val_pred)
        msg = f"Epoch {epoch}/{epochs} loss={epoch_loss:.4f} val_auc={auc:.4f} val_f1={f1:.4f} val_acc={acc:.4f}"
        if progress_callback:
            try:
                progress_callback(msg)
            except Exception:
                pass
        elif epoch % 20 == 0 or epoch == 1 or epoch == epochs:
            print(msg)

    save_model_state(model)
    # save model version
    version = f"v{datetime.now().strftime('%Y.%m.%d_%H:%M')}"
    save_model_version(version, get_feature_keys_hash())
    print("Training finished. Model saved.")
    return model, scaler


def load_model():
    global _CACHED_MODEL, _CACHED_SCALER
    if _CACHED_MODEL is None:
        _CACHED_MODEL = load_model_state()
    if _CACHED_SCALER is None:
        _CACHED_SCALER = load_scaler()
    if _CACHED_MODEL is None or _CACHED_SCALER is None:
        return None, None
    return _CACHED_MODEL, _CACHED_SCALER


def predict_from_features_dict(features_dict):
    model, scaler = load_model()
    if model is None or scaler is None:
        logger.warning("Model or scaler not available for prediction")
        return None, None
    
    try:
        xv = build_feature_vector(features_dict).reshape(1, -1)
        xs = scaler.transform(xv).astype(np.float32)
        with torch.no_grad():
            logits = model(torch.from_numpy(xs))
            prob = torch.sigmoid(logits).item()
            pred = 1 if prob >= 0.5 else 0
        return int(pred), float(prob)
    except Exception as e:
        logger.error(f"Prediction error: {e}")
        return None, None


def get_model_version():
    """Возвращает версию модели аутентичности"""
    try:
        if os.path.exists(MODEL_FILE):
            # Получаем версию из базы данных
            from src.db import get_conn

            conn = get_conn()
            cur = conn.cursor()
            cur.execute(
                "SELECT version FROM model_versions WHERE is_active = 1 ORDER BY created_at DESC LIMIT 1"
            )
            result = cur.fetchone()
            conn.close()

            if result:
                return result[0]
            else:
                # Если версии нет в БД, возвращаем базовую версию
                return "auth_v1"
        else:
            return None
    except Exception as e:
        print(f"Ошибка получения версии модели: {e}")
        return None
