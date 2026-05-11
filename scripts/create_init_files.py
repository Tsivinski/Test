#!/usr/bin/env python3
# scripts/create_init_files.py
import os
from pathlib import Path

def create_init_files(root_dir="src"):
    """Создать все необходимые __init__.py файлы"""
    created = 0
    for root, dirs, files in os.walk(root_dir):
        if '__pycache__' in root or 'venv' in root or '.git' in root:
            continue
        if not os.path.isdir(root):
            continue
        init_file = Path(root) / "__init__.py"
        if not init_file.exists():
            init_file.touch()
            print(f"Создан: {init_file}")
            created += 1
    print(f"\n✅ Создано {created} __init__.py файлов")

if __name__ == "__main__":
    create_init_files()
