from datetime import datetime
from enum import StrEnum

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class AppEnv(StrEnum):
    development = "development"
    test = "test"
    staging = "staging"
    production = "production"


class LogFormat(StrEnum):
    console = "console"
    json = "json"


class BotMode(StrEnum):
    disabled = "disabled"
    polling = "polling"
    webhook = "webhook"


DEFAULT_DATABASE_URL = "postgresql+asyncpg://miza:change-me-local@localhost:5432/miza"
DEFAULT_SECRET = "change-me-in-production"


class Settings(BaseSettings):
    """Runtime configuration. Secrets come from the environment, never from Git."""

    app_name: str = "MIZA API"
    app_version: str = "0.1.0"
    app_env: AppEnv = AppEnv.development
    debug: bool = False

    log_level: str = "INFO"
    log_format: LogFormat = LogFormat.console

    database_url: str = DEFAULT_DATABASE_URL
    database_echo: bool = False

    cors_origins: list[str] = []
    docs_enabled: bool | None = None

    default_business_slug: str = "miza"
    default_business_name: str = "МИЗА"
    privacy_version: str = "2026-11-27"
    dev_auth_enabled: bool = False
    dev_auth_telegram_id: int = 900_000_001
    main_developer_telegram_id_1: int | None = None
    main_developer_telegram_id_2: int | None = None
    developer_stats_since: datetime | None = None
    service_photos_dir: str = "../service-photos"
    master_photos_dir: str = "../master-photos"

    secret_key: str = DEFAULT_SECRET
    jwt_issuer: str = "miza-api"
    jwt_audience: str = "miza-mini-app"
    access_token_ttl_seconds: int = 3600
    refresh_token_ttl_days: int = 30
    init_data_ttl_seconds: int = 300
    replay_ttl_seconds: int = 300
    auth_rate_limit_per_minute: int = 10
    auth_refresh_rate_limit_per_minute: int = 30
    auth_logout_rate_limit_per_minute: int = 30
    trust_proxy_headers: bool = False

    bot_token: str | None = None
    bot_mode: BotMode = BotMode.disabled
    bot_webhook_secret: str | None = None
    bot_webhook_url: str | None = None
    mini_app_url: str | None = None
    bot_fsm_ttl_seconds: int = 900
    bot_rate_limit_per_minute: int = 20
    booking_rate_limit_per_minute: int = 20
    notification_max_attempts: int = 5
    notification_batch_size: int = 50
    notification_worker_interval_seconds: int = 5
    notification_scheduler_interval_seconds: int = 30
    notification_stale_seconds: int = 600
    redis_url: str | None = None
    owner_telegram_ids: list[int] = []
    sentry_dsn: str | None = None

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @field_validator(
        "main_developer_telegram_id_1",
        "main_developer_telegram_id_2",
        mode="before",
    )
    @classmethod
    def parse_main_developer_id(cls, value: object) -> int | None:
        """Invalid or non-positive values simply leave this slot disabled."""
        if value is None or isinstance(value, bool):
            return None
        if isinstance(value, int):
            return value if value > 0 else None
        if not isinstance(value, str):
            return None
        text = value.strip()
        if not text:
            return None
        try:
            parsed = int(text, 10)
        except ValueError:
            return None
        return parsed if parsed > 0 else None

    @model_validator(mode="after")
    def validate_settings(self) -> "Settings":
        if self.access_token_ttl_seconds < 60:
            raise ValueError("ACCESS_TOKEN_TTL_SECONDS must be at least 60")
        if self.refresh_token_ttl_days < 1:
            raise ValueError("REFRESH_TOKEN_TTL_DAYS must be at least 1")
        if self.init_data_ttl_seconds < 30:
            raise ValueError("INIT_DATA_TTL_SECONDS must be at least 30")
        if self.replay_ttl_seconds < self.init_data_ttl_seconds:
            raise ValueError("REPLAY_TTL_SECONDS must be >= INIT_DATA_TTL_SECONDS")
        for name in (
            "auth_rate_limit_per_minute",
            "auth_refresh_rate_limit_per_minute",
            "auth_logout_rate_limit_per_minute",
        ):
            if getattr(self, name) < 1:
                raise ValueError(f"{name.upper()} must be at least 1")

        if self.bot_fsm_ttl_seconds < 60:
            raise ValueError("BOT_FSM_TTL_SECONDS must be at least 60")
        if self.bot_rate_limit_per_minute < 1:
            raise ValueError("BOT_RATE_LIMIT_PER_MINUTE must be at least 1")
        if self.booking_rate_limit_per_minute < 1:
            raise ValueError("BOOKING_RATE_LIMIT_PER_MINUTE must be at least 1")
        if self.notification_max_attempts < 1:
            raise ValueError("NOTIFICATION_MAX_ATTEMPTS must be at least 1")
        if self.notification_batch_size < 1:
            raise ValueError("NOTIFICATION_BATCH_SIZE must be at least 1")
        if self.notification_worker_interval_seconds < 1:
            raise ValueError("NOTIFICATION_WORKER_INTERVAL_SECONDS must be at least 1")
        if self.notification_scheduler_interval_seconds < 1:
            raise ValueError("NOTIFICATION_SCHEDULER_INTERVAL_SECONDS must be at least 1")
        if self.notification_stale_seconds < 30:
            raise ValueError("NOTIFICATION_STALE_SECONDS must be at least 30")
        if self.mini_app_url and not self.mini_app_url.startswith("https://"):
            raise ValueError("MINI_APP_URL must use HTTPS")
        if self.bot_mode is BotMode.webhook:
            if not self.bot_token:
                raise ValueError("BOT_TOKEN is required for webhook mode")
            if not self.bot_webhook_url or not self.bot_webhook_url.startswith("https://"):
                raise ValueError("BOT_WEBHOOK_URL must be an HTTPS URL for webhook mode")
            if not self.bot_webhook_secret or len(self.bot_webhook_secret) < 16:
                raise ValueError("BOT_WEBHOOK_SECRET must be at least 16 characters")

        if self.app_env is not AppEnv.production:
            return self

        if self.dev_auth_enabled:
            raise ValueError("DEV_AUTH_ENABLED is not allowed in production")
        if self.bot_mode is BotMode.polling:
            raise ValueError("BOT_MODE=polling is not allowed in production; use webhook")
        if self.debug:
            raise ValueError("DEBUG must be false in production")
        if self.secret_key == DEFAULT_SECRET or len(self.secret_key) < 32:
            raise ValueError("SECRET_KEY must be a unique value of at least 32 characters")
        if self.database_url == DEFAULT_DATABASE_URL:
            raise ValueError("DATABASE_URL must be set explicitly in production")
        if "*" in self.cors_origins:
            raise ValueError("Wildcard CORS origins are forbidden in production")
        if self.docs_enabled:
            raise ValueError("API docs must be disabled in production")
        if not self.redis_url:
            raise ValueError("REDIS_URL is required in production (auth replay protection)")
        if not self.bot_token:
            raise ValueError("BOT_TOKEN is required in production (Telegram initData validation)")
        return self

    @property
    def main_developer_telegram_ids(self) -> frozenset[int]:
        return frozenset(
            telegram_id
            for telegram_id in (
                self.main_developer_telegram_id_1,
                self.main_developer_telegram_id_2,
            )
            if telegram_id is not None
        )

    @property
    def docs_url(self) -> str | None:
        if self.docs_enabled is True:
            return "/docs"
        if self.docs_enabled is False:
            return None
        return "/docs" if self.app_env is not AppEnv.production else None

    @property
    def openapi_url(self) -> str | None:
        if self.docs_url is None:
            return None
        return "/api/openapi.json"


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def reset_settings_cache() -> None:
    """Test helper: clear process-wide settings cache."""
    global _settings
    _settings = None
