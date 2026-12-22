from __future__ import annotations

import asyncio
import sys

import structlog

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.worker.main import run_worker

logger = structlog.get_logger(__name__)


def main() -> int:
    settings = get_settings()
    configure_logging(settings)
    if not settings.bot_token:
        logger.error("notification_worker_no_bot_token")
        return 2
    try:
        asyncio.run(run_worker(settings))
    except KeyboardInterrupt:
        logger.info("notification_worker_interrupted")
    except Exception as exc:
        logger.error("notification_worker_failed", error_type=type(exc).__name__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
