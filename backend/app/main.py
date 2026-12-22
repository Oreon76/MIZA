from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.api.router import router as api_router
from app.bot.factory import create_bot, create_dispatcher, create_storage, setup_bot_profile
from app.bot.runtime import register_webhook
from app.core.config import AppEnv, BotMode, Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware
from app.infrastructure.db import models as _models  # noqa: F401  (register metadata)
from app.infrastructure.db.session import Database
from app.infrastructure.redis.client import RedisStore, create_redis

logger = structlog.get_logger(__name__)


def create_app(
    settings: Settings | None = None,
    *,
    redis_client: RedisStore | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        database = Database(settings.database_url, echo=settings.database_echo)
        app.state.db = database
        owns_redis = redis_client is None
        redis = (
            redis_client
            if redis_client is not None
            else (create_redis(settings.redis_url) if settings.redis_url else None)
        )
        app.state.redis = redis
        app.state.bot = None
        app.state.bot_dispatcher = None
        app.state.bot_storage = None
        try:
            await database.check()
            logger.info("database_ready", environment=settings.app_env.value)
        except Exception:
            # The process stays up so /health/ready can report the failure.
            logger.warning("database_not_ready_at_startup", exc_info=True)
        if redis is not None:
            try:
                await redis.ping()
                logger.info("redis_ready", environment=settings.app_env.value)
            except Exception:
                logger.warning("redis_not_ready_at_startup", exc_info=True)

        try:
            if settings.bot_mode is BotMode.webhook:
                bot = create_bot(settings)
                bot_storage = create_storage(settings)
                bot_dispatcher = create_dispatcher(
                    settings,
                    database.session_factory,
                    storage=bot_storage,
                    redis=redis,
                )
                app.state.bot = bot
                app.state.bot_dispatcher = bot_dispatcher
                app.state.bot_storage = bot_storage
                if settings.app_env is not AppEnv.test:
                    await setup_bot_profile(bot, settings)
                    if settings.bot_webhook_url:
                        try:
                            await register_webhook(bot, bot_dispatcher, settings)
                        except Exception as exc:
                            logger.warning(
                                "bot_webhook_registration_failed",
                                error_type=type(exc).__name__,
                            )
            elif settings.bot_mode is BotMode.polling:
                # Polling runs in a separate `python -m app.bot` process.
                logger.info("bot_polling_external_process")

            yield
        finally:
            if app.state.bot is not None:
                await app.state.bot.session.close()
            if app.state.bot_storage is not None:
                await app.state.bot_storage.close()
            await database.dispose()
            if redis is not None and owns_redis:
                await redis.aclose()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.debug,
        lifespan=lifespan,
        docs_url=settings.docs_url,
        redoc_url=None,
        openapi_url=settings.openapi_url,
    )
    app.state.settings = settings

    app.add_middleware(RequestContextMiddleware)
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=False,
            allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-ID"],
        )

    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(api_router)

    @app.get("/", tags=["meta"])
    async def root(request: Request) -> dict[str, str]:
        current = request.app.state.settings
        return {
            "service": current.app_name,
            "version": current.app_version,
            "status": "ok",
        }

    return app


app = create_app()
