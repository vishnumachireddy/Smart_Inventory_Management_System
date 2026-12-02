import os
import time
import threading
from collections import defaultdict, deque
from fastapi import HTTPException, Request, status


class SlidingWindowRateLimiter:
    """Thread-safe in-memory IP rate limiter for public onboarding and auth endpoints."""

    def __init__(self, max_requests: int, window_seconds: int):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits = defaultdict(deque)
        self._lock = threading.Lock()

    def clear(self):
        with self._lock:
            self._hits.clear()

    def __call__(self, request: Request):
        # Allow bypassing rate limits during automated test runs unless explicitly enabled
        if (os.environ.get("TESTING") == "1") and not os.environ.get("ENABLE_RATE_LIMIT_TEST"):
            return

        client_ip = request.client.host if request.client else "unknown"
        key = f"{request.url.path}:{client_ip}"
        now = time.monotonic()
        cutoff = now - self.window_seconds

        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                retry_after = max(1, int(self.window_seconds - (now - q[0])))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Too many requests. Please try again in {retry_after} seconds.",
                    headers={"Retry-After": str(retry_after)},
                )
            q.append(now)

    def check_key(self, scope_key: str) -> None:
        """Apply sliding-window limit by custom composite key (e.g. normalized email + IP)."""
        if (os.environ.get("TESTING") == "1") and not os.environ.get("ENABLE_RATE_LIMIT_TEST"):
            return

        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._hits[scope_key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                retry_after = max(1, int(self.window_seconds - (now - q[0])))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Too many attempts. Please wait {retry_after} seconds before retrying.",
                    headers={"Retry-After": str(retry_after)},
                )
            q.append(now)


onboarding_rate_limiter = SlidingWindowRateLimiter(max_requests=10, window_seconds=60)
auth_rate_limiter = SlidingWindowRateLimiter(max_requests=25, window_seconds=60)
activation_rate_limiter = SlidingWindowRateLimiter(max_requests=15, window_seconds=60)
staff_register_rate_limiter = SlidingWindowRateLimiter(max_requests=8, window_seconds=300)
staff_otp_rate_limiter = SlidingWindowRateLimiter(max_requests=12, window_seconds=300)
staff_resend_rate_limiter = SlidingWindowRateLimiter(max_requests=5, window_seconds=300)
staff_status_rate_limiter = SlidingWindowRateLimiter(max_requests=20, window_seconds=60)
