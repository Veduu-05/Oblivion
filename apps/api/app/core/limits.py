import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import HTTPException

# shortcut: counts live in one process, move to Redis when the API runs more than one worker.
_hits: defaultdict[str, deque[float]] = defaultdict(deque)
_lock = Lock()


def limit(key: str, times: int, seconds: int) -> None:
    """Raise 429 once `key` was used `times` times in the last `seconds`."""
    now = time.monotonic()
    with _lock:
        if len(_hits) > 50_000:
            _hits.clear()
        hits = _hits[key]
        while hits and hits[0] <= now - seconds:
            hits.popleft()
        if len(hits) >= times:
            wait = "Try again tomorrow" if seconds >= 86400 else "Wait a few minutes and try again"
            raise HTTPException(429, f"Too many attempts. {wait}.")
        hits.append(now)


def reset() -> None:
    _hits.clear()
