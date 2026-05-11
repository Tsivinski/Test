"""
Скрипт обучения Vision AI модели (согласован с пайплайном проверки: 512×512, DPI из visual_config).
Данные: таблица checks или каталоги оригинал/фейк.
"""

from __future__ import annotations

import argparse
import logging
import math
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.cuda.amp import GradScaler, autocast
from sklearn.metrics import precision_recall_fscore_support
from sklearn.model_selection import train_test_split
from torch.utils.data import DataLoader, Dataset, WeightedRandomSampler
from tqdm import tqdm

from src.config import MODEL_DIR
from src.db import get_conn
from src.ml.vision.folder_dataset import load_folder_training_data
from src.ml.vision.image_preprocessor import get_augmentation_transforms, preprocess_pdf_page
from src.ml.vision.vision_model import HybridVisionModel, get_default_model_path
from src.verification.visual_config import get_visual_pdf_dpi

logger = logging.getLogger(__name__)

# Как в прод-инференсе visual_ml._build_input_tensor
ML_TARGET_SIZE: tuple[int, int] = (512, 512)


def _bce_logits_flat(logits: torch.Tensor, targets: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
    """Выравнивает формы для BCEWithLogitsLoss; без squeeze при batch_size=1."""
    return logits.reshape(-1), targets.reshape(-1).float()


def _get_logit_clip() -> float:
    """Ограничение логитов перед BCE (см. VISION_TRAIN_LOGIT_CLIP)."""
    return float(os.environ.get("VISION_TRAIN_LOGIT_CLIP", "20.0"))


def _auth_logits_for_bce(
    logits: torch.Tensor, targets: torch.Tensor, logit_clip: float
) -> tuple[torch.Tensor, torch.Tensor]:
    lg, lb = _bce_logits_flat(logits, targets)
    if logit_clip > 0:
        lg = lg.clamp(-logit_clip, logit_clip)
    return lg, lb


def _smooth_bce_targets(targets_01: torch.Tensor, smoothing: float) -> torch.Tensor:
    """Label smoothing: 0→ε, 1→1−ε (устойчивость к переобучению)."""
    if smoothing <= 0:
        return targets_01
    e = float(smoothing)
    return targets_01 * (1.0 - 2.0 * e) + e


def _pos_weight_authentic(train_idx: np.ndarray, labels: list[float], device: torch.device) -> torch.Tensor | None:
    """pos_weight для BCE: класс 1 = оригинал; n_fake/n_auth балансирует дисбаланс."""
    y = np.array([labels[int(i)] for i in train_idx])
    if not np.all(np.isin(y, [0.0, 1.0])):
        return None
    n_auth = max(1, int((y == 1.0).sum()))
    n_fake = max(1, int((y == 0.0).sum()))
    w = float(n_fake) / float(n_auth)
    return torch.tensor([w], device=device, dtype=torch.float32)


def _f1_fake_threshold(auth_prob: np.ndarray, y_label: np.ndarray, thr: float) -> float:
    """y_label: 0 фейк, 1 оригинал; auth_prob — sigmoid(logit)."""
    y_true = (y_label == 0.0).astype(np.int32)
    y_pred = (auth_prob < thr).astype(np.int32)
    _, _, f1, _ = precision_recall_fscore_support(y_true, y_pred, average="binary", zero_division=0)
    return float(f1)


def _best_threshold_fake_f1(auth_prob: np.ndarray, y_label: np.ndarray) -> tuple[float, float]:
    """Подбор порога по максимуму F1 для класса «фейк» на val."""
    best_t, best_f1 = 0.5, -1.0
    for thr in np.linspace(0.25, 0.75, 21):
        f1 = _f1_fake_threshold(auth_prob, y_label, float(thr))
        if f1 > best_f1:
            best_f1, best_t = f1, float(thr)
    return best_t, best_f1


def _set_backbone_eval_only(model: HybridVisionModel, backbone_frozen: bool) -> None:
    """При заморозке backbone — eval (BN), головы остаются в режиме обучения."""
    if backbone_frozen:
        model.cnn_backbone.eval()
        model.vit.eval()
        model.fusion.train()
        model.classifier.train()
        model.anomaly_head.train()
    else:
        model.train()


def _backbone_requires_grad(model: HybridVisionModel, requires: bool) -> None:
    for p in model.cnn_backbone.parameters():
        p.requires_grad = requires
    for p in model.vit.parameters():
        p.requires_grad = requires


def _train_env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, str(default)))
    except ValueError:
        return default


def _train_env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, str(default)))
    except ValueError:
        return default


