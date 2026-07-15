"""
Shared HTTP helpers for RepoSage routers.

Provides a common error boundary so endpoints don't repeat the
``try/except HTTPException/except Exception`` translation boilerplate.
"""

import logging
from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import HTTPException

logger = logging.getLogger(__name__)


@contextmanager
def http_error_boundary(action: str, status_code: int = 500) -> Iterator[None]:
    """
    Translate unexpected exceptions into a structured HTTPException.

    Re-raises any HTTPException unchanged (so intentional 4xx responses are
    preserved) and converts every other exception into
    ``HTTPException(status_code, "Failed to {action}: ...")`` after logging it.

    Args:
        action: Human-readable action for the error detail, e.g. "list repositories".
        status_code: Status code to raise for unexpected errors (default 500).

    Usage:
        with http_error_boundary("list repositories"):
            ...
    """
    try:
        yield
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error while trying to %s", action)
        raise HTTPException(
            status_code=status_code,
            detail=f"Failed to {action}: {str(e)}",
        ) from e
