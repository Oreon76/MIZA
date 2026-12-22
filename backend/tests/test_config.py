import pytest
from pydantic import ValidationError

from app.core.config import DEFAULT_DATABASE_URL, DEFAULT_SECRET, Settings


def test_development_defaults() -> None:
    settings = Settings(_env_file=None)
    assert settings.app_env == "development"
    assert settings.docs_url == "/docs"
    assert settings.debug is False


def test_production_rejects_debug() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="production",
            debug=True,
            secret_key="x" * 40,
            database_url="postgresql+asyncpg://user:pass@db:5432/miza",
        )


def test_production_rejects_default_secret() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="production",
            secret_key=DEFAULT_SECRET,
            database_url="postgresql+asyncpg://user:pass@db:5432/miza",
        )


def test_production_rejects_default_database() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="production",
            secret_key="x" * 40,
            database_url=DEFAULT_DATABASE_URL,
        )


def test_production_rejects_wildcard_cors() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="production",
            secret_key="x" * 40,
            database_url="postgresql+asyncpg://user:pass@db:5432/miza",
            cors_origins=["*"],
        )


def test_production_accepts_safe_values() -> None:
    settings = Settings(
        _env_file=None,
        app_env="production",
        secret_key="x" * 40,
        database_url="postgresql+asyncpg://user:pass@db:5432/miza",
        redis_url="redis://redis:6379/0",
        bot_token="123456:test",
    )
    assert settings.docs_url is None
    assert settings.openapi_url is None


def test_rejects_replay_ttl_shorter_than_init_data() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            init_data_ttl_seconds=300,
            replay_ttl_seconds=60,
        )


def test_production_rejects_missing_redis() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="production",
            secret_key="x" * 40,
            database_url="postgresql+asyncpg://user:pass@db:5432/miza",
            bot_token="123456:test",
            redis_url=None,
        )


def test_main_developer_ids_are_parsed_as_a_set() -> None:
    settings = Settings(
        _env_file=None,
        main_developer_telegram_id_1="123456789",
        main_developer_telegram_id_2=" 987654321 ",
    )
    assert settings.main_developer_telegram_ids == frozenset({123456789, 987654321})


def test_invalid_main_developer_ids_simply_disable_the_slot() -> None:
    settings = Settings(
        _env_file=None,
        main_developer_telegram_id_1="not-a-number",
        main_developer_telegram_id_2="-42",
    )
    assert settings.main_developer_telegram_ids == frozenset()

    one_valid = Settings(
        _env_file=None,
        main_developer_telegram_id_1="123456789",
        main_developer_telegram_id_2="",
    )
    assert one_valid.main_developer_telegram_ids == frozenset({123456789})


def test_production_rejects_missing_bot_token() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="production",
            secret_key="x" * 40,
            database_url="postgresql+asyncpg://user:pass@db:5432/miza",
            redis_url="redis://redis:6379/0",
            bot_token=None,
        )
