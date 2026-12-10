from collections import defaultdict, deque
import threading
import time
from typing import Optional

import redis

from app.core.config import get_settings


class RateLimiter:
    """Sliding-window rate limiter backed by Redis with safe in-memory fallback."""

    def __init__(self) -> None:
        settings = get_settings()
        self._limit = settings.rate_limit_requests
        self._window = settings.rate_limit_window_seconds
        self._lock = threading.Lock()
        self._memory_buckets: dict[str, deque[float]] = defaultdict(deque)
        self._redis: Optional[redis.Redis] = None
        try:
            client = redis.from_url(settings.redis_url, socket_connect_timeout=0.5, socket_timeout=0.5)
            client.ping()
            self._redis = client
        except Exception:
            self._redis = None

    @property
    def backend_mode(self) -> str:
        return "redis" if self._redis is not None else "in-memory"

    def check_redis_health(self) -> bool:
        if self._redis is None:
            return False
        try:
            return bool(self._redis.ping())
        except Exception:
            return False

    def is_allowed(self, key: str, limit: Optional[int] = None, window_seconds: Optional[int] = None) -> tuple[bool, int]:
        max_req = limit or self._limit
        win = window_seconds or self._window
        now = time.time()

        if self._redis is not None:
            try:
                redis_key = f"creditiq:rl:{key}"
                pipe = self._redis.pipeline()
                pipe.zremrangebyscore(redis_key, 0, now - win)
                pipe.zcard(redis_key)
                pipe.zadd(redis_key, {str(now): now})
                pipe.expire(redis_key, win + 1)
                _, current_count, _, _ = pipe.execute()
                remaining = max(0, max_req - int(current_count) - 1)
                return int(current_count) < max_req, remaining
            except Exception:
                pass

        with self._lock:
            bucket = self._memory_buckets[key]
            cutoff = now - win
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= max_req:
                return False, 0
            bucket.append(now)
            return True, max_req - len(bucket)


rate_limiter = RateLimiter()
