#!/usr/bin/env python3
# scripts/validate_requirements.py
import sys
from pathlib import Path

def check_package(package_name):
    import_name = package_name.replace("-", "_").lower()
    mapping = {
        "python-jose": "jose",
        "python-multipart": "multipart",
        "python-dotenv": "dotenv",
        "python-telegram-bot": "telegram",
        "pydantic-settings": "pydantic_settings",
        "psycopg2-binary": "psycopg2",
    }
    import_name = mapping.get(package_name, import_name)
    try:
        __import__(import_name)
        return True
    except ImportError:
        return False

def validate_requirements():
    requirements_file = Path("requirements.txt")
    if not requirements_file.exists():
        print("❌ requirements.txt не найден")
        return False
    
    packages = []
    for line in requirements_file.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            package = line.split(">=")[0].split("==")[0].split("<")[0].split(">")[0].strip()
            if package:
                packages.append(package)
    
    missing = [p for p in packages if not check_package(p)]
    installed = [p for p in packages if check_package(p)]
    
    print(f"Проверено пакетов: {len(packages)}")
    print(f"✅ Установлено: {len(installed)}")
    
    if missing:
        print(f"❌ Отсутствуют ({len(missing)}): {', '.join(missing[:10])}")
        if len(missing) > 10:
            print(f"   ... и еще {len(missing) - 10}")
        return False
    
    print("✅ Все зависимости установлены")
    return True

if __name__ == "__main__":
    success = validate_requirements()
    sys.exit(0 if success else 1)
