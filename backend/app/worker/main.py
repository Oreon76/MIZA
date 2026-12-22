from __future__ import annotations

import asyncio
import contextlib
import signal
from datetime import UTC, datetime
from time import monotonic

import structlog

from app.bot.factory import create_bot
from app.bot.services.telegram import TelegramGateway
from app.core.config import Settings
from app.infrastructure.db.session import Database
from app.infrastructure.redis.client import RedisStore, create_redis
from app.worker.scheduler import ReminderScheduler
from app.worker.worker import NotificationWorker

logger = structlog.get_logger(__name__)

HEARTBEAT_KEY = "notification:worker:heartbeat"


def _install_stop_handlers(stop: asyncio.Event) -> None:
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except (NotImplementedError, RuntimeError):
            # Windows asyncio does not support add_signal_handler.
            with contextlib.suppress(ValueError, OSError):
                signal.signal(sig, lambda *_: stop.set())


async def _heartbeat(redis: RedisStore | None, interval: int) -> None:
    if redis is None:
        return
    try:
        await redis.set(
            HEARTBEAT_KEY,
            datetime.now(UTC).isoformat(),
            ex=max(30, interval * 3),
        )
    except Exception as exc:
        logger.warning("notification_worker_heartbeat_failed", error_type=type(exc).__name__)


async def run_worker(settings: Settings) -> None:
    database = Database(settings.database_url, echo=settings.database_echo)
    bot = create_bot(settings)
    gateway = TelegramGateway(bot)
    redis: RedisStore | None = create_redis(settings.redis_url) if settings.redis_url else None
    worker = NotificationWorker(
        session_factory=database.session_factory,
        settings=settings,
        gateway=gateway,
    )
    scheduler = ReminderScheduler(
        session_factory=database.session_factory,
        settings=settings,
    )
    stop = asyncio.Event()
    _install_stop_handlers(stop)
    last_scheduler = 0.0
    try:
        await database.check()
        await _heartbeat(redis, settings.notification_worker_interval_seconds)
        logger.info("notification_worker_started")
        while not stop.is_set():
            now = datetime.now(UTC)
            now_monotonic = monotonic()
            try:
                if (
                    now_monotonic - last_scheduler
                    >= settings.notification_scheduler_interval_seconds
                ):
                    await scheduler.run_once(now)
                    last_scheduler = now_monotonic
                await worker.run_once(now)
            except Exception as exc:
                logger.error(
                    "notification_worker_cycle_failed",
                    error_type=type(exc).__name__,
                )
            await _heartbeat(redis, settings.notification_worker_interval_seconds)
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(
                    stop.wait(),
                    timeout=settings.notification_worker_interval_seconds,
                )
    finally:
        logger.info("notification_worker_stopped")
        await bot.session.close()
        if redis is not None:
            await redis.aclose()
        await database.dispose()
