"""
Global seed management for reproducibility
"""

import random
import numpy as np
import torch
import os

# Global seed value
GLOBAL_SEED = int(os.getenv('GLOBAL_SEED', '42'))

def set_global_seed(seed=None):
    """Set global seed for all random number generators"""
    if seed is None:
        seed = GLOBAL_SEED
    
    # Python random
    random.seed(seed)
    
    # NumPy
    np.random.seed(seed)
    
    # PyTorch
    torch.manual_seed(seed)
    torch.cuda.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    
    # Make PyTorch deterministic
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    
    # Set environment variables for additional reproducibility
    os.environ['PYTHONHASHSEED'] = str(seed)
    
    print(f"Global seed set to: {seed}")

def get_global_seed():
    """Get current global seed"""
    return GLOBAL_SEED

# Auto-set seed on import
set_global_seed()