def _env_use_pos_weight(use_balanced_sampler: bool) -> bool:
    """
    По умолчанию pos_weight не совмещаем с WeightedRandomSampler (избегаем двойного баланса).
    VISION_TRAIN_USE_POS_WEIGHT=1 — включить явно.
    """
    raw = os.environ.get("VISION_TRAIN_USE_POS_WEIGHT")
    if raw is None:
        return not use_balanced_sampler
    return raw.strip().lower() not in ("0", "false", "no", "")


def _build_adamw_param_groups(model: HybridVisionModel, lr: float, backbone_lr_mult: float) -> optim.AdamW:
    backbone = list(model.cnn_backbone.parameters()) + list(model.vit.parameters())
    b_ids = {id(p) for p in backbone}
    heads = [p for p in model.parameters() if id(p) not in b_ids]
    return optim.AdamW(
        [
            {"params": backbone, "lr": lr * backbone_lr_mult, "weight_decay": 1e-5},
            {"params": heads, "lr": lr, "weight_decay": 1e-5},
        ],
    )


def _cosine_lr_lambda(epochs: int, warmup_epochs: int, eta_min: float):
    """Множитель к базовому LR (LambdaLR): линейный warmup, затем cosine к eta_min."""

    def fn(epoch_idx: int) -> float:
        if warmup_epochs > 0 and epoch_idx < warmup_epochs:
            return float(epoch_idx + 1) / float(warmup_epochs)
        denom = max(1, epochs - warmup_epochs)
        t = float(epoch_idx - warmup_epochs) / float(denom)
        t = min(1.0, max(0.0, t))
        return eta_min + (1.0 - eta_min) * 0.5 * (1.0 + math.cos(math.pi * t))

    return fn


