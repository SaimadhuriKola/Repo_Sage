"""
Settings and configuration for RepoSage API.

Loads environment variables and provides a singleton settings instance.
"""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # API Configuration
    api_title: str = "RepoSage API"
    api_version: str = "0.1.0"
    debug: bool = False
    environment: str = "development"  # development, staging, production

    # Supabase
    supabase_url: str = ""
    supabase_key: str = ""
    supabase_service_key: str | None = None

    # Google APIs
    google_api_key: str = ""
    gemini_api_key: str | None = None

    # Groq
    groq_api_key: str = ""

    # Langfuse (optional for tracing)
    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_host: str = "https://cloud.langfuse.com"

    # Database
    database_url: str | None = None
    postgres_host: str | None = None
    postgres_port: int | None = 5432
    postgres_db: str | None = None
    postgres_user: str | None = None
    postgres_password: str | None = None

    # JWT
    jwt_secret: str | None = None

    # Rate Limiting (Upstash Redis)
    upstash_redis_url: str | None = None
    upstash_redis_token: str | None = None

    # Monitoring & Error Tracking (Sentry)
    sentry_dsn: str | None = None

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


# Singleton settings instance
_settings: Settings | None = None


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
