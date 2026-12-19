import pytest

from sentinel.common.config import Settings


def test_default_settings_are_lightweight_sqlite():
    settings = Settings.from_env(database_url="sqlite:///data/test.db")
    assert settings.database_url.startswith("sqlite:///")
    assert settings.resolved_database_url().endswith("/data/test.db")


def test_rejects_unknown_database_scheme():
    with pytest.raises(ValueError, match="SENTINEL_DATABASE_URL"):
        Settings.from_env(database_url="mysql://localhost/db")


def test_rejects_invalid_log_level(monkeypatch):
    monkeypatch.setenv("SENTINEL_LOG_LEVEL", "VERBOSE")
    with pytest.raises(ValueError, match="SENTINEL_LOG_LEVEL"):
        Settings.from_env(database_url="sqlite:///data/test.db")
