"""Lightweight thread-safe in-memory sliding-window rate limiter.

Protects authentication endpoints against credential-stuffing and spam
without introducing external infrastructure dependencies.
Note: For multi-worker production deployments, pair with a shared store
(e.g., Redis) or reverse-proxy rate limiting.
"""

from collections import defaultdict, deque
import math
import threading
import time
from fastapi import HTTPException, Request, status


class SlidingWindowRateLimiter:
    def __init__(self, max_requests: int, window_seconds: int):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            dq = self._hits[key]
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if len(dq) >= self.max_requests:
                retry_after = max(1, math.ceil(dq[0] + self.window_seconds - now))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please wait before trying again.",
                    headers={"Retry-After": str(retry_after)},
                )
            dq.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


def get_client_ip(request: Request) -> str:
    # Intentionally uses the direct socket peer address rather than untrusted X-Forwarded-For headers.
    return request.client.host if request.client and request.client.host else "unknown"
