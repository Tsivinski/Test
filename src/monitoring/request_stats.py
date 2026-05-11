"""In-memory снимок HTTP-трафика за скользящее окно (запросов/мин, доля 5xx)."""
from __future__ import annotations

import threading
import time
from collections import deque
from typing import Deque, Tuple

_lock = threading.Lock()
_events: Deque[Tuple[float, int]] = deque(maxlen=50_000)


def record_request(status_code: int) -> None:
    with _lock:
        _events.append((time.time(), status_code))


def _prune_and_sample(window_sec: float) -> list[Tuple[float, int]]:
    cutoff = time.time() - window_sec
    with _lock:
        while _events and _events[0][0] < cutoff:
            _events.popleft()
        return list(_events)  # copy under lock


def get_traffic_summary(window_sec: int = 60) -> dict[str, float | int]:
    recent = _prune_and_sample(float(window_sec))
    total = len(recent)
    errors = sum(1 for _, s in recent if s >= 500)
    rpm = total
    err_pct = round((errors / total) * 100, 2) if total else 0.0
    return {
        "requests_per_minute": rpm,
        "error_rate_percent": err_pct,
        "window_seconds": window_sec,
    }
