"""
Settings and configuration for RepoSage API.

Loads environment variables and provides a singleton settings instance.
"""

from typing import Optional

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # API Configuration
    api_title: str = "RepoSage API"
    api_version: str = "0.1.0"
    debug: bool = False
    environment: str = "development"  # development, staging, production

    # Supabase
    supabase_url: str
    supabase_key: str
    supabase_service_key: Optional[str] = None
    # Secret used by Supabase to sign JWTs (HS256). Required to verify tokens.
    supabase_jwt_secret: Optional[str] = None

    # CORS: comma-separated list of allowed origins.
    # Leave empty to fall back to safe localhost defaults in development.
    cors_allow_origins: str = ""

    # Google APIs
    google_api_key: str
    gemini_api_key: Optional[str] = None

    # Groq
    groq_api_key: str

    # Langfuse (optional for tracing)
    langfuse_public_key: Optional[str] = None
    langfuse_secret_key: Optional[str] = None
    langfuse_host: str = "https://cloud.langfuse.com"

    # Database
    database_url: Optional[str] = None
    postgres_host: Optional[str] = None
    postgres_port: Optional[int] = 5432
    postgres_db: Optional[str] = None
    postgres_user: Optional[str] = None
    postgres_password: Optional[str] = None

    # JWT
    jwt_secret: Optional[str] = None

    # Rate Limiting (Upstash Redis)
    upstash_redis_url: Optional[str] = None
    upstash_redis_token: Optional[str] = None

    # Monitoring & Error Tracking (Sentry)
    sentry_dsn: Optional[str] = None

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False

    def cors_origins(self) -> list[str]:
        """Resolve the list of allowed CORS origins.

        Uses the explicit ``cors_allow_origins`` allowlist when provided.
        Falls back to common localhost dev origins outside of production so
        that a wildcard origin is never combined with credentialed requests.
        """
        if self.cors_allow_origins.strip():
            return [
                origin.strip() for origin in self.cors_allow_origins.split(",") if origin.strip()
            ]

        if self.environment.lower() == "production":
            return []

        return [
            "http://localhost:5173",
            "http://localhost:3000",
            "http://127.0.0.1:5173",
            "http://127.0.0.1:3000",
        ]


# Singleton settings instance
_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Get or create global settings instance."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def set_settings(settings: Settings):
    """Override settings (for testing)."""
    global _settings
    _settings = settings
