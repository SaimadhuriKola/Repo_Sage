"""
Rate limiting middleware for RepoSage API using Upstash Redis.

Implements token bucket rate limiting with different limits per endpoint.
Uses httpx to call Upstash REST API (no extra dependencies).

Rate limits:
- POST /repos: 10 req/min (ingestion is heavy)
- GET /conversations/*/stream: 60 req/min (streaming chat)
- Global: 200 req/min per user

Key format: "rate:{user_id}:{endpoint_slug}:{time_bucket}"
Time bucket: floor(current_time / 60) for minute-level granularity
"""

import hashlib
import json
import time
import uuid
from typing import Optional

import httpx
import jwt
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send

from ..core.settings import get_settings


class RateLimitError(Exception):
    """Rate limit exceeded."""

    pass


class UpstashRateLimiter:
    """Rate limiter using Upstash Redis."""

    def __init__(
        self,
        redis_url: str,
        redis_token: str,
    ):
        """
        Initialize Upstash rate limiter.

        Args:
            redis_url: Upstash Redis URL (REST endpoint)
            redis_token: Upstash Redis token
        """
        self.redis_url = redis_url.rstrip("/")
        self.redis_token = redis_token
        self.client = httpx.AsyncClient(
            headers={
                "Authorization": f"Bearer {redis_token}",
            },
            timeout=5.0,
        )

        # Rate limit configs: (requests, window_seconds)
        self.limits = {
            "ingestion": (10, 60),  # 10 req/min
            "stream": (60, 60),  # 60 req/min
            "global": (200, 60),  # 200 req/min
        }

    async def check_rate_limit(
        self,
        user_id: str,
        endpoint: str,
    ) -> tuple[bool, Optional[int]]:
        """
        Check if request is within rate limit.

        Args:
            user_id: User identifier
            endpoint: Endpoint name (ingestion, stream, global)

        Returns:
            (is_allowed, retry_after_seconds)
        """
        try:
            if endpoint not in self.limits:
                endpoint = "global"

            requests_limit, window_seconds = self.limits[endpoint]

            # Use minute-level bucket
            time_bucket = int(time.time() / window_seconds)
            key = f"rate:{user_id}:{endpoint}:{time_bucket}"

            # Get current count
            count_response = await self.client.get(
                f"{self.redis_url}/get/{key}",
            )

            current_count = 0
            if count_response.status_code == 200:
                data = count_response.json()
                if data.get("result") is not None:
                    try:
                        current_count = int(data["result"])
                    except (ValueError, TypeError):
                        current_count = 0

            # Check limit
            if current_count >= requests_limit:
                # Calculate retry-after (seconds until next bucket)
                next_bucket = time_bucket + 1
                retry_after = int((next_bucket * window_seconds) - time.time())
                return False, max(1, retry_after)

            # Increment counter
            ttl = window_seconds + 1  # Expire after window
            await self.client.post(
                f"{self.redis_url}/incr/{key}",
            )

            # Set TTL if this is the first request
            if current_count == 0:
                await self.client.post(
                    f"{self.redis_url}/expire/{key}",
                    json={"ttl": ttl},
                )

            return True, None

        except Exception as e:
            # On error, allow request (fail open)
            print(f"Rate limit check error: {e}")
            return True, None

    async def close(self) -> None:
        """Close HTTP client."""
        await self.client.aclose()


# Global rate limiter instance
_rate_limiter: Optional[UpstashRateLimiter] = None


def get_rate_limiter() -> Optional[UpstashRateLimiter]:
    """Get global rate limiter instance."""
    return _rate_limiter


def init_rate_limiter() -> None:
    """Initialize rate limiter from settings."""
    global _rate_limiter

    settings = get_settings()

    # Upstash Redis is optional
    if not settings.upstash_redis_url or not settings.upstash_redis_token:
        print("WARNING: Upstash Redis not configured. Rate limiting disabled.")
        return

    _rate_limiter = UpstashRateLimiter(
        redis_url=settings.upstash_redis_url,
        redis_token=settings.upstash_redis_token,
    )


def _get_user_id(request: Request) -> str:
    """Derive a rate-limit key from a trusted identity.

    Never trusts client-supplied identity headers (e.g. ``X-User-ID``), which
    could otherwise be spoofed to evade or poison another user's rate limit.
    Prefers the verified subject of the bearer token, falling back to a hash
    of the client IP address for unauthenticated requests.
    """
    auth_header = request.headers.get("Authorization")
    if auth_header:
        parts = auth_header.split()
        if len(parts) == 2 and parts[0].lower() == "bearer":
            try:
                from ..core.auth import get_auth_manager

                decoded = jwt.decode(
                    parts[1],
                    get_auth_manager().jwt_secret,
                    algorithms=["HS256"],
                    audience="authenticated",
                )
                sub = decoded.get("sub")
                if sub:
                    return f"user:{sub}"
            except Exception:
                # Fall through to IP-based limiting on any verification failure.
                pass

    # Fallback: hash of client IP address
    client_host = request.client.host if request.client else "unknown"
    return "ip:" + hashlib.sha256(client_host.encode()).hexdigest()[:16]


def _classify_endpoint(path: str, method: str) -> str:
    """Classify endpoint for rate limiting."""
    if method == "POST" and "/repos" in path:
        return "ingestion"
    elif method == "GET" and "/stream" in path:
        return "stream"
    else:
        return "global"


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Rate limiting middleware for RepoSage API."""

    async def dispatch(self, request: Request, call_next) -> Response:
        """Check rate limit before processing request."""
        # Skip rate limiting for health checks and static files
        if request.url.path in ["/health", "/", "/docs", "/openapi.json"]:
            return await call_next(request)

        # Skip rate limiting if not configured
        limiter = get_rate_limiter()
        if not limiter:
            return await call_next(request)

        # Get rate limit endpoint
        user_id = _get_user_id(request)
        endpoint = _classify_endpoint(request.url.path, request.method)

        # Check rate limit
        is_allowed, retry_after = await limiter.check_rate_limit(user_id, endpoint)

        if not is_allowed:
            # Rate limit exceeded
            return Response(
                status_code=429,
                content=json.dumps(
                    {
                        "error": {
                            "code": "RATE_LIMIT_EXCEEDED",
                            "message": f"Rate limit exceeded for {endpoint}",
                            "request_id": str(uuid.uuid4()),
                        }
                    }
                ),
                media_type="application/json",
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(limiter.limits[endpoint][0]),
                    "X-RateLimit-Window": str(limiter.limits[endpoint][1]),
                },
            )

        # Proceed with request
        response = await call_next(request)

        # Add rate limit headers to response
        endpoint_limit, window = limiter.limits.get(endpoint, (200, 60))
        response.headers["X-RateLimit-Limit"] = str(endpoint_limit)
        response.headers["X-RateLimit-Window"] = str(window)

        return response
