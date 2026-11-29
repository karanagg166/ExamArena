import logging

from app.core.config import Settings


def _settings(**overrides):
    base = {
        "DATABASE_URL": "postgresql+asyncpg://u:p@localhost:5432/exam_arena_test",
        "ENVIRONMENT": "production",
    }
    base.update(overrides)
    return Settings(_env_file=None, **base)


def test_weak_production_key_warns_but_does_not_block_startup(caplog):
    # Regression: a hard failure here took the production API down.
    with caplog.at_level(logging.WARNING, logger="app.core.config"):
        settings = _settings(SECRET_KEY="short-key")
    assert settings.SECRET_KEY == "short-key"
    assert "SECURITY WARNING" in caplog.text


def test_strong_production_key_is_silent(caplog):
    with caplog.at_level(logging.WARNING, logger="app.core.config"):
        _settings(SECRET_KEY="x" * 48)
    assert "SECURITY WARNING" not in caplog.text
