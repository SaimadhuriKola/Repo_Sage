"""
Global error handler middleware for RepoSage API.

Catches all unhandled exceptions and returns structured JSON responses.
Logs errors to Sentry for monitoring.
Never exposes stack traces in production.
"""

import json
import logging
import traceback
import uuid
from typing import Optional

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from ..core.settings import get_settings

# Optional Sentry integration
try:
    import sentry_sdk
    HAS_SENTRY = True
except ImportError:
    HAS_SENTRY = False


logger = logging.getLogger(__name__)


class ApplicationError(Exception):
    """Base class for application errors."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 500,
        details: Optional[dict] = None,
    ):
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}
        super().__init__(message)


class IngestionError(ApplicationError):
    """Error during repository ingestion."""

    def __init__(self, message: str, details: Optional[dict] = None):
        super().__init__(
            code="INGESTION_ERROR",
            message=message,
            status_code=400,
            details=details,
        )


class ValidationError(ApplicationError):
    """Validation error in request."""

    def __init__(self, message: str, details: Optional[dict] = None):
        super().__init__(
            code="VALIDATION_ERROR",
            message=message,
            status_code=400,
            details=details,
        )


class NotFoundError(ApplicationError):
    """Resource not found."""

    def __init__(self, resource: str, identifier: str):
        super().__init__(
            code="NOT_FOUND",
            message=f"{resource} not found: {identifier}",
            status_code=404,
        )


class UnauthorizedError(ApplicationError):
    """Authentication failed."""

    def __init__(self, message: str = "Unauthorized"):
        super().__init__(
            code="UNAUTHORIZED",
            message=message,
            status_code=401,
        )


class ForbiddenError(ApplicationError):
    """Permission denied."""

    def __init__(self, message: str = "Access denied"):
        super().__init__(
            code="FORBIDDEN",
            message=message,
            status_code=403,
        )


class ExternalServiceError(ApplicationError):
    """Error calling external service."""

    def __init__(self, service: str, message: str):
        super().__init__(
            code="EXTERNAL_SERVICE_ERROR",
            message=f"Error calling {service}: {message}",
            status_code=503,
        )


def _init_sentry() -> None:
    """Initialize Sentry if configured."""
    if not HAS_SENTRY:
        return

    settings = get_settings()

    if not settings.sentry_dsn:
        return

    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment=settings.environment,
        traces_sample_rate=0.1,  # 10% of transactions
    )


# Initialize Sentry on module load
_init_sentry()


class ErrorHandlerMiddleware(BaseHTTPMiddleware):
    """Global error handler middleware."""

    async def dispatch(self, request: Request, call_next) -> Response:
        """Catch and handle all exceptions."""
        request_id = str(uuid.uuid4())

        # Store request_id in state for logging
        request.state.request_id = request_id

        try:
            response = await call_next(request)
            return response

        except ApplicationError as e:
            # Application errors: return with appropriate status code
            logger.warning(
                f"Application error: {e.code}",
                extra={
                    "request_id": request_id,
                    "path": request.url.path,
                    "method": request.method,
                    "code": e.code,
                },
            )

            return Response(
                status_code=e.status_code,
                content=json.dumps(
                    {
                        "error": {
                            "code": e.code,
                            "message": e.message,
                            "details": e.details,
                            "request_id": request_id,
                        }
                    }
                ),
                media_type="application/json",
            )

        except ValueError as e:
            # Validation errors from Pydantic, etc.
            logger.warning(
                f"Validation error: {str(e)}",
                extra={
                    "request_id": request_id,
                    "path": request.url.path,
                    "method": request.method,
                },
            )

            return Response(
                status_code=400,
                content=json.dumps(
                    {
                        "error": {
                            "code": "VALIDATION_ERROR",
                            "message": str(e),
                            "request_id": request_id,
                        }
                    }
                ),
                media_type="application/json",
            )

        except Exception as e:
            # Unhandled exceptions: log and return generic error
            error_msg = str(e)

            # Log full exception
            logger.exception(
                f"Unhandled exception: {type(e).__name__}",
                extra={
                    "request_id": request_id,
                    "path": request.url.path,
                    "method": request.method,
                    "exception": error_msg,
                },
            )

            # Send to Sentry if configured
            settings = get_settings()
            if HAS_SENTRY and settings.sentry_dsn:
                with sentry_sdk.push_scope() as scope:
                    scope.set_tag("request_id", request_id)
                    scope.set_context(
                        "http_request",
                        {
                            "path": request.url.path,
                            "method": request.method,
                            "query": dict(request.query_params),
                        },
                    )
                    sentry_sdk.capture_exception(e)

            # Build error response
            error_response = {
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Something went wrong. Please try again later.",
                    "request_id": request_id,
                }
            }

            # Include error details in development/debug mode
            if settings.debug:
                error_response["error"]["details"] = {
                    "exception_type": type(e).__name__,
                    "exception_message": error_msg,
                    "traceback": traceback.format_exc(),
                }

            return Response(
                status_code=500,
                content=json.dumps(error_response),
                media_type="application/json",
            )


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Middleware to log all requests and responses."""

    async def dispatch(self, request: Request, call_next) -> Response:
        """Log request and response."""
        request_id = getattr(request.state, "request_id", str(uuid.uuid4()))

        # Log request
        logger.info(
            f"HTTP {request.method} {request.url.path}",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "query": dict(request.query_params),
            },
        )

        try:
            response = await call_next(request)

            # Log response
            logger.info(
                f"HTTP {request.method} {request.url.path} - {response.status_code}",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                },
            )

            # Add request ID to response headers
            response.headers["X-Request-ID"] = request_id

            return response

        except Exception:
            # Exception will be handled by ErrorHandlerMiddleware
            raise
