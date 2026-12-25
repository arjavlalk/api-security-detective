"""Sliding-window rate limiters for authentication and global API endpoints."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from asd_api.config import settings


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(
        self,
        key: str,
        *,
        limit: int | None = None,
        window_seconds: int | None = None,
        detail: str = "Too many authentication attempts. Please try again later.",
    ) -> None:
        """Raise HTTP 429 if key exceeds configured attempts within window."""
        now = time.monotonic()
        window = (
            window_seconds
            if window_seconds is not None
            else settings.auth_rate_limit_window_seconds
        )
        max_hits = limit if limit is not None else settings.auth_rate_limit_max_attempts
        cutoff = now - window

        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= max_hits:
                retry_after = max(1, int(window - (now - bucket[0])))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=detail,
                    headers={"Retry-After": str(retry_after)},
                )
            bucket.append(now)

    def reset(self) -> None:
        """Clear recorded attempts (used in tests)."""
        with self._lock:
            self._hits.clear()


auth_rate_limiter = SlidingWindowRateLimiter()
global_rate_limiter = SlidingWindowRateLimiter()


def client_rate_limit_key(request: Request, scope: str) -> str:
    """Derive a rate-limit key from client IP and endpoint scope."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        ip = forwarded.split(",", 1)[0].strip()
    elif request.client:
        ip = request.client.host
    else:
        ip = "unknown"
    return f"{scope}:{ip}"
