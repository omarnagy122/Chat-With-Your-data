"""A per-user limit on questions, counted inside this process.

The window is a deque of request times per user id: the oldest stamp older than the window is
dropped on every check, so nothing has to run in the background. The counters live in memory, so
they start empty after a restart and each process counts its own requests.
"""
import math
import threading
import time
from collections import deque

_lock = threading.Lock()
_hits: dict = {}


def reset() -> None:
    """Forget every counter. Only the tests call this; the server never does."""
    with _lock:
        _hits.clear()


def retry_after(user_id: str, limit: int, window: int) -> int:
    """Zero when this user may ask now, otherwise the seconds to wait before the next question."""
    now = time.monotonic()
    with _lock:
        stamps = _hits.setdefault(user_id, deque())
        while stamps and now - stamps[0] >= window:
            stamps.popleft()
        if len(stamps) >= limit:
            return max(1, math.ceil(window - (now - stamps[0])))
        stamps.append(now)
        return 0
