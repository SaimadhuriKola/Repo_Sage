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

    # Supabase
    supabase_url: str
    supabase_key: str

    # Google APIs
    google_api_key: str

    # Groq
    groq_api_key: str

    # Langfuse (optional for tracing)
    langfuse_public_key: Optional[str] = None
    langfuse_secret_key: Optional[str] = None
    langfuse_host: str = "https://cloud.langfuse.com"

    # Database
    database_url: Optional[str] = None

    # JWT
    jwt_secret: Optional[str] = None

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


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
