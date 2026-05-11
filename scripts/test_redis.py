#!/usr/bin/env python3
# scripts/test_redis.py
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.core.config import settings

def test_redis():
    try:
        import redis
        r = redis.from_url(settings.REDIS_URL)
        r.set("test_key", "test_value", ex=10)
        value = r.get("test_key")
        
        if value and value.decode() == "test_value":
            r.delete("test_key")
            print("✅ Redis подключен и работает")
            return True
        else:
            print("❌ Redis не работает корректно")
            return False
    except ImportError:
        print("❌ redis пакет не установлен")
        return False
    except Exception as e:
        print(f"❌ Ошибка подключения к Redis: {e}")
        return False

if __name__ == "__main__":
    success = test_redis()
    sys.exit(0 if success else 1)
