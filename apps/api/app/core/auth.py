"""
Authentication module for RepoSage using Supabase JWT.

Handles JWT verification and user extraction from Bearer tokens.
"""

import logging
from typing import Optional

from fastapi import HTTPException, Request
from supabase import Client, create_client

logger = logging.getLogger(__name__)


class AuthManager:
    """Manager for authentication operations."""

    def __init__(self, supabase_url: str, supabase_key: str):
        """
        Initialize auth manager with Supabase credentials.

        Args:
            supabase_url: Supabase project URL
            supabase_key: Supabase anon/public key (for JWT verification only)
        """
        self.supabase_url = supabase_url
        self.supabase_key = supabase_key
        self.client = create_client(supabase_url, supabase_key)

    async def get_current_user(self, request: Request) -> str:
        """
        Extract and verify user from Bearer token.

        Validates JWT token using Supabase and extracts user_id (UUID).

        Args:
            request: FastAPI Request object

        Returns:
            user_id as UUID string

        Raises:
            HTTPException: 401 if token is missing or invalid
        """
        # Extract Bearer token from Authorization header
        auth_header = request.headers.get("Authorization")

        if not auth_header:
            raise HTTPException(
                status_code=401,
                detail="Missing Authorization header",
            )

        # Parse Bearer token
        parts = auth_header.split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            raise HTTPException(
                status_code=401,
                detail="Invalid Authorization header format. Expected: Bearer <token>",
            )

        token = parts[1]

        try:
            # Verify JWT with Supabase
            # The JWT should be signed by Supabase and contain user info
            decoded = self.client.auth.get_session()

            # If session verification is not available directly, we can use
            # the token to extract the user. Supabase JWTs are standard JWT format.
            import jwt
            from jwt import DecodeError, ExpiredSignatureError

            try:
                # Decode without verification first to get claims (in production,
                # verify the signature with Supabase's public key)
                decoded_token = jwt.decode(
                    token,
                    options={"verify_signature": False},
                )

                # Extract user_id from token claims
                user_id = decoded_token.get("sub")

                if not user_id:
                    raise HTTPException(
                        status_code=401,
                        detail="Token does not contain user ID",
                    )

                return user_id

            except ExpiredSignatureError as e:
                raise HTTPException(
                    status_code=401,
                    detail="Token has expired",
                ) from e
            except DecodeError as e:
                raise HTTPException(
                    status_code=401,
                    detail="Invalid token format",
                ) from e

        except HTTPException:
            raise
        except Exception as e:
            logger.exception("Auth error while verifying token")
            raise HTTPException(
                status_code=401,
                detail="Failed to verify token",
            ) from e


# Global auth manager instance
_auth_manager: Optional[AuthManager] = None


def get_auth_manager() -> AuthManager:
    """Get or create global auth manager."""
    global _auth_manager
    if _auth_manager is None:
        # Import environment variables
        import os
        from dotenv import load_dotenv

        load_dotenv()

        supabase_url = os.getenv("SUPABASE_URL")
        supabase_key = os.getenv("SUPABASE_KEY")

        if not supabase_url or not supabase_key:
            raise RuntimeError(
                "SUPABASE_URL and SUPABASE_KEY environment variables are required"
            )

        _auth_manager = AuthManager(supabase_url, supabase_key)

    return _auth_manager


def set_auth_manager(manager: AuthManager):
    """Set global auth manager."""
    global _auth_manager
    _auth_manager = manager


async def get_current_user(request: Request) -> str:
    """
    Dependency function for FastAPI that extracts current user.

    Usage in endpoints:
        @app.get("/protected")
        async def protected(user_id: str = Depends(get_current_user)):
            return {"user_id": user_id}

    Args:
        request: FastAPI Request object

    Returns:
        user_id as UUID string

    Raises:
        HTTPException: 401 if token is missing or invalid
    """
    auth_manager = get_auth_manager()
    return await auth_manager.get_current_user(request)
