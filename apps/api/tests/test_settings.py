"""Unit tests for settings singleton behavior."""

from app.core.settings import Settings, get_settings, set_settings


class TestSettings:
    def test_get_settings_is_singleton(self):
        assert get_settings() is get_settings()

    def test_set_settings_overrides(self):
        custom = Settings(groq_api_key="test-key", environment="staging")
        set_settings(custom)
        assert get_settings() is custom
        assert get_settings().groq_api_key == "test-key"

    def test_optional_fields_default_none(self):
        s = Settings()
        assert s.database_url is None
        assert s.sentry_dsn is None

    def test_langfuse_host_has_default(self):
        assert Settings().langfuse_host.startswith("http")
