#!/usr/bin/env python3
"""
Утилита для фиксации seed в ML экспериментах.
"""

import random
import numpy as np
import torch
import os

def set_seed(seed=42):
    """Установить все seed для воспроизводимости"""
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    
    # Устанавливаем seed для всех процессов
    os.environ['PYTHONHASHSEED'] = str(seed)

def get_reproducible_dataloader(dataset, batch_size=32, num_workers=4):
    """Создать воспроизводимый DataLoader"""
    def worker_init_fn(worker_id):
        np.random.seed(42 + worker_id)
    
    return torch.utils.data.DataLoader(
        dataset,
        batch_size=batch_size,
        num_workers=num_workers,
        worker_init_fn=worker_init_fn,
        pin_memory=True
    )
