"""IP-based rate limiting middleware."""

import time
from collections import defaultdict
from typing import Dict, List

from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Simple in-memory sliding window rate limiter per IP."""

    def __init__(self, app):
        super().__init__(app)
        self._requests: Dict[str, List[float]] = defaultdict(list)

    def _get_client_ip(self, request: Request) -> str:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    def _is_rate_limited(self, ip: str) -> bool:
        now = time.time()
        window_start = now - settings.RATE_LIMIT_WINDOW_SECONDS
        # Prune old entries
        self._requests[ip] = [t for t in self._requests[ip] if t > window_start]
        if len(self._requests[ip]) >= settings.RATE_LIMIT_REQUESTS:
            return True
        self._requests[ip].append(now)
        return False

    async def dispatch(self, request: Request, call_next):
        # Skip rate limiting for health checks
        if request.url.path == "/health":
            return await call_next(request)

        ip = self._get_client_ip(request)
        if self._is_rate_limited(ip):
            raise HTTPException(
                status_code=429,
                detail="Too many requests. Please try again later.",
            )

        response = await call_next(request)
        # Add rate limit headers
        remaining = max(
            0,
            settings.RATE_LIMIT_REQUESTS - len(self._requests.get(ip, [])),
        )
        response.headers["X-RateLimit-Limit"] = str(settings.RATE_LIMIT_REQUESTS)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response
