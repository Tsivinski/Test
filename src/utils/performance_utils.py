#!/usr/bin/env python3
"""
Утилиты для оптимизации производительности ML моделей.
"""

import torch
import time
from typing import Dict, Any

def optimize_model_for_inference(model):
    """Оптимизировать модель для инференса"""
    model.eval()
    
    # Включаем оптимизации (только для ScriptModule)
    try:
        if hasattr(torch, 'jit') and hasattr(model, 'forward'):
            # Создаем ScriptModule если это обычная модель
            if not isinstance(model, torch.jit.ScriptModule):
                # Для обычных моделей просто переводим в eval режим
                model.eval()
            else:
                model = torch.jit.optimize_for_inference(model)
    except Exception:
        # Если оптимизация не удалась, просто переводим в eval режим
        model.eval()
    
    return model

def profile_model_performance(model, input_shape, num_runs=100):
    """Профилировать производительность модели"""
    model.eval()
    test_input = torch.randn(input_shape)
    
    # Warmup
    for _ in range(10):
        with torch.no_grad():
            _ = model(test_input)
    
    # Измеряем время
    times = []
    for _ in range(num_runs):
        start_time = time.time()
        with torch.no_grad():
            _ = model(test_input)
        end_time = time.time()
        times.append(end_time - start_time)
    
    return {
        "avg_time_ms": sum(times) / len(times) * 1000,
        "min_time_ms": min(times) * 1000,
        "max_time_ms": max(times) * 1000,
        "throughput_per_sec": 1 / (sum(times) / len(times))
    }

def create_optimized_dataloader(dataset, batch_size=32, num_workers=4):
    """Создать оптимизированный DataLoader"""
    return torch.utils.data.DataLoader(
        dataset,
        batch_size=batch_size,
        num_workers=num_workers,
        pin_memory=True,
        persistent_workers=True
    )