def _progress_ts() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _pick_train_device() -> str:
    """CUDA > MPS (Apple Silicon) > CPU. AMP включаем только для CUDA."""
    if torch.cuda.is_available():
        return "cuda"
    if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def _load_hardset_manifest(manifest_path: str) -> tuple[list[str], list[float], list[None]]:
    """
    Читает JSONL из build_hardset_from_report.py.
    hard_positive -> label 0.0, hard_negative -> label 1.0.
    """
    import json

    paths: list[str] = []
    labels: list[float] = []
    anoms: list[None] = []
    with open(manifest_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            p = str(rec.get("path") or "")
            bucket = str(rec.get("bucket") or "")
            if not p or not os.path.exists(p):
                continue
            if bucket == "hard_positive":
                y = 0.0
            elif bucket == "hard_negative":
                y = 1.0
            else:
                continue
            paths.append(p)
            labels.append(y)
            anoms.append(None)
    return paths, labels, anoms


class CheckDataset(Dataset):
    """Датасет для обучения Vision модели (тот же препроцесс, что у проверки чеков)."""

    def __init__(
        self,
        pdf_paths: list[str],
        labels: list[float],
        anomaly_labels: list | None = None,
        *,
        is_training: bool = True,
        target_size: tuple[int, int] = ML_TARGET_SIZE,
        dpi: int | None = None,
    ):
        self.pdf_paths = pdf_paths
        self.labels = labels
        self.anomaly_labels = anomaly_labels or [None] * len(pdf_paths)
        self.is_training = is_training
        self.target_size = target_size
        self.dpi = dpi if dpi is not None else get_visual_pdf_dpi()
        self.augmentation = get_augmentation_transforms(is_training)

    def __len__(self) -> int:
        return len(self.pdf_paths)

    def __getitem__(self, idx: int) -> dict:
        pdf_path = self.pdf_paths[idx]
        label = self.labels[idx]
        anomaly_label = self.anomaly_labels[idx]

        image_tensor = preprocess_pdf_page(
            pdf_path,
            page_num=0,
            dpi=self.dpi,
            target_size=self.target_size,
        )
        if image_tensor is None:
            image_tensor = torch.zeros(1, 3, self.target_size[1], self.target_size[0])

        if self.is_training and self.augmentation:
            image = image_tensor.squeeze(0)
            image = self.augmentation(image)
            image_tensor = image.unsqueeze(0)

        if anomaly_label is None:
            anomaly_t = torch.zeros(4)
        else:
            anomaly_t = torch.tensor(anomaly_label, dtype=torch.float32)

        return {
            "image": image_tensor.squeeze(0),
            "label": torch.tensor(label, dtype=torch.float32),
            "anomaly_label": anomaly_t,
        }


def load_training_data_from_db(min_examples: int = 50):
    """
    Загружает данные из SQLite checks.

    Returns:
        (pdf_paths, labels, anomaly_labels) или None
    """
    try:
        conn = get_conn()
        cur = conn.cursor()

        cur.execute(
            """
            SELECT file_path, label, features_json
            FROM checks
            WHERE label IS NOT NULL
            AND file_path IS NOT NULL
            AND file_path != ''
        """
        )

        rows = cur.fetchall()
        conn.close()

        if len(rows) < min_examples:
            logger.warning("Недостаточно размеченных данных в БД: %s < %s", len(rows), min_examples)
            return None

        pdf_paths: list[str] = []
        labels: list[float] = []
        anomaly_labels: list = []

        for row in rows:
            file_path, label, features_json = row

            if not os.path.exists(file_path):
                continue

            pdf_paths.append(file_path)

            if label == 1:
                labels.append(1.0)
            elif label == 2:
                labels.append(0.0)
            else:
                labels.append(0.5)

            anomaly_label = None
            if features_json:
                try:
                    import json

                    features = json.loads(features_json)
                    security = features.get("security_data", {})
                    anomaly_label = [
                        1.0 if security.get("suspicious_producer") else 0.0,
                        1.0 if security.get("suspicious_metadata") else 0.0,
                        1.0 if security.get("suspicious_structure") else 0.0,
                        1.0 if security.get("suspicious_content") else 0.0,
                    ]
                except Exception:
                    pass

            anomaly_labels.append(anomaly_label)

        logger.info("Загружено %s примеров из БД", len(pdf_paths))
        return pdf_paths, labels, anomaly_labels

    except Exception as e:
        logger.error("Ошибка загрузки данных из БД: %s", e)
        return None


def _labels_binary_for_stratify(labels: list[float]) -> bool:
    y = np.array(labels, dtype=np.float64)
    return bool(np.all(np.isin(y, [0.0, 1.0])))


def _train_val_test_indices(
    labels: list[float],
    val_split: float,
    test_split: float,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray, np.ndarray] | None:
    n = len(labels)
    idx = np.arange(n)
    y = np.array(labels)

    if not _labels_binary_for_stratify(labels):
        return None

    idx_temp, idx_test = train_test_split(
        idx,
        test_size=test_split,
        stratify=y,
        random_state=seed,
    )
    y_temp = y[idx_temp]
    val_ratio = val_split / max(1e-6, (1.0 - test_split))
    idx_train, idx_val = train_test_split(
        idx_temp,
        test_size=val_ratio,
        stratify=y_temp,
        random_state=seed,
    )
    return idx_train, idx_val, idx_test


def _random_split_indices(n: int, val_split: float, test_split: float, seed: int = 42):
    rng = np.random.default_rng(seed)
    idx = np.arange(n)
    rng.shuffle(idx)
    n_test = int(n * test_split)
    n_val = int(n * val_split)
    n_train = n - n_val - n_test
    test_idx = idx[:n_test]
    val_idx = idx[n_test : n_test + n_val]
    train_idx = idx[n_test + n_val :]
    return train_idx, val_idx, test_idx


def _balanced_sampler_weights(train_idx: np.ndarray, labels: list[float]) -> WeightedRandomSampler:
    y_train = np.array([labels[i] for i in train_idx])
    n_fake = max(1, int((y_train == 0.0).sum()))
    n_auth = max(1, int((y_train == 1.0).sum()))
    w_fake = 1.0 / n_fake
    w_auth = 1.0 / n_auth
    weights = []
    for i in train_idx:
        lbl = labels[i]
        weights.append(w_fake if lbl == 0.0 else w_auth)
    t_weights = torch.tensor(weights, dtype=torch.double)
    return WeightedRandomSampler(t_weights, num_samples=len(weights), replacement=True)


def train_vision_model(
    epochs: int = 50,
    batch_size: int = 16,
    learning_rate: float = 1e-4,
    val_split: float = 0.15,
    test_split: float = 0.15,
    progress_callback: Optional[Callable[[str], None]] = None,
    device: str = "cpu",
    *,
    original_dir: Optional[str] = None,
    fake_dir: Optional[str] = None,
    min_examples: int = 50,
    checkpoint_path: Optional[str] = None,
    authenticity_only: Optional[bool] = None,
    use_balanced_sampler: bool = True,
    progress_every_train: int = 1,
    progress_every_val: int = 1,
    use_tqdm: bool = False,
    logit_clip: Optional[float] = None,
    hardset_manifest: Optional[str] = None,
    hardset_repeat: int = 1,
) -> Optional[HybridVisionModel]:
    """
    Обучает HybridVisionModel.

    Если заданы original_dir и fake_dir — данные из папок (authenticity_only по умолчанию True).
    Иначе — загрузка из БД (authenticity_only по умолчанию False).

    Гиперпараметры усиленного обучения: см. переменные окружения VISION_TRAIN_* в
    docs/training/VISION_RECEIPTS.md (cosine+warmup, разный LR backbone, smoothing,
    заморозка, AMP на CUDA, отбор чекпоинта по val F1 для бинарного authenticity_only).
    """
    if progress_callback:
        progress_callback("Загрузка данных...")

    data_from_folders = bool(original_dir and fake_dir)
    if data_from_folders:
        data = load_folder_training_data(
            original_dir,
            fake_dir,
            min_examples=max(10, min_examples),
        )
        if authenticity_only is None:
            authenticity_only = True
    else:
        data = load_training_data_from_db(min_examples=min_examples)
        if authenticity_only is None:
            authenticity_only = False

    if data is None:
        if progress_callback:
            progress_callback("ОШИБКА: не удалось загрузить данные для обучения")
        return None

    pdf_paths, labels, anomaly_labels = data

    if hardset_manifest:
        hs_paths, hs_labels, hs_anoms = _load_hardset_manifest(hardset_manifest)
        rep = max(1, int(hardset_repeat))
        if hs_paths:
            pdf_paths = pdf_paths + hs_paths * rep
            labels = labels + hs_labels * rep
            anomaly_labels = anomaly_labels + hs_anoms * rep
            if progress_callback:
                progress_callback(
                    f"Hardset manifest подключен: {len(hs_paths)} файлов, repeat={rep}, итог n={len(pdf_paths)}"
                )

    if progress_callback:
        progress_callback(f"Загружено {len(pdf_paths)} примеров (authenticity_only={authenticity_only})")

    split = _train_val_test_indices(labels, val_split, test_split)
    if split is None:
        if progress_callback:
            progress_callback("Сплит: случайный (метки не только 0/1)")
        train_idx, val_idx, test_idx = _random_split_indices(len(labels), val_split, test_split)
    else:
        train_idx, val_idx, test_idx = split
        if progress_callback:
            progress_callback("Сплит: стратифицированный по классу")

    def subset(paths, labs, anoms, indices, train: bool) -> CheckDataset:
        idx_list = [int(i) for i in indices]
        return CheckDataset(
            [paths[i] for i in idx_list],
            [labs[i] for i in idx_list],
            [anoms[i] for i in idx_list],
            is_training=train,
        )

    train_ds = subset(pdf_paths, labels, anomaly_labels, train_idx, train=True)
    val_ds = subset(pdf_paths, labels, anomaly_labels, val_idx, train=False)
    test_ds = subset(pdf_paths, labels, anomaly_labels, test_idx, train=False)

    train_sampler = None
    if use_balanced_sampler and _labels_binary_for_stratify(labels):
        train_sampler = _balanced_sampler_weights(train_idx, labels)

    train_loader = DataLoader(
        train_ds,
        batch_size=batch_size,
        shuffle=train_sampler is None,
        sampler=train_sampler,
        num_workers=0,
    )
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False, num_workers=0)
    test_loader = DataLoader(test_ds, batch_size=batch_size, shuffle=False, num_workers=0)

    n_train, n_val, n_test = len(train_idx), len(val_idx), len(test_idx)

    if progress_callback:
        progress_callback("Инициализация HybridVisionModel...")
    model = HybridVisionModel()
    model.to(device)

    save_path = Path(checkpoint_path) if checkpoint_path else get_default_model_path()
    os.makedirs(save_path.parent, exist_ok=True)

    clip = _get_logit_clip() if logit_clip is None else float(logit_clip)
    if progress_callback:
        progress_callback(f"Клип логитов authenticity: ±{clip} (VISION_TRAIN_LOGIT_CLIP)")

    use_amp = device == "cuda"
    scaler = GradScaler(enabled=use_amp)

    pos_w = None
    if _env_use_pos_weight(use_balanced_sampler and train_sampler is not None):
        pos_w = _pos_weight_authentic(train_idx, labels, torch.device(device))
    authenticity_criterion = nn.BCEWithLogitsLoss(pos_weight=pos_w) if pos_w is not None else nn.BCEWithLogitsLoss()
    anomaly_criterion = nn.BCEWithLogitsLoss()
    anomaly_weight = 0.0 if authenticity_only else 0.5

    backbone_lr_mult = _train_env_float("VISION_TRAIN_BACKBONE_LR_MULT", 0.12)
    warmup_epochs = min(_train_env_int("VISION_TRAIN_WARMUP_EPOCHS", 3), max(0, epochs - 1))
    eta_min = _train_env_float("VISION_TRAIN_COSINE_ETA_MIN", 0.02)
    label_smoothing = (
        _train_env_float("VISION_TRAIN_LABEL_SMOOTHING", 0.06) if authenticity_only else 0.0
    )
    freeze_backbone_epochs = min(
        _train_env_int(
            "VISION_TRAIN_FREEZE_BACKBONE_EPOCHS",
            1 if data_from_folders else 0,
        ),
        max(0, epochs - 1),
    )

    optimizer = _build_adamw_param_groups(model, learning_rate, backbone_lr_mult)
    scheduler = optim.lr_scheduler.LambdaLR(
        optimizer, lr_lambda=_cosine_lr_lambda(epochs, warmup_epochs, eta_min)
    )

    use_f1_selection = bool(
        authenticity_only and _labels_binary_for_stratify(labels) and n_val > 0
    )

    best_val_loss = float("inf")
    best_val_f1 = -1.0
    best_threshold_fake = 0.5
    patience = 10
    patience_counter = 0
    saved_this_run = False

    pet = max(1, progress_every_train)
    pev = max(1, progress_every_val)
    show_pbar = use_tqdm

    if progress_callback:
        if show_pbar:
            progress_callback(
                "Режим --tqdm: индикаторы tqdm; сводки эпох ниже. Построчный лог батчей отключён."
            )
        else:
            progress_callback(
                f"Обучение: epochs={epochs}, batch={batch_size}, train/val/test={n_train}/{n_val}/{n_test} | "
                f"строка в лог каждые {pet} train-батчей / {pev} val-батчей"
            )
        if device == "cpu":
            progress_callback(
                "На CPU первый батч (рендер PDF + EfficientNet + ViT) часто занимает 1–5+ минут — это не зависание."
            )
        progress_callback(
            f"LR: cosine+warmup (warmup={warmup_epochs}, η_min={eta_min}), backbone_lr×{backbone_lr_mult}, "
            f"label_smoothing={label_smoothing}, freeze_backbone={freeze_backbone_epochs}, AMP={use_amp}, "
            f"pos_weight={'да' if pos_w is not None else 'нет'}, отбор чекпоинта="
            f"{'val F1(фейк)' if use_f1_selection else 'val loss'}"
        )

    for epoch in range(epochs):
        if progress_callback:
            progress_callback(
                f"——— Эпоха {epoch + 1}/{epochs} | {_progress_ts()} | train-батчей: {len(train_loader)} ———"
            )

        frozen = epoch < freeze_backbone_epochs
        _backbone_requires_grad(model, not frozen)
        _set_backbone_eval_only(model, frozen)

        train_loss = train_auth = train_anom = 0.0
        n_tr = len(train_loader)
        t_epoch_start = time.monotonic()
        train_iter = (
            tqdm(train_loader, desc=f"Train {epoch + 1}", leave=False, mininterval=0.5, file=None)
            if show_pbar
            else train_loader
        )
        for batch_idx, batch in enumerate(train_iter):
            if batch_idx == 0 and progress_callback and device == "cpu":
                progress_callback("… шаг forward/backward первого батча (самый долгий) …")

            t_batch = time.monotonic()
            images = batch["image"].to(device)
            labs = batch["label"].to(device)
            anom = batch["anomaly_label"].to(device)

            optimizer.zero_grad(set_to_none=True)
            with autocast(enabled=use_amp):
                outputs = model(images, return_attention=False)
                lg, lb = _auth_logits_for_bce(outputs["authenticity_logits"], labs, clip)
                lb_s = _smooth_bce_targets(lb, label_smoothing)
                auth_loss = authenticity_criterion(lg, lb_s)
                anom_loss = anomaly_criterion(outputs["anomaly_logits"], anom)
                total_loss = auth_loss + anomaly_weight * anom_loss

            if use_amp:
                scaler.scale(total_loss).backward()
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
                scaler.step(optimizer)
                scaler.update()
            else:
                total_loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
                optimizer.step()

            train_loss += total_loss.item()
            train_auth += auth_loss.item()
            train_anom += anom_loss.item()
            if show_pbar:
                train_iter.set_postfix(loss=f"{total_loss.item():.4f}")

            if progress_callback and not show_pbar and (batch_idx % pet == 0 or batch_idx == n_tr - 1):
                dt = time.monotonic() - t_batch
                progress_callback(
                    f"train | ep {epoch + 1}/{epochs} | batch {batch_idx + 1}/{n_tr} | "
                    f"loss {total_loss.item():.4f} | последний батч {dt:.1f}s | с начала эпохи {time.monotonic() - t_epoch_start:.0f}s"
                )

        if show_pbar:
            train_iter.close()

        model.eval()
        val_loss = val_auth = val_anom = 0.0
        n_va = len(val_loader)
        val_iter = (
            tqdm(val_loader, desc=f"Val {epoch + 1}", leave=False, mininterval=0.5, file=None)
            if show_pbar
            else val_loader
        )
        val_lg_chunks: list[np.ndarray] = []
        val_y_chunks: list[np.ndarray] = []
        with torch.no_grad():
            for batch_idx, batch in enumerate(val_iter):
                images = batch["image"].to(device)
                labs = batch["label"].to(device)
                anom = batch["anomaly_label"].to(device)
                with autocast(enabled=use_amp):
                    outputs = model(images, return_attention=False)
                    lg, lb = _auth_logits_for_bce(outputs["authenticity_logits"], labs, clip)
                    auth_loss = authenticity_criterion(lg, lb)
                    if authenticity_only:
                        total_loss = auth_loss
                    else:
                        anom_loss = anomaly_criterion(outputs["anomaly_logits"], anom)
                        total_loss = auth_loss + anomaly_weight * anom_loss
                        val_anom += anom_loss.item()
                val_loss += total_loss.item()
                val_auth += auth_loss.item()
                if use_f1_selection:
                    val_lg_chunks.append(lg.detach().float().cpu().numpy())
                    val_y_chunks.append(lb.detach().cpu().numpy())
                if progress_callback and not show_pbar and (batch_idx % pev == 0 or batch_idx == n_va - 1):
                    progress_callback(
                        f"val   | ep {epoch + 1}/{epochs} | batch {batch_idx + 1}/{n_va} | loss {total_loss.item():.4f}"
                    )
        if show_pbar:
            val_iter.close()

        train_loss /= max(1, len(train_loader))
        val_loss /= max(1, len(val_loader))

        val_loss_ok = math.isfinite(val_loss)
        if not val_loss_ok and progress_callback:
            progress_callback("Предупреждение: val_loss не число (nan/inf) — эпоха не улучшает чекпоинт по loss.")

        val_f1_grid = -1.0
        val_f1_05 = -1.0
        thr_this = 0.5
        if use_f1_selection and val_lg_chunks:
            lg_all = np.concatenate(val_lg_chunks)
            y_all = np.concatenate(val_y_chunks)
            if clip > 0:
                lg_e = np.clip(lg_all, -clip, clip)
            else:
                lg_e = lg_all
            with np.errstate(over="ignore", invalid="ignore"):
                ap_all = 1.0 / (1.0 + np.exp(-lg_e))
            m = np.isin(y_all, [0.0, 1.0])
            if m.any():
                val_f1_05 = _f1_fake_threshold(ap_all[m], y_all[m], 0.5)
                thr_this, val_f1_grid = _best_threshold_fake_f1(ap_all[m], y_all[m])
                if not math.isfinite(val_f1_grid):
                    val_f1_grid = -1.0

        if progress_callback:
            extra = ""
            if use_f1_selection and val_f1_grid >= 0:
                extra = f" | val F1(fake) grid={val_f1_grid:.4f} @thr={thr_this:.2f} | F1@0.5={val_f1_05:.4f}"
            progress_callback(
                f"train_loss={train_loss:.4f} val_loss={val_loss:.4f} "
                f"(auth {train_auth/max(1,len(train_loader)):.4f} / {val_auth/max(1,len(val_loader)):.4f}){extra}"
            )

        scheduler.step()

        improved = False
        if use_f1_selection and val_f1_grid >= 0 and math.isfinite(val_f1_grid):
            improved = val_f1_grid > best_val_f1 + 1e-7
        elif val_loss_ok:
            improved = val_loss < best_val_loss - 1e-7

        if improved:
            if use_f1_selection and val_f1_grid >= 0:
                best_val_f1 = val_f1_grid
                best_threshold_fake = thr_this
            else:
                best_val_loss = val_loss
            patience_counter = 0
            sel = "val_f1_fake_grid" if use_f1_selection and val_f1_grid >= 0 else "val_loss"
            model.save_checkpoint(
                str(save_path),
                metadata={
                    "epoch": epoch + 1,
                    "train_loss": train_loss,
                    "val_loss": val_loss,
                    "val_f1_fake": val_f1_grid if use_f1_selection and val_f1_grid >= 0 else None,
                    "val_f1_fake_at_05": val_f1_05 if use_f1_selection and val_f1_05 >= 0 else None,
                    "best_threshold_fake": best_threshold_fake if use_f1_selection and val_f1_grid >= 0 else None,
                    "checkpoint_selection": sel,
                    "learning_rate_head": optimizer.param_groups[1]["lr"],
                    "learning_rate_backbone": optimizer.param_groups[0]["lr"],
                    "data_source": "folders" if data_from_folders else "db",
                    "authenticity_only": authenticity_only,
                    "target_size": list(ML_TARGET_SIZE),
                    "dpi": get_visual_pdf_dpi(),
                    "logit_clip": clip,
                    "label_smoothing": label_smoothing,
                    "warmup_epochs": warmup_epochs,
                    "freeze_backbone_epochs": freeze_backbone_epochs,
                    "backbone_lr_mult": backbone_lr_mult,
                },
            )
            if progress_callback:
                progress_callback(f"Сохранена лучшая модель ({sel}): {save_path}")
            saved_this_run = True
        else:
            patience_counter += 1
            if patience_counter >= patience:
                if progress_callback:
                    progress_callback(f"Early stopping на эпохе {epoch + 1}")
                break

    if save_path.exists() and saved_this_run:
        try:
            ckpt = torch.load(str(save_path), map_location=device, weights_only=False)
        except TypeError:
            ckpt = torch.load(str(save_path), map_location=device)
        state = ckpt["model_state_dict"] if isinstance(ckpt, dict) and "model_state_dict" in ckpt else ckpt
        model.load_state_dict(state, strict=True)
        model.eval()
        if progress_callback:
            progress_callback(f"Загружены лучшие веса в текущую модель (без пересоздания ViT): {save_path}")
    elif save_path.exists() and not saved_this_run and progress_callback:
        progress_callback(
            "В этом запуске чекпоинт не обновлялся — для test используются веса последней эпохи; "
            "файл на диске не подгружается, чтобы не подмешать старую модель."
        )

    if progress_callback:
        progress_callback("Метрики на test (класс «фейк» = label 0)...")

    ckpt_thr = 0.5
    if save_path.exists() and saved_this_run:
        try:
            ck = torch.load(str(save_path), map_location="cpu", weights_only=False)
        except TypeError:
            ck = torch.load(str(save_path), map_location="cpu")
        if isinstance(ck, dict) and ck.get("best_threshold_fake") is not None:
            try:
                ckpt_thr = float(ck["best_threshold_fake"])
            except (TypeError, ValueError):
                ckpt_thr = 0.5

    model.eval()
    all_labels: list[float] = []
    all_auth_prob: list[float] = []

    with torch.no_grad():
        for batch in test_loader:
            images = batch["image"].to(device)
            labs = batch["label"].to(device)
            outputs = model(images, return_attention=False)
            auth_np = outputs["authenticity"].detach().cpu().numpy().reshape(-1)
            labs_np = labs.detach().cpu().numpy().reshape(-1)
            for i in range(labs_np.size):
                lab = float(labs_np[i])
                if lab not in (0.0, 1.0):
                    continue
                all_labels.append(lab)
                all_auth_prob.append(float(auth_np[i]))

    y_labs = np.array(all_labels, dtype=np.float64)
    ap = np.array(all_auth_prob, dtype=np.float64)

    def _metrics_at_thr(thr: float) -> tuple[float, float, float, float]:
        y_true_fake = (y_labs == 0.0).astype(int)
        y_pred_fake = (ap < thr).astype(int)
        acc = float((y_true_fake == y_pred_fake).mean()) if y_labs.size else 0.0
        prec, rec, f1, _ = precision_recall_fscore_support(
            y_true_fake, y_pred_fake, average="binary", zero_division=0
        )
        return acc, float(prec), float(rec), float(f1)

    acc, prec, rec, f1 = _metrics_at_thr(0.5)
    acc_t, prec_t, rec_t, f1_t = _metrics_at_thr(ckpt_thr)

    logger.info("Test accuracy (fake as pos) @0.5: %.4f", acc)
    logger.info("Fake detection @0.5 precision=%.4f recall=%.4f f1=%.4f", prec, rec, f1)
    if abs(ckpt_thr - 0.5) > 1e-6:
        logger.info(
            "Test @val_thr=%.3f precision=%.4f recall=%.4f f1=%.4f",
            ckpt_thr,
            prec_t,
            rec_t,
            f1_t,
        )

    if progress_callback:
        progress_callback(
            f"Test @0.5: acc={acc:.4f} | fake P={prec:.4f} R={rec:.4f} F1={f1:.4f}"
        )
        if abs(ckpt_thr - 0.5) > 1e-6:
            progress_callback(
                f"Test @thr={ckpt_thr:.3f} (из val): acc={acc_t:.4f} | P={prec_t:.4f} R={rec_t:.4f} F1={f1_t:.4f}"
            )

    return model


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Обучение vision-модели для проверки чеков")
    p.add_argument(
        "--original-dir",
        default=os.environ.get("RECEIPT_TRAIN_ORIG_DIR"),
        help="Каталог оригинальных PDF (или RECEIPT_TRAIN_ORIG_DIR)",
    )
    p.add_argument(
        "--fake-dir",
        default=os.environ.get("RECEIPT_TRAIN_FAKE_DIR"),
        help="Каталог фейковых PDF (или RECEIPT_TRAIN_FAKE_DIR)",
    )
    p.add_argument(
        "--output",
        default=os.environ.get("RECEIPT_TRAIN_OUTPUT"),
        help="Путь к чекпоинту .pt (или RECEIPT_TRAIN_OUTPUT; иначе MODEL_DIR/vision_model.pt)",
    )
    p.add_argument("--epochs", type=int, default=50)
    p.add_argument("--batch-size", type=int, default=16)
    p.add_argument("--lr", type=float, default=1e-4)
    p.add_argument("--min-examples", type=int, default=50)
    p.add_argument(
        "--use-db",
        action="store_true",
        help="Брать данные только из БД (игнорировать папки даже если заданы)",
    )
    p.add_argument(
        "--authenticity-only",
        dest="authenticity_only",
        action="store_true",
        help="Только authenticity loss (для БД тоже)",
    )
    p.add_argument(
        "--no-authenticity-only",
        dest="authenticity_only",
        action="store_false",
        help="Включить вес anomaly-головы (как в старом режиме БД)",
    )
    p.set_defaults(authenticity_only=None)
    p.add_argument(
        "--progress-every",
        type=int,
        default=1,
        metavar="N",
        help="Логировать каждый N-й батч train и val; 1 = максимальная наглядность",
    )
    p.add_argument(
        "--tqdm",
        action="store_true",
        help="Прогресс-бар tqdm вместо построчного лога (удобно в интерактивном терминале)",
    )
    p.add_argument(
        "--hardset-manifest",
        default=os.environ.get("RECEIPT_TRAIN_HARDSET_MANIFEST"),
        help="JSONL manifest hard-positive/hard-negative (из scripts/build_hardset_from_report.py)",
    )
    p.add_argument(
        "--hardset-repeat",
        type=int,
        default=int(os.environ.get("RECEIPT_TRAIN_HARDSET_REPEAT", "1")),
        help="Сколько раз повторить hardset при смешивании с базовой выборкой",
    )
    return p.parse_args()


