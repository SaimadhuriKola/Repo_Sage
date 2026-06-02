"""Middleware modules for RepoSage API."""

from .error_handler import (
    ApplicationError,
    ErrorHandlerMiddleware,
    ExternalServiceError,
    ForbiddenError,
    IngestionError,
    NotFoundError,
    RequestLoggingMiddleware,
    UnauthorizedError,
    ValidationError,
)
from .rate_limit import (
    RateLimitMiddleware,
    get_rate_limiter,
    init_rate_limiter,
)

__all__ = [
    # Error handler
    "ErrorHandlerMiddleware",
    "RequestLoggingMiddleware",
    "ApplicationError",
    "IngestionError",
    "ValidationError",
    "NotFoundError",
    "UnauthorizedError",
    "ForbiddenError",
    "ExternalServiceError",
    # Rate limiter
    "RateLimitMiddleware",
    "init_rate_limiter",
    "get_rate_limiter",
]
