"""Юнит-тесты вспомогательных функций train_vision (без полного цикла обучения)."""

import numpy as np
import pytest
import torch

from src.ml.vision import train_vision as tv


def test_smooth_bce_targets_zero():
    t = torch.tensor([0.0, 1.0])
    out = tv._smooth_bce_targets(t, 0.0)
    assert torch.allclose(out, t)


def test_smooth_bce_targets_symmetric():
    t = torch.tensor([0.0, 1.0])
    e = 0.1
    out = tv._smooth_bce_targets(t, e)
    assert float(out[0]) == pytest.approx(e)
    assert float(out[1]) == pytest.approx(1.0 - e)


def test_pos_weight_authentic():
    labels = [1.0, 1.0, 0.0]
    train_idx = np.array([0, 1, 2])
    dev = torch.device("cpu")
    w = tv._pos_weight_authentic(train_idx, labels, dev)
    assert w is not None
    assert float(w.item()) == pytest.approx(1.0 / 2.0)


def test_pos_weight_nonbinary_returns_none():
    labels = [0.0, 0.5, 1.0]
    train_idx = np.array([0, 1, 2])
    assert tv._pos_weight_authentic(train_idx, labels, torch.device("cpu")) is None


def test_best_threshold_fake_f1_perfect():
    # Все оригиналы: auth_prob=1; фейки: auth_prob=0
    ap = np.array([1.0, 1.0, 0.0, 0.0], dtype=np.float32)
    y = np.array([1.0, 1.0, 0.0, 0.0], dtype=np.float32)
    thr, f1 = tv._best_threshold_fake_f1(ap, y)
    assert f1 == pytest.approx(1.0)
    assert 0.25 <= thr <= 0.75
