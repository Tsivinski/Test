#!/usr/bin/env python3
"""Смоук WebSocket FastAPI: подключение к /ws?token=... и чтение первого кадра.

Требуется JWT access-токен (как у фронта после логина).
Зависимость: pip install websocket-client

Пример:
  python scripts/ws_smoke.py "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."

Переменные окружения:
  WS_URL — по умолчанию ws://127.0.0.1:8000/ws
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def main() -> int:
    try:
        from websocket import create_connection
    except ImportError:
        print("Install: pip install websocket-client", file=sys.stderr)
        return 2

    if len(sys.argv) < 2:
        print("Usage: python scripts/ws_smoke.py <JWT_ACCESS_TOKEN>", file=sys.stderr)
        return 2

    token = sys.argv[1].strip()
    base = os.environ.get("WS_URL", "ws://127.0.0.1:8000/ws").rstrip("/")
    if base.endswith("/ws"):
        url = f"{base}?token={quote(token)}"
    else:
        url = f"{base}/ws?token={quote(token)}"

    try:
        ws = create_connection(url, timeout=10)
        raw = ws.recv()
        ws.close()
    except Exception as e:
        print(f"WebSocket failed: {e}", file=sys.stderr)
        return 1

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        print("Received (non-JSON):", raw[:500])
        return 0

    print(json.dumps(payload, indent=2, ensure_ascii=False))
    if payload.get("type") == "connected":
        print("Smoke OK: connected event received", file=sys.stderr)
        return 0
    print("Unexpected message type:", payload.get("type"), file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
