#!/usr/bin/env python3
# scripts/generate_secrets.py
import secrets
from pathlib import Path

def generate_secret_key():
    return secrets.token_hex(32)

def update_env_file():
    project_root = Path(__file__).parent.parent
    env_file = project_root / ".env"
    env_example = project_root / ".env.example"
    
    if not env_file.exists():
        if env_example.exists():
            env_file.write_text(env_example.read_text())
            print("✅ Создан .env из .env.example")
        else:
            print("❌ .env.example не найден")
            return
    
    content = env_file.read_text()
    
    if "change-this-secret-key-in-production" in content:
        secret_key = generate_secret_key()
        content = content.replace("change-this-secret-key-in-production", secret_key)
        print("✅ SECRET_KEY сгенерирован")
    
    if "change-this-jwt-secret-in-production" in content:
        jwt_secret = generate_secret_key()
        content = content.replace("change-this-jwt-secret-in-production", jwt_secret)
        print("✅ JWT_SECRET сгенерирован")
    
    env_file.write_text(content)
    print("✅ Секретные ключи обновлены в .env")

if __name__ == "__main__":
    update_env_file()
