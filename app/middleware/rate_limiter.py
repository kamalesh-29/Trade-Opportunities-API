"""
Rate limiting middleware for Trade Opportunities API.

Uses slowapi for decorator-based rate limiting with in-memory storage.
Limits are configurable via environment variables.
"""

from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.config import get_settings
from app.utils.logger import get_logger

logger = get_logger(__name__)
settings = get_settings()


def _key_func(request: Request) -> str:
    """
    Rate-limit key function.

    Uses authenticated username if available, otherwise client IP.
    """
    user = getattr(request.state, "user", None)
    if user and user.get("username"):
        return user["username"]
    return get_remote_address(request)


# ── Global limiter instance ──────────────────────────────────────────────────
limiter = Limiter(
    key_func=_key_func,
    default_limits=[
        f"{settings.RATE_LIMIT_PER_MINUTE}/minute",
        f"{settings.RATE_LIMIT_PER_HOUR}/hour",
    ],
    storage_uri="memory://",
)


async def rate_limit_exceeded_handler(
    request: Request, exc: RateLimitExceeded
) -> JSONResponse:
    """
    Custom handler for HTTP 429 — Too Many Requests.

    Returns a JSON body with retry information.
    """
    logger.warning(
        "Rate limit exceeded for %s on %s %s",
        _key_func(request),
        request.method,
        request.url.path,
    )
    retry_after = getattr(exc, "retry_after", 60)
    return JSONResponse(
        status_code=429,
        content={
            "status": "error",
            "error": "Rate limit exceeded",
            "detail": str(exc.detail),
            "retry_after_seconds": retry_after,
        },
        headers={"Retry-After": str(retry_after)},
    )
