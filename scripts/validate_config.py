#!/usr/bin/env python3
# scripts/validate_config.py
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from src.core.config import settings
    
    required_fields = ["APP_NAME", "APP_VERSION", "DATABASE_URL", "SECRET_KEY", "REDIS_URL"]
    missing = [f for f in required_fields if not hasattr(settings, f)]
    
    if missing:
        print(f"❌ Отсутствуют поля: {', '.join(missing)}")
        sys.exit(1)
    
    warnings = []
    if settings.SECRET_KEY == "change-me-in-production":
        warnings.append("SECRET_KEY не изменен")
    
    print("✅ Конфигурация валидна")
    print(f"   APP_NAME: {settings.APP_NAME}")
    print(f"   APP_VERSION: {settings.APP_VERSION}")
    print(f"   DEBUG: {settings.DEBUG}")
    print(f"   ENVIRONMENT: {settings.ENVIRONMENT}")
    
    if warnings:
        print("\n⚠️  Предупреждения:")
        for warning in warnings:
            print(f"   - {warning}")
    
except Exception as e:
    print(f"❌ Ошибка загрузки конфигурации: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