if __name__ == "__main__":
    import sys

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        stream=sys.stdout,
        force=True,
    )

    args = _parse_args()
    device = _pick_train_device()
    print(f"Устройство: {device}", flush=True)

    def progress_callback(msg: str) -> None:
        print(f"[{_progress_ts()}] [PROGRESS] {msg}", flush=True)
        logger.info(msg)

    orig = args.original_dir
    fake = args.fake_dir
    use_folders = bool(orig and fake and not args.use_db)

    if use_folders:
        print(f"Режим папок: оригинал={orig}, фейк={fake}", flush=True)
        model = train_vision_model(
            epochs=args.epochs,
            batch_size=args.batch_size,
            learning_rate=args.lr,
            device=device,
            progress_callback=progress_callback,
            original_dir=orig,
            fake_dir=fake,
            min_examples=args.min_examples,
            checkpoint_path=args.output,
            authenticity_only=args.authenticity_only,
            progress_every_train=max(1, args.progress_every),
            progress_every_val=max(1, args.progress_every),
            use_tqdm=args.tqdm,
            hardset_manifest=args.hardset_manifest,
            hardset_repeat=max(1, args.hardset_repeat),
        )
    else:
        if orig or fake:
            print("Задана только одна папка или --use-db: режим БД", flush=True)
        model = train_vision_model(
            epochs=args.epochs,
            batch_size=args.batch_size,
            learning_rate=args.lr,
            device=device,
            progress_callback=progress_callback,
            min_examples=args.min_examples,
            checkpoint_path=args.output,
            authenticity_only=args.authenticity_only if args.authenticity_only is not None else False,
            progress_every_train=max(1, args.progress_every),
            progress_every_val=max(1, args.progress_every),
            use_tqdm=args.tqdm,
            hardset_manifest=args.hardset_manifest,
            hardset_repeat=max(1, args.hardset_repeat),
        )

    if model:
        logger.info("Готово.")
    else:
        logger.error("Обучение не удалось")
        sys.exit(1)
